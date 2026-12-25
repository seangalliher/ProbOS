# BF-1047 (#2106), slice 2b: busy crew members share one wait, and a stop at the terminal has time to end

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25 (v1.1), 2026-12-25 (v2), 2026-12-25 (v3), 2026-12-25 (v4)
**This is v4, after review round 3 and the Architect's decision at the round-three brake** (the design holds; one more round, for F5 only). Round 3 accepted the repair of F4 and found F5; the orchestrator ran its probe again and got the same result. What changed, and why:
- **F5 (P3, a regression of ordinary reach on the console's update path; a wrong claim and a gap in the tests):** v3 said that a queue of an older build "may begin one more" turn after the queue step has begun. It can begin more: every waiting item that finishes without suspending, and then one that suspends (the probe: 0 extra turns on the base, 3 on v3). The text now states that exact bound as an accepted cost (D11), and each sentence about a member's last turn is limited to queues that offer `request_shutdown()` (D2, D11, sections 2, 6a, 10, 16, Q-K1, Q-K2). The same bound holds for an agent that is removed at run time; that is inherited, and only the text changes.
- **New test T10** (Q-15): the turn that an older queue is in when its `shutdown()` first runs is its last one. It pins a bound and is no red-before test: it is green on main.
- **The product changes in one comment** (Q-4). No statement differs from v3; the AST is the same.
- **Blocks changed: Q-4, Q-15, Q-K1, Q-K2.** The other 28 are byte for byte those of v3. Mutation rows M4, M13, M14, M17 and M18 change their count; no row is new.
- **The base moved** to `d679306bd` (#2272: UI, one architecture page, a prompt, the trackers and the ledger files).

**v3, after review round 2.** Round 2 accepted the repairs of F1 and F3 and the record of F2, and found F4, confirmed by reading the code. What changed then, and why:
- **F4 (P2, a regression of v2):** the queue step called `request_shutdown()` on every queue. A console that started before this build loads the stop code only when it stops, so the new code meets queues of the old class, which have no such method; the stop then raised at the queue step, and the freeze, the clean mark and everything else after the queues were lost. The step now asks each queue for the method and calls it when it is there; a queue without it is stopped by its `shutdown()` in the same one wait (D11, Q-4). New test T9 (Q-15).
- **A list of every read across the two builds** (section 6a). `request_shutdown` is the only one that an older object lacks.
- **The text on the update** said that the stop which loads this build runs the old code. That holds for the server, not for a console (sections 4, 6a, 10, Q-K1, Q-K2).
- **Blocks changed: Q-4, Q-15, Q-K1, Q-K2.** The other 28 are byte for byte those of v2. Mutation rows M1, M4, M12 and M13 change, M17 and M18 are new.

**v2, after review round 1.** All three findings were confirmed by reading the code. What changed then, and why:
- **F1 (P2, a regression of v1.1):** the queues' stop flags were set only when each `shutdown()` coroutine first ran, one turn of the event loop after the queue step began. The queue gets a synchronous `request_shutdown()`; the stop calls it on every queue, without an await in between, before the one wait (D2, Q-4, Q-26, Q-27, Q-30). New tests T7 and T8; four doubles of a queue get the new method (Q-15, Q-20, Q-28, Q-29).
- **F2 (P2, inherited):** the 60 s bound is no hard deadline while the session consolidation is held. The mechanism is unchanged and recorded in section 11; every claim that read "at most 60 s" is qualified (D6, D10, sections 4, 6a, 10, 11, Q-5, Q-K1, Q-K2).
- **F3 (P3, stale text):** the two docstrings are corrected (Q-23, Q-24), and a **third one that neither v1.1 nor the review found**, `AuditLog.drain` in `security/audit.py:385-386` (Q-25). A test now sweeps the whole package for the old number, in digits or words, wrapped or not (Q-17).
- **The live log:** "8 of 9" is said as what it is, the stretch in which the log ends, not the step that held the stop.

**v1.1:** only Q-17 changed. Its last assertion (pin P4) looked for the constant with line anchors in the output of `_text()`, which joins all lines into one, so it could not pass on the candidate. It now reads the raw text of `__main__.py`; `read_text` turns CRLF into LF, so the anchors hold on Windows and Linux. On the base, P4 still fails at its first assertion (`["10", "10"]`). Every count and every cell of the mutation table stays as in v1.
**Status:** Draft v4, for review round 4. Slice 2b of #2106. The issue stays, with slice 2c, after the merge.
**Base:** main `d679306bda64e5ef38d645ae3523419f8e047a9d`. Every SEARCH block is meant to match exactly once there and on `e79f9eee6382c8d02090921bbd4bcb20767c6300`, v3's base, and the blocks are applied to main, not to an earlier candidate. The step from one to the other (#2272) changed no Python file at all; the trackers moved, and both anchors hold. The step before it, from v2's base `b4e96d1c6a5ce587c7b25cc3ce678514438921c7` to v3's (#2271), changed no code or test file of this slice either. Between v2's base and the one before it the same is true: between v1.1's base (`3f860171c`) and v2's no code or test file of this slice changed (`git diff --stat`). No code or test file of this slice is in the candidate in flight (#1963 slice 2, as listed when v2 was written); the trackers are shared, so Q-K1 and Q-K2 anchor on the head of each file. Blocks anchor on text; line numbers are a reading aid.
**Number:** BF-1047 is the number of #2106. No new number is allocated and no new issue is made.
**Kind:** one slice, three commits (C0 contract, C1 the change with its tests, C2 trackers).
**Dependencies:** none in code. Slice 2a (#2265) is on main.
**Size:** four product files with code (about 50 changed lines), three with comment or docstring lines only, one new test file (10 functions, 11 nodes), seven edited test files, two trackers.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Names in code (`pytest.fixture`, `tests.fixtures`, `close_to_new_dispatches`) are not prose. Commit subjects carry no `AD-` or `BF-` token.

**The Captain's standing rules (2026-12-22):**
- Never pipe long inline Python through PowerShell: save a `.py` file and run it.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded and retried.
- Defender settings and exclusions are never changed.

`PY` below is `d:/ProbOS/.venv/Scripts/python.exe`. In PowerShell run `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

---

## 1. Problem and reach

A stop that begins at the terminal (Ctrl+C, `/quit`, a tab that is shut) is ended after 10 s (`__main__.py:868`, `:1151`). Late in the stop, `shutdown()` stops the crew's cognitive queues **one after another** (`startup/shutdown.py:1722-1724`). Each queue gives the turn in flight up to 10 s and then 5 s more to end (`cognitive/queue.py:70`, `:74`, `:256-259`). One busy crew member is enough to use up the 10 s, and several add up.

**What the retained live log shows** (`probos.log` and `probos.log.1`, every stop since 2026-11-28; read for this contract):

| Group | Stops | Which |
|---|---|---|
| Ran to the freeze | 4 of 13 | 11-29 23:26, 11-30 12:12, 12-01 00:17, 12-24 13:17 |
| The log ends after `ElasticTeamStore stopped` and before `cognitive queues stopped` | **8 of 13** | 11-28 23:41, 11-29 15:04, 16:50, 17:37, 17:46, 18:04, 11-30 12:03, 12-18 13:38 |
| Ended in Phase 1, while a dream ran | 1 of 13 | 12-18 15:12 (the only one with a slice 1 line: `the 10 s bound ended runtime.stop()`) |

- **In eight of the nine lost stops the log ends in the stretch that holds the queues.** That is a classification by stretch. It proves neither which step held the stop nor what ended the process: four short steps (identity registry, SIF, initiative engine, recreation turns) share the stretch and none of them logs, and builds before slice 1 log no terminal outcome. Review round 1 counted the logs again and got the same numbers. Three things point at the queues: the stop of 11-28 shows one queue done at +8 s and nothing of the stop after it (`probos.log.1:9491`), crew turns are being written in four of the eight, and in the four stops that got through the stretch took 0, 0, 0 and 45 s.
- **None of the eight has a route line**, so they came from the terminal, where the 10 s bound applies. Their builds had no slice 1 line, so the bound is the likely end, not a proven one.
- **The stop of 12-24** (the Bridge, which has no bound) spent 45 of its 50 s in that stretch (`probos.log:21245` to `:21308`). Older Bridge stops spent about 10 and 11 s (10-31 21:14, 11-04) and about 29 s (10-07 17:35) there.

**What a lost stop still loses after slice 2a.** Working memory is saved early. A stop that is cut short later still loses the last turns, the clean mark (so the next boot's `Stop:` line reads unclean), the proactive cooldowns, the trust snapshot and the final trust write, the routing weights, the workflow cache and the last knowledge commit: all of them come after the queues (`shutdown.py:1774`, `:2207`, `:2217`, `:2267-2286`, `:2302`).

**Reach:** every stop at the terminal with a busy crew member or a running dream; and every Bridge stop with more than one busy crew member (time only).

## 1a. The four remaining items against the live evidence

| Rank | Item | What the live evidence proves | What it does not prove | When |
|---|---|---|---|---|
| 1 | The queues stop together | The log of 8 of the last 9 lost stops ends in the stretch with the queues, and that stretch took 45 of 50 s on 12-24 | Which step or queue held each one, and what ended the process | **This slice.** Independent of the live check of slice 2a. |
| 2 | The 10 s bound | It ended one stop for certain (12-18 15:12, `:14684`) and most likely the eight above | How long Windows lets the process live after a tab is shut: 10 s was seen once, nothing longer | **This slice.** Item 1 without it would not have saved the eight: about 4 to 5 s are gone when the queues begin, and one busy turn may take 10 to 15 s. |
| 3 | Ctrl+C, or a tab shut, during a Bridge stop | Nothing: no retained log shows it, and the logs cannot rule it out, because builds before slice 1 log no terminal outcome. Reading the code proves it can happen (section 6a, path 6) | That it has ever happened | **Slice 2c, after the live check.** How long the second path may wait depends on the bound set here and on what the Captain sees when he shuts the tab. |
| 4 | `save_all` says nothing after a failed store start | Nothing: no retained log holds the WARNING of a failed start | | **Slice 2c.** No live case, and it has nothing to do with time. |

**Why the split is clean.** 2b answers one question: does a stop have the time that its own steps need? Items 1 and 2 are one answer, because the bound can only be a constant once the queue wait no longer grows with the number of crew members. 2c is about two rare states (a second stop path, a store that never started) in other lines of the code. The earlier plan put the repair of item 4 into 2b "or the next change to that start block"; this slice does not touch that block, so it moves to 2c.

**Slice 2a's live check is not needed first.** Its proof is the `Saved` line, which this slice does not touch. One restart can prove both (section 4).

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | How do the queues stop? | All at once, with `asyncio.gather(..., return_exceptions=True)` in the place where the loop was. The longest wait is that of one queue (10 s, then 5 s, and up to 5 s for shed messages), whatever the number of crew members. |
| D2 | When is a queue told? (F1) | All of them first, by a synchronous `request_shutdown()` on each queue that offers it (every queue of this build; D11 has the others), with no await between the first request and the last and none before them in the step. So for each of these queues the turn in flight is its member's last one, also when that turn ends in the very moment the step begins. `gather` alone does not give this: it only schedules the `shutdown()` coroutines, and a processor that is already due runs before them. `shutdown()` calls `request_shutdown()` itself, so a queue that is stopped alone (`IntentBus._shutdown_queue`) behaves as before. What is left in a backlog is treated as before for the first queue: JetStream delivers it again; an item without a JetStream message is dropped. |
| D3 | A queue whose stop raises? | `request_shutdown()` sets a flag and an event, so it has nothing that raises and gets no guard of its own. `shutdown()` may raise: a normal stop still raises it, but now after every queue has stopped. When several raise, the first in the bus's order is raised. In a rollback each is logged with its traceback and the rollback goes on, as before. Anything that is no `Exception` is raised in both cases, as before. |
| D4 | A cancellation during the wait? | It ends the stop, as before. `gather` cancels its children and passes its own cancellation on, also with `return_exceptions=True` (Python 3.12, `tasks.py:813-818`). |
| D5 | The bound | One constant, `_RUNTIME_STOP_BOUND_S = 60`, in `__main__.py`, used by both paths and both messages. |
| D6 | Why 60 s? | The waits a healthy stop can need: long-run settle 2, write grace 1, dispatch grace 2, one running dream at its full budget 30, the queues 15, shed messages 5: 55 s. T6 pins the sum of the constants. The sum covers these named waits only; it is no deadline for the whole stop (D10). Live stops that got to their end took 3 to 11 s, apart from 33 s (10-07) and 50 s (12-24), both of them the queues one after another. |
| D7 | Why no setting? | The two paths need one number that is longer than the steps' own limits, which have their own settings. Someone who raises `shutdown_drain_timeout_s` above its default can go past 60 s with a very long dream; that stop is cut and logged, as today. |
| D8 | Does the Bridge route get a bound? | No. It has never had one, and the live stops that used it ended by themselves. |
| D9 | The comments and docstrings that name 10 s (F3) | Eight places in four product files state the old number, in digits or in words (`shutdown.py:310-311`, `:344`, `:1131`, `long_runs.py:71`, `config.py:2926-2928`, `security/audit.py:70`, `:358`, `:385-386`), besides `__main__.py`'s own three. Left alone they would be false; the BF-781 guard exists for that. Where the number carries no weight, the new text does not repeat it. A test sweeps the whole package, because two hand-made sweeps missed one or more of them. |
| D10 | Is 60 s a hard deadline? (F2) | No, and it was none at 10 s. The bound cancels the stop once. A session consolidation that is running at that moment takes the cancellation, gets its full budget again (30 s by default, `shutdown.py:1392-1408`, BF-303), and the stop then goes on to its end with no outer bound; `wait_for` returns and the log says `returned`. The review's probe with a held consolidation: base 10 s bound, end at 40.2 s; v1.1 60 s bound, end at 90.2 s. Not changed here: it is inherited, needs a consolidation that is still running at the bound (no ordinary case is shown), and BF-303 guards the episodic store against a torn write, so it wants its own contract (section 11). |
| D11 | A queue that has no `request_shutdown()`? (F4, F5) | It is stopped by its `shutdown()` alone, in the same one wait. Only a queue object of an older build is like that (section 6a), and then all queues of that process are. It is told when that coroutine first runs, and a processor that is already due gets one run before it. In that run it can start any number of waiting items that finish without suspending (the whole backlog, if none suspends), and then at most one that suspends. That turn is its last, and it has the same 10 s and then 5 s to end as any other. **This is an accepted cost.** On the base the first queue with a live processor was told at once and started none, so for that one queue it is worse than before; the later queues were told only after the wait for those before them, so for them it is not. The extra items are ordinary queued work, in one stop per update, of a console (or of a start that fails while the files change). Nothing is logged: the reader could do nothing with the line. A normal stop and a rollback run the same statement. |

**The bound, ranked alternatives:**
1. **60 s (chosen).** Covers the sum above. A stop that hangs in a step which lets a cancellation through holds the terminal for 60 s instead of 10.
2. **30 s.** Covers the queues but not a dream at its budget; the stop of 12-18 15:12 could still be cut.
3. **No bound, as on the Bridge.** A hung stop would leave a process that holds the data directory until someone ends it.
4. **A bound computed from the settings.** Exact, but it needs every step's limit in one place, which nothing maintains.
5. **Keep 10 s and shorten the queue's wait.** It would cut turns that finish in 10 s today, and a dream would still end the stop.

**How the queues are told, ranked alternatives (F1):**
1. **`request_shutdown()`, a synchronous public method that `shutdown()` also calls (chosen).** The order "tell all, then wait once" can be read in `shutdown.py` and survives a rewrite of the wait. Cost: one method of two lines, its line in the queue's protocol, and `request_shutdown` in the four doubles that reach the stop's queue step.
2. **Make `shutdown()` a plain `def` that sets the flags and returns the coroutine of the wait.** No double and no caller changes, and `gather` would then be enough. But the guarantee would hang on a missing `async`: a tidy-up that puts it back restores the defect, and nothing in `shutdown.py` would show it.
3. **Eager tasks (`asyncio.Task(..., eager_start=True)`).** Runs each `shutdown()` up to its first await at once. Same objection: the guarantee rests on where the first await of another module stands.
4. **Set `_shutdown_requested` and `_notify` from `shutdown.py`.** Two private names of another class across a module boundary.
5. **Yield once before the `gather`.** Does not work: the yield is exactly the turn in which a processor that is due takes its next item.

**How a queue without the request is stopped, ranked alternatives (F4):**
1. **`getattr(queue, "request_shutdown", None)` for each queue, then the same one wait for all (chosen).** One way through the step. The waits do not add up in that stop either, which counts there: the process still has the old `__main__.py` with its 10 s bound. Cost: an older queue is told late, and until then it can start waiting turns, within the bound that D11 states.
2. **The old loop, one queue after another, when any queue lacks the method (the reviewer's proposal).** It keeps main's behaviour to the letter, also that the first queue is told at once. But the step then has two ways through, each with its own handling of a failure, for one stop per update; and the waits add up again under the old 10 s bound.
3. **`try` and `except AttributeError` around the call.** It would also hide an `AttributeError` that `request_shutdown()` itself raises, which is a real defect.
4. **An instruction to the Captain only.** He cannot see which code a console will load, and the price of a mistake is the whole rest of the stop.

The project's review rules reject a defensive `getattr` for a method that the same change adds. This is the exception that BF-291 describes (`startup/shutdown.py:237-249`): reader and object can come from two builds. The entry in `protocols.py` stays as it is: it says what a queue of this build offers, and nothing checks an object against that protocol at run time. The four test doubles keep the method, because they stand for a queue of this build.

**What to do about the late request to an older queue, ranked alternatives (F5):**
1. **State the exact bound, accept it, and pin its end with a test (chosen).** The harm is small and passes with the next start. No statement of the product changes.
2. **Make each older queue's `shutdown()` begin at once, for instance as an eager task.** A second mechanism for one stop per update; used for all queues it would make `request_shutdown()` redundant and undo what two rounds have verified.
3. **Set the older queue's private flags from `shutdown.py`.** Rejected under F1 already: private names of another class across a module boundary.

**The queues, rejected:**
- **Ask the queues to stop at the start of Phase 1 and collect them later.** Saves another 4 to 5 s, but moves a step across the consolidation and the recreation stop, whose order a test pins (`test_ad654d_internal_emitters.py:348`).
- **A method on `IntentBus` that stops its queues.** Right in principle (`_agent_queues` is read from outside today), but five test doubles and the slice test of AD-654d would have to change for no difference in behaviour.
- **One shared time budget handed to each queue.** A second time model beside the queue's own.

## 3. Operation order and commits

1. **C0:** this file only. Subject: `Build prompt: busy crew members share one wait and a terminal stop has time to end (#2106)`
2. **C1:** Q-1 to Q-30. Apply the test blocks alone first (Q-15 to Q-22, Q-28, Q-29) and run the red-before on main:
   - `tests/test_bf1047_s2b_the_stop_has_time_to_end.py`: **8 failed, 3 passed** (T3 `rollback`, T8, T10).
   - The edited pins (Q-16, Q-17, Q-19): **7 failed** (2 in `bf207`, 3 in `bf781`, 2 nodes in `bf1047_shutdown_freeze`).
   - `test_ad654d_internal_emitters.py` (Q-20), `test_bf1047_s2a_working_memory_saved_twice.py` (Q-21, Q-28) and `test_issue1419_failed_start_rollback.py` (Q-29): still green.

   The same tests on **v1.1's product code** (tree `f85a52a5951e886b87814bc2d3f6845cdca12092`): the new file **2 failed (T7, T9), 9 passed**; the pins **1 failed** (the sweep in `bf781`, naming `security/audit.py` and `startup/shutdown.py`); the rest green.

   The same tests on **v2's product code** (tree `6bf6df4e5fb3b49ef99e20897bfde8d6adbb0680`): the new file **2 failed (T9, T10), 9 passed**; every pin and the rest green.

   On **v3's product code** (tree `8624130b85f5013c7a8cfd5e7eb31a52c02de3d4`) every test is green, T10 too: v4 changes a claim and a comment there, no behaviour.

   Then the product blocks (Q-1 to Q-14, Q-23 to Q-27, Q-30). Subject: `Stop the crew's queues together and give a terminal stop 60 seconds (#2106)`
3. **C2:** Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `Trackers: a stop at the terminal has time to end (#2106)`

Each commit body ends with `Refs #2106.` and the Co-authored-by trailer. `git diff --check` before each commit. Stop on any unexpected file with more than 200 deletions. Stage files by name, never `git add -A`.

**The Builder may not:** change any file not named above, change an existing test other than those in Q-16 to Q-22, Q-28 and Q-29, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than the above; a mutant whose red count differs from its cell; a focused test that is red after C1; another existing test that would need a change; "Access is denied (os error 5)".

## 4. Captain boundary and the live check

**No Captain condition is met.** No setting, permission, stored format, prompt text or retention changes, no control is weakened and no dependency is added.

**One default changes, and he will notice it:** a stop at the terminal is now cancelled after 60 s; it was 10 s. Decided here; he can overrule it (it is one number).

**60 s is not a guaranteed end.** If the session consolidation is still running when the 60 s are over, it gets its own budget again (up to 30 s) and the stop then runs to its end, so the terminal can stay longer, and the log then says `returned`. The old 10 s had the same gap. No live stop is known to have done this; the consolidation is the short one of AD-959.

The column "After" holds for a process that was started with this build. One that was running during the update keeps the 10 s bound until it is started again.

| What he does | Before | After |
|---|---|---|
| Ctrl+C, `/quit` or shutting the tab, crew idle | about 4 to 5 s | the same |
| The same with busy crew members | cut at 10 s; the next boot reads `unclean` | the stop ends by itself, usually within about 20 s; the next boot reads clean |
| The same while a dream runs | cut at 10 s | the stop waits for the dream, up to 30 s for that step |
| A stop that hangs in an ordinary step | the terminal is free after 10 s | after 60 s; a further Ctrl+C ends it sooner (by reading the code; not tried) |
| A stop whose consolidation hangs | about 40 s, then the rest of the stop | about 90 s, then the rest of the stop |
| The Bridge button, several busy crew members | the waits add up (50 s on 12-24) | one wait, so about 20 s at most for the same case |

**Actions only the Captain can do:**

1. **Until a build with this slice runs:** stop the vessel through the Bridge once and wait until the process ends. Do not press again and do not shut the tab. The live vessel is a server (`probos serve`): it loaded the stop code when it started, so its first stop after the update still runs the old code. An interactive console (plain `probos`, which has no Bridge) is different: it loads the stop code only when it stops, so it can already stop its queues together, but its bound is still the old 10 s. There, type `/quit` once while the crew is idle.
2. Restart and let the crew work a few minutes. Best is a moment when at least one crew member is visibly busy.
3. Shut the terminal tab, or press Ctrl+C once. Wait up to two minutes.
4. In `%LOCALAPPDATA%\ProbOS\data\logs\probos.log` look for these lines, in this order:

```text
ProbOS shutting down...
AD-573: Saved working memory of 16 agents at the start of the stop
Shutdown: cognitive queues stopped
AD-573: Froze working memory for 16 agents
BF-1047: runtime.stop() returned; the server path ends the process next (os._exit), ...
```

5. Boot again and look at the start of the log. A clean stop is reported as `BF-1041: the previous stop was clean`, and the stasis record's `Stop:` line, when it is there at all, does not say unclean.

**How to read another result:**

| The log shows | It means |
|---|---|
| all five lines | slices 2a and 2b both work; this replaces the live check of slice 2a |
| all five lines, with `BF-303: shutdown task cancelled mid-consolidation` among them | the bound fired inside the consolidation (section 11, F2); report it on #2106: it would be the first live case |
| `BF-1047: the 60 s bound ended runtime.stop()` instead of the last two | a step took longer than all limits together; the line names the last named step. Report it on #2106. |
| the first lines, then nothing | Windows ended the process first. Note the time of the last line and report it: this is the one fact slice 2c needs. Working memory is saved all the same (the second line). |
| no `ProbOS shutting down...` line | the stop ended before the vessel's own stop began; report it |

**The instruction in comment 8052149434 of the issue names a `10 s bound` line.** With this slice that line says `60 s`.

## 5. Tests

One new file, seven edited. The real `shutdown()` runs on `BareRuntime` with real `AgentCognitiveQueue` objects. Two tests go through the real `_boot_and_run`, where only the boot, the shell and `os._exit` are doubles. No test waits for a real length of time: the event loop's clock is moved ahead, as in slice 2a's T6.

`tests/test_bf1047_s2b_the_stop_has_time_to_end.py` (C1), 10 functions, 11 nodes: on the base **8 failed, 3 passed**; on v1.1's code **2 failed (T7, T9), 9 passed**; on v2's code **2 failed (T9, T10), 9 passed**; on v3's code and on v4 all pass. T1 to T9 are unchanged. The shared `_CrewMember` gets one field, `own_release`, empty unless a test fills it, which only T10 does.

| Id | Test function | Nodes | On the base | On v1.1's code | Claim |
|---|---|---|---|---|---|
| T1 | `test_busy_crew_members_share_one_wait_when_the_vessel_stops` | 1 | red 1 | green | Three real queues, each with a turn that does not end. After one grace period all three turns have been ended, not only the first. |
| T2 | `test_no_crew_member_starts_another_turn_once_the_queues_are_asked_to_stop` | 1 | red 1 | green | While the first member's turn holds the stop, the second finishes its turn and does not take the next one from its backlog. |
| T3 | `test_a_queue_that_fails_to_stop_does_not_keep_the_others_from_stopping` | 2 | red 1 (`normal`), green 1 (`rollback`) | green 2 | The second queue is asked although the first raises. A normal stop then raises that error; a rollback logs it with its traceback and ends. The `rollback` node guards behaviour that is kept. |
| T4 | `test_a_terminal_stop_with_a_busy_crew_member_ends_by_itself_and_the_next_boot_reads_it_as_clean` | 1 | red 1 | green | The whole chain: `_boot_and_run`, its bound, `shutdown()`, a real busy queue, the real vessel clock on disk, and the next run's `start()`, which reads `clean`. |
| T5 | `test_a_terminal_stop_that_hangs_is_ended_by_the_bound_and_not_before` | 1 | red 1 | green | A step that lets a cancellation through: 30 s in, the stop still runs. After 61 s the bound has ended it; the log line and the console both say 60 s; the process ends once. |
| T6 | `test_the_bound_leaves_room_for_a_running_dream_and_a_busy_crew` | 1 | red 1 | green | The bound is longer than the sum of the limits in D6. |
| T7 (new, F1) | `test_a_turn_that_can_end_as_the_queue_step_begins_is_the_last_one_of_its_crew_member` | 1 | red 1 (the second member) | **red 1 (both members)** | The step before the queues releases both members' turns and returns without yielding, so both processors are due before any task the queue step creates. Neither takes the next turn from its backlog. |
| T8 (new) | `test_a_queue_that_is_stopped_by_itself_starts_no_other_turn` | 1 | green | green | `shutdown()` alone, as when one agent is removed, still tells the processor at once. It guards behaviour that is kept: the two lines moved into `request_shutdown()`. |
| T9 (new in v3, F4) | `test_queues_of_an_older_build_stop_in_the_same_wait_as_the_others` | 1 | red 1 | red 1 (and **red 1 on v2's code**) | Two busy queues that have only `shutdown()`, and a queue of this build behind them on the bus. The stop does not raise, the queue of this build is told at once, and after one grace period both older queues' turns have ended. |
| T10 (new in v4, F5) | `test_the_turn_an_older_queue_is_in_when_its_shutdown_first_runs_is_its_last` | 1 | green | green (and **red 1 on v2's code**) | A queue that has only `shutdown()`, with a backlog, whose turn can end as the step begins. The turn it is in when its `shutdown()` first runs is the last one. It pins the end of the bound in D11 and is no red-before test; how many turns came before is not asserted. |

**Why T7 is deterministic and needs no clock.** `Event.set()` puts each processor's wake-up in the loop's queue in the call itself, and the stop goes on in the same turn of the loop (`turns.stop()` returns without a suspension). On v2 both flags are set before the stop suspends at all. On v1.1 the `gather` tasks stand behind the wake-ups, so each processor ends `now`, sees no flag and takes `next`. On the base the first queue is told in the same turn (`await queue.shutdown()` runs up to its first real suspension), and the second one is not. Because the turns are released, nothing is held and the stop ends by itself in all three.

**How T9 builds an older queue.** `_QueueOfAnOlderBuild` holds a real `AgentCognitiveQueue` with a real turn and offers only `shutdown()`, which awaits the real one. So the flags are set when that coroutine first runs, as in the older class, and the waits are the real ones. A subclass cannot do this: it cannot lack a method that it inherits, and hiding the name would break the real `shutdown()`, which calls it. In a real process the queues are all of one kind; T9 puts both kinds on one bus so that one stop shows both halves.

**What T9 does on each code.** The step before the queues releases the third member's turn and returns without a suspension, as in T7. On the base the first queue holds the loop, so the third member is not told and takes `next`. On v1.1's code nobody is told in time, so it takes `next` too. On v2's code the first queue has no `request_shutdown`, the stop raises, and `assert not stop.done()` or, failing that, the third member's `next` shows it. On v3 and v4 it takes nothing more, and both older turns end after one grace period.

**What T10 does on each code.** The backlog is `now, fast, fast, long, last`. The step before the queues releases `now` and returns without a suspension, as in T7 and T9; the two `fast` turns find their event set and do not suspend; `long` waits for its own event. The test lets the loop run, releases `long`, awaits the stop, lets the loop run again and asserts one thing: `last` never began.

| Code | Turns that begin | T10 |
|---|---|---|
| Base | `now` (the first queue is told in the same turn of the loop) | green |
| v1.1 | `now, fast, fast, long` (told when the gathered `shutdown()` first runs) | green |
| v2 | not relevant: the stop raises `AttributeError` at this queue, and `await stop` passes it on | red |
| v3 and v4 | `now, fast, fast, long` | green |

The lists are from reading, and they are evidence for D11, not assertions: a test that demanded the two `fast` turns would turn an accepted cost into a contract and would fail if a later change removed it. **Observed by execution** with the base's own queue class and a real `CounselorAgent` turn that finishes without suspending (the reviewer's probe `legacy_backlog_claim.py`, run again by the orchestrator in `G:\tmp\scratch-probes\f5-192005`): `extra_turns=0` for the base's queue step, `extra_turns=3` for v3, the queue's flag `False` during all three. On v4 the probe gives the same numbers as on v3.

**Why the reviewer's end-to-end probe is not a test here.** It needs the older class from a second source tree and moves `probos.startup.__path__` in the running interpreter, which would leak into the other tests of the worker. What it adds to T9 is that `ProbOSRuntime.stop()` imports late (`runtime.py:4537`, not changed here) and that a stop that raises leaves an unclean mark (the reading side is T4's). Round 3 ran the probe against the v3 candidate, outside the suite, with the expectations of a good stop, and v3 met them (`runtime.stop() returned`, `stopped_clean` 1, next boot `clean`); v2, as the control, did not. No statement changes in v4, so that result carries over and the probe need not be run again.

**How the red counts follow from the code.** On the base only the first queue is asked, so after one grace period only its turn has ended (T1), the second member takes its next turn (T2) and a raising first queue leaves the second unasked (T3 `normal`; in a rollback the base goes on). In T4 the base's 10 s timer is due when the clock is 11 s ahead and was set before the queue's, so the bound ends the stop. In T5 the base has ended the stop at 30 s. T6 names a constant that the base does not have.

**Why T1 to T5 are deterministic on a loaded host.** Each of them first waits for an event that the stop itself sets, then lets the loop run a number of turns, then moves the clock. T4 has 49 s of real time left before the bound could be due, and T5 has 30 s. T9 joins both ways: its first half needs no clock, as T7, and its second half is built like T1. T10 needs no clock either: `Event.set()` puts the processor's wake-up in the loop's queue before the queue step creates any task.

**Existing tests edited:**

| Block | Test | Why it changes |
|---|---|---|
| Q-16 | `test_bf207...::TestMainShutdownTimeout` (2 tests, renamed) | They pin the text `timeout=10`; they now pin the shared constant. |
| Q-17 | `test_bf781...::TestShutdownReportsTheRealOuterTimeout` (2 of 3 tests, and one new test) | They pin the number in the comment of `shutdown.py` against the number in `__main__.py`. Same guard, new number, read through the constant. **New (F3): `test_no_other_text_names_the_old_budget`** reads every file of `src/probos` with its lines joined and looks for ten seconds, in digits or words, within 80 characters of the whole teardown, `runtime.stop(` or `timeout on stop()`. On the base it is red and names five files (`__main__.py`, `config.py`, `execution/long_runs.py`, `security/audit.py`, `startup/shutdown.py`); on v1.1's code red with two (`security/audit.py`, `startup/shutdown.py`); on v2 green. An AST walk of docstrings, as the reviewer used, would not see the four claims that stand in comments. |
| Q-18, Q-19 | `test_bf1047_shutdown_freeze.py`, the bound's case (2 nodes) | The two messages name the bound. |
| Q-20 | `test_ad654d_internal_emitters.py::test_shutdown_stops_same_support_before_queue_drain` | It executes the four statements around the queues with only two names in scope; they now use `asyncio` as well, and its queue double gets `request_shutdown`. Its assertions are untouched. |
| Q-28 | `test_bf1047_s2a...`, the `cognitive-queue` case | Its queue double gets `request_shutdown`. No assertion changes. |
| Q-29 | `test_issue1419_failed_start_rollback.py::_stocked_runtime` | Its queue double gets `request_shutdown`. It records nothing, so the recorded calls and the step list stay as they are. |
| Q-21, Q-22 | a docstring line of the slice 2a tests, a comment in `test_ad1278_audit_durability.py` | They name 10 s. No code changes. |

## 6. Mutation table

Each Old text is on one line and occurs exactly once in its file after C1.

One command for every row: `PY -m pytest tests/test_bf1047_s2b_the_stop_has_time_to_end.py tests/test_bf207_shutdown_episodic_integrity.py tests/test_bf781_isolation_claims.py tests/test_bf1047_shutdown_freeze.py -q -n 0`

Edited pins in that command: P1 `bf207` console, P2 `bf207` server, P3 `bf781` comment, P4 `bf781` number, P5 the bound's case in `bf1047_shutdown_freeze` (2 nodes), P6 the sweep in `bf781` (new).

| Tag | Path |
|---|---|
| S | `src/probos/startup/shutdown.py` |
| M | `src/probos/__main__.py` |
| Q | `src/probos/cognitive/queue.py` |
| A | `src/probos/security/audit.py` |

**Cells that change against v3** (each gains T10): M4 (7 to 8), M13 (4 to 5), M14 (1 to 2), M17 (1 to 2), M18 (1 to 2). No row is new, and no Old or New text changes. All others keep their count; for v4 the five rows, M1, M12 and the three controls are run again, and the rest carry over from v3. M7 to M9 and M15, M16 are applied on disk: P1, P2 and P6 read source text.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 one after another | S | `*(queue.shutdown() for _, queue in queues), return_exceptions=True,` | `*[asyncio.sleep(0, await queue.shutdown()) for _, queue in queues], return_exceptions=True,` | T1, T3 2, T9: 4 |
| M2 the first failure ends the wait | S | `*(queue.shutdown() for _, queue in queues), return_exceptions=True,` | `*(queue.shutdown() for _, queue in queues), return_exceptions=False,` | T3 rollback: 1 |
| M3 a normal stop hides a failure | S | `if not isinstance(outcome, Exception) or not getattr(runtime, "_start_failed", False):` | `if not isinstance(outcome, Exception):` | T3 normal: 1 |
| M4 no queue is asked | S | `queues = list(runtime.intent_bus._agent_queues.items())` | `queues = list({}.items())` | T1, T2, T3 2, T4, T7, T9, T10: 8 |
| M5 the rollback's warning has no traceback | S | `exc_info=outcome,` | `exc_info=False,` | T3 rollback: 1 |
| M6 the old bound | M | `_RUNTIME_STOP_BOUND_S = 60` | `_RUNTIME_STOP_BOUND_S = 10` | T4, T5, T6, P4, P5 2: 6 |
| M7 the console path keeps 10 s | M | `asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=_RUNTIME_STOP_BOUND_S),` | `asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=10),` | T4, T5, P1, P4: 4 |
| M8 the console path waits ten times as long | M | the same Old as M7 | `asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=600),` | T5, P1, P4: 3 |
| M9 the server path keeps 10 s | M | `runtime, console, "server", asyncio.wait_for(runtime.stop(), timeout=_RUNTIME_STOP_BOUND_S),` | `runtime, console, "server", asyncio.wait_for(runtime.stop(), timeout=10),` | P2, P4: 2 |
| M10 the log line names the old number | M | `_STOP_BOUND = f"the {_RUNTIME_STOP_BOUND_S} s bound ended runtime.stop() (wait_for raised TimeoutError)"` | `_STOP_BOUND = "the 10 s bound ended runtime.stop() (wait_for raised TimeoutError)"` | T5, P5 2, P6: 4 |
| M11 the console names the old number | M | `console.print(f" [yellow]timed out ({_RUNTIME_STOP_BOUND_S}s)[/yellow]")` | `console.print(" [yellow]timed out (10s)[/yellow]")` | T5, P5 2: 3 |
| M12 the queues are not told before the wait (v1.1's code) | S | `request = getattr(queue, "request_shutdown", None)` | `request = None` | T7, T9: 2 |
| M13 the request sets no flag | Q | `self._shutdown_requested = True` | `self._shutdown_requested = False` | T2, T7, T8, T9, T10: 5 |
| M14 a queue stopped alone is not told | Q | `self.request_shutdown()` | `pass` | T8, T10: 2 |
| M15 a docstring names the old number in words | S | `throughout: the whole teardown shares one budget` | `throughout: the whole teardown has ten seconds` | P6: 1 |
| M16 the same in another file, in digits | A | `gives the WHOLE teardown one shared` | `gives the WHOLE teardown 10 s, one shared` | P6: 1 |
| M17 every queue must have the request (v2's code) | S | the same Old as M12 | `request = queue.request_shutdown` | T9, T10: 2 |
| M18 a queue without the request is not waited for | S | the same Old as M1 | `*(queue.shutdown() for _, queue in queues if hasattr(queue, "request_shutdown")), return_exceptions=True,` | T9, T10: 2 |
| N3 control | Q | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N1 control | S | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 control | M | `_STOP_RETURNED = "runtime.stop() returned"` | `_STOP_RETURNED = "runtime.stop() returned"  # control` | 0 |

Why some cells read as they do:
- **M1 leaves T4 green**: it has one busy member. In M1 the first queue's error is raised at once, so T3 `rollback` sees it leave the rollback. **M1 leaves T2 and T7 green**: every queue has been told before the first is waited for, which is the point of `request_shutdown()`. **M1 reddens T9** in its second half: after one grace period only the first older queue's turn has ended. **M1 leaves T10 green**: its one queue is asked in the same turn of the loop.
- **M4 reddens T7, T9 and T10**: no queue is told, so the members whose turn may end take their next one, and in T10 `last` begins once `long` has ended. T8 does not go through the stop.
- **M12 leaves T2 green**: there the stop has had 50 turns of the loop before the second member's turn may end. This is why v1.1's test did not see F1. **M12 leaves T10 green**: an older queue is not told before the wait in any case.
- **M17 and M18 redden T9 and T10 only**: every other queue and double in the four files has the method. In M18 the two lists then differ in length, and `zip(..., strict=True)` raises.
- **M13 and M14 wait for real time**, because a processor that is not told sleeps and `shutdown()` cancels it after its 10 s: about 80 s for M13 (20 in T2, 10 in T7, 10 in T8, 30 in T9, 10 in T10) and 20 s for M14 (10 in T8, 10 in T10), inside the suite's limit of 180 s per test. In M13, T1 and T4 stay green: their turns are cancelled after the grace as before.
- **M14 leaves T7 and T9 green**: the stop has told the queues of this build itself, and the older queues' turns in T9 are cancelled after the grace. **M14 reddens T10**: `shutdown()` is all that tells an older queue, so `last` begins after `long`.
- **M10 reddens P6**, because the line puts the old number beside `runtime.stop()`. M6, M7, M9 and M11 do not: `= 10`, `timeout=10` and `(10s)` without one of the three names near it are no text of that kind.
- **M2 leaves T3 `normal` green**: both stops have been started in the same turn of the loop, and the error is the one expected.
- **M4 in T4**: the stop ends clean, but the member's turn was never ended.
- **M8 leaves T4 green**: a longer bound does not cut that stop.
- **M9 is seen by the two text pins only.** `_serve` needs a server, a pidfile and a browser double; its call has the same shape as the console's and goes through the same helper. The real `_serve` runs to its end in `test_ad1341_s1_reset_and_erase.py` (group 25).
- **P3 stays green in every row**: it reads the comment in `shutdown.py`.

## 6a. Consumer trace: every way a stop can go

| # | Path | Where slice 2a's early write sits | Where the stop can still end before it | After this slice |
|---|---|---|---|---|
| 1 | The Bridge button or a request (`routers/system.py:405-435`) | about 1 s after the request, then the preamble | a crew orchestrator stop that never ends (no bound) | shorter with several busy members; still no bound |
| 2 | The console (`probos`): `/quit`, Ctrl+C or the end of input (`shell.py:212`, `__main__.py:838-872`) | right after the preamble | as in 1 | the bound cancels after 60 s (no hard end, D10); the queues share one wait |
| 3 | The server (`probos serve`): Ctrl+C ends uvicorn, then `_serve`'s `finally` (`__main__.py:1101-1164`) | after uvicorn's own end, the mDNS stop and each channel adapter (up to 5 s each) | in any of those waits: uvicorn waits for its connections without a limit until a second Ctrl+C (`uvicorn/server.py:303-316`) | as in 2 |
| 4 | SIGTERM or Ctrl+Break to a serving process | **never reached** | uvicorn sends the caught signal again when it has ended (`server.py:338-339`), and its default action ends the process ahead of `_serve`'s `finally` | unchanged; by reading, no live case; a question for 2c |
| 5 | The terminal tab is shut | as 2 or 3: the shell's prompt most likely sees the end of input (inferred; the stop of 12-18 15:12 took the server path and lived 10 s) | when Windows ends the process first | the stop runs on until it is done or Windows ends the process |
| 6 | A second path during a running stop: Ctrl+C or a shut tab while a Bridge stop runs | already written, unless the second path comes within the first moments | `runtime.stop()` returns at once through the BF-598 guard (`shutdown.py:1078-1084`), so the terminal path logs `returned`, removes the pidfile and ends the process under the running stop | unchanged: **slice 2c**. The window is shorter, because the Bridge stop is. |
| 7 | A second Bridge request during any stop | already written | no: slice 1 lets the first stop finish | unchanged |
| 8 | A store that failed to start | nothing is written and both lines say it was | always | unchanged: slice 2c |
| 9 | A start that fails (rollback) | nothing is written, by design | | the queues stop together; each failure is logged as before |

**Inside the queue step (F1 and its neighbours):**

| Shape | What happens (a queue of this build, unless the row says otherwise) |
|---|---|
| A turn that can end just as the step begins, with a backlog | The flag is set before the stop suspends, so the processor ends the turn, sees the flag and leaves its loop (`queue.py:301`, `:314`). T7. |
| An idle queue | The request wakes it, it leaves its loop, and the wait has nothing to wait for. |
| A queue whose processor sits in the dequeue guard's `nak` or `term` | It goes back to the loop's test and sees the flag. No turn starts. |
| A queue whose `shutdown()` raises | All have been told and all are waited for; then a normal stop raises the first error, a rollback logs each. T3. |
| A failed start (rollback) | The same request and the same wait; `request_shutdown()` on a queue that never started sets a flag nobody reads. |
| The stop is cancelled during the wait | `gather` cancels its children and passes the cancellation on; the queues of this build stay told, so none of them starts another turn while the process ends. The turns in flight are not cancelled by this, as before. |
| One agent is removed at run time (`mesh/intent.py:907-922`) | Calls `shutdown()` alone, which tells the queue first. T8. `unsubscribe_and_wait` awaits it, so the queue is told in the same turn of the loop. `_schedule_queue_shutdown` (`:940`) runs it in a task, so a processor that is already due gets one run first and can start waiting turns within the same bound as in D11: any number that do not suspend, then at most one that does. Inherited; no code changes. |
| The two terminal paths and the Bridge route | All go through the same step; only the first two have a bound. |
| A queue object of an older build (F4, F5) | It has no `request_shutdown()`, so its `shutdown()` alone tells it, when that first runs, and the one wait covers it (T9). A processor that is already due gets one run before that: it can start any number of waiting turns that do not suspend, then at most one that does, and that one is its last (T10, D11). If the stop is cancelled before that `shutdown()` first runs, the queue is not told at all; on the base the same was true of every queue behind the first. |

**Which process can run this build's stop code over older objects (F4).** `startup/shutdown.py` has four importers in `src`: `routers/system.py:28` at module level, and three inside functions (`runtime.py:4537`, `__main__.py:773`, `startup/rollback.py:93`). So:

| Process that runs during the update | When it loads the stop code | Its first stop |
|---|---|---|
| The server (`probos serve`, with or without `--interactive`) | while it starts: `create_app()` (`__main__.py:967`) imports the routers (`api.py:313`). True for every server since slice 1 (`db289a28a`, 2026-12-08); an older one loads it at its first stop | the old code whole; F4 cannot happen |
| The console (`probos`, `_boot_and_run`) | at its first stop, because it never calls `create_app()`; earlier only if an avatar was rendered (`agents/utility/avatar_agents.py:136` imports the router module) | **this build's queue step over the older queues**, under the old 10 s bound of its own `__main__.py` |
| Either, when its start fails | when the rollback begins (`rollback.py:93`) | the same, if the files changed during that start; seconds to a minute |

**Every read of the changed lines from an object that an older process made:**

| Read | Has the older object it? |
|---|---|
| `queue.request_shutdown` | **no**: new here (Q-26). Read through `getattr` (D11). |
| `queue.shutdown()` | yes: `cognitive/queue.py:237`, a coroutine without arguments |
| `runtime.intent_bus`, `intent_bus._agent_queues`, its `items()` | yes: `mesh/intent.py:294`; the base step reads the same three (`startup/shutdown.py:1721-1722`) |
| `runtime._start_failed` | read through `getattr` with a default, as on the base |
| `runtime.recreation_service`, `turns.stop()` | only the comment above them changes (Q-3) |
| Config models, the dream scheduler, the audit log, the long-run service | no block adds a read: Q-11 to Q-14 and Q-23 to Q-25 change comments and docstrings only. D6's limits are read by T6, not by the stop. |
| `protocols.py` | a declaration; no code reads an object through it |
| `_shutdown_requested`, `_notify` in `request_shutdown()` | the queue's own; an object has the method only together with its class |
| `_RUNTIME_STOP_BOUND_S` in `__main__.py` | a name of the same module, loaded once at the start; no module of `src` imports `probos.__main__` |

The other direction holds as well: an older `__main__.py` imports `shutdown_step_reached` from the new file (`:773`), which this slice does not touch. **So `request_shutdown` is the only one**, as the reviewer found. The list is about this slice's lines, not about what earlier changes to `shutdown.py` read.

**Who else reads what changes:** the pidfile is still removed only after a stop that returned (`__main__.py:1159`). The next boot's AD-816 guard refuses while the old process lives, so a restart typed during a long stop is refused for about 60 s, not 10, and longer in the case of D10. The audit drain keeps its 2 s. `LONG_RUN_SETTLE_SECONDS` keeps its value.

## 7. Focused commands

A name `x` stands for `tests/test_x.py`; each line is one `PY -m pytest <files> -q -n 0`.

**F0, on the staged C1 tree:**

```text
F0a: bf1047_s2b_the_stop_has_time_to_end bf1047_s2a_working_memory_saved_twice bf1047_shutdown_freeze bf1041_unclean_stop bf207_shutdown_episodic_integrity
F0b: bf781_isolation_claims ad654d_internal_emitters issue1419_failed_start_rollback ad654b_cognitive_queue ad1273_agent_rehydration
```

**F1, on the staged C1 tree.** Every group runs before the gate. Groups 01 to 36 are slice 2a's, with three names replaced that moved to F0. Groups 37 to 44 name `__main__`. 45 and 46 read `config.py`. 47 uses the cognitive queues, plus the layout test. **48 is new in v2**: the intent bus with queue doubles that have only `shutdown` (they never reach the stop's queue step, and `_shutdown_queue` still calls `shutdown` alone), and two files that use `protocols.py`. Expected node counts against v3: the new file 11 (was 10), nothing else; so F0a 74 (was 73), F0b 401, F2 135, and the four files of the mutation command one more than before (181 if they were the 180). The F1 groups and their files are those of v2 and v3. **For v4** no statement of the product changes, so the build check is the new file, `bf781_isolation_claims` (its sweep reads comments), the AST of `startup/shutdown.py` against v3's, and the mutation rows named in section 6; the results of F0 and F1 on v3 carry over.

```text
01: ad1270_working_memory_cognition bf296_shutdown_phase_ordering bf598_shutdown_idempotency bf602_ward_room_shutdown_quiesce bf663_confab_probe_shutdown
02: ad1270f_shutdown_grace ad1278_audit_durability ad654a_async_dispatch ad1276_inbound_authorization ad722b_5a_federation_telemetry_relay
03: ad738g_s2_kokoro_prewarm ad959_shutdown_light_consolidation bf918_attachment_io bf918_tts_latency ad1212_1216_approval_ui
04: ad1195_eventlog_pair_freeze ad1195_durable_event_seam ad1240_workspace_result_lifecycle ad1246_long_run_promotion bf1017_alert_persistence
05: issue1417_run_python_child_ownership issue1452_stop_leftovers bf932_d2_loop_stall_sampler bf291_shutdown_field_absence ad820_shutdown_integrity
06: ad824_shutdown_hygiene ad825_drain_shutdown ad828_startup_incomplete ad1127_crew_session_lifecycle_recovery ad1131_crew_session_delivery_metrics
07: ad1198_fork_resolution ad1198_identity_continuity ad1213_delegated_approvals ad1214_decision_pre_clearance ad1228_standing_interests
08: ad1286_wiring ad1326_procedure_ledger ad1337_executor_seam ad1346_admission_service ad1346_identity_service_boot
09: ad1378_s0_synth_tool ad1378_s1_e2e ad1378_s1_hearing_tool ad1378_s2_e2e ad1378_s2_wiring
10: ad1378_s2b_nature ad1378_s2b_skill cognitive_skill_596b ad1343_stop_crossing bf297_rebuilt_clean
11: ad1343_seam_registry ad1343_stop_seam_inventory ad1270b_seam_contracts ad1270b_architecture_fitness layer_boundaries
12: ad1346_admission_file_write_census ad1346_admission_store_census ad1346_admission_store_family_census ad1346_admission_store_writes ad1346_admission_effect_census
13: working_memory_store bf127_crew_only_wm_persistence agent_working_memory ad1427_s1_held_conflicts ad1427_s2b2_hold_and_list_actions
14: ad1375_s1a_conclusions_and_census ad1375_s1c_metabolism ad742f_wm_persistence bf1033_stasis_record_one_instant bf1018_vessel_clock
15: bf1018_s2_record_a_past_stasis bf989_guided_reminiscence_recall restart_announcements ad1346_admission_service_boot ad1270a_startup_receipts
16: runtime experience_panels bf1002_full_dream_complete_event bf919_archive_isolation bf906_crew_enrollment_boot
17: ad1346_admission_egress_census ad1346_admission_egress_sinks ad1346_admission_build_test_sink ad1346_admission_subprocess_plumbing ad1346_admission_ticket_issue
18: ad1346_admission_ticket_sinks ad1346_admission_ticket_offers ad1346_admission_tickets ad1346_admission_shadow_recorder ad1346_identity_service
19: ad1135_provider_setup ad1137_doctor ad1156_plan_mode_learning ad1156_plan_mode_scope ad1180_agentic_disposition
20: ad1234_captain_card_contract ad1248_slice_b ad1248_slice_c_one_shape ad1256_store_registry ad1265_backup_coverage
21: ad1270_night_orders_recall ad1270_boot_camp_tracker_retired ad1270e2g_crew_models ad1270f_codebase_index_memo ad1270f_phantom_helper_memo
22: ad1271_scaffolding_is_not_work ad1287_slot_qualification ad1288_s1_commission_chain ad1299_s1b_repair_evidence_store ad1299_s2a_approval_chain
23: ad1302_s1_claim_currency ad1320_agentic_budget_awareness ad1326_procedure_challenger ad1328_s1_policy_evaluation ad1328_s2a_startup_and_doctor
24: ad1337_per_run ad1337_reflect_route ad1337_render_seam ad1337_secret_masking ad1344_constitution_write_refusal
25: ad1340_s1_erasure ad1340_s2b_restore_route ad1341_s1_promotion ad1341_s1_reset_and_erase ad1341_s2_inherited_label
26: ad1341_s3_erasure_cascade ad1341_s3_veto_store ad1341_s4_exit_note_erasure ad1341_s5_continuous_promotion ad1341_s6_clean_slate
27: ad1341_s6_records_snapshot ad1355_birth_chamber_removed ad1360_s2b_direct_producer_guard ad1374_s2b_session_trace ad1378_s0_turn_provenance
28: ad1378_s1_boundaries ad1378_s2_boundaries ad1378_s2_lesson_service ad1427_s2b3_episode_citations ad1428_s2_credit_census
29: ad1433_eventtype_declarations ad620_clearance_model ad680_public_runtime_api ad722_avatar_telemetry ad738g_kokoro_voice
30: ad742a_vision_fast_tier ad747_conversation_config bf1030_process_timing_marker bf1073_challenge_tag_and_backlinks bf791_bf792_bypass_egress
31: bf810_811_consumers bf875_mcp_inbound_auth bf877_unapproved_design_is_refused bf892_spawn_env_guard bf908_crew_scope_token
32: bf925_guard_names bf927_boot_claims bf938_episode_source_guard bf941_cold_start_detector bf949_notebook_reader_identity
33: bf984_recall_gate_coverage bf987_drain_prunes_finished_tasks events phantom_api_precheck_kwargs bf926_config_readers
34: bf906_acm_commissioning codebase_index bf880_codebase_index_test_discovery bf_codebase_index_config_models ad833_grounding_gate
35: ad1270e2e_operations_models ad1270e2f_knowledge_models ad1270e2h_emergence_models ad1270e2i_agentic_models medical_team
36: ad1270f_impact_selector ad1270f_duration_scheduler ci_shards ad1391_map_capture run_test_gate
37: reset_integration quality_hardening proactive per_tier_llm identity_deterministic
38: dotenv distribution claude_architect_bridge claude_bootstrap_init_defaults bf995_setup_redaction
39: bf993_logger_level_leak bf994_init_config_reaches_its_api bf984_rebuild_binding bf908_floor_and_children bf903_visitor_scope
40: bf902_fts_reconciliation bf886_model_routing_config bf748_file_log_carries_the_date bf141_session_record bf1009_records_history_alert
41: better_agents_behavior_contract ad819_rebuild_episodic ad708e_mdns_discovery ad682_fixture_isolation ad628i_drill_calendar_persistence
42: ad484_ux_adoption ad1426_s1_belief_shadow ad1341_s3_review_cli ad1340_s1_restore_reset ad1327_verifier_independence
43: ad1296_working_dir_ownership ad1196_did_key_binding ad1186_contract_inconclusive ad1260_wellness_domain ad1261_authority_domain
44: ad1137_quickstart_chain ad1135_setup_cli ad1135_setup_chain ad1026_boot_verbosity ad1025b_path_anchoring
45: ad1270e1_config_facade ad1270e2_config_models ad1270e2b_cognition_models ad1270e2c_experience_models ad1270e2d_integrations_models
46: ad1185_config_profiles bf257_dm_receive_rate_limiter ad741_integration ad741_config_api builder_guardrails
47: cognitive_agent_dm_game bf1077_work_item_assigned_reaches_the_assignee bf1074_fanout_log_level_announce_name_queue_order bf1055_mention_task_event bf1056_thread_creation_responder_cap bf1057_registry_aware_mentions ad1324_srp_layout
48: intent bf815_dispatch_admission bf234_ward_room_dispatch_dedup ad654c_taskevent_dispatcher database_abstraction
```

Then `PY scripts/check_architecture_principles.py`.

**F2**, on the staged C2 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py tests/test_bf1049_progress_entry_sections.py tests/test_codebase_index.py -q -n 0`.

**Pins on the changed lines, and why the unedited ones hold:**

| Pin | Why it stays |
|---|---|
| `test_issue1419...:1437-1498` (guarded steps, `keep_failed` and sink calls) | No `steps(...)` call is added. `cognitive queue shutdown` stays inline, as `:1439` lists it. |
| `test_issue1419...:1502-1545` | Finds the warning by the step's text, which stays, and reads the raised object and its traceback, which D3 keeps. |
| `test_bf1047_s2a...:154` (`cognitive-queue`) | The double's `shutdown` is awaited through `gather`; a cancellation still ends the stop. Only the double gains a method (Q-28). |
| `test_ad1273_agent_rehydration.py:672-743` | Calls `shutdown()` on a queue whose `_task` it set itself; both waits and both constants are untouched. `:475-489` and `:498` go through the bus, which calls `shutdown` only. |
| `test_ad654b_cognitive_queue.py` | `shutdown()` still sets the flag before its first suspension, which `:399-414` relies on. |
| `test_bf1077...:87` (`_RecordingQueue`, a subclass) | Inherits the new method. |
| `test_bf1074...:170` names `queue.py:133-169` | The queue block starts at `:237`, below those lines. |
| `test_bf781...:186` (its other sweep of `src/probos`) and `:319` | Look for other names; the call of `_drain_audit_log` is untouched. |
| `test_bf207...:226`, `:239-242` | Look for literals inside `shutdown()`: none is added. |
| `test_bf987_drain_prunes_finished_tasks.py` | Looks for a `gather` in a loop over live tasks in `tests/`; the new test file has no `gather`. |
| `test_ad1278_audit_durability.py:821-827` | The audit drain keeps its 2 s. |

**How the windows were found:** Grep over `tests` on main's tree for (1) `startup/shutdown|startup\.shutdown|startup import shutdown|BareRuntime\(|_shutdown_started` (52 files), (2) `__main__\.py|probos\.__main__|main_mod` (69 files, two of them no tests and four fixtures), (3) `_boot_and_run|_await_runtime_stop|timed out \(10s\)|10 s bound|timeout=10"`, (4) `AgentCognitiveQueue|probos\.cognitive\.queue|_agent_queues` (13 files), (5) `working_memory_store|WorkingMemoryStore\b|save_all|AD-573`, (6) `long_runs\.py|security/audit|"audit\.py"|config\.py|LONG_RUN_SETTLE_SECONDS`, (7) `rglob\(|walk_packages|iter_modules|glob\(...\.py|os\.walk\(|ls-files|src_sources` (156 files). Every test file of (1), (2), (4) is in F0 or F1. Of (7), the package-wide scans are slice 2a's groups 17 to 36; the others read a temporary folder or one other package. Of (6), `ad1151_durable_tool_outputs` and `ad1328_s1_command_parse_repair` use the names as data only and are left to the gate.

**Added for v2, from the test side:** (8) `_agent_queues|register_queue|AgentCognitiveQueue|cognitive\.queue|cognitive/queue|queue\.py|_shutdown_requested|request_shutdown` over `tests`: the users of the class are in F0b and groups 02, 03 and 47; the doubles behind `register_queue` (`test_intent.py:533`, `:576`, `:639`, `test_bf815...:134`, `:147`, `test_bf234...:117`) are in group 48; the doubles in `_agent_queues` that the stop reads are `test_ad654d...:382`, `test_bf1047_s2a...:170` and `test_issue1419...:1358` (edited here), and `test_issue1419...:445` (an empty dict). (9) `probos\.protocols|protocols\.py`: 20 files import single protocols, none reads the file as text and none uses the queue's protocol. (10) `SRP_MAX_DIRECT_METHODS` is 15 in `scripts/check_architecture_principles.py:188`; the queue goes from 8 methods to 9. The two test files that came with the new base (`ad1340_s1b...`, `bf1018_s3...`) use nothing of this slice.

**Checked again for v3:** the one test file that came with `e79f9eee6` (`test_ad1400_sa_the_oracle_reads_the_eventlog.py`) imports three names from `protocols.py`, none of them the queue's, and nothing else of this slice. The sweep's pattern, run over the candidate on that base, finds nothing. `test_ad654d...:352-359` still finds its four statements: the `getattr` stands inside the last one, and a builtin needs no entry in the test's namespace. No pin counts `getattr` calls in `shutdown.py` (`scripts/check_architecture_principles.py` has no such rule).

**Checked again for v4:** the step to `d679306bd` brings no Python file, so no window changes. The longer comment of Q-4 names no number and none of the three phrases of the sweep, and it does not hold the Old text of any mutant.

**Gate:** one canonical broad gate, run by the orchestrator after C2, with `--receipt`, after `--preflight-only`.

## 8. Review brief (round 4)

**A delta review of v3 to v4, for F5 only.** The delta is text, one comment and one test. No statement of the product changes: the AST of `startup/shutdown.py` equals v3's, and no other product file differs from v3.

**The finding of round 3 and what the repair changes** (line numbers of the v4 candidate; the test file's are its own):

| Finding | Repair | Where |
|---|---|---|
| F5: v3 understated how many waiting turns a queue of an older build can start before its `shutdown()` first runs, and no test had such a backlog | the exact bound as an accepted cost (D11); each sentence on a member's last turn limited to queues that offer `request_shutdown()`; the same bound stated for an agent removed at run time; T10 | contract: D2, D11 and the F4 and F5 alternatives in section 2, section 5 (T10), two rows of "Inside the queue step" in 6a, the PR paragraph in 10, two entries in 16, Q-K1, Q-K2; `startup/shutdown.py:1730-1732` (the comment); `tests/test_bf1047_s2b...:36-55` (`own_release` in `_CrewMember`) and `:272-297` (T10) |

**Two readings that are intended:**
1. **The extra turns are an accepted cost.** That an older queue can start waiting turns until its `shutdown()` first runs is decided (D11), as is that the product does nothing about it. A place where the text states the bound wrongly is a finding; the bound itself is not.
2. **T10 asserts a ceiling on purpose.** It says that `last` never begins, not that the `fast` turns did, and it is green on main, on v1.1's code and on v3's. It is no red-before test for F5; F5 was a wrong claim, not wrong behaviour that v4 changes.

**Properties to verify in this round:**
- A. Every sentence of the contract, the comment, the trackers and the PR paragraph about which turns can still start is true for each kind of queue it speaks of: one of this build, one of an older build, and one that is stopped alone.
- B. The bound of D11 is exact: of the turns that an older queue starts after the queue step has begun, the first one that suspends is the last one, and it starts none once its `shutdown()` has first run.
- C. T10 fails when an older queue is not told, not waited for, or makes the stop raise (M4, M13, M14, M17, M18), and it does so for that reason.
- D. The new field of `_CrewMember` leaves T1 to T9 as they were.
- E. The delta changes no statement of the product and breaks nothing that rounds 1 to 3 accepted.

**Consumers to trace:** `AgentCognitiveQueue._processor_loop` and `shutdown()` of main (`cognitive/queue.py:237-292`, `:294-374`) for a queue that nobody told first; `IntentBus.unsubscribe`, `unsubscribe_and_wait`, `_schedule_queue_shutdown` and `_shutdown_queue` (`mesh/intent.py:907-944`, `:978-1002`); and the sweep in `test_bf781_isolation_claims.py`, which reads the comment.

**Verified in rounds 2 and 3, not to be repeated:** properties 1 to 14 below, apart from what A says about 2; F1, F3 and F4 with their controls and probes; the wording and the record of F2; the list of reads across two builds; the 28 blocks that v4 leaves as they were; the test and mutation matrices.

**What round 4 may report:** whether F5's text is now true everywhere, whether T10 can fail for the right reason, and anything the delta breaks. A new P1 or a real regression still counts. Any further round needs a new decision by the Architect.

**The finding of round 2 and what v3 changed:**

| Finding | Repair | Where |
|---|---|---|
| F4: a console that started before this build runs the new queue step over queues without `request_shutdown()`, and the stop raised | Q-4 (D11); T9 in Q-15; the text in sections 4, 6a, 10, Q-K1, Q-K2 | `startup/shutdown.py:1729-1730` of the v2 candidate, now a loop of six lines; `tests/test_bf1047_s2b...`: the class `_QueueOfAnOlderBuild` after `_CrewMember`, and T9 after T8 |

**Round 1's findings and what v2 changed** (line numbers of main; the candidate moves them by a few lines):

| Finding | Repair | Where |
|---|---|---|
| F1 | Q-4, Q-26, Q-27, Q-30; T7, T8 | `startup/shutdown.py:1720-1735`; `cognitive/queue.py:237-246`; `protocols.py:299`; `tests/test_bf1047_s2b...` (T7, T8 and the doubles in T3); doubles at `test_ad654d...:382`, `test_bf1047_s2a...:170`, `test_issue1419...:1358` |
| F2 | text only; recorded in section 11 | `__main__.py:744` (the constant's comment), sections 2 (D6, D10), 4, 6a, 10, 11, Q-K1, Q-K2 |
| F3 | Q-23, Q-24, Q-25, and the sweep in Q-17 | `startup/shutdown.py:309-312`, `:343-346`; `security/audit.py:385-387`; `test_bf781...:365-382` |

The properties of the whole slice, as verified by round 3:

1. Every queue of this build on the bus is told to stop, with no suspension between the first request and the last, before any of them is waited for; and the wait for all of them is no longer than the wait for one.
2. No queue of this build starts a new turn once the queue step has begun, whatever state its processor is in at that moment. A queue that is stopped alone keeps the same guarantee from the moment its `shutdown()` runs.
3. A queue whose stop raises neither prevents the others from stopping nor goes unreported: a normal stop raises it, a rollback logs it by agent with its traceback.
4. A cancellation of the stop during the queue step still ends the stop.
5. The recreation service still stops before the queues, and the proactive loop after them.
6. Both terminal paths use the same constant, and the log line and the console message name its value.
7. The bound is longer than the sum of the limits of the steps in D6, and a stop that hangs in a step which lets a cancellation through is still ended by it. No text of the change claims a hard deadline (D10).
8. The pidfile is still removed only after a stop that returned.
9. No remaining comment, docstring or message in `src` states that the whole teardown has 10 s, in digits or in words, and the sweep in `test_bf781_isolation_claims.py` would find one that came back.
10. The edited pins protect what they protected before.
11. A queue without `request_shutdown()` neither makes the stop raise nor is left out of it, in a normal stop and in a rollback, and all queues still share one wait.
12. An error that a present `request_shutdown()` raises is not hidden.
13. No other object that an older process made lacks something that the changed lines read (the list in section 6a).
14. The text on the update says for each way of starting ProbOS which code its first stop runs, and what holds for the bound.

**The consumers that must accept this change:** `_await_runtime_stop` (its outcome decides the pidfile), and the vessel clock's `start()` at the next boot, which reads the clean mark.

## 9. Implementation

### Q-1: `src/probos/startup/shutdown.py` (base `:1131`)

SEARCH:
```python
    # __main__.py enforces a 10s timeout on stop() (`__main__.py:653`, `:938`;
    # the 5s at `:928` bounds `adapter.stop()`, a different call). If Ward Room
```
REPLACE:
```python
    # __main__.py enforces a 60s timeout on stop() (`_RUNTIME_STOP_BOUND_S`; the
    # 5s there bounds `adapter.stop()`, a different call). If Ward Room
```

### Q-2: `src/probos/startup/shutdown.py` (base `:1092`)

SEARCH:
```python
        # only ``runtime`` and ``logger``), so they read this instead of ``steps``.
```
REPLACE:
```python
        # only ``runtime``, ``logger`` and ``asyncio``), so they read this instead of ``steps``.
```

### Q-3: `src/probos/startup/shutdown.py` (base `:1701`)

SEARCH:
```python
    # only ``runtime`` and ``logger`` in scope, so they read the runtime's own flag
```
REPLACE:
```python
    # only ``runtime``, ``logger`` and ``asyncio`` in scope, so they read the runtime's own flag
```

### Q-4: `src/probos/startup/shutdown.py` (base `:1720`)

SEARCH:
```python
    # AD-654b: Shutdown cognitive queues (before proactive loop stops)
    if hasattr(runtime, 'intent_bus') and runtime.intent_bus:
        for agent_id, queue in list(runtime.intent_bus._agent_queues.items()):
            try:
                await queue.shutdown()
            except Exception:
                if not getattr(runtime, "_start_failed", False):
                    raise
                logger.warning(
                    "BF-882: startup rollback step 'cognitive queue shutdown' raised for "
                    "agent %s; it may not have released everything. The rollback continues "
                    "with the next step.",
                    agent_id,
                    exc_info=True,
                )
```
REPLACE:
```python
    # AD-654b: Shutdown cognitive queues (before proactive loop stops). BF-1047 slice 2b (#2106): tell
    # all of them first, without an await in between, so that the turn in flight is each member's last;
    # then wait for all of them at once. Each gives its turn 10 s and then 5 s to end; one after another,
    # those waits added up with the number of busy crew members. A queue that raises is reported after
    # all of them have stopped.
    if hasattr(runtime, 'intent_bus') and runtime.intent_bus:
        queues = list(runtime.intent_bus._agent_queues.items())
        for _, queue in queues:
            # A console that started before this build loads this code only now, at its stop, and its queues
            # have no such method (BF-291 has the same for config fields): only their shutdown() tells them, so
            # such a queue can still start waiting turns until that first runs, in the wait below.
            request = getattr(queue, "request_shutdown", None)
            if request is not None:
                request()
        outcomes = await asyncio.gather(
            *(queue.shutdown() for _, queue in queues), return_exceptions=True,
        )
        for (agent_id, _), outcome in zip(queues, outcomes, strict=True):
            if not isinstance(outcome, BaseException):
                continue
            if not isinstance(outcome, Exception) or not getattr(runtime, "_start_failed", False):
                raise outcome
            logger.warning(
                "BF-882: startup rollback step 'cognitive queue shutdown' raised for "
                "agent %s; it may not have released everything. The rollback continues "
                "with the next step.",
                agent_id,
                exc_info=outcome,
            )
```

### Q-5: `src/probos/__main__.py` (base `:744`)

SEARCH:
```python
# BF-1047 (#2106): the probos.log record of how the console or server path's bounded runtime.stop()
```
REPLACE:
```python
# BF-1047 slice 2b (#2106): how long the console and the server path wait for runtime.stop() before they
# cancel it and end the process. It is longer than the limits of the steps a healthy stop can need, taken
# together: the grace waits (5 s), a running dream (30 s by default), and the crew's queues, which stop at
# the same time (15 s, and 5 s for shed messages). It is no hard deadline: a session consolidation that is
# running when it fires gets its own budget again (BF-303), and the stop then goes on to its end.
# The Bridge route has no bound. Not a setting: the steps have theirs.
_RUNTIME_STOP_BOUND_S = 60

# BF-1047 (#2106): the probos.log record of how the console or server path's bounded runtime.stop()
```

### Q-6: `src/probos/__main__.py` (base `:754`)

SEARCH:
```python
_STOP_BOUND = "the 10 s bound ended runtime.stop() (wait_for raised TimeoutError)"
```
REPLACE:
```python
_STOP_BOUND = f"the {_RUNTIME_STOP_BOUND_S} s bound ended runtime.stop() (wait_for raised TimeoutError)"
```

### Q-7: `src/probos/__main__.py` (base `:796`)

SEARCH:
```python
    ``bounded_stop`` is the caller's ``runtime.stop()`` bounded to 10 s by ``asyncio.wait_for``, and ``path``
```
REPLACE:
```python
    ``bounded_stop`` is the caller's ``runtime.stop()`` under ``asyncio.wait_for`` with
    ``_RUNTIME_STOP_BOUND_S``, and ``path``
```

### Q-8: `src/probos/__main__.py` (base `:813`)

SEARCH:
```python
        console.print(" [yellow]timed out (10s)[/yellow]")
```
REPLACE:
```python
        console.print(f" [yellow]timed out ({_RUNTIME_STOP_BOUND_S}s)[/yellow]")
```

### Q-9: `src/probos/__main__.py` (base `:868`)

SEARCH:
```python
                asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=10),
```
REPLACE:
```python
                asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=_RUNTIME_STOP_BOUND_S),
```

### Q-10: `src/probos/__main__.py` (base `:1151`)

SEARCH:
```python
                runtime, console, "server", asyncio.wait_for(runtime.stop(), timeout=10),
```
REPLACE:
```python
                runtime, console, "server", asyncio.wait_for(runtime.stop(), timeout=_RUNTIME_STOP_BOUND_S),
```

### Q-11: `src/probos/execution/long_runs.py` (base `:71`)

SEARCH:
```python
# and is a fifth of the 10 s budget ``__main__`` gives ``runtime.stop()``; a stop
```
REPLACE:
```python
# and is small beside the budget ``__main__`` gives ``runtime.stop()``; a stop
```

### Q-12: `src/probos/config.py` (base `:2926`)

SEARCH:
```python
    # purpose -- `__main__.py` gives the WHOLE teardown 10s, so a drain that
    # hangs shutdown is a worse defect than the tail it saves. Deliberately NOT
    # `shutdown_drain_timeout_s` (30.0), which is larger than the outer budget.
```
REPLACE:
```python
    # purpose -- `__main__.py` gives the WHOLE teardown one budget, so a drain that
    # hangs shutdown is a worse defect than the tail it saves. Deliberately NOT
    # `shutdown_drain_timeout_s` (30.0), which is half of that budget.
```

### Q-13: `src/probos/security/audit.py` (base `:70`)

SEARCH:
```python
# the whole teardown budget is ten seconds and a retry that outlives shutdown
```
REPLACE:
```python
# the whole teardown shares one budget and a retry that outlives shutdown
```

### Q-14: `src/probos/security/audit.py` (base `:358`)

SEARCH:
```python
        ten-second whole-teardown budget, and a bare ``queue.join()`` against a
```
REPLACE:
```python
        budget for the whole teardown, and a bare ``queue.join()`` against a
```

### Q-15: `tests/test_bf1047_s2b_the_stop_has_time_to_end.py` (new file)

```python
"""BF-1047 (#2106), slice 2b: busy crew members share one wait, and a stop at the terminal has time to end.

The real shutdown() runs on a bare runtime with real cognitive queues whose turns do not end by themselves. Two tests
go through the real _boot_and_run, where only the boot, the shell and the end of the process are doubles. No test waits
for a length of time: once the stop has reached the step in question, the event loop's clock is moved ahead.
"""

from __future__ import annotations

import asyncio
import io
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from rich.console import Console

import probos.__main__ as main_module
from probos.cognitive.queue import _CANCEL_GRACE_SECONDS, _INFLIGHT_GRACE_SECONDS, AgentCognitiveQueue
from probos.config import MemoryConfig, SystemConfig
from probos.execution.long_runs import LONG_RUN_SETTLE_SECONDS
from probos.startup.shutdown import SHUTDOWN_DISPATCH_GRACE_S, SHUTDOWN_WRITE_GRACE_S, shutdown
from probos.substrate.vessel_clock import VesselClock
from probos.types import Priority
from tests.fixtures.runtime_lifecycle import BareRuntime

_SHUTDOWN_LOGGER = "probos.startup.shutdown"
_STOP_LOGGER = "probos.stop"


class _CrewMember:
    """A crew member's real cognitive queue. Each turn is held until ``release`` is set or the turn is cancelled; a turn
    that is named in ``own_release`` waits for that event instead."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.began: list[str] = []
        self.ended: list[str] = []
        self.busy = asyncio.Event()
        self.release = asyncio.Event()
        self.own_release: dict[str, asyncio.Event] = {}
        self.queue = AgentCognitiveQueue(agent_id=name, handler=self._turn)

    async def _turn(self, intent: Any) -> None:
        self.began.append(intent.intent)
        self.busy.set()
        try:
            await self.own_release.get(intent.intent, self.release).wait()
        finally:
            self.ended.append(intent.intent)


class _QueueOfAnOlderBuild:
    """What a stop finds in a process that started before request_shutdown() existed: a real queue with a real turn, of
    which only ``shutdown()`` can be reached. A subclass could not lack a method that it inherits."""

    def __init__(self, queue: AgentCognitiveQueue) -> None:
        self._queue = queue

    async def shutdown(self) -> None:
        await self._queue.shutdown()


_Join = Callable[..., Awaitable[_CrewMember]]


@pytest.fixture
async def join() -> AsyncIterator[_Join]:
    """``await join(name, *turns)``: a crew member that is busy with the first turn and has the others waiting."""
    crew: list[_CrewMember] = []

    async def _join(name: str, *turns: str) -> _CrewMember:
        member = _CrewMember(name)
        crew.append(member)
        await member.queue.start()
        for turn in turns:
            assert member.queue.enqueue(SimpleNamespace(intent=turn), Priority.NORMAL)
        await member.busy.wait()
        return member

    yield _join
    for member in crew:  # a stop that was cut short, or never asked, leaves them running
        member.release.set()
        await member.queue.shutdown()


def _vessel(tmp_path: Path, queues: dict[str, Any]) -> tuple[BareRuntime, asyncio.Event]:
    """A bare runtime with these queues on its bus, and the event its stop sets in the step before the queues."""
    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    runtime = BareRuntime(tmp_path / "data", config=config, started=True)
    queues_are_next = asyncio.Event()

    async def turns_stop() -> None:
        queues_are_next.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=turns_stop))
    runtime.intent_bus = SimpleNamespace(close_to_new_dispatches=lambda: None, _agent_queues=queues)
    return runtime, queues_are_next


class _Terminal:
    """``probos`` at a terminal whose shell has ended: the real ``_boot_and_run`` and the real shutdown()."""

    def __init__(self, runtime: BareRuntime, monkeypatch: pytest.MonkeyPatch) -> None:
        self.exits: list[int] = []
        self.out = io.StringIO()

        async def boot(*args: Any, **kwargs: Any) -> tuple[Any, Any, Console]:
            return runtime, runtime.config, Console(file=self.out, width=200)

        async def run() -> None:
            return None

        async def stop(reason: str = "") -> None:
            await shutdown(runtime, reason)  # type: ignore[arg-type]

        runtime.stop = stop
        monkeypatch.setattr(main_module, "_boot_runtime", boot)
        monkeypatch.setattr(main_module, "ProbOSShell", lambda *args, **kwargs: SimpleNamespace(run=run))
        monkeypatch.setattr(main_module.os, "_exit", self.exits.append)
        self.task = asyncio.create_task(main_module._boot_and_run())

    async def leave(self) -> None:
        """End the task while os._exit is still the double."""
        await _end(self.task)


async def _end(task: asyncio.Task[None]) -> None:
    task.cancel()
    await asyncio.wait({task})


async def _reached(event: asyncio.Event, task: asyncio.Task[None]) -> bool:
    """Wait until ``event`` is set or the task has ended, whichever comes first. No clock is read."""
    waiter = asyncio.create_task(event.wait())
    await asyncio.wait({waiter, task}, return_when=asyncio.FIRST_COMPLETED)
    waiter.cancel()
    return event.is_set()


async def _turns_of_the_loop() -> None:
    for _ in range(50):
        await asyncio.sleep(0)


@contextmanager
def _clock_ahead(monkeypatch: pytest.MonkeyPatch, seconds: float) -> Iterator[None]:
    """Move the event loop's clock ahead, so that every timer of a shorter length is due in the next turn."""
    loop = asyncio.get_running_loop()
    clock = loop.time
    with monkeypatch.context() as patch:
        patch.setattr(loop, "time", lambda: clock() + seconds)
        yield


def _stop_line(caplog: pytest.LogCaptureFixture) -> str:
    [record] = [record for record in caplog.records if record.name == _STOP_LOGGER]
    return record.getMessage()


async def test_busy_crew_members_share_one_wait_when_the_vessel_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, join: _Join,
) -> None:
    """On 2026-12-24 the stretch of the stop that holds the queues took 45 s."""
    crew = [await join(name, "turn") for name in ("first", "second", "third")]
    runtime, queues_are_next = _vessel(tmp_path, {member.name: member.queue for member in crew})

    stop = asyncio.create_task(shutdown(runtime, reason="together"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        assert [member.ended for member in crew] == [[], [], []]  # each turn still has its grace

        with _clock_ahead(monkeypatch, _INFLIGHT_GRACE_SECONDS + 1.0):
            await _turns_of_the_loop()
            assert [member.ended for member in crew] == [["turn"], ["turn"], ["turn"]]
        await stop
    finally:
        await _end(stop)

    assert runtime._started is False


async def test_no_crew_member_starts_another_turn_once_the_queues_are_asked_to_stop(
    tmp_path: Path, join: _Join,
) -> None:
    first = await join("first", "long")
    second = await join("second", "now", "next")
    runtime, queues_are_next = _vessel(tmp_path, {"first": first.queue, "second": second.queue})

    stop = asyncio.create_task(shutdown(runtime, reason="backlog"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        second.release.set()
        await _turns_of_the_loop()
        assert first.ended == []  # the first member's turn still holds the stop
        assert second.began == ["now"] and second.ended == ["now"]

        first.release.set()
        await stop
    finally:
        await _end(stop)


async def test_a_turn_that_can_end_as_the_queue_step_begins_is_the_last_one_of_its_crew_member(
    tmp_path: Path, join: _Join,
) -> None:
    """Both processors are due before any task the queue step creates, so only a request made at once is in time."""
    crew = [await join(name, "now", "next") for name in ("first", "second")]
    runtime, _ = _vessel(tmp_path, {member.name: member.queue for member in crew})

    async def both_turns_can_end() -> None:  # the step before the queues; it returns without a suspension
        for member in crew:
            member.release.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=both_turns_can_end))
    await shutdown(runtime, reason="ready at entry")  # type: ignore[arg-type]

    assert [member.began for member in crew] == [["now"], ["now"]]
    assert [member.ended for member in crew] == [["now"], ["now"]]


async def test_a_queue_that_is_stopped_by_itself_starts_no_other_turn(join: _Join) -> None:
    """The bus stops one queue alone when its agent is removed; nobody calls request_shutdown() for it."""
    member = await join("removed", "now", "next")

    member.release.set()
    await member.queue.shutdown()

    assert member.began == ["now"] and member.ended == ["now"]


async def test_queues_of_an_older_build_stop_in_the_same_wait_as_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, join: _Join,
) -> None:
    """A console that was updated while it ran loads the new stop code at its stop, over the queues it already has."""
    older = [await join(name, "turn") for name in ("older one", "older two")]
    newer = await join("newer", "now", "next")
    queues: dict[str, Any] = {member.name: _QueueOfAnOlderBuild(member.queue) for member in older}
    runtime, queues_are_next = _vessel(tmp_path, {**queues, "newer": newer.queue})

    async def the_newer_turn_can_end() -> None:  # the step before the queues; it returns without a suspension
        newer.release.set()
        queues_are_next.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=the_newer_turn_can_end))

    stop = asyncio.create_task(shutdown(runtime, reason="two builds"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        assert not stop.done()  # a queue without the request does not end the stop
        assert newer.began == ["now"] and newer.ended == ["now"]  # told at once, although it stands last
        assert [member.ended for member in older] == [[], []]

        with _clock_ahead(monkeypatch, _INFLIGHT_GRACE_SECONDS + 1.0):
            await _turns_of_the_loop()
            assert [member.ended for member in older] == [["turn"], ["turn"]]
        await stop
    finally:
        await _end(stop)

    assert runtime._started is False


async def test_the_turn_an_older_queue_is_in_when_its_shutdown_first_runs_is_its_last(
    tmp_path: Path, join: _Join,
) -> None:
    """Nothing but its ``shutdown()`` tells such a queue. How many waiting turns it starts before that first runs is
    an accepted cost of the update and is not asserted here; that it starts none afterwards is."""
    member = await join("older", "now", "fast", "fast", "long", "last")
    long_can_end = member.own_release["long"] = asyncio.Event()
    runtime, queues_are_next = _vessel(tmp_path, {"older": _QueueOfAnOlderBuild(member.queue)})

    async def the_first_turn_can_end() -> None:  # the step before the queues; it returns without a suspension
        member.release.set()
        queues_are_next.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=the_first_turn_can_end))

    stop = asyncio.create_task(shutdown(runtime, reason="older backlog"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        long_can_end.set()
        await stop
        await _turns_of_the_loop()
        assert "last" not in member.began
    finally:
        long_can_end.set()
        await _end(stop)


@pytest.mark.parametrize("rollback", [False, True], ids=["normal", "rollback"])
async def test_a_queue_that_fails_to_stop_does_not_keep_the_others_from_stopping(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, rollback: bool,
) -> None:
    caplog.set_level(logging.WARNING, logger=_SHUTDOWN_LOGGER)
    error = RuntimeError("the queue did not stop")
    asked: list[str] = []

    async def fails() -> None:
        asked.append("first")
        raise error

    async def stops() -> None:
        asked.append("second")

    runtime, _ = _vessel(tmp_path, {
        "first": SimpleNamespace(request_shutdown=lambda: None, shutdown=fails),
        "second": SimpleNamespace(request_shutdown=lambda: None, shutdown=stops),
    })

    if rollback:
        runtime._started = False
        await shutdown(runtime, reason="startup_failed", rollback=True)  # type: ignore[arg-type]
        [record] = [record for record in caplog.records if "'cognitive queue shutdown'" in record.getMessage()]
        assert "agent first;" in record.getMessage()
        assert record.exc_info and record.exc_info[1] is error
    else:
        with pytest.raises(RuntimeError) as raised:
            await shutdown(runtime, reason="normal")  # type: ignore[arg-type]
        assert raised.value is error

    assert asked == ["first", "second"]


async def test_a_terminal_stop_with_a_busy_crew_member_ends_by_itself_and_the_next_boot_reads_it_as_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, join: _Join,
) -> None:
    """From the terminal to the next boot. The log of eight stops between 2026-11-28 and 2026-12-18 ends in the
    stretch that holds the queues; what held each of them is not known."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    member = await join("busy", "turn")
    runtime, queues_are_next = _vessel(tmp_path, {"busy": member.queue})
    ledger = str(tmp_path / "vessel_clock.db")
    clock = VesselClock(db_path=ledger)
    await clock.start()
    runtime.vessel_clock = clock

    terminal = _Terminal(runtime, monkeypatch)
    try:
        assert await _reached(queues_are_next, terminal.task)
        await _turns_of_the_loop()
        with _clock_ahead(monkeypatch, _INFLIGHT_GRACE_SECONDS + 1.0):
            await _turns_of_the_loop()
        await terminal.task

        assert _stop_line(caplog).startswith("BF-1047: runtime.stop() returned; the console path ")
        assert terminal.exits == [0]
        assert member.ended == ["turn"]

        next_run = VesselClock(db_path=ledger, wall_fn=lambda: time.time() + 60.0)
        try:
            stasis = await next_run.start()
        finally:
            await next_run.stop()
        assert stasis is not None and stasis.stop == "clean"
    finally:
        await terminal.leave()
        await clock.stop()


async def test_a_terminal_stop_that_hangs_is_ended_by_the_bound_and_not_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    runtime, _ = _vessel(tmp_path, {})
    entered = asyncio.Event()

    async def hangs() -> None:
        entered.set()
        await asyncio.Event().wait()

    runtime.acm = SimpleNamespace(stop=hangs)

    terminal = _Terminal(runtime, monkeypatch)
    try:
        assert await _reached(entered, terminal.task)
        with _clock_ahead(monkeypatch, 30.0):
            await _turns_of_the_loop()
            assert not terminal.task.done()
        with _clock_ahead(monkeypatch, 61.0):
            await _turns_of_the_loop()
            assert terminal.task.done()
        await terminal.task
    finally:
        await terminal.leave()

    assert _stop_line(caplog).startswith(
        "BF-1047: the 60 s bound ended runtime.stop() (wait_for raised TimeoutError); the console path "
    )
    assert "timed out (60s)" in terminal.out.getvalue()
    assert terminal.exits == [0]


def test_the_bound_leaves_room_for_a_running_dream_and_a_busy_crew() -> None:
    """A step limit that is raised past the bound would bring the cut stops back."""
    steps = (
        LONG_RUN_SETTLE_SECONDS + SHUTDOWN_WRITE_GRACE_S + SHUTDOWN_DISPATCH_GRACE_S
        + MemoryConfig().shutdown_drain_timeout_s
        + _INFLIGHT_GRACE_SECONDS + _CANCEL_GRACE_SECONDS
    )
    shed_messages = 5.0  # the last wait of AgentCognitiveQueue.shutdown()
    assert main_module._RUNTIME_STOP_BOUND_S >= steps + shed_messages
```

### Q-16: `tests/test_bf207_shutdown_episodic_integrity.py` (base `:295`)

SEARCH:
```python
class TestMainShutdownTimeout:
    """Verify __main__.py shutdown timeout is 10s (BF-207)."""

    def test_boot_and_run_timeout_10s(self):
        """_boot_and_run shutdown uses 10s timeout."""
        import probos.__main__ as main_mod
        source = inspect.getsource(main_mod._boot_and_run)
        assert "runtime.stop(reason=" in source and "timeout=10" in source, \
            "runtime.stop() shutdown timeout should be 10s"
        assert "timeout=5)" not in source, "old 5s timeout should be removed"

    def test_serve_timeout_10s(self):
        """_serve shutdown uses 10s timeout for runtime, 5s for adapter."""
        import probos.__main__ as main_mod
        source = inspect.getsource(main_mod._serve)
        # Pin both: runtime stop at 10s AND adapter stop at 5s (asymmetric by design)
        assert "runtime.stop(), timeout=10" in source, \
            "runtime.stop() should use 10s timeout"
```
REPLACE:
```python
class TestMainShutdownTimeout:
    """Verify that both paths of __main__.py bound runtime.stop() by one constant (BF-207; BF-1047 slice 2b)."""

    def test_boot_and_run_uses_the_shared_stop_bound(self):
        """_boot_and_run shutdown uses the shared bound."""
        import probos.__main__ as main_mod
        source = inspect.getsource(main_mod._boot_and_run)
        assert "runtime.stop(reason=" in source and "timeout=_RUNTIME_STOP_BOUND_S" in source, \
            "runtime.stop() should use the shared bound"
        assert "timeout=5)" not in source, "old 5s timeout should be removed"

    def test_serve_uses_the_shared_stop_bound(self):
        """_serve shutdown uses the shared bound for runtime, 5s for adapter."""
        import probos.__main__ as main_mod
        source = inspect.getsource(main_mod._serve)
        # Pin both: runtime stop at the shared bound AND adapter stop at 5s (asymmetric by design)
        assert "runtime.stop(), timeout=_RUNTIME_STOP_BOUND_S" in source, \
            "runtime.stop() should use the shared bound"
```

### Q-17: `tests/test_bf781_isolation_claims.py` (base `:358`)

SEARCH:
```python
    """``shutdown.py`` said "__main__.py enforces a 5s timeout on stop()".

    It is 10s (``__main__.py:653`` and ``:938``); the 5s at ``:928`` bounds
    ``adapter.stop()``, a different call. The number matters because the whole
    teardown budget is what bounds the AD-1278 audit drain.
    """

    def test_the_false_claim_is_gone(self) -> None:
        assert "enforces a 5s timeout on stop()" not in _text(SHUTDOWN)

    def test_the_correction_is_present(self) -> None:
        assert "enforces a 10s timeout on stop()" in _text(SHUTDOWN)

    def test_the_number_the_correction_depends_on(self) -> None:
        """Read from ``__main__.py`` rather than restated, so a change to the
        real budget fails here instead of leaving a second false claim."""
        import re

        source = _text("src/probos/__main__.py")

        stops = re.findall(
            r"asyncio\.wait_for\(runtime\.stop\(.{0,80}?\), timeout=(\d+)",
            source,
        )
        assert stops == ["10", "10"], stops
```
REPLACE:
```python
    """``shutdown.py`` said "__main__.py enforces a 5s timeout on stop()".

    It was 10s then and is 60s since BF-1047 slice 2b (``_RUNTIME_STOP_BOUND_S``);
    the 5s bounds ``adapter.stop()``, a different call. The number matters because
    the whole teardown budget is what bounds the AD-1278 audit drain.
    """

    def test_the_false_claim_is_gone(self) -> None:
        assert "enforces a 5s timeout on stop()" not in _text(SHUTDOWN)

    def test_the_correction_is_present(self) -> None:
        assert "enforces a 60s timeout on stop()" in _text(SHUTDOWN)

    def test_no_other_text_names_the_old_budget(self) -> None:
        """Comments, docstrings and messages of the whole package, in digits or in words, wrapped or not. A sweep
        for digits on one line missed three docstrings when the budget went from 10 s to 60 s."""
        import re

        budget = r"(?:whole[\s#-]+teardown|runtime\.stop\(|timeout on stop\(\))"
        ten = r"\b(?:ten|10)[\s#-]*(?:s|sec|seconds?)\b"
        old = re.compile(f"{budget}.{{0,80}}?{ten}|{ten}.{{0,80}}?{budget}", re.IGNORECASE)
        claims = ("gives the WHOLE teardown ten # seconds", "a ten-second whole-teardown budget", "10s timeout on stop()")
        assert all(old.search(claim) for claim in claims)

        sources = sorted(Path("src/probos").rglob("*.py"))
        assert Path(SHUTDOWN) in sources
        assert [path.as_posix() for path in sources if old.search(_text(str(path)))] == []

    def test_the_number_the_correction_depends_on(self) -> None:
        """Read from ``__main__.py`` rather than restated, so a change to the
        real budget fails here instead of leaving a second false claim."""
        import re

        source = _text("src/probos/__main__.py")

        stops = re.findall(
            r"asyncio\.wait_for\(runtime\.stop\(.{0,80}?\), timeout=(\w+)",
            source,
        )
        assert stops == ["_RUNTIME_STOP_BOUND_S", "_RUNTIME_STOP_BOUND_S"], stops
        # From the raw text: _text() joins all lines into one, where a line anchor matches nothing.
        raw = Path("src/probos/__main__.py").read_text(encoding="utf-8")
        assert re.findall(r"^_RUNTIME_STOP_BOUND_S = (\d+)$", raw, re.MULTILINE) == ["60"]
```

### Q-18: `tests/test_bf1047_shutdown_freeze.py` (base `:250`)

SEARCH:
```python
    through asyncio.wait_for, whose bound fires on a stop that never returns. The line names the 10 s
```
REPLACE:
```python
    through asyncio.wait_for, whose bound fires on a stop that never returns. The line names the 60 s
```

### Q-19: `tests/test_bf1047_shutdown_freeze.py` (base `:271`)

SEARCH:
```python
    assert "timed out (10s)" in out.getvalue()
    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert record.levelno == logging.WARNING
    assert message.startswith(
        "BF-1047: the 10 s bound ended runtime.stop() (wait_for raised TimeoutError); "
```
REPLACE:
```python
    assert "timed out (60s)" in out.getvalue()
    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert record.levelno == logging.WARNING
    assert message.startswith(
        "BF-1047: the 60 s bound ended runtime.stop() (wait_for raised TimeoutError); "
```

### Q-20: `tests/test_ad654d_internal_emitters.py` (base `:382`)

SEARCH:
```python
            intent_bus=SimpleNamespace(_agent_queues={"crew-id": SimpleNamespace(shutdown=drain)}),
        )
        namespace = dict(runtime=runtime, logger=logging.getLogger(__name__))
```
REPLACE:
```python
            intent_bus=SimpleNamespace(_agent_queues={
                "crew-id": SimpleNamespace(request_shutdown=lambda: None, shutdown=drain),
            }),
        )
        namespace = dict(runtime=runtime, logger=logging.getLogger(__name__), asyncio=asyncio)
```

### Q-21: `tests/test_bf1047_s2a_working_memory_saved_twice.py` (base `:6`)

SEARCH:
```python
and waits for ever, and the test then cancels the stop, as the 10 s bound of the console and server paths does.
```
REPLACE:
```python
and waits for ever, and the test then cancels the stop, as the bound of the console and server paths does.
```

### Q-22: `tests/test_ad1278_audit_durability.py` (base `:825`)

SEARCH:
```python
    # Deliberately NOT `shutdown_drain_timeout_s` (30.0), which is larger than
    # the 10s `__main__.py` allows the whole teardown.
```
REPLACE:
```python
    # Deliberately NOT `shutdown_drain_timeout_s` (30.0), which is half of what
    # `__main__.py` allows the whole teardown.
```

### Q-23: `src/probos/startup/shutdown.py` (base `:310`)

SEARCH:
```python
    gets the full value afterwards and ``__main__.py`` gives the whole teardown
    ten seconds. On expiry ``flush`` logs and returns; phase 2 tries again.
```
REPLACE:
```python
    gets the full value afterwards and the whole teardown has one budget
    (``_RUNTIME_STOP_BOUND_S`` in ``__main__.py``). On expiry ``flush`` logs and
    returns; phase 2 tries again.
```

### Q-24: `src/probos/startup/shutdown.py` (base `:344`)

SEARCH:
```python
    throughout: ``__main__.py`` gives the whole teardown ten seconds, and a
    drain that hangs shutdown is a worse defect than the tail it saves.
```
REPLACE:
```python
    throughout: the whole teardown shares one budget (``_RUNTIME_STOP_BOUND_S``
    in ``__main__.py``), and a drain that hangs shutdown is a worse defect than
    the tail it saves.
```

### Q-25: `src/probos/security/audit.py` (base `:385`)

SEARCH:
```python
        Bounded on purpose: ``__main__.py`` gives the WHOLE teardown ten
        seconds, so a drain that hangs shutdown is a worse defect than the tail
```
REPLACE:
```python
        Bounded on purpose: ``__main__.py`` gives the WHOLE teardown one shared
        budget, so a drain that hangs shutdown is a worse defect than the tail
```

### Q-26: `src/probos/cognitive/queue.py` (base `:237`)

SEARCH:
```python
    async def shutdown(self) -> None:
        """Stop the processor, give in-flight handler up to 10s to finish, then force cancel.
```
REPLACE:
```python
    def request_shutdown(self) -> None:
        """Tell the processor to stop after the turn in flight, and return at once.

        No waiting item is started once this has returned. ``shutdown()`` calls it
        too. A caller that stops several queues calls it on each of them before it
        waits for any (BF-1047 slice 2b): ``shutdown()`` in a task of its own begins
        only in a later turn of the loop, and a processor may start an item before.
        """
        self._shutdown_requested = True
        self._notify.set()  # Wake up if sleeping

    async def shutdown(self) -> None:
        """Stop the processor, give in-flight handler up to 10s to finish, then force cancel.
```

Its second half is Q-30. The two are separate because the docstring between them stays as it is.

### Q-27: `src/probos/protocols.py` (base `:299`)

SEARCH:
```python
    async def shutdown(self) -> None:
        """Stop the processor loop. In-flight handler gets grace period, then cancel."""
```
REPLACE:
```python
    def request_shutdown(self) -> None:
        """Tell the processor loop to stop after the turn in flight. Returns at once."""
        ...

    async def shutdown(self) -> None:
        """Stop the processor loop. In-flight handler gets grace period, then cancel."""
```

### Q-28: `tests/test_bf1047_s2a_working_memory_saved_twice.py` (base `:170`)

SEARCH:
```python
            close_to_new_dispatches=lambda: None, _agent_queues={"crew-1": SimpleNamespace(shutdown=held)},
```
REPLACE:
```python
            close_to_new_dispatches=lambda: None,
            _agent_queues={"crew-1": SimpleNamespace(request_shutdown=lambda: None, shutdown=held)},
```

### Q-29: `tests/test_issue1419_failed_start_rollback.py` (base `:1358`)

SEARCH:
```python
        _agent_queues={"agent-q": SimpleNamespace(
```
REPLACE:
```python
        _agent_queues={"agent-q": SimpleNamespace(
            request_shutdown=lambda: None,
```

### Q-30: `src/probos/cognitive/queue.py` (base `:245`)

The SEARCH takes the line after the two flag lines with it, so that it matches once before and after Q-26.

SEARCH:
```python
        self._shutdown_requested = True
        self._notify.set()  # Wake up if sleeping

        if self._task and not self._task.done():
```
REPLACE:
```python
        self.request_shutdown()

        if self._task and not self._task.done():
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2106 (YYYY-MM-DD), BF-1047 slice 2b -- busy crew members share one wait, and a stop at the terminal has time to end.**
- **Cause.** The crew's cognitive queues stopped one after another, each with up to 15 s for a turn in flight, and a stop at the terminal was ended after 10 s. Of the 13 stops in the live log since 2026-11-28, nine were lost; the log of eight of them ends in the stretch that holds the queues (it does not name the step that held them), and a Bridge stop, which has no bound, spent 45 of its 50 s in that stretch.
- **Change.** `shutdown()` first tells every queue to stop (`AgentCognitiveQueue.request_shutdown()`, new, synchronous) and then waits once for all, so the wait no longer grows with the number of busy crew members and no queue that has this method starts another turn once the step has begun. The console and server paths cancel the stop after 60 s (`_RUNTIME_STOP_BOUND_S`, one constant) instead of 10 s; both messages name the new number, and a test sweeps the package for text that still names the old one. Restart; no UI change, no new setting. A process that runs during the update keeps the 10 s bound until it is started again. A server's first stop then still runs the old stop code; a console loads the new code at its stop, and its older queues, which have no `request_shutdown()`, are stopped by their `shutdown()` in the same one wait. In that one stop such a queue can still start waiting turns until its `shutdown()` first runs: any number that finish without suspending, then at most one that suspends. Tests: `tests/test_bf1047_s2b_the_stop_has_time_to_end.py`, and the pins that named the old number. Contract `prompts/bf-1047-s2b-busy-crew-members-share-one-wait-and-a-terminal-stop-has-time-to-end.md`.
- **What the Captain sees.** With an idle crew a stop takes as long as before. With busy crew members, or during a dream, the terminal stays until the stop has ended, usually within about 20 s, and the next boot then reads the stop as clean. A stop that hangs is cancelled after 60 s; that is no hard end, because a session consolidation still running then gets its own budget again (up to 30 s) and the stop goes on, as it did with the old bound. How long Windows lets the process live after a tab is shut is not known; that is his live check.
- **Not in this slice.** Slice 2c: Ctrl+C or a shut tab during a Bridge stop still ends that stop, and a working-memory store that failed to start still says nothing when it is asked to save. Recorded with it: the outer bound does not hold while the consolidation is held.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2106 -- BF-1047 slice 2b: the crew's queues stop together, and a terminal stop has 60 seconds (YYYY-MM-DD, #2106)
- **The rule.** A stop first tells every cognitive queue that offers `request_shutdown()`, with that synchronous request and no await in between, and then waits once for all queues; a `gather` over their `shutdown()` alone tells them too late, because a processor that is already due runs first and can start waiting turns. The bound of the console and server paths is longer than the limits of the steps a healthy stop can need, taken together: the grace waits (5 s), one running dream at its default budget (30 s) and the queues (20 s). A test pins that sum, so a step limit that is raised has to be weighed against the bound.
- **Why together.** The wait of one queue is bounded; the wait of all of them one after another was not, because it grew with the number of busy crew members. Only a wait that does not grow lets the outer bound be a constant.
- **What the bound is not.** No hard deadline. It cancels the stop once; a session consolidation that is running then keeps the cancellation and gets its full budget again (BF-303), after which the stop goes on with no outer bound. Inherited, recorded on #2106, not changed here.
- **Two builds in one stop.** `ProbOSRuntime.stop()` imports the stop code when it is called, so a console that was updated while it ran stops its older objects with the new code. New code in `startup/shutdown.py` therefore asks an object of the runtime for a method that is new, and does without it when it is missing (as BF-291 does for config fields). A server loads the stop code when it starts and does not meet this. Accepted cost: an older queue is told only when its `shutdown()` first runs, so in that one stop it can start any number of waiting turns that finish without suspending and then at most one that suspends, which is its last; before this change the first queue with a live processor started none.
- **What it costs.** A stop that hangs in an ordinary step holds the terminal for 60 s instead of 10. Turns waiting in a queue's backlog are no longer worked off while an earlier queue is being waited for: JetStream delivers them again, and an item without a JetStream message is dropped, as was already the case for the first queue.
- **Rejected.** 30 s, which a dream at its budget would still exceed; no bound, which would leave a hung process holding the data directory; a bound computed from the settings; a shorter wait for turns in flight; setting the queue's private flags from the stop; a `shutdown()` that is no coroutine function and tells the processor when it is called. The Bridge route keeps having no bound.

```

## 10. PR paragraph

> **Busy crew members share one wait, and a stop at the terminal has time to end (Refs #2106, BF-1047 slice 2b; change commit dated YYYY-MM-DD).** `shutdown()` stopped the crew's cognitive queues one after another, each with up to 15 s for a turn in flight, and the console and server paths ended the whole stop after 10 s. In the live log, eight of the last nine lost stops have their last line in the stretch that holds the queues, and a Bridge stop spent 45 of its 50 s there; the log does not name the step that held them. The stop now tells every queue that offers the new synchronous `request_shutdown()` first, so the turn in flight is the last one of that queue's member, and then waits once for all queues. A queue that raises is reported after all have stopped, by an error in a normal stop and by a warning in a rollback. Both terminal paths cancel the stop after 60 s, one constant that covers the grace waits, a running dream at its default budget and the queues; a test pins that sum. A stop that hangs in an ordinary step is still ended and logged, 50 s later than before. The 60 s are no hard deadline: a session consolidation still running then gets its own budget again (BF-303) and the stop goes on; that is inherited and recorded on the issue. A process that runs during the update keeps its 10 s bound until it is started again; a console then loads the new stop code at its stop, and its older queues, which lack the new method, are stopped by their `shutdown()` in the same wait. Until that first runs, such a queue can still start waiting turns, any number that finish without suspending and then at most one that suspends; that is an accepted cost of this one stop. Nine of the eleven new test nodes go through the real `shutdown()`, two of them through the real `_boot_and_run`, one as far as the next run's clean mark. The pins, comments and docstrings that named 10 s follow, and a test sweeps the package for any that is left. No setting, stored format or UI changes. Slice 2c of the issue remains: Ctrl+C or a shut tab during a Bridge stop, and a working-memory store that failed to start.

## 11. What this does not change

- `AgentCognitiveQueue`: its two waits, its log lines, what `shutdown()` does for its other caller, and what happens to a pending JetStream message. It only gains `request_shutdown()`.
- What the consolidation does with a cancellation (F2, below).
- The order of the teardown, its named steps, the grace waits, the AD-820 marker, the event rows and the two working-memory writes.
- The Bridge route: its 1 s delay, its answer, its refusal of a second request, and that it has no bound.
- The 5 s for each channel adapter and uvicorn's own wait for its connections.
- What a second stop path does during a running stop (slice 2c).
- `WorkingMemoryStore` and the start block in `runtime.py` (slice 2c).
- The budgets of the dream, the consolidation and the drain.
- What a crash, a hard kill or a power loss saves.

**Slice 2c, in short, for its own contract:** (1) a terminal path that finds a stop running waits for it within the bound and does not remove the pidfile early (`shutdown_has_started` exists for the check); (2) in the `except` of `runtime.py:3326`, end the partial connection and drop the store, as comment 8049358112 says; (3) decide whether SIGTERM and Ctrl+Break should run the stop at all (section 6a, path 4); (4) the entry below, unless the wave's one follow-up takes it.

**Recorded for the follow-up, from review round 1 (F2), to be posted on #2106:**

> **The terminal bound does not hold while the session consolidation is held.** P2; injected-only (no ordinary case shown); not a regression. `shutdown()` keeps the cancellation of the outer `wait_for` and waits for the consolidation with its full budget again (`startup/shutdown.py:1392-1408` on main `b4e96d1c6`, BF-303). `asyncio.wait_for` cancels only once, so the rest of the stop then has no outer bound at all, `wait_for` returns, and the log says `runtime.stop() returned`. Probe `deadline_consumer.py` in `G:\tmp\rev-bf1047s2b-tmp\deadline-consumer-8f64295b6f784405acdf5a83275c9a8a`, run again by the orchestrator in `G:\tmp\scratch-probes\verify-2b-r1-150523\f2`: with a held consolidation the base still ran at 10.1 s and ended at 40.2 s, the candidate still ran at 60.1 s and ended at 90.2 s; the integrity marker stayed `partial` in both. By reading, three more places take a cancellation and go on (`:1188` and `:2399`, the event rows; `:1242`, the periodic flush task), each a short wait. A repair has to keep what BF-303 protects (a stop that begins in a task already cancelled must still be able to consolidate) and carry the outer deadline into the second wait, so that it gets what is left of the bound instead of a new budget.

## 12. Tracking

| Tracker | Change |
|---|---|
| `PROGRESS.md` | Q-K1 |
| `DECISIONS.md` | Q-K2 |
| `docs/development/roadmap.md` | none: BF-1047 is an existing number and gets no new row |
| AD ledger | regenerated in C2 by `PY scripts/gen_ad_ledger.py` |
| #2106 | stays with slice 2c. After the merge the orchestrator posts section 4's live check, which replaces the one in comment 8052149434, and the list of slice 2c above. |

## 13. Acceptance criteria

1. Red-before on main: the new file 8 failed and 3 passed (T3 `rollback`, T8, T10); the edited pins 7 failed; the three files with an edited double green. On v1.1's product code: T7, T9 and the sweep fail, nothing else. On v2's product code: T9 and T10 fail, nothing else. T10 pins a bound and is green on main by design.
2. After C1 the new file passes with 11 nodes, and every edited file passes whole. The AST of `startup/shutdown.py` equals that of the v3 candidate.
3. Every mutant's red count equals its cell; the three controls are green. For v4: M1, M4, M12, M13, M14, M17, M18 and the controls run again; the other rows carry over from v3.
4. F0, every group of F1, and F2 are green, and no existing test other than those named was edited. For v4: the new file and `bf781_isolation_claims` run again, F2 runs on C2, and the rest of F0 and F1 carries over from v3.
5. `PY scripts/check_architecture_principles.py` reports nothing new.
6. The broad gate is green on the final tree, with a receipt.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
8. Live (the Captain, section 4): after a stop at the terminal with a busy crew, the `BF-1047: runtime.stop() returned` line, and at the next boot `BF-1041: the previous stop was clean`.

**Counts for the build script:** 32 blocks (Q-1 to Q-30, Q-K1, Q-K2): 31 SEARCH/REPLACE and 1 new file (Q-15). Paths per commit: C0 1; C1 15 (7 product: `startup/shutdown.py`, `__main__.py`, `cognitive/queue.py`, `protocols.py`, `execution/long_runs.py`, `config.py`, `security/audit.py`; 8 tests: 1 new, 7 edited); C2 2 (plus generated ledger files when they change). New test file: 10 functions, 11 nodes; and 1 new function in `test_bf781_isolation_claims.py`. Pins that are red before: 6 functions, 7 nodes. Mutants 18, controls 3. Red-before on main: 8 of 11, plus the 7 pin nodes. On v1.1's product code: 2 of 11 (T7, T9), plus 1 pin node (the sweep). On v2's product code: 2 of 11 (T9, T10), no pin. On v3's: 0 of 11, no pin. F0 groups 2 (10 files); F1 groups 48 (242 files). Blocks in one file do not overlap; any order gives the same file.

**Delta against v3:** blocks 0 new, 4 changed (Q-4 in its comment, Q-15, Q-K1, Q-K2; every SEARCH is unchanged); nodes +1 (T10); mutation rows +0, five cells changed (M4 7 to 8, M13 4 to 5, M14, M17 and M18 1 to 2); paths, F0 and F1 groups and files unchanged.

**Delta of v3 against v2:** blocks 0 new, 4 changed (Q-4, Q-15, Q-K1, Q-K2; in the first two the SEARCH, where there is one, is unchanged, as in the trackers); nodes +1 (T9); mutation rows +2 (M17, M18), four cells changed (M1, M4, M12, M13); paths, F0 and F1 groups and files unchanged.

**Delta of v2 against v1.1:** blocks +8 (Q-23 to Q-30), changed Q-4, Q-5, Q-15, Q-17, Q-20, Q-K1, Q-K2; nodes +2 in the new file (T7, T8) and +1 in `bf781`; mutation rows +5 and one control, three cells changed; product paths +2 (`cognitive/queue.py`, `protocols.py`), test paths +1 (`test_issue1419_failed_start_rollback.py`).

## 14. Verified Against Codebase (2026-12-25)

Read on main's tree `G:\tmp\read-main-d679` (main `d679306bd`) and on the v3 candidate (`G:\tmp\bld-bf1047s2d`) for everything v4 adds; `git diff --stat e79f9eee6 d679306bd` lists 16 files, none of them Python, so every earlier line holds. Read on `G:\tmp\read-main-e79f` (main `e79f9eee6`) and on the v2 candidate rebuilt on it (`G:\tmp\bld-bf1047s2m`) for everything v3 added; `git diff --stat b4e96d1c6 e79f9eee6` lists none of this slice's code or test files, so every earlier line holds. Read on `G:\tmp\read-main-b4e9` (main `b4e96d1c6`) for everything v2 added; v1.1's rows were read on `3f860171c`, and `git diff --stat 3f860171c b4e96d1c6` lists none of this slice's code or test files, so their lines hold. The v1.1 candidate was read in `G:\tmp\bld-bf1047s2b`.

| Claim | Evidence |
|---|---|
| F5: an older queue is told only in its `shutdown()` | main `cognitive/queue.py:245-246`; v3 candidate `startup/shutdown.py:1729-1737`: no request for it, then the `gather`, whose tasks first run in a later turn |
| F5: a processor goes from item to item without a suspension when the turns do not suspend | `cognitive/queue.py:314-374`: between `_dequeue()` and the next test of the flag stand only the guard's `nak` or `term`, the turn itself and the item's `ack` or `term` |
| F5: such turns exist | the reviewer's probe drives a real `CounselorAgent.handle_intent()` for a thread already handled to its end in one step |
| F5: on the base the first queue with a live processor starts none, the later ones are told after it | main `startup/shutdown.py:1722-1724`; `cognitive/queue.py:245-256`: the flag is set before the first suspension, and a queue without a live processor does not suspend there |
| F5: an agent removed by a synchronous caller has the same bound | `mesh/intent.py:940-943` (a task), reached from `unsubscribe` (`:992`); `unsubscribe_and_wait` awaits instead (`:986`) |
| T10's `fast` turns do not suspend | `asyncio.Event.wait()` returns at once when the event is set; the test's queue has no guard and its items no JetStream message |
| Both tracker anchors match once on both bases | `PROGRESS.md:1`; `DECISIONS.md:11` |
| F4: v2 calls the method on every queue | v2 candidate `startup/shutdown.py:1729-1730` |
| F4: the older class has no such method | main `cognitive/queue.py:237-246`: `shutdown()` sets the two flags itself |
| F4: the stop code is imported when `stop()` is called | `runtime.py:4535-4538` |
| F4: the server loads it at its start, the console does not | `routers/system.py:28`; `api.py:313-314`; `create_app(` is called at `__main__.py:967` only, inside `_serve`; `_boot_and_run` is `:828-872`; the two are chosen at `:4988-5007` |
| F4: that is so for a server since slice 1 | `git log -S "import shutdown_has_started"` on `routers/system.py`: `db289a28a`, 2026-12-08 |
| The live vessel runs as a server with slice 1 or later | `probos.log:14684` ("the server path"), `:21324` (the Bridge route) |
| The precedent for two builds in one stop | `startup/shutdown.py:237-249` (BF-291), `:252-265`, `:285-295`, `:1078-1080` |
| All queues of a process are of one class | one creator, `startup/finalize.py:4252`, with one import at `:4212` |
| A console's rollback loads the stop code late too | `startup/rollback.py:93` |
| F1: v1.1's `gather` tells the queues late | candidate `startup/shutdown.py:1725-1728`; the flags are set in the coroutine's body, `cognitive/queue.py:245-246`; `gather` wraps each coroutine in a task, which first runs in a later turn |
| F1: on the base the first queue is told in the same turn, the others are not | `startup/shutdown.py:1722-1724` |
| No await between `turns.stop()` and the queue step | `startup/shutdown.py:1706-1722` |
| A processor tests the flag before each item, and no await stands between taking an item and starting its turn when the guard allows it | `cognitive/queue.py:301`, `:314-315`, `:331-355` |
| The other caller of a queue's stop | `mesh/intent.py:907-922`; `:924` schedules it as a task |
| F2: the second budget | `startup/shutdown.py:1387-1408`; default 30.0, `config.py:870` |
| F2: a timeout cancels once and is not armed again | Python 3.12.13, `asyncio/timeouts.py:109-126` |
| F3: the three docstrings | `startup/shutdown.py:310-311`, `:344`; `security/audit.py:385-386` |
| `_text()` joins the lines of a file | `tests/test_bf781_isolation_claims.py:55-57`; `SHUTDOWN` at `:245` |
| The stretch markers and the one bound line in the current log | `probos.log:4598` (no queue line after it), `:14684`, `:21245`, `:21308` |
| The queues stop one after another | `startup/shutdown.py:1720-1735` |
| A queue's waits: 10 s, 5 s, and 5 s for shed messages | `cognitive/queue.py:70`, `:74`, `:256`, `:259`, `:274-276` |
| A queue that has not been asked goes on taking turns | `:301`, `:314`: only its own `_shutdown_requested` ends the loop |
| The bound | `__main__.py:868`, `:1151`; messages `:754`, `:813` |
| The Bridge route has no bound | `routers/system.py:422` |
| Where the early and the late write stand | `shutdown.py:1194`, `:2207` |
| What comes after the queues | cooldowns `:1774`; clean mark `:2217`; manifest, trust snapshot, routing weights, workflows, flush `:2267-2286`; trust network `:2302` (`consensus/trust.py:336-341` writes in `stop()`) |
| The grace waits and the dream's budget | `:41-42`; `execution/long_runs.py:74`; `config.py:902-903` (30.0, from 1 to 300) |
| A dream can hold Phase 1 | `:1325-1332`; `probos.log:14684` |
| The statements the AD-654d test executes, and their names in scope | `tests/test_ad654d_internal_emitters.py:352-385`; the last must hold an attribute named `shutdown` (`:359`), and it does |
| The rollback test reads the raised object from `exc_info` | `tests/test_issue1419_failed_start_rollback.py:1512-1515`; `logging` accepts an exception instance |
| `gather` passes its own cancellation on with `return_exceptions=True` | Python 3.12.13, `asyncio/tasks.py:726-727`, `:813-818` |
| A second SIGINT raises `KeyboardInterrupt` | `asyncio/runners.py:150-157` |
| uvicorn sends caught signals again; SIGBREAK is one of them on Windows | `uvicorn/server.py:34-39`, `:329-339` |
| The end of input ends the shell | `experience/shell.py:205-213` |
| The clean mark is written by `VesselClock.stop()` and read by the next `start()` | `substrate/vessel_clock.py:249-252`, `:298-312`, `:361` |
| An interval needs a start before now, so T4's second clock is 60 s ahead | `:261-266` |
| `BareRuntime` runs `shutdown()` to its end with a queue double | `tests/test_bf1047_s2a_working_memory_saved_twice.py:154-181`; `tests/fixtures/runtime_lifecycle.py:525-574` |
| `loop.time` can be replaced on the loop the suite uses | slice 2a's T6 does it and passed its gate |
| `__main__` imports `ProbOSShell` and `os` as module names | `__main__.py:15`, `:63` |
| The candidates hold the same anchors in `startup/shutdown.py` and `__main__.py` | Grep over `wt-l3m`, `bld-s1b-v3`, `bld-bf1028s2`, `bld-ad1400sa`: the bound's lines and the queue block at the same line numbers. Their changed files, as listed in the request, hold none of this slice's files. |
| The stops of the live log | `probos.log:3921-3942`, `:4575-4601`, `:14680-14684`, `:21199-21324`; `probos.log.1:9474-9493`, `:18686-18704`, `:30016-30031`, `:35379-35395`, `:35836-35850`, `:38106-38127`, `:51356-51377`, `:54474-54494`, `:54858-54873`; older ones in `probos.log.2` and `.3` |

**Premises corrected:**
- v3 said that an older queue may begin one more turn. It can begin as many as finish without suspending, and one more (F5).
- F5's report says that the first older queue started nothing further on the base. That is the first queue *with a live processor*; the later ones went on through their backlog while the earlier ones were waited for.
- v2 said that the stop which loads this build still runs the old code. That is true of a server and false of a console (F4).
- F4 speaks of "the console upgrade path", which is right, and narrower than the text around it: the live vessel, a server since slice 1, does not meet it.
- The issue says a bound that ends Phase 2 stops "after `ElasticTeamStore stopped`" and leaves the step unnamed. Counting every stop since 2026-11-28 gives eight whose log ends in that stretch. That makes the queues the most likely main cause; the log does not prove the step (v2 corrects v1.1's wording here).
- v1.1 said that every queue is asked before any is waited for. Its code did not do that (F1).
- v1.1 and D6 were worded as if 60 s were an end for every stop. It is not (F2).
- The review named two docstrings with the old number. There are three (F3).
- The plan was to put all four items into slice 2b. Two of them have live evidence and belong together; the other two have none.
- "Stop the queues together" alone was thought to help the terminal. It does not: the queue step begins about 4 to 5 s into a stop, and one busy turn may take 10 to 15 s.
- The follow-up on the store that failed to start was tied to slice 2b "or the next change to that start block". This slice does not touch that block.

**Executed while drafting:** read-only commands only: `gh issue view`, `scripts/ad_ceiling.py` (AD-1435 is the highest; none is allocated here), Grep, Glob and Read over main's tree, the candidate trees, the live logs and the installed `uvicorn` and `asyncio`, and two web searches. No pytest, no import of the package, no script of my own, no scratch file. Every count above is from reading. **For v2:** Grep and Read over `G:\tmp\read-main-b4e9`, the v1.1 candidate and the live log, `git log`, `git diff --stat`, and `scripts/ad_ceiling.py` (AD-1435 still the highest). The probes of round 1 were run by the reviewer and again by the orchestrator, not by me. **For v3:** Grep and Read over `G:\tmp\read-main-e79f`, the v2 candidate on it, the reviewer's F4 probe and the live log, `git log`, `git diff --stat` and `scripts/ad_ceiling.py` (AD-1435 still the highest). The F4 probe was run by the reviewer and again by the orchestrator, not by me. **For v4:** Grep and Read over `G:\tmp\read-main-d679`, `G:\tmp\read-main-e79f`, the v3 candidate, the report of round 3 and its F5 probe, `git log` and `git diff --stat`. The F5 probe was run by the reviewer and again by the orchestrator, not by me.

## 15. Absence Verified (2026-12-25)

```
CLAIM (v4): in the product, one text says without a limit that a turn is a member's last, and Q-4's longer comment limits it
RUN:   Grep `one more turn|starts another turn|turn in flight|_schedule_queue_shutdown` over src/probos of the v3 candidate
FOUND: startup/shutdown.py:1723 (that text); cognitive/queue.py:238 and protocols.py:300 (docstrings of
       request_shutdown() itself, true for a queue that has it); mesh/intent.py:924, :992 (the function and its caller)
HOLDS: yes

CLAIM (v4): the step from e79f9eee6 to d679306bd brings no Python file
RUN:   git diff --stat e79f9eee6 d679306bd
FOUND: 16 files: DECISIONS.md, PROGRESS.md, docs/architecture/hearing.md, two ledger files, one prompt, ten under ui/
HOLDS: yes

CLAIM (v3): only routers/system.py imports the stop code at module level, and only api.py imports that router outside a
       function that a request or an avatar rendering calls
RUN:   Grep `startup\.shutdown|startup import .*shutdown|from \.shutdown|from \.+startup` over src; Grep
       `^\s*(from probos\.routers|import probos\.routers)` and `from \.+(system|shutdown)? ?import|from \.system` over src
FOUND: routers/system.py:28 (module level); __main__.py:773, runtime.py:4537, startup/rollback.py:93 (in functions);
       config.py:1180 and rollback.py:10 (text). The router module: api.py:313 (in create_app);
       agents/utility/avatar_agents.py:136 and routers/agents.py:331, :358, :749, :937 (in functions)
HOLDS: yes, by reading; no console was booted for it

CLAIM (v3): no module of src imports probos.__main__
RUN:   Grep `probos\.__main__|from probos import __main__` over src
FOUND: provider_setup.py:6 (a docstring)
HOLDS: yes

CLAIM (v3): `request` is a free name in shutdown()
RUN:   Grep `request\b` over startup/shutdown.py
FOUND: :755, a docstring of another function
HOLDS: yes

CLAIM: runtime.stop() has three production callers
RUN:   Grep `runtime\.stop\(` over src
FOUND: calls at __main__.py:868, :1151 and routers/system.py:422; every other hit is a comment, a docstring or a text
HOLDS: yes

CLAIM: outside `__main__.py`, eight places in src state that the whole teardown has ten seconds, and v2 edits all (F3)
RUN:   multi-line, case-insensitive Grep over src/probos, *.py, both orders, up to 80 characters apart (and again with
       260 on the v1.1 candidate): `(whole[\s#-]+teardown|runtime\.stop\(|timeout on stop\(\))` with
       `\b(ten|10)[\s#-]*(s|sec|seconds?)\b`
FOUND: main: __main__.py:754, :796; config.py:2926; long_runs.py:71; audit.py:70, :358, :385-386; shutdown.py:310-311,
       :344, :1131. v1.1 candidate, both widths: audit.py:385-386, shutdown.py:310-311, :344
HOLDS: yes; every hit is edited here, and __main__.py:813 (no such name near it) is pinned by T5 and P5

CLAIM: four doubles of a queue reach the stop's queue step
RUN:   Grep `_agent_queues` over tests
FOUND: test_ad654d_internal_emitters.py:382; test_bf1047_s2a_working_memory_saved_twice.py:170;
       test_issue1419_failed_start_rollback.py:1358, and :445 (an empty dict). The fourth is T3's in the new file.
       A MagicMock runtime yields no queue: iterating its items() gives nothing.
HOLDS: yes

CLAIM: a queue's shutdown() has two production callers
RUN:   Grep `queue\.shutdown|\.shutdown\(\)` and `_agent_queues|register_queue|AgentCognitiveQueue` over src
FOUND: startup/shutdown.py:1724; mesh/intent.py:909-913 (through getattr); the rest is comments and logging.shutdown()
HOLDS: yes

CLAIM: `request_shutdown` is a free name, and nothing uses the queue's protocol
RUN:   Grep `request_shutdown` and `AgentCognitiveQueueProtocol` over the tree
FOUND: scripts/_gate_process_supervisor.py (an unrelated helper of the gate); protocols.py:257 only
HOLDS: yes

CLAIM (v1.1, kept as written; it missed the three docstrings because it looked for digits only):
       nothing else in the named product files states that the whole teardown has 10 s
RUN:   Grep `outer budget|teardown budget|10s\b|10-second|10 second|\b10 s\b` over config.py, __main__.py, runtime.py,
       security, startup, execution, substrate, routers/system.py, crew_orchestrator.py, queue.py, knowledge
FOUND: __main__.py:754, :796, :813; config.py:2926, :2928; long_runs.py:71; audit.py:70, :358; shutdown.py:1131 (all
       edited here); queue.py:12, :69, :238, :252 and config.py:884 (other limits); audit.py:409, :698 (no number)
HOLDS: NO for numbers in words (F3; see the claim above); a first Grep over all of src for `10 s` next to bound, timeout, budget or stop adds
       only agents/http_fetch.py:138 and config_models/experience.py:775 (other limits)

CLAIM: no UI file, script or document that is not history names the 10 s bound
RUN:   Grep `_boot_and_run|_await_runtime_stop|timed out \(10s\)|10 s bound|10s bound|timeout=10"` over tests, scripts,
       docs, ui/src, README.md and .github
FOUND: the tests edited here; test_ad1135_setup_cli.py:1561 (replaces _boot_and_run); docs/development/
       roadmap-era-5-completed.md:7150 (history)
HOLDS: yes, for those patterns

CLAIM: `queues`, `outcomes` and `outcome` are new names in shutdown()
RUN:   Grep `\bqueues\b|\boutcomes?\b` over startup/shutdown.py
FOUND: comments at :642, :864, :1720 and the log text at :1735
HOLDS: yes

CLAIM: `_RUNTIME_STOP_BOUND_S` is free
RUN:   Grep `_RUNTIME_STOP_BOUND_S` over tests (with other patterns); the Greps over __main__.py above
FOUND: none
HOLDS: yes, for tests and __main__.py, the only files that use it

CLAIM: no retained live log shows a failed start of the working-memory store
RUN:   Grep `WorkingMemoryStore failed` (with other patterns) over probos.log*
FOUND: none in probos.log, .1, .2 and the head of .3, where that listing was cut; slice 2a's own search (2026-12-24)
       covered all of them
HOLDS: yes

CLAIM: no retained live log shows a terminal stop during a Bridge stop
RUN:   Grep of the stop lines, the route's lines and the probos.stop lines over probos.log*
FOUND: one probos.stop line (12-18 15:12), with no route line near it. Builds before slice 1 wrote no such line.
HOLDS: only from slice 1 on
```

**Not verified:** anything by execution. In particular: how long Windows lets the process live after a tab is shut (10 s was seen; Microsoft documents about 5 s for the console event); that a further Ctrl+C ends a running stop at once (by reading, a stop that is inside its consolidation finishes that first); which of the steps in the queue stretch held each of the eight stops; the real time of a stop with several busy members after this change.

## 16. Prior Art and Blind Spots

**Internal.** BF-296 shuts the intent bus to new dispatches first, so the queues take nothing new from outside when they are asked. AD-1273 bounded a queue whose handler ignores cancellation; without that, waiting for all of them at once could hang on one. BF-207 raised the bound from 5 to 10 s for the same reason as this slice, before the queues existed. AD-1270f keeps the grace waits as bounded settings; D6 uses their maximums.

**External.**
- [Kubernetes, termination of pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/): one outer grace period (30 s by default), and a workload whose own stop needs longer must raise it. Adopted as the rule behind D6: the outer bound is set from the inner limits.
- [NVIDIA Dynamo, graceful shutdown](https://docs.nvidia.com/dynamo/latest/kubernetes/fault-tolerance/graceful-shutdown): every internal timeout stays below the outer one. Adopted as T6.
- [CPython bpo-32684](https://www.python.org/pipermail/python-checkins/2018-May/155253.html): `gather` passes its own cancellation on also with `return_exceptions=True`. Checked in the installed 3.12 source (D4).
- `docs/research/reference-projects.md`: no row bears on this slice, as found for slice 2a; not searched again.

**Blind spots.**
- **The stop is the one part of ProbOS that can run newer than the process around it** (new in v3). A method that a change adds to a long-lived object is safe everywhere except where the stop calls it. Tests with fresh objects do not see it; T9 and the list in section 6a do. BF-291 is the internal precedent; no outside source was needed.
- **The same update with other files.** A console's stop also loads other modules late (`shutdown.py` imports five inside its functions). This slice changes none of them.
- **`gather` does not begin a coroutine at once** (new in v2). It is the general trap behind F1: anything that must happen "now" for several coroutines has to be a plain call before the `gather`. No outside source was needed for v2; the installed `asyncio` was read.
- **One agent removed from a synchronous caller** (`_schedule_queue_shutdown`, `mesh/intent.py:924`) runs `shutdown()` in a task, so a processor that is already due can first start any number of waiting turns that do not suspend, and then at most one that does (the bound of D11). That is as before and outside a stop; considered, not taken here.
- **A count of turns is not a count of loop turns** (new in v4). "One turn of the loop later" was read as "one crew turn more", but a processor takes items for as long as nothing suspends. A test with a held turn cannot show the difference; T10 has turns that do not suspend. No outside source was needed.
- **The backlog.** On the base, later queues worked off part of their backlog while earlier ones were being waited for. They no longer do (an older queue only until its `shutdown()` first runs, D11). With JetStream those messages come again after the restart; an item without a JetStream message is lost, as the first queue's always was. On 12-24 the log named five such items in two queues.
- **A restart typed during a long stop** is refused by the pidfile guard for about 60 s, longer in the case of D10. That is right, because the old process still holds the stores, but it is new to see.
- **Several turns end at once.** All of them are cancelled in the same second after 10 s, so their last writes meet in one moment. The late freeze comes after all of them, as before.
- **A dream at its budget and a slow consolidation together** (30 s each) can exceed 60 s. The consolidation is the lean one of AD-959; Phase 1 took 2.5 to 5.7 s in the stops read here. Such a stop is not simply cut: a consolidation that is running at the bound gets its budget again, and the stop goes on (D10).
- **A long drain** (`_drain_tasks`, 30 s) is not in D6 either. In every stop read here it took under a second.
- **The queue step has no name** in `shutdown_step_reached`, so a bound that fires in it would name an earlier step. Not taken here: the AD-654d test executes these statements with three names in scope, and the missing `cognitive queues stopped` line already places it.
