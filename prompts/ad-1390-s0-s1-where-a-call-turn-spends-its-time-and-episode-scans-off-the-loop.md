# AD-1390 (#1966), slices S0 and S1: where a call turn spends its time, and episode scans off the event loop

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24, v2 after review round 1, v3 after review round 2, v4 after review round 3
**Revised by:** claude-architect (Claude Code, Opus 5.6), 2026-12-25, v5 after the red broad gate
**Status:** Draft v5, for review round 5 (a delta after a failed gate). First pull request of #1966: S0 and S1. S2 to S7 stay with the issue.
**Base:** main `a3c1122f561870f57226f127021a30ad37739bf7`. Every SEARCH block is meant to match exactly once on that main and also after the vision batch's blocks (they touch `perception/consumer.py`, `routers/agents.py`, two new test files and the trackers; this contract touches none of those code files). Blocks anchor on text; line numbers are a reading aid. Q-45 to Q-47 (v5) apply to the committed branch, head `d85c458591032b960166e760ce7810cfc4cc4ed9`, which holds main `3c85daf087c580a5c0369ea09e4a692641309e69`.
**Number:** AD-1390 is the number of #1966. This is a parent-backed slice of that issue. No new number is allocated and no new issue is made.
**Kind:** two slices, five commits (C0 contract, C1 S0 and its tests, C2 S1 and its tests, C3 trackers, and from v5 C4, the repair of three existing pins with this contract).
**Dependencies:** none in code. The gate and merge come after the vision batch.
**Size:** seven product files (v1 measured 276 added and 104 removed lines; v2 adds about 30 and removes 2 more; v3 adds 4 and removes 1), two new test files (28 functions, 36 nodes), one existing test file edited (v5: 3 expectations in 2 functions, 3 nodes; 6 added and 3 removed lines), two trackers. v5 changes no product file.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Commit subjects carry no `AD-` or `BF-` token.

**The Captain's standing rules (2026-12-22):**
- Never pipe long inline Python through PowerShell: save a `.py` file and run it.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded and retried.
- Defender settings and exclusions are never changed.

`PY` below is `d:/ProbOS/.venv/Scripts/python.exe`. In PowerShell run `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

---

## 1. Problem and reach

On a voice call, six measured turns had a median total of 14.4 s. Recall took 6.9 s of it, and 55.4 s of 89.8 s over turns 2 to 6. The log cannot say more: `BF-932: dm turn` (`cognitive_agent.py:7947`) gives one number for perceive and one for recall, and nothing for the stages inside recall, prompt assembly, tool setup or the model.

Part of the time is known to be the event loop standing still. Four methods of `EpisodicMemory` read the whole collection and convert every row on the loop's own thread:

| Method | Base | What it does on the loop |
|---|---|---|
| `recent_for_agent` | `:4243` | `count()`, `get()` of every row with its text, a Python filter, a sort |
| `recent` | `:4343` | `count()`, `get()` of every row with its text, a sort |
| `count_for_agent` | `:4404` | `count()`, `get()` of every row's metadata, a Python tally |
| `get_stats` | `:4425` | `count()`, `get()` of every row's metadata, a Python tally |

A Captain DM calls `count_for_agent` twice (recall `:12212`; prompt assembly through `introspective_telemetry.py:91`). The recall sampler, the proactive loop and the micro-dream call the others while the Captain waits.

**Measured by the orchestrator on a copy of the live store** (2,925 episodes, chromadb 1.5.8, Python 3.12, 3 repeats, a task that sleeps 5 ms): the full `get` takes about 0.5 s. The worst gap in the beating task is 517 ms when the read runs on the loop and 49 ms when it runs in `asyncio.to_thread`. The metadata-only read: 498 ms and 62 ms. Twenty `add` calls on the loop beside three threaded reads: no error, no lost write.

**Reach:** every call turn, and every other thing the vessel does during a scan. **What S1 does not promise:** the turn's own wait for the scan is as long as before; the rest of the vessel, and the other work of the call, keep running.

## 1a. What review round 1 changed (v2)

Round 1 (`gpt-6.1-sol`, tree `2329bdb6`) said NOT READY. The design of both slices holds: each finding is repaired where it was found.

| Finding | Decision | Changed |
|---|---|---|
| 1, P2: a failed lateness or clock reading fails the turn | Repaired: the three stage functions contain it, and the turn is no longer measured (D13) | Q-1, Q-2; T23, T25; M1, M13, M15, M30 to M33 |
| 2, P2: a turn nested inline overwrites or adds to the stages of the turn around it | Repaired: every cognitive cycle has its own scope, and the outer one is put back (D14) | Q-1, Q-2, Q-7, Q-42 (new); T24; M11, M15, M34 to M36 |
| 3, P2: T20 can pass with the repair's re-read removed | Repaired: the test waits for an event that is set after the rows were read (D15) | Q-41 |
| 4, P3: section 3 asked for conventional commit subjects (`type(scope): ...`) | Section 3 amended to plain sentences (D16) | Section 3 |
| 5: "the scheduler does not start a second full dream" is not true of `force_dream` | Section 4 corrected; the older defect is recorded apart, not repaired here (D17) | Section 4 |
| 6: readers of the changed files outside F1 | Eleven pin groups added, 80 to 90 | Section 7 |

## 1b. What review round 2 changed (v3)

Round 2 (`gpt-6.1-sol`, tree `965de739`) said NOT READY. The round 1 repairs and D13 to D17 hold. S0's code and tests are unchanged.

| Finding | Decision | Changed |
|---|---|---|
| 1, P2: two overlapping activities graduate a boot-camp member twice, because the episode count now yields | Repaired: the state is tested again right after the count (D18) | Q-43 (new), Q-41; T26, T27; M37, M38 |
| 1, second half: section 4 said that only `micro_dream` relied on a scan that never yields | A census of every call site (section 4). It found one more caller, the dream monitor, repaired in the same way (D19) | Section 4; Q-44 (new), Q-41; T28; M39 |
| 2, P3: D5 left out the cost of `own_stages()` | D5 corrected; the scope stays | D5 |
| 3: the older BF-932 clock stamps can still fail a turn, and T25 passes without the containment | Recorded, not repaired here (section 12); T25's row says what it is | Sections 5 and 12 |

## 1c. What review round 3 changed (v4)

Round 3 (`gpt-6.1-sol`, tree `564c29c9`) said NOT READY on one P3 in a test. Every runtime repair holds. No product file changes.

| Finding | Decision | Changed |
|---|---|---|
| P3: T28 needs a clock reading of 10 s or more, the default micro-dream interval | Repaired: the test passes an interval of 0 | Q-41 |
| P3, found at the round-three brake: T9 compares two prompts that hold a memory's age, which changes once an hour | Repaired: the age is pinned for both turns | Q-31 |

## 1d. What the red broad gate changed (v5)

Gate `ad1390-s01` (2026-12-25 02:49Z to 03:41Z, full, head `d85c4585`): **3 failed, 64,034 passed**. All three nodes are in `tests/test_episodic_chromadb.py`, the pins of issue 1370 on the order of calls to the episode collection:
- `test_issue1370_real_availability_empty_start_and_stop[False]` and `[True]` (lines 69 and 75);
- `test_issue1370_real_count_is_unbounded_membership_not_recall` (line 107).

**Cause.** They expect `count()` before the read of the rows. D9 dropped that call on purpose.

**Decision** (request `s01gate`, recorded on #1966, comment 8055340810). `Design: holds`: in each red node every result assertion before the call-order line passed (0 for the empty start; 1, 2, 0 and 254 for the full store); only the order that D9 removed differs. **Continue, one delta round.** The three pins are edited to the order D9 produces. `count()` stays on the test's double, so a call that comes back shows up. No file under `src/` changes.

| Rank | Option | Verdict |
|---|---|---|
| 1 | Edit the three pins to the one read | **Chosen.** |
| 2 | Bring the `count()` guard back | Rejected. It opens reviewed product code again and adds a store call to a scan, only to satisfy a pin. In the base's full form a write could now land between `count()` and `get()`, and the total could disagree with its own rows. |
| 3 | Loosen the pins to "a read happened" | Rejected. It loses "one read" and "nothing after the stop". |

**What the edited pins still guard:**

| Guard | How |
|---|---|
| Zero on an empty start is a real read, not a default | Exactly one `get` after the start |
| Nothing is read before the start or after the stop | Line 75: the list is unchanged after `stop()` |
| Unbounded membership | The double's `get` accepts only `include`, so `limit`, `where` or `ids` raises `TypeError`; 254 of 259 rows are counted |
| Not recall | The double has no `query`, and `include` must be `["metadatas"]` |
| One read per count | The lists are compared for equality |

Lost: the pin that an empty store does no `get`. No result depends on it.

**Correction.** The file was in F1 (group 71) all along. The gate was started without group 71 having been run, so criterion 4 was not met. The rule is now written out in section 7 and in criterion 4. Two statements of v4 were also wrong: that no existing test needs a change, and the claim in section 15 that no test calls one of the four scans on a memory with a mocked collection.

**Changed in v5:** the header; sections 1d (new), 2 (D9), 3, 5, 7, 8 and 10 to 16; Q-45, Q-46 and Q-47 (new). Q-1 to Q-44, Q-K1, Q-K2 and the mutation table are as in v4.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Where are S0's stages kept? | In a `ContextVar` that holds one `TurnStages` object, in `utils/step_timing.py`. The observation gets no key, no signature changes, and the Oracle can mark its tiers without knowing the turn. |
| D2 | Whose marks count? | A mark names the turn's intent id and counts only for that turn. A mark without an id (the Oracle, a shared service) counts only until the turn's recall ends. After the line is written nothing counts, also not from a background task that copied the context (a promoted run, AD-1165). |
| D3 | How is the loop's lateness read? | The BF-932 heartbeat adds, at each beat, how long after its tick it came. `loop_late_ms()` returns that total plus the overdue part of the next beat, so a stall is charged to the stage that ended with it. The total is written and read on the loop's own thread, so it needs no lock. |
| D4 | What if the sampler is off? | `loop_late_ms()` returns None and the line prints `-` for every lateness. The durations are still right. |
| D5 | What does a turn that is not a Captain DM pay (corrected in v3)? | For the scope of its cycle (`own_stages()`): one context-variable read, two sets and one context-manager object. In the lifecycle: one flag test, one more at its end, and one context-variable read for each mark it passes. It reads no lateness. The round 2 reviewer measured about 1.2 microseconds for an empty scope (mean of 50,000) and, in one real unmeasured crew cycle, 13 reads and 2 sets. |
| D6 | Where does "tool setup" end? | At the first call of the run-start hook that `_maybe_run_conversational_agentic` already passes to the tool loop. `agentic_loop.py` and `agentic_dispatch.py`, which many tests pin, stay untouched. The hook fires when the vessel records durable tool events (the live vessel does); when it does not, tool setup is counted in `model`. |
| D7 | What runs in S1's thread? | The collection read, the shard filter, the sort, the cap and the tallies: pure functions on a local reference. Building episodes, repairing a hash and the exclusion filters stay on the loop. |
| D8 | How are scans ordered? | One `asyncio.Lock`, held around the `to_thread` call. See the ranking below. |
| D9 | `count()` before each read | Dropped from the four scans. The row count of the same read is the same number, and it cannot disagree with the rows. Empty store: `[]`, `0` and `{"total": 0}`, as before. (v5) Three existing nodes of `tests/test_episodic_chromadb.py` pinned the dropped call and are repointed by Q-45 to Q-47: `test_issue1370_real_availability_empty_start_and_stop[False]` and `[True]`, and `test_issue1370_real_count_is_unbounded_membership_not_recall` (section 1d). |
| D10 | `stop()` during a scan | `stop()` drops `_collection` first (its first statement today), then waits for the lock before it shuts the client. A scan that is running ends normally and returns its rows. A scan that waits for the lock finds no collection and returns the empty result. So `stop()` waits for at most one scan, and nothing uses the store after it is shut. |
| D11 | A hash repair in `recent_for_agent` | The repair writes the row's whole metadata back. On the base nothing could run between the read and that write; now something can, and the write would put an older value over a newer one. So a mismatch re-reads that one row on the loop and repairs from it. A row with a good hash costs what it did. |
| D12 | Two overlapping micro-dreams | `micro_dream` reads twice and moves its cursor after. On the base the two reads never gave up the loop. Now a second dream could replay the same new episodes. One guarded slice drops what the other dream replayed meanwhile (section 4). |
| D13 | What does a failed clock or lateness reading do (v2)? | It ends the measurement of that turn and nothing else. `begin_stages`, `mark_stage` and `write_stages` each catch `Exception`: the turn is not measured or is marked done, so no later mark reads anything, and one DEBUG note goes to the logger of `step_timing`. No partial line is written. `asyncio.CancelledError` is no `Exception` and passes. |
| D14 | What does a turn that runs inside another turn see (v2)? | Its own scope. `_run_cycle_bound_lifecycle`, which already binds and unbinds the cycle's id, runs the lifecycle inside `own_stages()`: it starts with no measurement, and the outer turn's is back at its end, also after a raise or a cancellation. |
| D15 | When may T20 change the row (v2)? | After `_Watched.has_rows`, which the worker sets when `get()` has returned. `started` still says only that the read began. |
| D16 | Commit subjects (v2) | Amendment of section 3: plain sentences, as in this repository's history, with no `type(scope):` in front and no `AD-` or `BF-` token. |
| D17 | Two full dreams at once (v2) | Not repaired here. `force_dream` is as on the base, and this slice's step is right when two dreams overlap (section 4). The defect goes as one comment on #1820, the consolidated follow-up that already holds the `force_dream` item bf-989 R6. |
| D18 | Two activities, or a timeout, while `check_graduation` counts episodes (v3) | `check_graduation` tests `state.graduated` again right after the count and returns True. From there to the end of the graduation nothing yields. |
| D19 | A forced dream that starts while the dream monitor's tick is in its micro-dream (v3) | The monitor reads `_is_dreaming` again before it starts the idle full dream. The same loop already does so for its procedure scan (`dreaming.py:3451`). |

**D18 ranked:**

| Rank | Option | Verdict |
|---|---|---|
| 1 | Test the state again right after the await, in `check_graduation` | **Chosen.** Two lines, at the one place that yields. All later criteria, the change of state and the event then run in one step of the loop (`_graduate_agent` awaits nothing). One graduation, two reads. The second caller always gets True, which is what the method promises for a graduated agent. `_active` and the "all graduated" step run once. |
| 2 | Return at once at the top of `_graduate_agent` (the reviewer's) | Also two lines, one graduation and two reads. But the second caller first tests the other criteria again: if its count failed or the trust score moved, it returns False for an agent that has graduated. A timeout during the count has the same gap. |
| 3 | Both | With rank 1 in place the second guard cannot be reached, so no test could tell whether it is there. |
| 4 | A lock or an in-flight set per agent | Saves the second read. It adds state that must be freed after an error and a cancellation, and the timeout, which takes no lock, would still need rank 1. |

**D19 ranked:**

| Rank | Option | Verdict |
|---|---|---|
| 1 | Read the flag again in the condition of the idle dream | **Chosen.** One line. Nothing yields between it and the line that sets the flag. |
| 2 | A guard in `force_dream` | It does not help here: the forced dream is the one that starts first. What `/dream now` should answer while a dream runs is the question of #1820 (D17). |
| 3 | Record it only | On the base an idle tick with nothing new to replay reads the store without yielding, so S1 opens this window on every such tick. It belongs to S1. |

**D13 ranked:**

| Rank | Option | Verdict |
|---|---|---|
| 1 | `try` in the three functions that the turn calls | **Chosen.** Covers creation, laps and rendering in about 10 lines, and each place can end the measurement properly. |
| 2 | One decorator or context manager around the three | Same effect. It hides the return value of `write_stages` and still has to reach the turn to mark it done. |
| 3 | `try` in `TurnStages` around the two readings | Leaves creation and rendering outside, and a stage without a reading would be printed as a number. |
| 4 | `try` in `loop_late_ms` | Turns a failure into "the sampler is off", which is false, and leaves the clock outside. |
| 5 | Record it as a limit: `loop_late_ms` is plain arithmetic and does not raise today | Rejected. The module promises that a measurement never fails a reply, and the last reading comes after the model has answered. |

**D14 ranked:**

| Rank | Option | Verdict |
|---|---|---|
| 1 | One scope per cycle, at the one place where production starts a lifecycle for an intent | **Chosen.** Covers both failures and a turn that raises. One helper and one `with`. |
| 2 | Only put the outer value back, in `write_stages` | Leaves the crew turn that adds Oracle stages to its host, and a turn that raises leaves its object behind. |
| 3 | Record it as a limit | Defensible: no production path nests a lifecycle inline today (below). Rejected because the cost is small and the AD-1360 docstring of that method already allows for "an inline cycle of another agent". |

**Who can nest a lifecycle inline in a Captain DM (read for D14).** `IntentBus.send` awaits a local handler in the caller's own task (`intent.py:1194`, `:1229`; on Python 3.12 `wait_for` makes no task).
- The one `send` inside a turn is the compound replay (`cognitive_agent.py:2305`). It runs after recall, and its target answers in `_handle_compound_step_replay` (`:8573`, `:2341`) without a lifecycle.
- The tool loop's intents go out by `broadcast` (`agentic_dispatch.py:1659`, `:1661`, `tools/adapters.py:87`), which makes a task for each handler (`intent.py:1455`). A task holds a copy of the context, so it could mark the host's turn during recall but not replace it; tools run after recall.
- `self.handle_intent(dm)` (`cognitive_agent.py:2494`) runs for a work item, outside any lifecycle.
- The senders that set `hxi_profile` (`routers/agents.py`, `routers/chat.py`, `routers/thread_fanout.py`, `perception/observer.py`) start turns; none runs inside one.

**D8 ranked:**

| Rank | Option | Verdict |
|---|---|---|
| 1 | One `asyncio.Lock` around the `to_thread` await, for the four scans and for `stop()`, not for `store()` or eviction | **Chosen.** One scan at a time, as today. |
| 2 | The same lock released from the thread's done callback (`run_in_executor` and `asyncio.shield`), so it is held to the thread's true end also after a cancellation | Heavier. It buys only that a cancelled scan's thread never overlaps the next read, and two reads do not harm each other. |
| 3 | The lock also orders `store()` and `evict_by_ids` behind scans | Not needed: one read sees a row or does not, as if it ran just before or after the write; the contention probe lost nothing. It would make each write wait for a queue of scans. |
| 4 | No lock | Up to 32 threads convert rows at once and compete for the interpreter lock. |

**Heavier designs rejected:** a private executor (nothing else saturates the default one); a cached count per agent (needs upkeep at every writer; S2's question); paged reads (the read already gives up the interpreter lock).

**S0 designs rejected:** stamps in the observation (the model-facing dict must not change); one log line per stage (up to 20 lines a turn); a histogram store (S0 needs a reading, not a service).

## 3. Operation order and commits

1. **C0:** this file only. Subject: `Build prompt for faster call turns: stage timing and episode scans off the loop (#1966)`
2. **C1 (S0):** Q-1 to Q-31 and Q-42. Run `tests/test_ad1390_call_turn_stages.py` with only Q-31 applied first (red-before: **14 failed, 4 passed**), then with Q-1 to Q-30 and Q-42. Subject: `Log where a Captain DM turn spends its time (#1966)`
3. **C2 (S1):** Q-32 to Q-41, Q-43 and Q-44. Run `tests/test_ad1390_episode_scans_off_loop.py` with only Q-41 applied on the C1 tree first (red-before: **13 failed, 5 passed**), then with Q-32 to Q-40, Q-43 and Q-44. Subject: `Read whole episode collections off the event loop (#1966)`
4. **C3:** Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `Trackers: faster call turns, stage timing and scans off the loop (#1966)`
5. **C4 (v5):** Q-45, Q-46 and Q-47, and this contract. One more commit on the committed branch (head `d85c4585`); C0 to C3 are not rewritten. Paths, exactly two: `tests/test_episodic_chromadb.py` and `prompts/ad-1390-s0-s1-where-a-call-turn-spends-its-time-and-episode-scans-off-the-loop.md`. No file under `src/`, no tracker, no ledger file. Subject: `Expect one read and no count in the pins of the episode count (#1966)`

**Order for C4:** apply the three blocks; run the windows for C4 (section 7); the delta review on the staged tree; commit; merge main; every group of F0 and F1; the gate.

Each commit body ends with `Refs #1966.` and the Co-authored-by trailer. `git diff --check` before each commit. Stop on any unexpected file with more than 200 deletions. Stage files by name, never `git add -A`.

**The Builder may not:** change any file not named above, change an existing test beyond the three expectations of Q-45 to Q-47, touch `ui/`, `agentic_loop.py` or `agentic_dispatch.py`, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than the two above; a mutant whose red count differs from its cell; a focused test that is red after C1, C2 or C4 (on the C2 and C3 trees the three nodes of section 1d are red, as expected); an existing test, other than those three nodes, that would need a change; "Access is denied (os error 5)".

## 4. Captain boundary and consumers

No Captain condition is met: no setting, default, prompt text, permission, stored format or retention changes, and no control is weakened. BF-984's recall verdict and AD-1293's exclusion run where they ran. The Captain sees no difference in what an agent answers. Licence posture: no dependency is added.

**The census (v3, D18 and D19): every call site of the four methods.** On the base each call was an `await` that never yielded. Now other tasks run during it, so a caller that reads shared state before the call and acts on it after the call is exposed. There are 35 call sites in `src/probos` and none in `scripts`. Three callers relied on the old behaviour: `micro_dream` (handled in v1), the boot camp and the dream monitor (both new in v3). v2 named only the first, which was wrong.

| Call site | Read before the await | Done after it | Can another call interleave now? | Verdict |
|---|---|---|---|---|
| `cognitive_agent.py:12212`, `:12332` (recall) | this turn's intent and recall parameters | a strategy is picked; this turn's `observation` is filled | yes, another turn of the agent | Harmless: local to the turn, which also yields at its model call |
| `cognitive_agent.py:13364` (own dreams) | the config switch, the model client | a local list, then a model call | yes | Harmless: local |
| `introspective_telemetry.py:91` (prompt assembly) | `is_available`, the subject's id | `is_available` is read again; the snapshot is rendered and put in the agent's working memory | yes | Harmless: tested again; the last snapshot wins, as between any two turns |
| `sif.py:426` (`_refresh_anchor_cache`) | nothing | writes the cache, then the set of threads | no, only `_check_loop` (`:161`) calls it | Harmless. Its scan for `"__all__"` still matches no episode (recorded on #1966, not in this slice) |
| `proactive.py:2070`, `:2195` (`_gather_context`) | the agent's id and tier | this think's context | yes, a Captain DM: that is the point | Harmless: local; duty and cooldown are read after it (`:1425-1440`), and the method awaits the Ward Room anyway |
| `proactive.py:2907` (self-monitoring) | recent posts; the cooldown, already changed (`:2877-2883`) | one dict | yes | Harmless: the change is complete before the await |
| `orientation.py:146`, from `proactive.py:2014` and `startup/finalize.py:4450` | the agent's age | one text | yes | Harmless: the age is at most one scan old |
| **`boot_camp.py:216`** (`check_graduation`) | **`state.graduated`** | **graduates the agent and emits the event** | **yes: a post beside a DM (`proactive.py:4365`, `:5223`), and a timeout enforced by any reader** | **Repaired: D18, Q-43, T26, T27** |
| `dreaming.py:274`, `:281` (`micro_dream`) | the consolidation cursor | replays and moves the cursor | yes: the monitor, a forced dream, the Surgeon | Repaired since v1: D12, Q-40, T21 |
| **`dreaming.py:3425`** (`_monitor_loop`, around `micro_dream`) | **`_is_dreaming` (`:3417`)** | **starts the idle full dream (`:3467-3483`) without reading the flag again** | **yes: `force_dream`** | **Repaired: D19, Q-44, T28** |
| `dreaming.py:421` (shutdown) | nothing | one trust pass | only with a dream that outlived the stop, as on the base | Harmless |
| `dreaming.py:508`, `:1526` (full dream) | its own report | its own passes | two full dreams, as on the base (below) | No new step; #1820 |
| `behavioral_metrics.py:629` | a local map of owners | a local sum | yes | Harmless: it yields once per agent already (`sleep(0)`). Its comment on synchronous scans becomes out of date; left alone |
| `guided_reminiscence.py:179` | the recall function | a session record, added after its model calls | yes | Harmless: as on the base |
| `qualification_tests.py:500`, `:529` | the agent's memory id | one result | yes | Harmless: local |
| `after_action.py:433` | no report at the path | the path is tested again right before the write (`:364`) | yes | Harmless: guarded |
| `stand_down.py:492` | the billet, claimed before any await (`:409-412`) | the path is tested again under the write lock (`:315-316`) | yes, four turns at a time | Harmless: guarded |
| `acm.py:578` | this profile's trust and rank | the same dict | yes | Harmless: local |
| `routers/agents.py:3979`, `routers/memory_graph.py:198`, `:205`, `tools/recall_artifact_tool.py:358` | the request's ids | one answer | yes | Harmless: request-local |
| `agents/introspect.py:215` | that no execution is recorded | answers from the newest episode | yes, a request that ends meanwhile | Harmless: right for the moment it was asked |
| `agents/introspect.py:678`, `commands_memory.py:34`, `commands_status.py:25` | nothing, or a status dict | one answer | yes | Harmless: local |
| `session.py:72` | the session's fields | adds to the session's history | no, one console loop awaits each command (`shell.py:240`, `:254`) | Harmless |
| `startup/crew_start.py:46`, from `startup/dreaming.py:269` and `startup/finalize.py:1323` | the lifecycle state | one bool; startup acts on it once | no, one startup path | Harmless |
| `captains_log.py:150`, `anchor_quality.py:124`, `representative_queries.py:85` | nothing | one text, profile or map | no production caller reaches these scans | Harmless |

`stop()` (`startup/shutdown.py:1438`) comes after dream consolidation, as before, and waits for at most one scan.

- **Order of two scans:** first come, first served, one at a time, as on the base. Two results of one caller can now differ by a write that came between them. The base had that between any two calls that yielded elsewhere.
- **The boot camp and the timeout (v3).** On the base the count and the graduation ran in one step of the loop, so a member either graduated or timed out. With S1 another reader can enforce the timeout while the count runs. Without Q-43 the count's end would then graduate the member a second time, move `graduated_at` and emit a graduation after the timeout event.
- **Two full dreams at once (corrected in v2 and v3).** v1 said the scheduler never starts a second one. On the base that holds for an idle tick of `_monitor_loop` that has nothing to replay: it reads the flag (`dreaming.py:3417`) and starts the dream (`:3474`) with nothing in between that yields. A tick that did replay, or whose procedure scan had work, could already yield there. S1 makes every micro-dream yield; Q-44 makes the monitor right in all three cases. `force_dream` (`:3379`) sets the flag without reading it: the Counselor asks first (`counselor.py:2756`), `/dream now` does not (`commands_memory.py:93`), and the Surgeon calls the engine directly and sets no flag (`surgeon.py:82`). All of this is as on the base and stays so. What S1 owes is that its own step is right then: each full dream starts with `micro_dream`, so Q-40 lets one of them replay the new episodes and the other none. The round 1 probe saw `[6, 0]` for two overlapping dreams and 0 for the next.
- **An episode stored between `micro_dream`'s two reads:** the newest rows then hold that episode, and the oldest new one can miss its replay while the later one is replayed again at the next dream. This is one Hebbian step for the episodes stored in that window. Accepted; a joint read would need a new public method.
- **A timeout or a cancellation of the waiting task:** the lock is freed at once, the thread finishes its read and its result is dropped. It holds its own reference to the collection. If `stop()` runs in that moment, Chroma's client is reference counted and the thread's call holds the bindings; a thread that has not yet reached them raises, and nobody reads that error.
- **Erasure:** a scan that read an episode just before it was erased can return it once, as a caller that held a recalled list on the base could.

## 5. Tests

Two new files. No existing test is edited except the three D9 pins in `tests/test_episodic_chromadb.py` (v5, Q-45 to Q-47; the end of this section). S1's file uses the real `EpisodicMemory` over a real `PersistentClient` in `tmp_path`. A thin wrapper of the collection notes the thread of each whole-collection read and can hold a read on a `threading.Event`. No assertion compares a measured time with a threshold.

`tests/test_ad1390_call_turn_stages.py` (C1), 14 functions, 18 nodes: on the base **14 failed, 4 passed**.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_captain_dm_writes_one_line_with_its_stages_in_order` | 1 | red 1 | A full turn writes one line with 18 named stages in order; the stages add up to the total; `-` with no sampler; the log redactor leaves it unchanged. |
| T2 | `test_the_stages_leave_no_gap_and_a_repeated_name_adds_up` | 1 | red 1 | The exact line for scripted clock and lateness values. |
| T3 | `test_only_the_turns_own_marks_count` | 1 | red 1 | Another turn's marks, a service's marks after recall and marks after the end are not counted; a copied context writes no second line. |
| T4 | `test_the_loops_lateness_counts_a_late_beat_once` | 1 | red 1 | The overdue part counts before the beat, the same amount after it, and None when no sampler runs. |
| T5 | `test_the_line_carries_the_lateness_of_each_stage` | 1 | red 1 | The lifecycle hands the sampler's reading to every stage. |
| T6 | `test_a_dm_from_another_sender_writes_no_stage_line` | 2 | green | Control. |
| T7 | `test_a_failing_log_handler_does_not_fail_the_turn` | 1 | red 1 | The reply goes out when both the line and its DEBUG note fail. |
| T8 | `test_tool_setup_ends_at_the_first_run_start` | 1 | red 1 | A second pass of the tool loop is not setup. |
| T9 | `test_the_measured_turn_shows_the_model_the_same_text` | 1 | green | With the stage functions replaced by no-ops the prompts' sha256 and the observation's keys are the same. |
| T10 | `test_the_measured_turn_adds_no_observation_key` | 1 | green | The keys equal those of an unmeasured sender's turn. |
| T11 | `test_a_turn_whose_lookup_is_the_graph_only_names_that_tier` | 1 | red 1 | Tiers that did not run are not in the line. |
| T23 | `test_a_failing_lateness_reading_does_not_fail_the_turn` | 3 | red 3 | D13 on the real lifecycle: the reading fails at the start, at the last mark (the model has answered) and at the final write. The reply goes out, nothing is read after the failure, and the only `AD-1390:` record is one DEBUG note. |
| T24 | `test_a_turn_inside_a_turns_recall_leaves_its_stages_alone` | 2 | red 2 | D14 on the real lifecycle: another agent's Captain turn or crew turn, with an Oracle, runs inline in the recall of the outer turn. The outer line has the same stages as the turn alone. |
| T25 | `test_a_cancellation_passes_through_the_stage_functions` | 1 | red 1 | `CancelledError` leaves each of the three functions. An invariant only: it is no evidence of D13's containment, for it also passes with the three `try` blocks removed (round 2, executed). T23 is that evidence. |

`tests/test_ad1390_episode_scans_off_loop.py` (C2), 14 functions, 18 nodes: on the C1 tree **13 failed, 5 passed**.

| Id | Test function | Nodes | On the C1 tree | Claim |
|---|---|---|---|---|
| T12 | `test_each_scan_returns_what_the_base_returned` | 2 | green | Against a transcription of the base: ties, an empty store, one and several agents, an unknown one and None, four caps, with and without self-contradicted episodes; the statistics as literals. |
| T13 | `test_a_scan_reads_the_collection_once_and_off_the_loop_thread` | 4 | red 4 | One node per method. |
| T14 | `test_the_loop_keeps_beating_while_a_scan_is_held` | 1 | red 1 | Fifty turns of the loop pass while the read is held. |
| T15 | `test_one_scan_runs_at_a_time` | 1 | red 1 | Four scans together: never two reads. |
| T16 | `test_scans_beside_stores_lose_no_write` | 1 | green | Twelve stores during repeated scans: all stored, no error. |
| T17 | `test_stop_waits_for_the_running_scan_and_the_queued_one_returns_empty` | 1 | red 1 | D10. |
| T18 | `test_a_cancelled_scan_frees_the_lock` | 1 | red 1 | The next scan runs and is right. |
| T19 | `test_a_dm_turn_reads_no_whole_collection_on_the_loop_thread` | 1 | red 1 | The seam: a full DM turn of a real agent over a real store. |
| T20 | `test_a_hash_repair_keeps_a_change_made_during_the_scan` | 1 | red 1 | D11. |
| T21 | `test_two_overlapping_micro_dreams_replay_each_episode_once` | 1 | green | D12. |
| T22 | `test_a_memory_built_without_init_can_scan` | 1 | green | Several test modules build the class with `__new__`. |
| T26 | `test_two_overlapping_checks_graduate_an_agent_once` | 1 | red 1 | D18 on the real coordinator, trust network and store: both checks read the store, both return True, one graduation event. |
| T27 | `test_a_timeout_during_the_count_is_the_only_end_of_the_camp` | 1 | red 1 | D18: the timeout event stands alone, `graduated_at` keeps its value, and the check returns True. |
| T28 | `test_an_idle_dream_does_not_start_beside_a_forced_one` | 1 | red 1 | D19 on the real scheduler: the monitor's tick, held in its micro-dream, starts no full dream beside the forced one. |

How the red counts follow from the code: T2, T3, T8 import names the base lacks; T4 reads `loop_stall.loop_late_ms`; T1, T5, T11 unpack exactly one stage line and the base writes none; T7 expects one failed INFO call and the base makes none; T23's and T24's premise is the stage line of an undisturbed turn, which the base does not write; T25 imports names the base lacks. In the second file, the wrapper raises at once when a held read runs on the loop's thread, so T14, T15, T17, T18 and T20 end red at once instead of hanging (T20 also stops waiting when the scan has ended); T13 and T19 compare thread ids.

**Red for T26 to T28 on the two trees (v3).** On the C1 tree the held read raises on the loop's thread. `check_graduation` catches it and counts 0 episodes, so T26 gets `[False, False]` and T27 gets False. The monitor catches it too, and the same tick starts its full dream before the test has forced one, so T28 ends at its premise. These reds show the scan on the loop, not the repaired defects. On v2's candidate (the scans moved, Q-43 and Q-44 absent) the same three are red for the defects themselves: two graduation events, a graduation after the timeout, two full dreams; the other 15 nodes pass. M37 and M39 reproduce that.

**What T15 and T17 can and cannot show.** They check that something does not happen (a second read, a stop that has finished) for twenty turns of 10 ms. The product cannot fail them by chance. On a very loaded host a mutant (M20, M22) could stay green in that time; its row would then differ from its cell, which is a hard stop and not a silent pass. T20's M28 no longer depends on time.

**The existing file edited in v5:** `tests/test_episodic_chromadb.py`, 21 functions, 22 nodes. No test is added, removed or renamed. The results expected from it (section 1d has the guard table):

| Test file | `episodic.py` | Result | Status |
|---|---|---|---|
| as on main | main's | 22 passed | run by the orchestrator |
| as on main | the candidate's | 3 failed, 19 passed | run by the orchestrator |
| with Q-45 to Q-47 | the candidate's | **22 passed** | to run |
| with Q-45 to Q-47 (control 1) | main's | **3 failed, 19 passed** | to run in the review |
| with Q-45 and Q-47, without Q-46 (control 2) | the candidate's | **2 failed, 20 passed**, both at the last assertion of the first function | to run in the review |

Control 2 is there because lines 69 and 75 are in one test function: where line 69 is red, line 75 is never reached. So neither the gate nor control 1 says anything about Q-46.

## 6. Mutation table

Each Old text is on one line and occurs exactly once in its file after the commit.

### S0, on the C1 tree

One command for every row: `PY -m pytest tests/test_ad1390_call_turn_stages.py -q -n 0`.

**In `src/probos/utils/step_timing.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 a finished turn still counts | `turn.done = True  # nothing counts after this` | `turn.done = False  # nothing counts after this` | T3: 1 |
| M2 any turn's marks count | `elif turn_id != turn.turn_id:` | `elif False:` | T3: 1 |
| M3 a service's marks always count | `if not turn.recalling:` | `if False:` | T3: 1 |
| M4 recall never ends | `turn.recalling = False` | `turn.recalling = True` | T3: 1 |
| M5 the lateness is counted from the start each time | `self._at, self._late_at = now, late` | `self._at = now` | T2, T5: 2 |
| M6 a repeated stage keeps its last part only | `spent[0] += ms_between(self._at, now)` | `spent[0] = ms_between(self._at, now)` | T2: 1 |
| M7 a failing handler fails the turn | `_note_dropped(logger, "BF-930: a timing line failed and was dropped: %s", message)` | `raise` | T7: 1 |
| M30 a failure at the start fails the turn | `_note_dropped(_logger, "AD-1390: a turn's stages could not begin; the turn is not measured")` | `raise` | T23 begin: 1 |
| M31 a failure at a mark fails the turn | `_note_dropped(_logger, "AD-1390: the stage %s failed; the turn is no longer measured", name)` | `raise` | T23 lap: 1 |
| M32 the turn is measured on after a failure | `turn.done = True  # its later marks read nothing` | `turn.done = False  # its later marks read nothing` | T23 lap: 1 |
| M33 a failure at the end fails the turn | `_note_dropped(_logger, "AD-1390: the stages of a turn failed and were not written")` | `raise` | T23 write: 1 |
| M34 a cycle starts with the outer turn's stages | `_TURN.set(None)` | `pass` | T24 crew: 1 |
| M35 the outer turn's stages do not come back | `_TURN.set(outer)` | `pass` | T24 2: 2 |

**In `src/probos/utils/loop_stall.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M8 a beat adds nothing | `self._late_s += max(0.0, now - self._last_beat - self._tick_s)` | `self._late_s += 0.0` | T4: 1 |
| M9 the overdue part is left out | `overdue_s = max(0.0, self._clock() - self._last_beat - self._tick_s)` | `overdue_s = 0.0` | T4: 1 |
| M10 a stopped sampler still answers | `if _beating is self:` | `if False:` | T4: 1 |

**In `src/probos/cognitive/cognitive_agent.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M11 every DM is measured | `_captain_dm = intent.intent == "direct_message" and intent.params.get("from") == "hxi_profile"` | `_captain_dm = intent.intent == "direct_message"` | T6 2, T24 crew: 3 |
| M12 the observation gets a key | `begin_stages(intent.id, loop_late_ms)` | `begin_stages(intent.id, loop_late_ms); observation["_ad1390"] = 1` | T10: 1 |
| M13 the sampler is not read | `begin_stages(intent.id, loop_late_ms)` | `begin_stages(intent.id, lambda: None)` | T5, T23 3: 4 |
| M14 one stage is missing | `mark_stage("count", intent.id)` | `pass` | T1, T11: 2 |
| M15 no line | `write_stages(logger, intent.id, self.id)` | `pass` | T1, T5, T7, T11, T23 3, T24 2: 9 |
| M16 each pass ends tool setup | `if _current_run["run_id"] is None:` | `if True:` | T8: 1 |
| M36 a cycle has no scope of its own | `with own_stages():` | `if True:` | T24 2: 2 |

**In `src/probos/cognitive/oracle_service.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M17 the graph tier is not marked | `mark_stage("oracle_graph")` | `pass` | T1, T11: 2 |
| M18 the expansion is not marked | `mark_stage("oracle_expand")` | `pass` | T1, T11: 2 |
| N1 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/utils/loop_stall.py`, control:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| N2 control | `_JOIN_TIMEOUT_S = 1.0` | `_JOIN_TIMEOUT_S = 1.0  # control` | 0 |

### S1, on the C2 tree

One command for every row: `PY -m pytest tests/test_ad1390_episode_scans_off_loop.py -q -n 0`.

**In `src/probos/cognitive/episodic.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M19 the scan runs on the loop | `return await asyncio.to_thread(read, collection, *args)` | `return read(collection, *args)` | T13 4, T14, T15, T17, T18, T19, T20, T26, T27, T28: 13 |
| M20 no lock around a scan | `async with self._get_scan_lock():  # AD-1390: one whole-collection read at a time` | `if True:` | T15, T17: 2 |
| M21 a waiting scan ignores the stop | `if not collection:  # AD-1390: stopped while this scan waited` | `if False:` | T17: 1 |
| M22 stop does not wait | `async with self._get_scan_lock():  # AD-1390: after the scan that is running` | `if True:` | T17: 1 |
| M23 every agent's episodes | `if _in_shard(row[1], agent_id)` | `if True` | T12 populated, T14, T17: 3 |
| M24 the count is of all episodes | `if _in_shard(metadata, agent_id))` | `if True)` | T12 populated, T16, T18, T22: 4 |
| M25 oldest first | `reverse=True)[:k]` | `reverse=False)[:k]` | T12 populated: 1 |
| M26 no cap | `reverse=True)[:k]` | `reverse=True)` | T12 populated: 1 |
| M27 the total counts outcomes | `"total": len(result["ids"]),` | `"total": outcome_total,` | T12 populated, T16: 2 |
| M28 the repair writes the older row | `metadata, document = now["metadatas"][0], now["documents"][0]` | `document = now["documents"][0]` | T20: 1 |
| N3 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/cognitive/dreaming.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M29 the second dream replays again | `if self._last_consolidated_count + new_count != current_count:` | `if False:` | T21: 1 |
| M39 the monitor does not read the flag again | `not self._is_dreaming  # AD-1390 (#1966): a forced dream can start during the micro-dream` | `True  # AD-1390 (#1966): a forced dream can start during the micro-dream` | T28: 1 |
| N4 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/boot_camp.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M37 the state is not tested again | `if state.graduated:  # AD-1390 (#1966): by another activity or the timeout, during the count` | `if False:  # AD-1390 (#1966): by another activity or the timeout, during the count` | T26, T27: 2 |
| M38 the second caller is told no | `return True  # nothing is graduated or emitted twice` | `return False  # nothing is graduated or emitted twice` | T26, T27: 2 |
| N5 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

M20's old text removed leaves `if True:` with the same indented body, which is valid; the same holds for M22 and M36.

Why the v2 cells read as they do: T23 counts the readings of an undisturbed turn first, so M14's missing stage does not touch it, while M13 (no reading at all) and M15 (no line, its premise) turn all three nodes red. T24 compares the outer line with the line of the same turn alone, so M14, M17 and M18 leave it green. M34 leaves T24's Captain node green because `begin_stages` replaces the outer object and the scope still puts it back.

Why the v3 cells read as they do: M20 leaves T26 green, because two reads at once still end in one graduation. M21 to M29 leave T26 to T28 green: these tests call neither `recent_for_agent` nor `recent`, T26 and T27 hold only their own agent's episodes, and T28's store is empty. S0's cells do not change.

## 7. Focused commands

**Before any gate (v5): every group of F0 and every group of F1 has run and is green on the tree that goes to the gate.** The order advice below says which groups come first, not which ones may be left out. The gate of 2026-12-25 found group 71 red because group 71 had not been run.

**Windows for C4, before the review (v5):** `PY -m pytest tests/test_episodic_chromadb.py -q -n 0` (22 passed), the two AD-1390 files (36 passed), group 71 of F1, and F2. The mutation campaigns are not repeated: no product file and no AD-1390 test file changes.

**F0, on the staged C1 tree** (`PY -m pytest <files> -q -n 0`), three groups:
- `tests/test_ad1390_call_turn_stages.py tests/test_bf932_reply_path_timing.py tests/test_bf932_d2_loop_stall_sampler.py tests/test_bf930_voice_path_timing.py tests/test_ad1357_context_manifest.py`
- `tests/test_cognitive_agent.py tests/test_ad1165_turn_promotion.py tests/test_ad686_oracle_semantic_tier.py tests/test_ad1248_slice_a_crossing.py tests/test_ad1360_s1_cycle_trace.py`
- `tests/test_ad1393_s1a_cycle_causes.py tests/test_ad1393_s1b_cycle_posts.py tests/test_ad1360_s2a_producers.py tests/test_ad1360_s2b_entry_chains.py tests/test_bf239_ward_room_engagement_tracking.py` (v2: they run or replace the lifecycle inside `_run_cycle_bound_lifecycle`)

**F1, on the staged C2 tree.** First `PY -m pytest tests/test_ad1390_call_turn_stages.py tests/test_ad1390_episode_scans_off_loop.py -q -n 0` (36 passed), then the groups below, one line at a time. A name `x` stands for `tests/test_x.py`. The list is the union of six greps (section 14): every test that names a changed source file, tests of the four methods, tests that build an `EpisodicMemory`, tests of the DM turn, of the Oracle and of dreams.

Groups 8, 13, 16, 19 to 23, 47, 48, 64 to 67 and, from v2, 80 to 90 hold the source, AST and census pins; run them first. Groups 80 to 90 are the tests that scan the whole package, or the whole test tree, by file pattern and were not in v1's groups, and the two that set `_last_consolidated_count`.

v3 adds groups 91 to 96; F0 and groups 01 to 90 are unchanged. Group 91 with `ad1270_boot_camp_lifecycle` (10, the one AST reader of `boot_camp.py`), `ad638_boot_camp` (38) and `bf992_boot_camp_episode_owner` (68) is the boot-camp family; run 10, 38, 68 and 91 first among them. Groups 92 to 94 hold the DM path that reports to it, the other tests that name it, and the dream scheduler; 94 to 96 the tests of census callers that no group had.

```text
01: acm ad1019c_consensus ad1034_cognitive_spine ad1035_dreaming_organ ad1037_affect_capture
02: ad1038_remember_know_render ad1065_conversational_agentic ad1070_capability_suppression ad1070a_artifact_suppression ad1119_referent_gate
03: ad1120_ground_before_collaborate ad1138_records_semantic_index ad1139_oracle_query_tool ad1140_publish_finding ad1141_crew_loop_sigma
04: ad1152_agentic_correlation ad1156_plan_execute_mode ad1156_plan_mode_containment ad1156_plan_mode_learning ad1156_plan_mode_reply_tags
05: ad1156_plan_mode_scope ad1156_plan_mode_side_effects ad1160_canvas_actions ad1164_continue_or_ask ad1165_turn_promotion
06: ad1167_conversational_compaction ad1180_agentic_disposition ad1194_unified_capability_triage ad1195_durable_event_seam ad1195_eventlog_pair_freeze
07: ad1204_approval_resumes_the_turn ad1205_fault_paths ad1208_cost_bounded_turns ad1224_durable_tool_start ad1226_recall_artifact
08: ad1227_recent_outputs ad1245_verdict_assessment ad1246_long_run_promotion ad1248_slice_a_crossing ad1248_slice_a_gaps
09: ad1256_store_registry ad1257_defect_follows_failure ad1258_self_knowledge ad1259_one_source_of_truth ad1260_wellness_domain
10: ad1263_shapley_players_not_ballots ad1270_boot_camp_lifecycle ad1270_boot_camp_orientation ad1270_boot_camp_repair_a1 ad1270_boot_camp_trust
11: ad1270_dormant_classes ad1270a_startup_receipts ad1270b_architecture_fitness ad1270b_seam_contracts ad1270e1_config_facade
12: ad1270e2_config_models ad1273_agent_rehydration ad1275_sink_side_composition ad1293_turn_record_reaches_episode ad1294_read_provenance_rendering
13: ad1295_tool_success_ledger ad1302_s1_claim_currency ad1322_economic_judgment_integration ad1323_continue_extension_seam ad1324_srp_layout
14: ad1324_tier_choice_e2e ad1326_config ad1326_dreaming_challenger ad1326_startup_wiring ad1327_verifier_independence
15: ad1332_s2_turn_net_diff ad1340_s1_erasure ad1340_s1_eviction ad1340_s1_restore_reset ad1340_s2a_lookup_route
16: ad1340_s2b_eviction_locking ad1340_s2b_restore ad1340_s2b_restore_route ad1341_s1_archive_store ad1341_s1_promotion
17: ad1341_s1_reset_and_erase ad1341_s2_inherited_label ad1341_s3_review_cli ad1341_s4_lessons ad1341_s4_stand_down
18: ad1341_s5_after_action_format ad1341_s5_continuous_promotion ad1341_s6_nature_description ad1341_s6_records_snapshot ad1343_agent_stop
19: ad1343_seam_registry ad1343_stop_crossing ad1343_stop_seam_inventory ad1346_admission_effect_census ad1346_admission_egress_census
20: ad1346_admission_file_write_census ad1346_admission_service ad1346_admission_shadow_seams ad1346_admission_store_census ad1346_admission_store_family_census
21: ad1346_admission_store_writes ad1346_admission_ticket_issue ad1346_admission_ticket_sinks ad1346_admission_tickets ad1357_context_manifest
22: ad1358_s1_head_to_head ad1358_s2_a2_repairs ad1358_s2_lookup_claim ad1360_s1_cycle_trace ad1360_s2a_producers
23: ad1360_s2b_direct_producer_guard ad1360_s2b_entry_chains ad1374_s1_session_notice ad1374_s2b_session_trace ad1375_s1a_conclusions_and_census
24: ad1375_s1b_recall_and_practice ad1378_s0_route_provenance ad1378_s0_turn_provenance ad1378_s1_boundaries ad1378_s2_boundaries
25: ad1393_s1a_cycle_causes ad1393_s1b_cycle_posts ad1426_s2_episode_contradictions ad1426_s4_corroboration_tool ad1427_s2a_divergence_conflicts
26: ad1427_s2b1_settle_and_retraction_rule ad1427_s2b2_hold_and_list_actions ad1427_s2b3_episode_citations ad1428_s2_credit_census ad1428_s3_independent_convergence
27: ad1428_s4_hidden_profile_probe ad1433_eventtype_declarations ad428b_skill_advanced ad456d_audit_log_persistence ad462f_memory_refs
28: ad492_cognitive_correlation_ids ad524_ships_archive ad541b_reconsolidation ad541d_guided_reminiscence ad541e_content_hashing
29: ad541f_eviction_audit ad551_notebook_consolidation ad561_intervention_classification ad566b_baseline_tests ad567b_anchor_recall
30: ad567c_anchor_quality ad567d_dream_provenance ad568d_cognitive_proprioception ad568e_faithfulness_verification ad570c_nl_anchor_query
31: ad572_procedural_bridge ad572d_i_573e_i_forcing_infra ad573_memory_budget ad574_reconsolidation ad579b_temporal_validity
32: ad579c_validity_dream ad582_memory_probes ad584_recall_qa_fix ad584c_scoring_rebalance ad588_telemetry_introspection
33: ad590_composite_score_floor ad591_quality_aware_budget ad593_pruning_acceleration ad598_importance_scoring ad599_reflection_episodes
34: ad600_transactive_memory ad601_tcm_temporal_context ad603_anchor_recall_composite_scoring ad604_spreading_activation ad605_enhanced_embedding
35: ad606_think_in_memory ad607_memory_security ad608_retroactive_evolution ad610_storage_gating ad611_memory_graph
36: ad619_counselor_awareness ad620_clearance_model ad625_comm_discipline ad626_skill_activation ad628i_drill_due_checker
37: ad628i_drill_query_tool ad631_skill_effectiveness ad632a_sub_task_foundation ad632e_evaluate_reflect ad632f_activation_triggers
38: ad632g_cognitive_jit_integration ad633_predictive_branching ad636_llm_priority_scheduling ad638_boot_camp ad639_chain_tuning
39: ad643a_intent_routing ad644_phase1_duty_context ad645_phase3_metacognitive ad657_trace_exemplars ad666_sensorium
40: ad671_dream_wm_integration ad673_anomaly_window ad680_public_runtime_api ad682_fixture_isolation ad686_oracle_semantic_tier
41: ad686b_oracle_write_semantic ad686c_semantic_stats ad688_oracle_graph_integration ad692_classification_enforcement ad695_ship_health_oracle
42: ad696_agentic_oracle_retrieval ad700c_diagnostician_tier_routing ad721d_propose_appearance ad722_avatar_telemetry ad722b_websocket_push
43: ad723a_1_consumer_migration ad730_4_directed_federated_vision_dm ad731_attachment_ref_wire_format ad809_personality ad818_schema_versions
44: ad818a_paginated_migrations ad818a2_paginated_migrations ad819_rebuild_episodic ad821_hnsw_sync_threshold ad843c2_device_consensus
45: ad871_provenance_envelope ad873_episode_decay ad914_group_chat_fanout ad916_chat_file_sharing ad933a_group_episode
46: ad935_group_reactivity ad959_shutdown_light_consolidation ad970_agent_kickoff ad977_group_recall ad979a_recall_confidence
47: ad979b_control_loop ad979c_hybrid_retrieval ad979d_cross_agent_recall ad979d_slice2_live_wiring ad979e_reconsolidation
48: ad979f_remember_know_affect ad980b_dream_attribution ad980c_dream_interpretation ad981a_recall_fok_logging ad981b_recall_confidence_gating
49: ad981c_sovereign_hybrid ad988_retrieval_reason anchor_indexed_recall api_profile behavioral_metrics
50: bf1002_full_dream_complete_event bf1007_convergence_report_names bf1013_s2_earlier_turn_lookup bf1015_s1_read_record bf1015_s2_cut_notices
51: bf1016_one_decision_per_think bf1018_s2_record_a_past_stasis bf1018_vessel_clock bf1020_s3_episode_sources bf1020_s4_notification_replies
52: bf103_episode_id_mismatch bf1043_dm_episode_source bf1043_s2_episode_source_default bf1052_crew_record_agency_level bf1055_mention_task_event
53: bf1056_thread_creation_responder_cap bf1062_s2_skill_paths_agent_overlay bf1062_s3_descriptions_and_profile_agent_overlay bf1062_s3b_chain_step_compositions_agent_overlay bf1062_s4_department_and_rank_for_the_skill_loaders
54: bf1065_routed_chain_standing_and_skill_data bf1077_work_item_assigned_reaches_the_assignee bf1078_reused_observation_context bf1092_no_evidence_is_not_independence bf1101_qualification_and_ledger_follow_ups
55: bf101_callsign_consistency bf138_sovereign_id_completion bf155_temporal_merge bf157_mention_response bf165_stasis_cluster
56: bf189_chain_memory_context bf206_confab_feedback bf207_shutdown_episodic_integrity bf233_grounding_false_positives bf239_ward_room_engagement_tracking
57: bf265_transport_stripped_params bf296_shutdown_phase_ordering bf312_perception_backfill bf602_ward_room_shutdown_quiesce bf630_keyword_search_nl
58: bf632_dm_recall_query bf657_local_embedding_fallback bf675_oracle_tier5_sovereignty bf679_oracle_records_reader_identity bf684_records_index_coverage
59: bf688_chain_priority_inheritance bf697_agentic_final_text_on_max_iterations bf698_thread_provenance bf731_captain_llm_lane bf732_promoted_run_slot
60: bf733_promoted_run_deadline bf740_correlation_id_persists bf773_failure_reaches_the_captain bf791_bf792_bypass_egress bf795_episode_carries_the_tool_facts
61: bf798_cache_replays_no_provenance bf825_a_run_someone_is_waiting_on bf866_artifact_channel_seams bf868_erasure_declared_fields bf869_fused_frame_refs
62: bf887_continue_resumes_the_promoted_turn bf901_s2_journal_token_provenance bf902_fts_reconciliation bf905_erasure_live_scan bf907_trust_identity
63: bf921_counselor_event_delivery bf922_fallback_gate bf923_episodic_recall_callers bf924_compilation_trust bf925_event_log_window
64: bf925_guard_names bf926_config_readers bf930_speech_defers_idle_dream bf930_voice_path_timing bf932_d1_dream_yields
65: bf932_d2_loop_stall_sampler bf932_reply_path_timing bf932_residual_d_doc_step_7g bf934_s3_intended_actions_ledger bf938_ad607_binding
66: bf938_ad607_recall_gate bf938_episode_source_guard bf938_mock_episodic_binding bf941_cold_start_detector bf941_fresh_start_window
67: bf949_notebook_reader_identity bf950_oracle_result_age bf952_records_keyword_search bf984_rebuild_binding bf984_recall_gate_coverage
68: bf988_llm_response_text bf989_guided_reminiscence_recall bf992_boot_camp_episode_owner bf992_drift_skipped_rows bf992_slot_id_readers
69: codebase_index cognitive_agent cognitive_skill_596b combo_a_ad538b_manifest combo_a_ad655_contrastive
70: communications_settings compound_procedures counselor_therapeutic dream_step_7f dreaming
71: emergent_detector episode_clustering episodic episodic_chromadb erasure_manager
72: experience_nl_memory fallback_learning gap_dream_integration graduated_compilation hxi_events
73: introspect introspect_design introspect_memory_stats introspection_phase14d issue1419_failed_start_rollback
74: issue2116_g1_dream_events knowledge_store layer_boundaries medical_team memory_architecture
75: memory_integrity mention_fanout_episode_owner negative_extraction participant_index proactive
76: procedure_extraction procedure_store public_apis records_store runtime_discovery
77: self_monitoring semantic_knowledge semantic_mapper session_mode storage_gate_owner_scope
78: system_qa temporal_context trigger_learning ward_room_dms ward_room_identity_keys
79: workflow_cache ad1155_loop_until_done ad1239_mcp_before_the_browser ad1323_continue_extension_costed_continue_ask ad1324_audit
80: ad1135_provider_setup ad1137_doctor ad1234_captain_card_contract ad1240_workspace_result_lifecycle ad1248_slice_b
81: ad1248_slice_c_one_shape ad1265_backup_coverage ad1270_night_orders_recall ad1270e2g_crew_models ad1270f_codebase_index_memo
82: ad1270f_phantom_helper_memo ad1270f_shutdown_grace ad1271_scaffolding_is_not_work ad1287_slot_qualification ad1288_s1_commission_chain
83: ad1299_s1b_repair_evidence_store ad1299_s2a_approval_chain ad1320_agentic_budget_awareness ad1326_procedure_challenger ad1328_s1_policy_evaluation
84: ad1328_s2a_startup_and_doctor ad1337_executor_seam ad1337_per_run ad1337_reflect_route ad1337_render_seam
85: ad1337_secret_masking ad1341_s3_erasure_cascade ad1341_s3_veto_store ad1341_s4_exit_note_erasure ad1341_s6_clean_slate
86: ad1344_constitution_write_refusal ad1346_admission_build_test_sink ad1346_admission_egress_sinks ad1346_admission_subprocess_plumbing ad1346_identity_service
87: ad1355_birth_chamber_removed ad1378_s0_synth_tool ad1378_s2_lesson_service ad541c_retrieval_practice ad738g_kokoro_voice
88: ad742a_vision_fast_tier ad747_conversation_config bf1030_process_timing_marker bf1073_challenge_tag_and_backlinks bf781_isolation_claims
89: bf810_811_consumers bf875_mcp_inbound_auth bf877_unapproved_design_is_refused bf892_spawn_env_guard bf908_crew_scope_token
90: bf927_boot_claims bf987_drain_prunes_finished_tasks dream_step_7e events phantom_api_precheck_kwargs
91: ad1270_boot_camp_tracker_retired ad640_tiered_trust ad683_ship_state_snapshot ad1195_event_persistence_contract ad1270e2i_agentic_models
92: bf874_dm_callsign_and_fail_closed bf874_dm_e2e ad729b_peer_observation_training ad702_diplomatic_relations ad723a_2_wr_consumer_migration
93: ad658_chain_harness_metrics ad658a_chain_trace_token_split ad659b_chain_optimizer_apply ad659c_optimization_counselor ad1229_receipt_facts
94: bf922_output_grounding ad825_drain_shutdown reactive_proactive_triggers ad477_naval ad1043_representative_queries
95: session_manager session_continuity ad885_acm_unified_lens ad891_duty_lens ad892_crew_record_api
96: bf1050_acm_skill_summary bf1070_service_record_live_rank_and_active_skills ad1025b_path_anchoring ad1195_durable_producers issue1452_stop_leftovers
```

Then `PY scripts/check_architecture_principles.py`.

**F2**, on the staged C3 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.

**What could move, and why it should not:**

| Pin | Why it stays |
|---|---|
| `check_architecture_principles.py`, rule `srp-size` | `CognitiveAgent`, `EpisodicMemory` and `OracleService` already have baseline rows for both triggers (`lines`, `methods`). A row records the trigger, not the size, so growth moves nothing. The baseline file, which `test_ad1324_srp_layout.py` pins by hash, is not touched. |
| `test_bf984_recall_gate_coverage.py` | Reads the public methods of `EpisodicMemory` as an AST. No public method is added or renamed, and `recent` and `recent_for_agent` still call both filters themselves. |
| `test_ad981b_recall_confidence_gating.py`, `test_ad979d_slice2_live_wiring.py`, `test_ad584_recall_qa_fix.py` | Compare positions of names, or absent text, in `_recall_relevant_memories`. The marks hold none of those names. |
| `test_ad1248_slice_a_crossing.py`, `_gaps.py`, `test_ad631_skill_effectiveness.py` | Look for literal calls in `_decide_via_llm`, the lifecycle and the tool-loop method; those lines are unchanged. |
| `test_bf932_reply_path_timing.py` | The BF-932 line, its condition and its values are unchanged. The condition moved into a name; no test holds its text (grep, section 15). |
| `test_bf932_d2_loop_stall_sampler.py` | The heartbeat reads its clock as often as before: the new sum uses the value already read. |
| AD-1343 and AD-1346 censuses | Keyed by file, class, function and call; no refusal, store write, file write, spawn or egress is added or moved. |
| `test_ad818a_paginated_migrations.py`, `test_ad818a2_paginated_migrations.py` | Replace `episodic.asyncio.to_thread` during a migration only. |
| `test_ad1156_plan_mode_scope.py`, `test_ad1360_s2b_direct_producer_guard.py`, `test_bf938_episode_source_guard.py` | Read episode producers; none is added. |
| `test_layer_boundaries.py`, `test_ad1270b_seam_contracts.py` | `cognitive` already imports `utils`; `utils` imports nothing new from ProbOS. |
| `test_ad1270_boot_camp_lifecycle.py:235` (v3) | Reads `boot_camp.py` as an AST and allows no `time.time()` or `time.monotonic()` in the coordinator; Q-43 adds no call. |
| `test_ad1270_boot_camp_tracker_retired.py:44` (v3) | Asserts that `crew_development/boot_camp.py`, another path, does not exist. |
| Boot-camp tests with a fast count, and tests of the monitor loop (v3) | With no second call and no forced dream both new tests read False, and the code runs as before. No test holds the text of either condition (section 15). |
| `test_episodic_chromadb.py:69`, `:75`, `:107` (v5) | **These did move.** They pin the calls to the collection, `count()` included, and D9 dropped that call. Repointed by Q-45 to Q-47; the results they check are unchanged (section 1d). |
| `test_ad1259_one_source_of_truth.py:291`, `:369-370` (v5) | Its double records `count` too, but the test asserts only that both forms of `get` occur and that an anchor recall adds no call. |
| `test_ad1340_s1_eviction.py:484`, `:491` (v5) | Pin the calls of the eviction, whose `count()` D9 does not touch. |

A design choice for pins: no docstring was changed and no statement was added before a pinned one, except that `_run_cognitive_lifecycle` gets one assignment and one `if` before the recall call, and `LoopStallSampler.run` gets two statements before its `try`. In `_run_cycle_bound_lifecycle` the call of the lifecycle moves into a `with`; the `try` is still the statement after `bind_cycle`. The greps found no test that pins a statement index in any of the three.

**Gate:** one canonical broad gate, run by the orchestrator after C4 and the merge of main, with `--receipt`, after `--preflight-only`. The red receipt of `ad1390-s01` is no evidence for the new tree.

## 8. Review brief

Properties to verify:

1. The observation has the same keys and values with and without S0, and no prompt text changes.
2. A mark of one turn is never counted in another turn's line, also when a turn, measured or not, runs inside another's recall or model step; each measured turn writes its own line; a background task writes no second one.
3. No failure of the clock, of the lateness reading, of the line, of its handler or of a DEBUG note reaches the reply. After a failed reading the turn reads nothing more and writes no line. A cancellation passes.
4. The lateness total is written and read on the loop's thread only, and is None whenever no heartbeat runs.
5. Each of the four scans returns what the base returned for the same rows, in the same order, ties included.
6. Nothing that writes, builds episodes or judges them runs in the worker thread.
7. The scan lock is held only while one read runs, and never while a caller's code runs.
8. After `stop()` no read starts, and the client is not shut while a scan that is not cancelled runs.
9. A hash repair never writes a value older than the row's current one.
10. Two overlapping dreams replay a new episode once, and one dream alone behaves as before.
11. (v3) A boot-camp member ends the camp once, by graduation or by timeout, whatever runs during the count, and a check of a member that has graduated returns True.
12. (v3) The monitor's idle dream does not start while a forced dream runs.
13. (v3) No row of the census in section 4 is wrong about what its caller reads before and does after the scan.

Round 5 is a delta (v5). Properties to verify, besides that nothing above is affected:

14. The change against `d85c4585` is exactly two files, this contract and `tests/test_episodic_chromadb.py`, and in the test file only three expectations and their comments.
15. The guard table of section 1d is right, and the double still records `count()`.
16. The two controls of section 5 give the listed results: 3 failed and 19 passed; 2 failed and 20 passed. With all three blocks the candidate gives 22 passed.

**The consumer that must accept this change:** for S0, whoever greps `AD-1390: dm stages` next to `BF-932: dm turn` by intent id. For S1, `_recall_relevant_memories`, `micro_dream`, `BootCampCoordinator.check_graduation` and `DreamScheduler._monitor_loop`.

## 9. Implementation

### Q-1: `src/probos/utils/step_timing.py` (base `:15`)

SEARCH:
```python
from collections import deque
from collections.abc import Callable


def ms_between(
```
REPLACE:
```python
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_logger = logging.getLogger(__name__)  # for AD-1390's notes; the functions below take their caller's ``logger``


def ms_between(
```

### Q-2: `src/probos/utils/step_timing.py` (base `:42`)

SEARCH:
```python
        _note_dropped(logger, "BF-930: a timing line failed and was dropped: %s", message)
        return False


class TimingLines:
```
REPLACE:
```python
        _note_dropped(logger, "BF-930: a timing line failed and was dropped: %s", message)
        return False


class TurnStages:
    """AD-1390 (#1966): where one turn's time went, by named stage, with the event loop's lateness during each.

    ``late_ms`` returns the running total of the loop's lateness, or None when nothing measures it. Each lap takes the
    time since the previous one, so the stages leave no gap and add up to the total. A name that comes back adds up.
    """

    def __init__(
        self, turn_id: str, late_ms: Callable[[], float | None], clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.turn_id = turn_id
        self.recalling = True  # until the turn's recall ends; a shared service's marks count only meanwhile
        self.done = False
        self._late_ms = late_ms
        self._clock = clock
        self._late_known = True
        self._spent: dict[str, list[float]] = {}  # name -> [milliseconds, of which the loop was late]
        self._started = self._at = clock()
        self._late_at = late_ms()

    def lap(self, name: str) -> None:
        now, late = self._clock(), self._late_ms()
        spent = self._spent.setdefault(name, [0.0, 0.0])
        spent[0] += ms_between(self._at, now)
        if late is None or self._late_at is None:
            self._late_known = False
        else:
            spent[1] += max(0.0, late - self._late_at)
        self._at, self._late_at = now, late

    def summary(self) -> tuple[float, str, str]:
        """The total in milliseconds, the loop's lateness, and ``name=ms/late`` for each stage in order."""

        def _late(value: float) -> str:
            return f"{value:.0f}" if self._late_known else "-"

        return (
            ms_between(self._started, self._at),
            _late(sum(late for _ms, late in self._spent.values())),
            " ".join(f"{name}={ms:.0f}/{_late(late)}" for name, (ms, late) in self._spent.items()),
        )


# The Captain-DM turn this context measures. A context variable, so the observation gets no key and a task started by
# the turn (the tool loop) marks the same turn; ``done`` stops the marks of a task that outlives it.
_TURN: ContextVar[TurnStages | None] = ContextVar("ad1390_turn_stages", default=None)


@contextmanager
def own_stages() -> Iterator[None]:
    """The scope of one cognitive cycle: it starts with no measurement, and the one around it is back at the end.

    A cycle that runs inside another's turn so marks and ends only its own stages.
    """
    outer = _TURN.get()
    _TURN.set(None)
    try:
        yield
    finally:
        _TURN.set(outer)


def begin_stages(
    turn_id: str, late_ms: Callable[[], float | None], clock: Callable[[], float] = time.perf_counter,
) -> None:
    """Start measuring the turn ``turn_id`` in this context. Never raises: on a failure the turn is not measured."""
    try:
        _TURN.set(TurnStages(turn_id, late_ms, clock))
    except Exception:
        _note_dropped(_logger, "AD-1390: a turn's stages could not begin; the turn is not measured")


def mark_stage(name: str, turn_id: str | None = None, *, ends_recall: bool = False) -> None:
    """The stage ``name`` ends here. Does nothing unless this context measures a turn.

    With a ``turn_id`` the mark counts only for that turn: another agent's turn that runs inside this one is not
    counted. Without one (a shared service) it counts while the turn's recall runs. Never raises: a failure ends the
    measurement of the turn.
    """
    turn = _TURN.get()
    if turn is None or turn.done:
        return
    if turn_id is None:
        if not turn.recalling:
            return
    elif turn_id != turn.turn_id:
        return
    try:
        turn.lap(name)
    except Exception:
        turn.done = True  # its later marks read nothing
        _note_dropped(_logger, "AD-1390: the stage %s failed; the turn is no longer measured", name)
    if ends_recall:
        turn.recalling = False


def write_stages(logger: logging.Logger, turn_id: str, agent_id: str) -> bool:
    """End the turn and write its one line; True when it was written. Never raises: a failure costs only the line."""
    turn = _TURN.get()
    if turn is None or turn.done or turn.turn_id != turn_id:
        return False
    turn.done = True  # nothing counts after this
    try:
        turn.lap("after")
        total_ms, late_ms, stages = turn.summary()
    except Exception:
        _note_dropped(_logger, "AD-1390: the stages of a turn failed and were not written")
        return False
    return emit_line(
        logger,
        "AD-1390: dm stages intent=%s agent=%s total_ms=%.0f late_ms=%s stages=%s",
        turn_id[:8], agent_id[:12], total_ms, late_ms, stages,
    )


class TimingLines:
```

### Q-3: `src/probos/utils/loop_stall.py` (base `:43`)

SEARCH:
```python
_STACK_DEPTH = 12
_JOIN_TIMEOUT_S = 1.0
```
REPLACE:
```python
_STACK_DEPTH = 12
_JOIN_TIMEOUT_S = 1.0
_beating: LoopStallSampler | None = None  # AD-1390: the sampler whose heartbeat runs now; see loop_late_ms
```

### Q-4: `src/probos/utils/loop_stall.py` (base `:130`)

SEARCH:
```python
        self.checks = 0
        self.stall_count = 0
        self.resume_count = 0
```
REPLACE:
```python
        self.checks = 0
        self.stall_count = 0
        self.resume_count = 0
        self._late_s = 0.0  # AD-1390: how late the heartbeats came, summed; written and read on the loop's thread only
```

### Q-5: `src/probos/utils/loop_stall.py` (base `:150`)

SEARCH:
```python
        self._thread = thread
        thread.start()
        try:
            while True:
                with self._lock:
                    now = self._clock()
                    if self._last_beat == self._stalled_beat:  # the first beat after the stall the thread found
                        self._resume_gap_s = now - self._last_beat
                    self._last_beat = now
                await asyncio.sleep(self._tick_s)
        finally:  # nothing on the cancellation path logs before the stop event is set
            self._stop.set()
            thread.join(timeout=_JOIN_TIMEOUT_S)
```
REPLACE:
```python
        self._thread = thread
        thread.start()
        global _beating
        _beating = self
        try:
            while True:
                with self._lock:
                    now = self._clock()
                    if self._last_beat == self._stalled_beat:  # the first beat after the stall the thread found
                        self._resume_gap_s = now - self._last_beat
                    self._late_s += max(0.0, now - self._last_beat - self._tick_s)
                    self._last_beat = now
                await asyncio.sleep(self._tick_s)
        finally:  # nothing on the cancellation path logs before the stop event is set
            self._stop.set()
            if _beating is self:
                _beating = None
            thread.join(timeout=_JOIN_TIMEOUT_S)

    def late_ms(self) -> float:
        """AD-1390 (#1966): the running total of the loop's lateness in milliseconds, stalls under the threshold too.

        Each beat adds how long after its tick it came. The overdue part of the next beat is added here, so a stall is
        in the total as soon as the loop runs again, before its beat. A stall counts for up to one tick less than it
        lasted. Call it on the loop's thread: only that thread writes the two values.
        """
        overdue_s = max(0.0, self._clock() - self._last_beat - self._tick_s)
        return (self._late_s + overdue_s) * 1000.0
```

### Q-6: `src/probos/utils/loop_stall.py` (base `:213`)

SEARCH:
```python
        except Exception as error:  # the wait itself: the thread ends
            _drop(error)
```
REPLACE:
```python
        except Exception as error:  # the wait itself: the thread ends
            _drop(error)


def loop_late_ms() -> float | None:
    """AD-1390 (#1966): the running sampler's ``late_ms``, or None when no heartbeat runs (the sampler is off)."""
    return None if _beating is None else _beating.late_ms()
```

### Q-7: `src/probos/cognitive/cognitive_agent.py` (base `:61`)

SEARCH:
```python
from probos.utils import format_duration

if TYPE_CHECKING:
```
REPLACE:
```python
from probos.utils import format_duration
from probos.utils.loop_stall import loop_late_ms  # AD-1390 (#1966)
from probos.utils.step_timing import begin_stages, mark_stage, own_stages, write_stages  # AD-1390 (#1966): log-only

if TYPE_CHECKING:
```

### Q-8: `src/probos/cognitive/cognitive_agent.py` (base `:4272`)

SEARCH:
```python
        user_message = await self._build_user_message(observation)
        # AD-1357 (#1749): the ledger ``_build_user_message`` left for a
```
REPLACE:
```python
        mark_stage("pre_assembly", observation.get("intent_id"))
        user_message = await self._build_user_message(observation)
        mark_stage("assembly", observation.get("intent_id"))
        # AD-1357 (#1749): the ledger ``_build_user_message`` left for a
```

### Q-9: `src/probos/cognitive/cognitive_agent.py` (base `:4681`)

SEARCH:
```python
        _t_turn = time.monotonic()  # AD-1357: the DM-turn journal row's latency
        _agentic_output = await self._maybe_run_conversational_agentic(
            observation,
            system_prompt=composed,
            user_message=user_message,
            owned_steps_presentation=owned_presentation,
        )
        if _agentic_output is not None:
```
REPLACE:
```python
        mark_stage("system_prompt", observation.get("intent_id"))
        _t_turn = time.monotonic()  # AD-1357: the DM-turn journal row's latency
        _agentic_output = await self._maybe_run_conversational_agentic(
            observation,
            system_prompt=composed,
            user_message=user_message,
            owned_steps_presentation=owned_presentation,
        )
        mark_stage("model", observation.get("intent_id"))
        if _agentic_output is not None:
```

### Q-10: `src/probos/cognitive/cognitive_agent.py` (base `:4883`)

SEARCH:
```python
        response = await self._llm_client.complete(request, priority=_priority)
        if owned_presentation is not None and getattr(response, "error", None) is None:
```
REPLACE:
```python
        response = await self._llm_client.complete(request, priority=_priority)
        mark_stage("model", observation.get("intent_id"))
        if owned_presentation is not None and getattr(response, "error", None) is None:
```

### Q-11: `src/probos/cognitive/cognitive_agent.py` (base `:5274`)

SEARCH:
```python
            def _record_run_started(run_id: str) -> None:
                _current_run["run_id"] = run_id
```
REPLACE:
```python
            def _record_run_started(run_id: str) -> None:
                if _current_run["run_id"] is None:  # AD-1390: the first pass ends the tool setup
                    mark_stage("tool_setup", observation.get("intent_id"))
                _current_run["run_id"] = run_id
```

### Q-12: `src/probos/cognitive/cognitive_agent.py` (base `:7939`)

SEARCH:
```python
        observation = await self._recall_relevant_memories(intent, observation)
        if intent.intent == "direct_message" and intent.params.get("from") == "hxi_profile":
            # BF-932: one line per Captain DM (the HXI route's own marker), keyed by the id the route's line carries.
```
REPLACE:
```python
        _captain_dm = intent.intent == "direct_message" and intent.params.get("from") == "hxi_profile"
        if _captain_dm:
            begin_stages(intent.id, loop_late_ms)  # AD-1390 (#1966): the stages of this turn, written at its end
        observation = await self._recall_relevant_memories(intent, observation)
        if _captain_dm:
            mark_stage("transcript", intent.id, ends_recall=True)
            # BF-932: one line per Captain DM (the HXI route's own marker), keyed by the id the route's line carries.
```

### Q-13: `src/probos/cognitive/cognitive_agent.py` (base `:8392`)

SEARCH:
```python
            _wm.clear_correlation_id()
        self._current_correlation_id = ""

        return IntentResult(
```
REPLACE:
```python
            _wm.clear_correlation_id()
        self._current_correlation_id = ""
        if _captain_dm:
            write_stages(logger, intent.id, self.id)

        return IntentResult(
```

### Q-14: `src/probos/cognitive/cognitive_agent.py` (base `:12143`)

SEARCH:
```python
            # AD-567b: Use salience-weighted recall when available
            em = self._runtime.episodic_memory
```
REPLACE:
```python
            mark_stage("anchor", intent.id)
            # AD-567b: Use salience-weighted recall when available
            em = self._runtime.episodic_memory
```

### Q-15: `src/probos/cognitive/cognitive_agent.py` (base `:12209`)

SEARCH:
```python
            _episode_count = 0
            if hasattr(em, 'count_for_agent'):
```
REPLACE:
```python
            mark_stage("strategy", intent.id)
            _episode_count = 0
            if hasattr(em, 'count_for_agent'):
```

### Q-16: `src/probos/cognitive/cognitive_agent.py` (base `:12215`)

SEARCH:
```python
            # AD-568d: Thread confabulation rate from Counselor profile
            _confab_rate = 0.0
```
REPLACE:
```python
            mark_stage("count", intent.id)
            # AD-568d: Thread confabulation rate from Counselor profile
            _confab_rate = 0.0
```

### Q-17: `src/probos/cognitive/cognitive_agent.py` (base `:12390`)

SEARCH:
```python
                logger.debug(
                    "recall_tier=%s for %s (query=%s)",
```
REPLACE:
```python
                mark_stage("weighted", intent.id)
                logger.debug(
                    "recall_tier=%s for %s (query=%s)",
```

### Q-18: `src/probos/cognitive/cognitive_agent.py` (base `:12499`)

SEARCH:
```python
            if episodes and query:
                _non_echo = _filter_query_echoes(episodes, query)
```
REPLACE:
```python
            mark_stage("framing", intent.id)
            if episodes and query:
                _non_echo = _filter_query_echoes(episodes, query)
```

### Q-19: `src/probos/cognitive/cognitive_agent.py` (base `:12601`)

SEARCH:
```python
                observation["recent_memories"] = memory_list
                context_manifest.note_episodes(observation, episodes)  # AD-1357
```
REPLACE:
```python
                mark_stage("event_log", intent.id)
                observation["recent_memories"] = memory_list
                context_manifest.note_episodes(observation, episodes)  # AD-1357
```

### Q-20: `src/probos/cognitive/cognitive_agent.py` (base `:12661`)

SEARCH:
```python
        # AD-986b: transcript-grounded recall. The sovereign shard above is a
```
REPLACE:
```python
        mark_stage("probe", intent.id)
        # AD-986b: transcript-grounded recall. The sovereign shard above is a
```

### Q-21: `src/probos/cognitive/oracle_service.py` (base `:31`)

SEARCH:
```python
    dominant_match_reason,  # AD-988
)

logger = logging.getLogger(__name__)
```
REPLACE:
```python
    dominant_match_reason,  # AD-988
)
from probos.utils.step_timing import mark_stage  # AD-1390 (#1966): log-only, counted during a Captain DM's recall

logger = logging.getLogger(__name__)
```

### Q-22: `src/probos/cognitive/oracle_service.py` (base `:733`)

SEARCH:
```python
                logger.debug("Oracle: Tier 1 (episodic) query failed", exc_info=True)
```
REPLACE:
```python
                logger.debug("Oracle: Tier 1 (episodic) query failed", exc_info=True)
            mark_stage("oracle_episodic")
```

### Q-23: `src/probos/cognitive/oracle_service.py` (base `:753`)

SEARCH:
```python
                logger.debug("Oracle: Tier 2 (records) query failed", exc_info=True)
```
REPLACE:
```python
                logger.debug("Oracle: Tier 2 (records) query failed", exc_info=True)
            mark_stage("oracle_records")
```

### Q-24: `src/probos/cognitive/oracle_service.py` (base `:761`)

SEARCH:
```python
                logger.debug("Oracle: Tier 3 (operational) query failed", exc_info=True)
```
REPLACE:
```python
                logger.debug("Oracle: Tier 3 (operational) query failed", exc_info=True)
            mark_stage("oracle_operational")
```

### Q-25: `src/probos/cognitive/oracle_service.py` (base `:769`)

SEARCH:
```python
                logger.debug("Oracle: Tier 4 (archive) query failed", exc_info=True)
```
REPLACE:
```python
                logger.debug("Oracle: Tier 4 (archive) query failed", exc_info=True)
            mark_stage("oracle_archive")
```

### Q-26: `src/probos/cognitive/oracle_service.py` (base `:777`)

SEARCH:
```python
                logger.debug("Oracle: Tier 5 (semantic) query failed", exc_info=True)
```
REPLACE:
```python
                logger.debug("Oracle: Tier 5 (semantic) query failed", exc_info=True)
            mark_stage("oracle_semantic")
```

### Q-27: `src/probos/cognitive/oracle_service.py` (base `:794`)

SEARCH:
```python
                logger.warning("BF-265: Tier 6 (graph) query FAILED", exc_info=True)
```
REPLACE:
```python
                logger.warning("BF-265: Tier 6 (graph) query FAILED", exc_info=True)
            mark_stage("oracle_graph")
```

### Q-28: `src/probos/cognitive/oracle_service.py` (base `:803`)

SEARCH:
```python
                logger.debug("Oracle: Tier 7 (health) query failed", exc_info=True)
```
REPLACE:
```python
                logger.debug("Oracle: Tier 7 (health) query failed", exc_info=True)
            mark_stage("oracle_health")
```

### Q-29: `src/probos/cognitive/oracle_service.py` (base `:812`)

SEARCH:
```python
            logger.debug("Oracle: graph expansion failed", exc_info=True)
```
REPLACE:
```python
            logger.debug("Oracle: graph expansion failed", exc_info=True)
        mark_stage("oracle_expand")
```

### Q-30: `src/probos/cognitive/cognitive_agent.py` (base `:7933`)

SEARCH:
```python
        _t_perceive = time.perf_counter()  # BF-932: log-only stamps of the turn's start
```
REPLACE:
```python
        _t_perceive = time.perf_counter()  # BF-932, AD-1390: log-only stamps; the stages start where perceive ends
```

### Q-42: `src/probos/cognitive/cognitive_agent.py` (base `:7893`; new in v2, part of C1)

SEARCH:
```python
                result = await self._run_cognitive_lifecycle(intent, cognitive_skill_instructions, skill_entries)
```
REPLACE:
```python
                with own_stages():  # AD-1390 (#1966): not the stages of a turn this cycle may run inside
                    result = await self._run_cognitive_lifecycle(intent, cognitive_skill_instructions, skill_entries)
```

### Q-31: `tests/test_ad1390_call_turn_stages.py` (new file)

```python
"""AD-1390 S0 (#1966): one log line per Captain DM says which stage of the turn took the time.

The turn runs through ``handle_intent`` of a real ``CognitiveAgent`` with the runtime and the scripted model of
``test_ad1357_context_manifest.py``; the Oracle is the real service over a real records store. Clock and lateness are
scripted where a number is compared, so nothing here depends on how fast the host is. Names the change adds are
imported inside the tests, so the file collects on the base.
"""

from __future__ import annotations

import asyncio
import contextvars
import hashlib
import logging
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import cognitive_agent as agent_module
from probos.cognitive import oracle_service as oracle_module
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.security.pii_redaction import PIIRedactor
from probos.types import Episode, IntentMessage
from probos.utils import loop_stall
from probos.utils.loop_stall import LoopStallSampler
from tests import test_ad1165_turn_promotion as promotion
from tests.test_ad1357_context_manifest import (
    AGENT_ID, GAME_QUERY, _agent, _Episodic, _OneReply, _records_oracle, _runtime,
)

_HEAD = "AD-1390: dm stages"
_LINE = re.compile(_HEAD + r" intent=(\S+) agent=(\S+) total_ms=(\d+) late_ms=(\S+) stages=(.+)")
_INTENT_ID = "ad1390feedbeef"
_GUARD_S = 30.0
_BEFORE_THE_ORACLE = ["anchor", "strategy", "count", "weighted"]
_AFTER_THE_ORACLE = [
    "framing", "event_log", "probe", "transcript", "pre_assembly", "assembly", "system_prompt", "model", "after",
]


@pytest.fixture
def bf932_live_loop_stall_sampler() -> None:
    """Asks tests/conftest.py to leave the real sampler in place for the test that requests this."""
    return None


class _Log:
    """A logger that keeps the INFO lines."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def info(self, message: str, *args: object) -> None:
        self.lines.append(message % args)


def _crew(*, oracle: Any = None, trust: float | None = 0.95) -> CognitiveAgent:
    """A crew agent with two episodes; ``kept`` gets the observation's keys at the end of each turn."""
    attributes: dict[str, Any] = {"episodic_memory": _Episodic([
        Episode(id="ep-own-direct-0001", timestamp=1.0, user_input="The Captain and I ran the warp drill."),
        Episode(id="ep-own-reflection-02", timestamp=2.0, user_input="I keep thinking about our games."),
    ])}
    if trust is not None:
        attributes["trust_network"] = SimpleNamespace(get_score=lambda _agent_id: trust)
    if oracle is not None:
        attributes["_oracle_service"] = oracle
    agent = _agent(_runtime(**attributes), _OneReply("Good game, Captain."))
    kept: list[list[str]] = []

    async def _keep(_intent: Any, observation: dict[str, Any], _report: Any) -> None:
        kept.append(sorted(observation))

    agent._store_action_episode = _keep  # type: ignore[method-assign]
    agent.kept = kept  # type: ignore[attr-defined]
    return agent


async def _dm(agent: CognitiveAgent, sender: str = "hxi_profile", intent_id: str = _INTENT_ID) -> Any:
    return await agent.handle_intent(IntentMessage(
        intent="direct_message", id=intent_id, target_agent_id=AGENT_ID,
        params={"text": GAME_QUERY, "captain_message": GAME_QUERY, "from": sender},
    ))


def _stage_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith(_HEAD)]


def _parsed(line: str) -> tuple[re.Match[str], dict[str, tuple[int, str]]]:
    match = _LINE.fullmatch(line)
    assert match is not None, line
    stages: dict[str, tuple[int, str]] = {}
    for part in match[5].split(" "):
        name, values = part.split("=")
        spent, late = values.split("/")
        stages[name] = (int(spent), late)
    return match, stages


async def _until(predicate: Callable[[], bool]) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + _GUARD_S
    while not predicate():
        assert loop.time() < deadline, "guard: the awaited condition never held"
        await asyncio.sleep(0.01)


async def test_a_captain_dm_writes_one_line_with_its_stages_in_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    result = await _dm(_crew(oracle=await _records_oracle(tmp_path)))
    assert result.success is True  # premise: the turn ran to its end
    [line] = _stage_lines(caplog)
    match, stages = _parsed(line)
    assert (match[1], match[2]) == (_INTENT_ID[:8], AGENT_ID[:12])
    assert list(stages) == [
        *_BEFORE_THE_ORACLE,
        "oracle_records", "oracle_semantic", "oracle_graph", "oracle_health", "oracle_expand",
        *_AFTER_THE_ORACLE,
    ]
    # Consecutive laps: the parts add up to the total, but for the rounding of each printed number.
    assert abs(int(match[3]) - sum(spent for spent, _late in stages.values())) <= len(stages) / 2 + 1
    assert match[4] == "-" and {late for _spent, late in stages.values()} == {"-"}  # no sampler runs in this test
    assert PIIRedactor.redact_all(line) == line


def test_the_stages_leave_no_gap_and_a_repeated_name_adds_up() -> None:
    from probos.utils.step_timing import begin_stages, mark_stage, write_stages

    now, late, log = [10.0], [0.0], _Log()
    begin_stages("intent-abcdef", lambda: late[0], lambda: now[0])
    for at, loop_late, name in ((10.1, 0.0, "anchor"), (10.3, 150.0, "count"), (10.35, 150.0, "anchor")):
        now[0], late[0] = at, loop_late
        mark_stage(name, "intent-abcdef")
    now[0] = 10.4
    assert write_stages(log, "intent-abcdef", "agent-0123456789") is True  # type: ignore[arg-type]
    assert log.lines == [
        "AD-1390: dm stages intent=intent-a agent=agent-012345 total_ms=400 late_ms=150 "
        "stages=anchor=150/0 count=200/150 after=50/0"
    ]


def test_only_the_turns_own_marks_count() -> None:
    from probos.utils.step_timing import begin_stages, mark_stage, write_stages

    now, log = [10.0], _Log()
    begin_stages("turn-1", lambda: 0.0, lambda: now[0])
    now[0] = 11.0
    mark_stage("other", "turn-2")  # another agent's turn that runs inside this one
    now[0] = 12.0
    mark_stage("oracle_graph")  # a shared service, during recall
    now[0] = 13.0
    mark_stage("transcript", "turn-1", ends_recall=True)
    now[0] = 14.0
    mark_stage("oracle_graph")  # the same service after recall: a tool the model called
    now[0] = 15.0
    mark_stage("assembly", "turn-1")
    background = contextvars.copy_context()  # what a task started by the turn holds
    assert write_stages(log, "turn-2", "agent-0") is False  # type: ignore[arg-type]
    assert write_stages(log, "turn-1", "agent-0") is True  # type: ignore[arg-type]
    background.run(mark_stage, "late", "turn-1")
    assert background.run(write_stages, log, "turn-1", "agent-0") is False
    assert log.lines == [
        "AD-1390: dm stages intent=turn-1 agent=agent-0 total_ms=5000 late_ms=0 "
        "stages=oracle_graph=2000/0 transcript=1000/0 assembly=2000/0 after=0/0"
    ]


async def test_the_loops_lateness_counts_a_late_beat_once(bf932_live_loop_stall_sampler: None) -> None:
    assert loop_stall.loop_late_ms() is None  # no heartbeat runs
    now = [100.0]
    sampler = LoopStallSampler(threshold_s=0.2, clock=lambda: now[0])  # one tick is 0.05
    task = asyncio.create_task(sampler.run())
    try:
        await _until(lambda: loop_stall.loop_late_ms() is not None)
        now[0] = 100.03
        assert loop_stall.loop_late_ms() == pytest.approx(0.0, abs=1e-6)  # not due yet
        now[0] = 100.45
        assert loop_stall.loop_late_ms() == pytest.approx(400.0)  # overdue, before the beat
        await _until(lambda: sampler._last_beat == 100.45)
        assert loop_stall.loop_late_ms() == pytest.approx(400.0)  # the same stall after its beat, not twice
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert loop_stall.loop_late_ms() is None


async def test_the_line_carries_the_lateness_of_each_stage(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    readings: list[float] = []

    def _late() -> float:
        readings.append(10.0 * len(readings))
        return readings[-1]

    monkeypatch.setattr(agent_module, "loop_late_ms", _late, raising=False)
    await _dm(_crew())
    [line] = _stage_lines(caplog)
    match, stages = _parsed(line)
    assert int(match[4]) == readings[-1] - readings[0]
    assert all(int(late) > 0 for _spent, late in stages.values())


@pytest.mark.parametrize("sender", ["captain", "crew_member"])
async def test_a_dm_from_another_sender_writes_no_stage_line(sender: str, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    result = await _dm(_crew(), sender)
    assert result.success is True
    assert _stage_lines(caplog) == []


async def test_a_failing_log_handler_does_not_fail_the_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    real = agent_module.logger

    class _Failing:
        """The agent's logger, except that INFO raises for the stage line and DEBUG for the helper's note of it."""

        def __init__(self) -> None:
            self.failed = {"info": 0, "debug": 0}

        def __getattr__(self, name: str) -> Any:
            return getattr(real, name)

        def info(self, message: Any, *args: Any, **kwargs: Any) -> None:
            if str(message).startswith(_HEAD):
                self.failed["info"] += 1
                raise RuntimeError("handler failed")
            real.info(message, *args, **kwargs)

        def debug(self, message: Any, *args: Any, **kwargs: Any) -> None:
            if str(message).startswith("BF-930:"):
                self.failed["debug"] += 1
                raise RuntimeError("handler failed")
            real.debug(message, *args, **kwargs)

    failing = _Failing()
    monkeypatch.setattr(agent_module, "logger", failing)
    result = await _dm(_crew())
    assert (result.success, result.result) == (True, "Good game, Captain.")
    assert failing.failed == {"info": 1, "debug": 1}


async def test_tool_setup_ends_at_the_first_run_start(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.utils.step_timing import begin_stages, write_stages

    now, log = [10.0], _Log()

    class _TwoPasses(promotion._FastExecutor):
        async def run(self, **kwargs: Any) -> Any:
            now[0] = 11.0
            kwargs["on_run_started"]("a" * 32)
            now[0] = 13.0
            kwargs["on_run_started"]("b" * 32)
            return await super().run(**kwargs)

    monkeypatch.setattr("probos.cognitive.agentic_dispatch.WorkItemAgenticExecutor", _TwoPasses)
    runtime = promotion._dm_runtime(
        budget=0.0, work_items=promotion._FakeWorkItemStore(), threads=promotion._FakeThreadStore(),
    )
    runtime.event_log = object()  # the run-start hook is passed only when the vessel has an event log
    begin_stages("turn-1", lambda: 0.0, lambda: now[0])
    text = await CognitiveAgent._maybe_run_conversational_agentic(
        promotion._agent(runtime),
        {
            "intent": "direct_message", "intent_id": "turn-1", "thread_id": "threadone",
            "params": {"captain_message": "type Hello World into my document"},
        },
        system_prompt="You are Ezri.", user_message="a very long assembled prompt",
    )
    assert text  # premise: the tool loop answered
    now[0] = 14.0
    assert write_stages(log, "turn-1", "agentezri") is True  # type: ignore[arg-type]
    assert log.lines == [
        "AD-1390: dm stages intent=turn-1 agent=agentezri total_ms=4000 late_ms=0 "
        "stages=tool_setup=1000/0 after=3000/0"
    ]


async def _what_the_turn_used(sender: str) -> tuple[list[str], str]:
    """The observation's keys and the sha256 of the prompts of one turn of a fresh agent."""
    agent = _crew()
    result = await _dm(agent, sender)
    assert result.success is True
    [request] = agent._llm_client.requests
    [keys] = agent.kept  # type: ignore[attr-defined]
    assert GAME_QUERY in request.prompt and "warp drill" in request.prompt  # premise: the turn's own text is in it
    return keys, hashlib.sha256(f"{request.system_prompt}\0{request.prompt}".encode()).hexdigest()


async def test_the_measured_turn_shows_the_model_the_same_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agent_module, "new_cycle_id", lambda: "0123456789ab")
    monkeypatch.setattr(agent_module, "format_duration", lambda _seconds: "long")  # a memory's age turns over each hour
    measured = await _what_the_turn_used("hxi_profile")
    for module in (agent_module, oracle_module):
        for name in ("begin_stages", "mark_stage", "write_stages"):
            monkeypatch.setattr(module, name, lambda *_args, **_kwargs: None, raising=False)
    assert await _what_the_turn_used("hxi_profile") == measured


async def test_the_measured_turn_adds_no_observation_key() -> None:
    measured, _digest = await _what_the_turn_used("hxi_profile")
    unmeasured, _digest = await _what_the_turn_used("captain")
    assert measured == unmeasured


async def test_a_turn_whose_lookup_is_the_graph_only_names_that_tier(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    await _dm(_crew(oracle=await _records_oracle(tmp_path), trust=None))  # no trust: BF-265's graph-only lookup
    [line] = _stage_lines(caplog)
    _match, stages = _parsed(line)
    assert list(stages) == [*_BEFORE_THE_ORACLE, "oracle_graph", "oracle_expand", *_AFTER_THE_ORACLE]


@pytest.mark.parametrize("where", ["begin", "lap", "write"])
async def test_a_failing_lateness_reading_does_not_fail_the_turn(
    where: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    caplog.set_level(logging.DEBUG, logger="probos.utils.step_timing")
    readings = 0
    fails_from: int | None = None

    def _late() -> float:
        nonlocal readings
        readings += 1
        if fails_from is not None and readings >= fails_from:
            raise RuntimeError("no lateness")
        return 0.0

    monkeypatch.setattr(agent_module, "loop_late_ms", _late, raising=False)
    await _dm(_crew())
    assert len(_stage_lines(caplog)) == 1  # premise: undisturbed, the turn writes its line
    # The turn's first reading, the one at its last mark (the model has answered by then), or the one of its line.
    first_failure = fails_from = {"begin": 1, "lap": readings - 1, "write": readings}[where]
    readings = 0
    caplog.clear()
    agent = _crew()
    result = await _dm(agent)
    assert (result.success, result.result) == (True, "Good game, Captain.")
    assert len(agent._llm_client.requests) == 1
    assert readings == first_failure  # nothing is read after the failure
    notes = [record.levelno for record in caplog.records if record.getMessage().startswith("AD-1390:")]
    assert notes == [logging.DEBUG]  # one note, and no stage line


@pytest.mark.parametrize("sender", ["hxi_profile", "crew_member"], ids=["captain", "crew"])
async def test_a_turn_inside_a_turns_recall_leaves_its_stages_alone(
    sender: str, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    await _dm(_crew())
    [alone] = _stage_lines(caplog)
    caplog.clear()
    inner, outer = _crew(oracle=await _records_oracle(tmp_path)), _crew()  # only the inner agent has an Oracle
    memory = outer._runtime.episodic_memory
    real_count = memory.count_for_agent
    nested: list[Any] = []

    async def _count(agent_id: str) -> int:
        if not nested:
            nested.append(await _dm(inner, sender, "inner0feedbeef"))
        return await real_count(agent_id)

    memory.count_for_agent = _count
    result = await _dm(outer)
    assert result.success is True and [turn.success for turn in nested] == [True]  # premise: both turns ran
    parsed = [_parsed(line) for line in _stage_lines(caplog)]
    measured = ["inner0fe", _INTENT_ID[:8]] if sender == "hxi_profile" else [_INTENT_ID[:8]]
    assert [match[1] for match, _stages in parsed] == measured
    assert list(parsed[-1][1]) == list(_parsed(alone)[1])


def test_a_cancellation_passes_through_the_stage_functions() -> None:
    from probos.utils.step_timing import begin_stages, mark_stage, write_stages

    cancelled, log = [True], _Log()

    def _late() -> float:
        if cancelled[0]:
            raise asyncio.CancelledError
        return 0.0

    with pytest.raises(asyncio.CancelledError):
        begin_stages("turn-1", _late)
    cancelled[0] = False
    begin_stages("turn-1", _late)
    cancelled[0] = True
    with pytest.raises(asyncio.CancelledError):
        mark_stage("anchor", "turn-1")
    with pytest.raises(asyncio.CancelledError):
        write_stages(log, "turn-1", "agent-0")  # type: ignore[arg-type]
    assert log.lines == []
```

### Q-32: `src/probos/cognitive/episodic.py` (base `:19`)

SEARCH:
```python
from collections.abc import AsyncIterator, Mapping
```
REPLACE:
```python
from collections.abc import AsyncIterator, Callable, Mapping
```

### Q-33: `src/probos/cognitive/episodic.py` (base `:1388`)

SEARCH:
```python
    return ids[0] if type(ids) is list and len(ids) == 1 and type(ids[0]) is str and ids[0] else None


class EpisodicMemory:
```
REPLACE:
```python
    return ids[0] if type(ids) is list and len(ids) == 1 and type(ids[0]) is str and ids[0] else None


# AD-1390 S1 (#1966): the whole-collection reads. EpisodicMemory._scan runs each one in a worker thread, on a reference
# it was given: they read rows and count, and touch no other state. The number of rows is that of the same read.


def _in_shard(metadata: dict, agent_id: str) -> bool:
    """Whether an episode's metadata names ``agent_id``; a list that cannot be read names nobody."""
    try:
        agent_ids = json.loads(metadata.get("agent_ids_json", "[]"))
    except (json.JSONDecodeError, TypeError):
        agent_ids = []
    return agent_id in agent_ids


def _all_rows(collection: Any) -> list[tuple[str, dict, str]]:
    """Every episode as (id, metadata, document), in the collection's order."""
    result = collection.get(include=["metadatas", "documents"])
    if not result or not result["ids"]:
        return []
    return list(zip(result["ids"], result["metadatas"], result["documents"]))


def _newest(rows: list[tuple[str, dict, str]], k: int) -> list[tuple[str, dict, str]]:
    """The ``k`` newest rows, newest first; rows with the same time keep their order."""
    return sorted(rows, key=lambda row: row[1].get("timestamp", 0), reverse=True)[:k]


def _newest_rows(collection: Any, k: int) -> list[tuple[str, dict, str]]:
    return _newest(_all_rows(collection), k)


def _newest_shard_rows(collection: Any, agent_id: str, k: int) -> list[tuple[str, dict, str]]:
    return _newest([row for row in _all_rows(collection) if _in_shard(row[1], agent_id)], k)


def _shard_size(collection: Any, agent_id: str) -> int:
    result = collection.get(include=["metadatas"])
    if not result or not result["metadatas"]:
        return 0
    return sum(1 for metadata in result["metadatas"] if _in_shard(metadata, agent_id))


def _store_stats(collection: Any) -> dict[str, Any]:
    """What ``EpisodicMemory.get_stats`` returns."""
    result = collection.get(include=["metadatas"])
    if not result or not result["metadatas"]:
        return {"total": len(result["ids"]) if result else 0}

    from collections import Counter
    intent_counts: Counter[str] = Counter()
    agent_counts: Counter[str] = Counter()
    success_total = 0
    outcome_total = 0

    for metadata in result["metadatas"]:
        outcomes = json.loads(metadata.get("outcomes_json", "[]"))
        agents = json.loads(metadata.get("agent_ids_json", "[]"))
        for o in outcomes:
            intent_counts[o.get("intent", "unknown")] += 1
            outcome_total += 1
            if o.get("success"):
                success_total += 1
        for a in agents:
            agent_counts[a] += 1

    return {
        "total": len(result["ids"]),
        "intent_distribution": dict(intent_counts.most_common(10)),
        "avg_success_rate": (
            success_total / outcome_total if outcome_total else 0.0
        ),
        "most_used_agents": dict(agent_counts.most_common(5)),
    }


class EpisodicMemory:
```

### Q-34: `src/probos/cognitive/episodic.py` (base `:1506`)

SEARCH:
```python
        self._store_write_lock = asyncio.Lock()
        self._store_tails: dict[str, list[asyncio.Event]] = {}  # AD-1340 R3: see _get_store_tails
```
REPLACE:
```python
        self._store_write_lock = asyncio.Lock()
        self._store_tails: dict[str, list[asyncio.Event]] = {}  # AD-1340 R3: see _get_store_tails
        self._scan_lock: asyncio.Lock | None = None  # AD-1390 (#1966): made by _get_scan_lock
```

### Q-35: `src/probos/cognitive/episodic.py` (base `:1829`)

SEARCH:
```python
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
```
REPLACE:
```python
        if self._client is not None:
            try:
                async with self._get_scan_lock():  # AD-1390: after the scan that is running
                    self._client.close()
            except Exception:
```

### Q-36: `src/probos/cognitive/episodic.py` (base `:2048`)

SEARCH:
```python
            raise TypeError("_store_write_lock must be an asyncio.Lock")
        return lock
```
REPLACE:
```python
            raise TypeError("_store_write_lock must be an asyncio.Lock")
        return lock

    def _get_scan_lock(self) -> asyncio.Lock:
        """AD-1390 (#1966): the lock of the whole-collection reads; made here, as tests build this class with ``__new__``."""
        lock = getattr(self, "_scan_lock", None)
        if lock is None:
            lock = self._scan_lock = asyncio.Lock()
        return lock

    async def _scan(self, read: Callable[..., Any], *args: Any, empty: Any) -> Any:
        """AD-1390 (#1966): ``read(collection, *args)`` in a worker thread, so the event loop keeps running meanwhile.

        ``read`` converts every row, about 0.5 s for 3,000 episodes, most of it without the interpreter lock. One scan
        runs at a time, in the order asked for. The lock does not order scans against ``store`` or eviction: one read
        sees a row or does not, as if it ran just before or after the write. The collection is taken under the lock, so
        a scan that waited past ``stop`` returns ``empty``. A cancelled caller frees the lock while its thread ends on
        its own; what that thread read is dropped.
        """
        async with self._get_scan_lock():  # AD-1390: one whole-collection read at a time
            collection = self._collection
            if not collection:  # AD-1390: stopped while this scan waited
                return empty
            return await asyncio.to_thread(read, collection, *args)

    def _episode_of_scanned_row(self, doc_id: str, document: str, metadata: dict) -> Episode:
        """AD-1390 (#1966): the row's episode, its AD-541e content hash verified and repaired as before.

        A repair writes the row's whole metadata back, and the loop ran since the worker read it. So a row whose hash
        does not match is read again here, and the repair starts from the row as it is now.
        """
        ep = self._metadata_to_episode(doc_id, document, metadata)
        stored_hash = metadata.get("content_hash", "")
        if not self._verify_on_recall or not self._collection or not stored_hash or compute_episode_hash(ep) == stored_hash:
            return ep
        now = self._collection.get(ids=[doc_id], include=["metadatas", "documents"])
        if not now or not now["ids"]:
            return ep  # removed since the scan: there is no row to repair
        metadata, document = now["metadatas"][0], now["documents"][0]
        ep = self._metadata_to_episode(doc_id, document, metadata)
        _verify_episode_hash(ep, metadata.get("content_hash", ""), metadata, self._collection)
        return ep
```

### Q-37: `src/probos/cognitive/episodic.py` (base `:4250`)

SEARCH:
```python
        Does NOT record activation access (fallback scan, not deliberate recall).
        """
        if not self._collection:
            return []
        count = self._collection.count()
        if count == 0:
            return []

        result = self._collection.get(
            include=["metadatas", "documents"],
        )
        if not result or not result["ids"]:
            return []

        # Filter to this agent's sovereign shard, sort by timestamp
        agent_episodes: list[tuple[str, dict, str]] = []
        for i, doc_id in enumerate(result["ids"]):
            metadata = result["metadatas"][i] if result["metadatas"] else {}
            agent_ids_json = metadata.get("agent_ids_json", "[]")
            try:
                agent_ids = json.loads(agent_ids_json)
            except (json.JSONDecodeError, TypeError):
                agent_ids = []
            if agent_id in agent_ids:
                document = result["documents"][i] if result["documents"] else ""
                agent_episodes.append((doc_id, metadata, document))

        # Sort by timestamp descending (most recent first)
        agent_episodes.sort(key=lambda x: x[1].get("timestamp", 0), reverse=True)

        episodes: list[Episode] = []
        for doc_id, metadata, document in agent_episodes[:k]:
            ep = self._metadata_to_episode(doc_id, document, metadata)
            # AD-541e: Content hash verification
            if self._verify_on_recall:
                stored_hash = metadata.get("content_hash", "")
                _verify_episode_hash(ep, stored_hash, metadata, self._collection)
            episodes.append(ep)
        # AD-1293 (#1200): after the k-cap, so an excluded episode shortens the
```
REPLACE:
```python
        Does NOT record activation access (fallback scan, not deliberate recall).
        """
        if not self._collection:
            return []
        episodes = [
            self._episode_of_scanned_row(doc_id, document, metadata)
            for doc_id, metadata, document in await self._scan(_newest_shard_rows, agent_id, k, empty=[])
        ]
        # AD-1293 (#1200): after the k-cap, so an excluded episode shortens the
```

### Q-38: `src/probos/cognitive/episodic.py` (base `:4346`)

SEARCH:
```python
        """Return the k most recent episodes."""
        if not self._collection:
            return []

        count = self._collection.count()
        if count == 0:
            return []

        result = self._collection.get(
            include=["metadatas", "documents"],
        )

        if not result or not result["ids"]:
            return []

        # Sort by timestamp descending
        paired = list(zip(result["ids"], result["metadatas"], result["documents"]))
        paired.sort(key=lambda x: x[1].get("timestamp", 0), reverse=True)

        return self._drop_security_anomalies(  # BF-984 (#1830): AD-607's recall verdict, after the exclusion
            self._drop_self_contradicted(  # AD-1293 (#1200)
                [
                    self._metadata_to_episode(doc_id, document, metadata)
                    for doc_id, metadata, document in paired[:k]
                ],
```
REPLACE:
```python
        """Return the k most recent episodes."""
        if not self._collection:
            return []
        rows = await self._scan(_newest_rows, k, empty=[])

        return self._drop_security_anomalies(  # BF-984 (#1830): AD-607's recall verdict, after the exclusion
            self._drop_self_contradicted(  # AD-1293 (#1200)
                [
                    self._metadata_to_episode(doc_id, document, metadata)
                    for doc_id, metadata, document in rows
                ],
```

### Q-39: `src/probos/cognitive/episodic.py` (base `:4405`)

SEARCH:
```python
        """BF-033: Return the total episode count for a specific agent."""
        if not self._collection:
            return 0
        count = self._collection.count()
        if count == 0:
            return 0
        result = self._collection.get(include=["metadatas"])
        if not result or not result["metadatas"]:
            return 0
        total = 0
        for metadata in result["metadatas"]:
            agent_ids_json = metadata.get("agent_ids_json", "[]")
            try:
                agent_ids = json.loads(agent_ids_json)
            except (json.JSONDecodeError, TypeError):
                agent_ids = []
            if agent_id in agent_ids:
                total += 1
        return total

    async def get_stats(self) -> dict[str, Any]:
        """Total episodes, intent distribution, average success rate, most-used agents."""
        if not self._collection:
            return {"total": 0}

        count = self._collection.count()
        if count == 0:
            return {"total": 0}

        result = self._collection.get(include=["metadatas"])
        if not result or not result["metadatas"]:
            return {"total": count}

        from collections import Counter
        intent_counts: Counter[str] = Counter()
        agent_counts: Counter[str] = Counter()
        success_total = 0
        outcome_total = 0

        for metadata in result["metadatas"]:
            outcomes = json.loads(metadata.get("outcomes_json", "[]"))
            agents = json.loads(metadata.get("agent_ids_json", "[]"))
            for o in outcomes:
                intent_counts[o.get("intent", "unknown")] += 1
                outcome_total += 1
                if o.get("success"):
                    success_total += 1
            for a in agents:
                agent_counts[a] += 1

        return {
            "total": count,
            "intent_distribution": dict(intent_counts.most_common(10)),
            "avg_success_rate": (
                success_total / outcome_total if outcome_total else 0.0
            ),
            "most_used_agents": dict(agent_counts.most_common(5)),
        }
```
REPLACE:
```python
        """BF-033: Return the total episode count for a specific agent."""
        if not self._collection:
            return 0
        return await self._scan(_shard_size, agent_id, empty=0)

    async def get_stats(self) -> dict[str, Any]:
        """Total episodes, intent distribution, average success rate, most-used agents."""
        if not self._collection:
            return {"total": 0}
        return await self._scan(_store_stats, empty={"total": 0})
```

### Q-40: `src/probos/cognitive/dreaming.py` (base `:280`)

SEARCH:
```python
        new_count = current_count - self._last_consolidated_count
        episodes = await self.episodic_memory.recent(k=min(new_count, 10))
```
REPLACE:
```python
        new_count = current_count - self._last_consolidated_count
        episodes = await self.episodic_memory.recent(k=min(new_count, 10))
        # AD-1390 (#1966): the two reads give up the loop, so another dream may have replayed some of these meanwhile
        # and moved the cursor. Only the episodes that are still new are kept; they are the newest, which come first.
        if self._last_consolidated_count + new_count != current_count:
            episodes = episodes[:max(0, current_count - self._last_consolidated_count)]
```

### Q-43: `src/probos/boot_camp.py` (base `:218`; new in v3)

SEARCH:
```python
            logger.debug("AD-638: Episode count failed for %s, treating as 0", agent_id)
            episode_count = 0
```
REPLACE:
```python
            logger.debug("AD-638: Episode count failed for %s, treating as 0", agent_id)
            episode_count = 0
        if state.graduated:  # AD-1390 (#1966): by another activity or the timeout, during the count
            return True  # nothing is graduated or emitted twice
```

### Q-44: `src/probos/cognitive/dreaming.py` (base `:3468`; new in v3)

SEARCH:
```python
                    idle_time >= self.idle_threshold_seconds
                    and time_since_last_dream >= self.dream_interval_seconds
```
REPLACE:
```python
                    not self._is_dreaming  # AD-1390 (#1966): a forced dream can start during the micro-dream
                    and idle_time >= self.idle_threshold_seconds
                    and time_since_last_dream >= self.dream_interval_seconds
```

### Q-41: `tests/test_ad1390_episode_scans_off_loop.py` (new file)

```python
"""AD-1390 S1 (#1966): the four whole-collection episode scans read off the event loop's thread.

A real ``EpisodicMemory`` over a real ``PersistentClient`` in ``tmp_path``. ``_Watched`` wraps the collection: it notes
the thread of each whole-collection ``get``, counts reads that overlap, and can hold a finished read on an event. No
test compares a measured time with a threshold; ``_GUARD_S`` only ends a test that would wait for ever.
"""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest

from probos.boot_camp import BootCampCoordinator
from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.config import BootCampConfig, DreamingConfig
from probos.consensus.trust import TrustNetwork
from probos.events import EventType
from probos.mesh.routing import HebbianRouter
from probos.types import DreamReport, Episode, EpisodeStoreOutcome, IntentMessage
from tests import test_bf938_ad607_recall_gate as gate
from tests.test_ad1357_context_manifest import AGENT_ID, _agent, _OneReply, _runtime

_T0 = gate._T0  # long ago, so BF-039's last-hour limit never sees these episodes
_GUARD_S = 30.0
_REPORT = {"intent": "report", "success": True}

_SCANS: dict[str, Callable[[EpisodicMemory], Awaitable[Any]]] = {
    "recent_for_agent": lambda em: em.recent_for_agent("agent-a", k=2),
    "recent": lambda em: em.recent(k=2),
    "count_for_agent": lambda em: em.count_for_agent("agent-a"),
    "get_stats": lambda em: em.get_stats(),
}


def _ep(episode_id: str, seconds: float, agents: list[str], *outcomes: dict[str, Any], **fields: Any) -> Episode:
    return Episode(
        id=episode_id, timestamp=_T0 + seconds, user_input=f"{episode_id} reported the coolant loop reading",
        agent_ids=agents, source="direct", correlation_id=f"corr-{episode_id}",
        outcomes=[dict(outcome) for outcome in outcomes or (_REPORT,)], **fields,
    )


def _mixed() -> list[Episode]:
    """Three agents, three episodes with one time, one self-contradicted episode, one with two outcomes."""
    return [
        _ep("e-0", 0, ["agent-a"]),
        _ep("e-1", 600, ["agent-b"]),
        _ep("e-2", 1200, ["agent-a", "agent-b"]),
        _ep("e-3", 1200, ["agent-a"], {"intent": "report", "success": False}),
        _ep("e-4", 1800, ["agent-a"], self_contradicted_channels=["notebook"]),
        _ep("e-5", 1200, ["agent-b"], {"intent": "scan", "success": True}),
        _ep("e-6", 300, ["agent-c"], _REPORT, _REPORT),
    ]


class _Watched:
    """The real collection, watched. With a ``release`` a whole-collection read is held after it has its rows."""

    def __init__(self, inner: Any, release: threading.Event | None = None) -> None:
        self._inner = inner
        self._release = release
        self._count_lock = threading.Lock()
        self._running = 0
        self.loop_thread = threading.get_ident()
        self.threads: list[int] = []
        self.peak = 0
        self.started = threading.Event()  # a held read has begun
        self.has_rows = threading.Event()  # a held read has its rows and waits for the release

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def get(self, *args: Any, **kwargs: Any) -> Any:
        if args or any(kwargs.get(name) is not None for name in ("ids", "where", "where_document", "limit")):
            return self._inner.get(*args, **kwargs)
        with self._count_lock:
            self.threads.append(threading.get_ident())
            self._running += 1
            self.peak = max(self.peak, self._running)
        try:
            if self._release is None:
                return self._inner.get(**kwargs)
            self.started.set()
            assert threading.get_ident() != self.loop_thread, "a held read on the loop's thread would stop the loop"
            rows = self._inner.get(**kwargs)
            self.has_rows.set()
            assert self._release.wait(_GUARD_S), "guard: the held read was never released"
            return rows
        finally:
            with self._count_lock:
                self._running -= 1


async def _until(predicate: Callable[[], bool]) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + _GUARD_S
    while not predicate():
        assert loop.time() < deadline, "guard: the awaited condition never held"
        await asyncio.sleep(0.01)


async def _some_turns() -> None:
    """Gives other tasks and threads the chance to do what they must not do."""
    for _ in range(20):
        await asyncio.sleep(0.01)


def _base_newest(em: EpisodicMemory, k: int, owner: tuple[Any, ...], include: bool) -> list[Episode]:
    """The base's two list scans, transcribed; ``owner`` is () for every agent."""
    result = em._collection.get(include=["metadatas", "documents"])
    rows = []
    for i, doc_id in enumerate(result["ids"]):
        metadata = result["metadatas"][i]
        if not owner or owner[0] in json.loads(metadata.get("agent_ids_json", "[]")):
            rows.append((doc_id, metadata, result["documents"][i]))
    rows.sort(key=lambda row: row[1].get("timestamp", 0), reverse=True)
    episodes = [em._metadata_to_episode(doc_id, document, metadata) for doc_id, metadata, document in rows[:k]]
    return [ep for ep in episodes if include or not ep.self_contradicted_channels]


@pytest.mark.parametrize("populated", [True, False], ids=["populated", "empty"])
async def test_each_scan_returns_what_the_base_returned(tmp_path: Path, populated: bool) -> None:
    async with gate._memory(tmp_path, _mixed() if populated else []) as em:
        for k in (1, 2, 4, 10):
            for include in (False, True):
                assert await em.recent(k, include_self_contradicted=include) == _base_newest(em, k, (), include)
                for agent_id in ("agent-a", "agent-b", "agent-c", "nobody", None):
                    got = await em.recent_for_agent(agent_id, k, include_self_contradicted=include)  # type: ignore[arg-type]
                    assert got == _base_newest(em, k, (agent_id,), include), (agent_id, k, include)
        counts = [await em.count_for_agent(a) for a in ("agent-a", "agent-b", "agent-c", "nobody")]
        stats = await em.get_stats()
        assert stats["total"] == em._collection.count()
    if not populated:
        assert (counts, stats) == ([0, 0, 0, 0], {"total": 0})
        return
    assert counts == [4, 3, 1, 0]
    assert stats == {
        "total": 7,
        "intent_distribution": {"report": 7, "scan": 1},
        "avg_success_rate": 7 / 8,
        "most_used_agents": {"agent-a": 4, "agent-b": 3, "agent-c": 1},
    }


@pytest.mark.parametrize("name", list(_SCANS))
async def test_a_scan_reads_the_collection_once_and_off_the_loop_thread(tmp_path: Path, name: str) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        watched = em._collection = _Watched(em._collection)
        await _SCANS[name](em)
        assert len(watched.threads) == 1
        assert watched.threads[0] != watched.loop_thread


async def test_the_loop_keeps_beating_while_a_scan_is_held(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        scan = asyncio.create_task(em.recent_for_agent("agent-a", k=10))
        try:
            await _until(watched.started.is_set)
            beats = 0
            for _ in range(50):
                await asyncio.sleep(0)
                beats += 1
            assert beats == 50 and not scan.done()  # the loop turned while the read was held
        finally:
            release.set()
            await asyncio.gather(scan, return_exceptions=True)
        assert {ep.id for ep in scan.result()} == {"e-0", "e-2", "e-3"}


async def test_one_scan_runs_at_a_time(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        scans = [asyncio.create_task(scan(em)) for scan in _SCANS.values()]
        try:
            await _until(watched.started.is_set)
            await _some_turns()
            assert len(watched.threads) == 1  # the others wait
        finally:
            release.set()
            results = await asyncio.gather(*scans, return_exceptions=True)
        assert not [result for result in results if isinstance(result, BaseException)]
        assert (len(watched.threads), watched.peak) == (4, 1)


async def test_scans_beside_stores_lose_no_write(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        stored = asyncio.Event()

        async def _keep_scanning() -> int:
            scans = 0
            while not stored.is_set():
                await em.recent(k=5)
                await em.count_for_agent("agent-a")
                scans += 2
                await asyncio.sleep(0)  # a scan that runs on the loop never yields: without this the base would hang
            return scans

        scanners = [asyncio.create_task(_keep_scanning()) for _ in range(2)]
        try:
            outcomes = [
                await em.store(_ep(f"w-{i}", 3600 + 60 * i, [f"writer-{i}"], {"intent": f"write-{i}", "success": True}))
                for i in range(12)
            ]
        finally:
            stored.set()
            scans = await asyncio.gather(*scanners)  # an error of a scan ends the test here
        assert outcomes == [EpisodeStoreOutcome.STORED] * 12
        assert all(count > 0 for count in scans)
        assert await em.count_for_agent("agent-a") == 4
        assert (await em.get_stats())["total"] == 19


async def test_stop_waits_for_the_running_scan_and_the_queued_one_returns_empty(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        running = asyncio.create_task(em.recent_for_agent("agent-a", k=10))
        tasks = [running]
        try:
            await _until(watched.started.is_set)
            queued = asyncio.create_task(em.count_for_agent("agent-a"))
            tasks.append(queued)
            await asyncio.sleep(0)  # the queued scan is past its own check and waits for the lock
            stopping = asyncio.create_task(em.stop())
            tasks.append(stopping)
            await _some_turns()
            assert not stopping.done()  # the client is not shut under the read
        finally:
            release.set()
            await asyncio.gather(*tasks, return_exceptions=True)
        assert {ep.id for ep in running.result()} == {"e-0", "e-2", "e-3"}
        assert queued.result() == 0 and len(watched.threads) == 1
        assert stopping.exception() is None and em._client is None


async def test_a_cancelled_scan_frees_the_lock(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        scan = asyncio.create_task(em.recent(k=10))
        try:
            await _until(watched.started.is_set)
            scan.cancel()
            with pytest.raises(asyncio.CancelledError):
                await scan
        finally:
            release.set()
        assert await em.count_for_agent("agent-a") == 4


async def test_a_dm_turn_reads_no_whole_collection_on_the_loop_thread(tmp_path: Path) -> None:
    episodes = [_ep(f"own-{i}", 600 * i, [AGENT_ID]) for i in range(3)]
    async with gate._memory(tmp_path, episodes) as em:
        watched = em._collection = _Watched(em._collection)
        agent = _agent(_runtime(episodic_memory=em), _OneReply("Within limits, Captain."))
        words = "coolant loop reading"
        result = await agent.handle_intent(IntentMessage(
            intent="direct_message", target_agent_id=AGENT_ID,
            params={"text": words, "captain_message": words, "from": "hxi_profile"},
        ))
        assert result.success is True
        assert watched.threads  # premise: the turn scans the collection
        assert watched.loop_thread not in watched.threads


async def test_a_hash_repair_keeps_a_change_made_during_the_scan(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, [_ep("e-0", 0, ["agent-a"])], verify_content_hash=True) as em:
        inner = em._collection
        [metadata] = inner.get(ids=["e-0"], include=["metadatas"])["metadatas"]
        stale = {**metadata, "content_hash": "0" * 64, "ad1390_note": "before"}
        inner.update(ids=["e-0"], metadatas=[stale])
        release = threading.Event()
        watched = em._collection = _Watched(inner, release)
        scan = asyncio.create_task(em.recent_for_agent("agent-a", k=5))
        try:
            # The worker holds the older row before it is changed; a scan that ended without one shows its error below.
            await _until(lambda: watched.has_rows.is_set() or scan.done())
            inner.update(ids=["e-0"], metadatas=[{**stale, "ad1390_note": "after"}])
        finally:
            release.set()
            await asyncio.gather(scan, return_exceptions=True)
        assert [ep.id for ep in scan.result()] == ["e-0"]
        [row] = inner.get(ids=["e-0"], include=["metadatas"])["metadatas"]
        assert row["content_hash"] == metadata["content_hash"]  # repaired
        assert row["ad1390_note"] == "after"


async def test_two_overlapping_micro_dreams_replay_each_episode_once(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, [_ep(f"n-{i}", 600 * i, ["agent-a"]) for i in range(3)]) as em:
        engine = DreamingEngine(HebbianRouter(), TrustNetwork(), em, DreamingConfig())
        dreams = await asyncio.gather(engine.micro_dream(), engine.micro_dream())
        assert sorted(dream["episodes_replayed"] for dream in dreams) == [0, 3]
        assert (await engine.micro_dream())["episodes_replayed"] == 0


async def test_a_memory_built_without_init_can_scan(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        bare = EpisodicMemory.__new__(EpisodicMemory)
        bare._collection = em._collection
        assert await bare.count_for_agent("agent-a") == 4


async def _camp_ready_to_graduate(
    em: EpisodicMemory, clock: list[float],
) -> tuple[BootCampCoordinator, list[EventType]]:
    """A camp with the default config whose one member meets every criterion; the store holds its five episodes."""
    trust = TrustNetwork()
    events: list[EventType] = []
    camp = BootCampCoordinator(
        BootCampConfig(), trust, em, lambda event_type, _data: events.append(event_type), clock=lambda: clock[0],
    )
    await camp.activate([{"agent_id": "crew-1", "callsign": "Wesley", "department": "engineering"}])
    for _ in range(3):
        await camp.on_agent_post("crew-1", "department")
    await camp.on_agent_dm("crew-1")  # like the posts, before the hour is over: no episode is counted yet
    trust.record_outcome("crew-1", True)
    clock[0] += 3601.0
    assert camp.is_enrolled("crew-1") and events == [EventType.BOOT_CAMP_ACTIVATED]  # premise
    return camp, events


def _camp_episodes() -> list[Episode]:
    return [_ep(f"c-{i}", 600 * i, ["crew-1"]) for i in range(5)]


async def test_two_overlapping_checks_graduate_an_agent_once(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _camp_episodes()) as em:
        camp, events = await _camp_ready_to_graduate(em, [1000.0])
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        checks = [asyncio.create_task(camp.check_graduation("crew-1")) for _ in range(2)]
        try:
            await _until(lambda: watched.has_rows.is_set() or all(check.done() for check in checks))
        finally:
            release.set()
            graduated = await asyncio.gather(*checks, return_exceptions=True)
        assert len(watched.threads) == 2  # premise: both checks began before the agent had graduated
        assert graduated == [True, True]
        assert events == [EventType.BOOT_CAMP_ACTIVATED, EventType.BOOT_CAMP_GRADUATION]
        assert not camp.is_active


async def test_a_timeout_during_the_count_is_the_only_end_of_the_camp(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _camp_episodes()) as em:
        clock = [1000.0]
        camp, events = await _camp_ready_to_graduate(em, clock)
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        check = asyncio.create_task(camp.check_graduation("crew-1"))
        try:
            await _until(lambda: watched.has_rows.is_set() or check.done())
            clock[0] = 1000.0 + 120 * 60
            assert not camp.is_enrolled("crew-1")  # another reader enforces the timeout
            clock[0] += 5.0
        finally:
            release.set()
            [graduated] = await asyncio.gather(check, return_exceptions=True)
        assert graduated is True
        assert events == [EventType.BOOT_CAMP_ACTIVATED, EventType.BOOT_CAMP_TIMEOUT]
        state = camp.get_state("crew-1")
        assert state is not None and state.graduated_at == 1000.0 + 120 * 60


async def test_an_idle_dream_does_not_start_beside_a_forced_one(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, []) as em:
        release, finish = threading.Event(), asyncio.Event()
        watched = em._collection = _Watched(em._collection, release)
        engine = DreamingEngine(HebbianRouter(), TrustNetwork(), em, DreamingConfig())
        dreams: list[str] = []

        async def _held_dream() -> DreamReport:
            dreams.append("full")
            await finish.wait()
            return DreamReport()

        engine.dream_cycle = _held_dream  # type: ignore[method-assign]
        scheduler = DreamScheduler(
            engine, idle_threshold_seconds=0.0, dream_interval_seconds=0.0,
            micro_dream_interval_seconds=0.0,  # a micro-dream is due on the first tick, whatever the clock's origin
        )
        scheduler.start()
        forced: list[asyncio.Task[DreamReport]] = []
        try:
            await _until(lambda: watched.has_rows.is_set() or bool(dreams))
            assert not dreams  # premise: the monitor's tick is still in its micro-dream
            forced.append(asyncio.create_task(scheduler.force_dream()))
            await _until(lambda: bool(dreams))
            release.set()
            await _until(lambda: scheduler._last_micro_dream_time > 0.0)
            assert dreams == ["full"]  # the tick went on past its micro-dream and started no second one
        finally:
            release.set()
            finish.set()
            await asyncio.gather(*forced, return_exceptions=True)
            await scheduler.stop()
```

### Q-45: `tests/test_episodic_chromadb.py` (base `:69`; new in v5, C4)

SEARCH:
```python
        assert result["measurement"]["status"] == "available"
        assert collection.calls == [("count", None)]
    finally:
```
REPLACE:
```python
        assert result["measurement"]["status"] == "available"
        # AD-1390 repoint (D9, #1966): the number comes from the rows of one read; count() is no longer called first.
        assert collection.calls == [("get", ["metadatas"])]
    finally:
```

### Q-46: `tests/test_episodic_chromadb.py` (base `:75`; new in v5, C4)

SEARCH:
```python
    assert memory.is_available is False
    assert (await service.get_memory_state("subject"))["episode_count"] == "unknown"
    assert collection.calls == [("count", None)]
```
REPLACE:
```python
    assert memory.is_available is False
    assert (await service.get_memory_state("subject"))["episode_count"] == "unknown"
    # AD-1390 repoint (D9, #1966): the number comes from the rows of one read; count() is no longer called first.
    assert collection.calls == [("get", ["metadatas"])]
```

### Q-47: `tests/test_episodic_chromadb.py` (base `:107`; new in v5, C4)

SEARCH:
```python
        assert result["measurement"]["population"] == "stored_agent_membership"
        assert collection.calls == [("count", None), ("get", ["metadatas"])] * 4
```
REPLACE:
```python
        assert result["measurement"]["population"] == "stored_agent_membership"
        # AD-1390 repoint (D9, #1966): the number comes from the rows of one read; count() is no longer called first.
        assert collection.calls == [("get", ["metadatas"])] * 4
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1966 (YYYY-MM-DD), AD-1390 S0 and S1 -- the log says where a call turn spends its time, and whole-memory scans no longer hold the event loop.**
- **Cause.** On a voice call a turn took about 14 s and the log had one number for all of recall. Four reads of episodic memory converted every episode on the event loop's own thread, about half a second each on the live store, and the whole vessel stood still meanwhile.
- **Change.** S0: each Captain DM writes one line, `AD-1390: dm stages`, with the milliseconds of each stage of the turn and how late the event loop ran during it. It is log-only and the model sees the same text. S1: `count_for_agent`, `recent_for_agent`, `recent` and `get_stats` read and sort in a worker thread, one at a time; a stop waits for the running one; two overlapping micro-dreams replay an episode once, two overlapping activities graduate a boot-camp member once, and the idle dream does not start beside a forced one. Restart; no UI change, no new setting. Tests: `tests/test_ad1390_call_turn_stages.py`, `tests/test_ad1390_episode_scans_off_loop.py`. Contract `prompts/ad-1390-s0-s1-where-a-call-turn-spends-its-time-and-episode-scans-off-the-loop.md`.
- **Not in this slice.** A turn still waits for its own scans. Slices S2 to S7 of the issue remain, among them fewer scans per turn and priority for the Captain's turn.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1966 -- AD-1390 S0 and S1: whole-memory scans run beside the event loop, one at a time (YYYY-MM-DD, #1966)
- **The rule.** A read of the whole episode collection runs in a worker thread, on a reference taken under one scan lock. Only reading, filtering, sorting and counting happen there; building episodes, repairing a hash and the recall verdicts stay on the loop.
- **Order.** Scans run one at a time, as before. They are not ordered against stores or eviction: one read sees a row or does not, as if it ran just before or after the write. A stop waits for the scan that runs, and a scan still waiting returns the empty result.
- **What gave up the loop.** A caller may no longer assume that nothing ran during such a read. Three did: `micro_dream` now drops the episodes another dream replayed meanwhile, the boot camp tests again after its count whether the member has graduated, and the dream monitor reads its flag again before an idle dream. The contract holds the census of all 35 call sites. A hash repair starts from the row as it is at that moment.
- **Where the time goes.** The stages of a Captain DM are kept in a context variable, never in the observation, with one scope for each cognitive cycle, and are written as one log line. A failed reading ends the measurement, never the turn. The lateness of the event loop comes from the BF-932 heartbeat.
- **Rejected.** A lock shared with the writers, which would make each write wait for a queue of scans; a private thread pool; a cached count per agent, which needs upkeep at every writer.

```

## 10. PR paragraph

> **Where a call turn spends its time, and episode scans off the event loop (Refs #1966, AD-1390 S0 and S1).** S0 writes one log line per Captain DM with the time of each stage (recall by step and Oracle tier, prompt assembly, tool setup, model) and the event loop's lateness during it; the observation and the prompts are unchanged, a turn inside another keeps its stages to itself, and a failed reading costs only the line. S1 moves the four whole-collection reads of episodic memory (`count_for_agent`, `recent_for_agent`, `recent`, `get_stats`) into a worker thread, one at a time. On a copy of the live store the worst gap in the loop's heartbeat during a scan went from 517 ms to 49 ms. A stop waits for the running scan, a hash repair starts from the current row, and overlapping micro-dreams replay an episode once. Two callers that relied on a read that never yielded now test their state again: the boot camp graduates a member once, and the idle dream does not start beside a forced one. Three existing expectations in `tests/test_episodic_chromadb.py` pinned a `count()` before each read; they now expect the one read, and the numbers they check are the same. No setting, stored format or UI changes. S2 to S7 of the issue remain.

## 11. What this does not change

- What any scan returns, the recall verdicts (BF-984), the AD-1293 exclusion, activation records and stored formats.
- `recall_by_intent`, `list_episodes`, `recall_by_anchor` and the eviction reads: some also read many rows on the loop. `recall_by_intent` filters in Chroma; `list_episodes` has no caller in a turn. They stay for S2.
- How many scans a turn makes, and the wait of a turn for its own scan (S2, S5).
- `sif.py`'s scan for `"__all__"`, which matches no episode (recorded on #1966).
- The BF-932 lines, the stall WARNING and their limits, and the sampler's setting.
- `agentic_loop.py`, `agentic_dispatch.py`, the perception code, the HXI routes and `ui/`.
- `MockEpisodicMemory`.
- Existing tests, except the three expectations of Q-45 to Q-47 (v5). The double in that file, `_Issue1370Collection`, keeps its `count()`.
- The boot camp's criteria, its config and its events' payloads; `force_dream` itself (#1820); the BF-932 clock stamps (#1670, section 12).

## 12. Tracking

| Tracker | Change |
|---|---|
| `PROGRESS.md` | Q-K1 |
| `DECISIONS.md` | Q-K2 |
| `docs/development/roadmap.md` | none (no BF) |
| Trackers in v5 | no change in C4: neither Q-K1 nor Q-K2 says anything about edits to existing tests |
| AD ledger | regenerated in C3 by `PY scripts/gen_ad_ledger.py`; C4 changes none of its inputs; regenerate it if the merge of main brings new tracker entries |
| #1966 | stays with S2 to S7; the orchestrator ticks S0 and S1 after the merge |
| #1820 | the `force_dream` follow-up of D17, already recorded there (comment 8048481679) |
| #1670 (v3) | one comment by the orchestrator, no new issue: BF-932's own `time.perf_counter()` stamps in `_run_cognitive_lifecycle` (`cognitive_agent.py:7943`, `:7945`, `:7963` on this contract's tree) are outside D13's containment, so a clock that raises there fails the turn, as on the base. Injected failures only. Smallest repair: take each stamp through a helper that returns None on `Exception`, never on a cancellation, and write no BF-932 line when a stamp is missing. #1670 is BF-932 itself and still open. |

## 13. Acceptance criteria

1. Red-before: C1's file 14 failed and 4 passed on the base; C2's file 13 failed and 5 passed on the C1 tree.
2. After C1 and C2 both files pass: 36 nodes.
3. Every mutant's red count equals its cell; the five controls are green.
4. F0, F1 and F2 are green, and no existing test was edited except the three D9 pins (Q-45 to Q-47). Every group of F0 and F1 runs before a gate, none left out. (v5) The gate of 2026-12-25 found group 71 red because it had not been run; this criterion was not met then.
5. `PY scripts/check_architecture_principles.py` reports nothing new.
6. The broad gate is green on the final tree (C4 and main merged), with a receipt.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
8. After the restart: a call turn writes one `AD-1390: dm stages` line whose intent id equals its `BF-932: dm turn` line, and no `BF-932: event loop blocked` WARNING names `episodic.py` at one of the four methods.
9. (v5) `tests/test_episodic_chromadb.py`: 22 passed on the candidate; the two controls of section 5 as listed.

**Counts for the build script:** 49 blocks (Q-1 to Q-47, Q-K1, Q-K2): 47 SEARCH/REPLACE, one hunk each, and 2 new files. Paths per commit: C0 1, C1 5, C2 4 (v3 adds `src/probos/boot_camp.py`), C3 2 (plus generated ledger files when they change), C4 2 (v5: the test file and this contract). New test functions 28 (14 and 14), nodes 36 (18 and 18). Existing tests edited 1 file, 3 nodes (2 functions, 3 expectations). Mutants 39 (25 in S0, 14 in S1), controls 5 (2 and 3). Red-before 14 of 18, then 13 of 18. F0 groups 3; F1 groups 96, files 480.

**Tests by slice:** `tests/test_ad1390_call_turn_stages.py` (S0) holds T1 to T11 and T23 to T25; `tests/test_ad1390_episode_scans_off_loop.py` (S1) holds T12 to T22 and T26 to T28.

**Block order note:** Q-42 stands between Q-30 and Q-31 and belongs to C1. Q-43 and Q-44 stand between Q-40 and Q-41 and belong to C2; Q-40 and Q-44 are both in `dreaming.py`. Q-45 to Q-47 stand between Q-41 and Q-K1, are all in `tests/test_episodic_chromadb.py`, and belong to C4. Q-30 and Q-42 are in `cognitive_agent.py`, so that file's blocks are Q-7 to Q-20, Q-30 and Q-42. No two blocks overlap; any order gives the same file.

## 14. Verified Against Codebase (2026-12-24)

`git rev-parse HEAD` in this worktree: `a3c1122f561870f57226f127021a30ad37739bf7`; `git status --short` was empty before this file.

| Claim | Evidence |
|---|---|
| The four scans and their `count()` | `episodic.py:4243-4295`, `:4343-4373`, `:4404-4462`; `count()` at `:4254`, `:4350`, `:4408`, `:4430` |
| The hash repair writes the row's whole metadata | `episodic.py:1190-1198`: `updated_meta = dict(metadata)`, `collection.update(ids=..., metadatas=[updated_meta])` |
| `stop()` drops the collection first and shuts the client last | `episodic.py:1806`, `:1829-1833` |
| The lazily made lock pattern | `episodic.py:2042-2050` `_get_store_write_lock` |
| `micro_dream` reads twice, then replays and moves the cursor with no await between | `dreaming.py:274`, `:281`, `:299-300` |
| The Captain-DM condition and the BF-932 line | `cognitive_agent.py:7941-7950` |
| The turn's end | `cognitive_agent.py:8389-8395` |
| The recall steps in order | `cognitive_agent.py:12139` anchor, `:12212` count, `:12390` after the weighted recall, `:12403` and `:12435` Oracle, `:12579` event log, `:12651` probe, `:12669` transcript |
| The prompt, tool loop and model | `cognitive_agent.py:4272`, `:4682`, `:4883` |
| The run-start hook | `cognitive_agent.py:5274`, `:5288`; forwarded at `agentic_dispatch.py:4509` when `recording_enabled`; called at `agentic_loop.py:1619` |
| The Oracle's tiers | `oracle_service.py:707-812`; semantic, graph and health run whenever they are active, the others only with their store |
| The heartbeat | `loop_stall.py:153-162`; `_tick_s = threshold_s / 4.0` at `:120` |
| The failing-handler rule | `step_timing.py:36-43` |
| The one place where production starts a lifecycle for an intent (v2) | `cognitive_agent.py:7893` in `_run_cycle_bound_lifecycle`, called at `:8607` and `:8631`. The other caller, `_run_recreation_turn` (`:8425`), runs inside it, for a `move_required` intent |
| The bind and reset pattern D14 follows (v2) | `cognitive_agent.py:7890`, `:7906-7907`; `cycle_trace.py:81-93` `cycle_scope` |
| Who can nest a lifecycle inline (v2) | `intent.py:1194`, `:1229`, `:1455`; `cognitive_agent.py:2305`, `:2341-2362`, `:2494`, `:8573`; `agentic_dispatch.py:1659`, `:1661`; `tools/adapters.py:87` |
| Who starts a full dream (v2) | `dreaming.py:3379-3409`, `:3417`, `:3483`; `counselor.py:2756-2757`; `commands_memory.py:93`; `surgeon.py:82`; step 0 at `dreaming.py:498` |
| Tests run without a sampler unless they ask | `tests/conftest.py:226-247` |
| The graduation tests its state before the count and not after (v3) | `boot_camp.py:206`, `:216`, `:241`; `_graduate_agent` (`:320-347`) and `_emit` (`:349-355`) await nothing |
| Who else ends the camp during the count (v3) | `boot_camp.py:98`, `:304-316` (`is_enrolled` enforces the timeout), `:248-278` |
| Who reports activities (v3) | `proactive.py:4365` (post), `:5223` (DM); nobody else in `src` calls `on_agent_post`, `on_agent_dm` or `check_graduation` |
| Default criteria (v3) | `config_models/crew.py:28-47`: 5 episodes, 3 posts, 1 DM, trust 0.55, 60 minutes, timeout 120 |
| The monitor's flag test, its micro-dream, the scan's second test, the idle dream (v3) | `dreaming.py:3417`, `:3425-3426`, `:3451`, `:3467-3474`; without a procedure store or a model client the scan returns at once (`:2576`) |
| A full DM turn reaches the Oracle tier at trust 0.95 and the graph-only lookup with no trust | `tests/test_ad1357_context_manifest.py:225-262`, `:1025-1040` |
| The stub executor pattern | `tests/test_ad1165_turn_promotion.py:1110-1203` |

**How the windows were found:** Grep over `tests`, `scripts` and `src` for (1) `(cognitive_agent|episodic|oracle_service|dreaming|step_timing|loop_stall)\.py`, (2) `getsource(` of the changed functions and classes, (3) `recent_for_agent|count_for_agent`, `get_stats`, `.recent(` on an episodic memory, (4) `EpisodicMemory\(`, (5) `_decide_via_llm|_recall_relevant_memories|_maybe_run_conversational_agentic|_run_cognitive_lifecycle|hxi_profile`, (6) `oracle_service|OracleService` and `micro_dream|force_dream|dream_cycle`. Further tests scan the source tree by glob for other subjects (Grep `rglob\(|walk_packages|glob\(.\*\*/\*\.py`); those that name a changed file are in F1.

**v2, groups 80 to 90:** Grep over `tests` for `rglob("*.py")`, `glob(...*.py)`, `walk_packages`, `iter_modules`, `os.walk(`, `ls-files` and the shared census helpers (`src_sources`, the AD-1343 census, the two memo helpers). Each hit whose root is `src/probos`, or the whole test tree, and that was in no group is now in one: 53 files. The other two, `ad541c_retrieval_practice` and `dream_step_7e`, set `_last_consolidated_count`; the rest that name it (`ad567d_dream_provenance`, `dream_step_7f`, `dreaming`, `fallback_learning`) were there already. The 109 test files under `tests/` itself that name a changed file, or read a changed class or module with `getsource`, were already in F1. Left to the broad gate: scans rooted in one other package (`config_models`, `consensus`, `audio`, `ablation`), `ad1270f_impact_selector` (it lists file names and reads none of the changed ones), and `tests/research/test_compression_ratio_harness.py` and `tests/benchmarks/test_locomo_episodic.py`, which name a changed file and lie outside `tests/test_*.py`.

**S0's line and its cost.** Example: `AD-1390: dm stages intent=1f0c22aa agent=counselor_co total_ms=14435 late_ms=2210 stages=anchor=12/0 strategy=3/0 count=510/40 weighted=2300/900 oracle_episodic=... after=35/0` (values invented). At most 23 stages, about 600 characters, once per Captain DM (a call greeting is one too). A mark is two clock reads and a dictionary update, on the order of microseconds, about 20 per turn. The heartbeat gets one subtraction and one addition four times a second. A turn that raises, or that ends in the compound-replay early return, writes no stage line; its BF-932 line is there.

**How to read it:** `strategy` holds the AD-604 hop recall and the tier choice; `weighted` the fallbacks and the merge of anchor results; `framing` the rendering of the Oracle's text and the procedure count; `event_log` the rendering of memories with their event-log check; `probe` also the cross-agent recall (both off by default); `system_prompt` everything between assembly and the tool loop; `model` the tool loop with its tool runs, or the single call; `after` the checks that follow. Lateness is a lower bound: each stall counts up to one tick less (250 ms at the default threshold), and Windows' timer adds up to about 16 ms per beat, a few percent of the time.

**Executed while drafting:** read-only commands only: `git rev-parse`, `git log`, `git status`, `gh issue view 1966`, grep, ls, file reads and two web searches. No pytest, no import of the package, no script, no scratch file. Every count above is from reading the test code in Q-31 and Q-41.

**Executed for v2:** again read-only commands only: Grep, Glob and Read over this worktree, the staged candidate and the round 1 probes, `git status`, `git log`, `gh issue view 1820`, `gh issue view 1523`, `gh issue list` and `gh search issues`. No pytest, no import, no script. The round 1 results quoted here (`[6, 0]`, 276 and 104 lines) are the reviewer's, and v1's windows and mutation campaign ran at the orchestrator's; v2's new counts come from reading.

**v3, groups 91 to 96:** Grep over `tests` for `boot_camp|BootCamp|on_agent_dm` (31 Python files; 2 of them, `ad1433_eventtype_members.py` and `bf934_world.py`, are helpers and no test modules), for `DreamScheduler|force_dream|stop_gracefully`, and for the names of the census callers. Every `test_*.py` file of the first search is in F1 now. From the other two, the files that no group had and that run a changed or censused caller were added. Left to the broad gate: `ad738g_s2_kokoro_prewarm`, which has a scheduler double of its own. `scripts` holds no reader of `boot_camp.py` and no caller of the four methods.

**Executed for v3:** read-only commands only: Grep, Glob and Read over this worktree, the staged candidate, the round 2 report and its boot-camp probe; `git status`; `gh issue view 1820`, `gh issue view 1670`, `gh issue list`. No pytest, no import, no script. The round 2 results quoted here (two graduations against one, 1.2 microseconds, 13 reads) are the reviewer's, the first re-run by the orchestrator; v3's counts come from reading. T28's defect was found by reading and has not been reproduced by a probe.

**v5 (2026-12-25):**

| Claim | Evidence |
|---|---|
| The three pins and the double | `tests/test_episodic_chromadb.py:69`, `:75`, `:107`; `_Issue1370Collection` at `:18-29`, with `count()` at `:22` |
| The file is the same on the contract's base, main `3c85daf0`, the gated head `d85c4585` and main `138cdf16` | `git ls-tree` on the last three: blob `24ab4d7e` each; `git diff --stat` from `a3c1122f` to `3c85daf0` on it is empty |
| Each SEARCH of Q-45 to Q-47 matches once | Read of lines 1 to 111 and Grep: the `"status"` line only at `:68`, the `"population"` line only at `:106`, the one-item `count` list only at `:69` and `:75`, and `:75` alone follows the `"unknown"` line |
| The candidate's one read per count | `_shard_size` and `_store_stats` in `episodic.py` at `d85c4585`, `:1426-1437`; run by `_scan`, `:2135-2148` |
| No other candidate touches the file | The late-greeting branch changes `routers/agents.py`, `threads/__init__.py` and one new test (`git diff --stat`); the block list of AD-1436's contract v2a does not name it; `138cdf16` adds nothing under `src/` or `tests/` to `3c85daf0` |
| 22 nodes | 21 test functions, one of them with two parameters |

**Executed for v5:** read-only commands only: Grep and Read over this worktree, the gated tree and main's copy; `git diff`, `git log`, `git show`, `git ls-tree`, `git status`, `gh issue view 1966`. No pytest, no import, no script. The gate's counts and the two results marked "run by the orchestrator" in section 5 are the orchestrator's; the results marked "to run" come from reading.

## 15. Absence Verified (2026-12-24)

```
CLAIM: no caller of the four scans except micro_dream, check_graduation and the dream monitor relies on no
       interleaving (v3; v2 claimed it for micro_dream alone and was wrong)
RUN:   Grep `\.(count_for_agent|recent_for_agent|get_stats|recent)\(` over src and scripts, and the four names without a
       dot or a bracket (which finds tools/recall_artifact_tool.py:358, a getattr); then a read of each function
       around a hit and of its callers, for state read before the await and used after it
FOUND: 35 call sites, all in the census of section 4; other hits are other classes (journal, participant index, ward
       room, records store, task scheduler, clinical telemetry, counselor history); scripts: none
HOLDS: yes, by reading, for the functions around the calls and their direct callers

CLAIM: no test holds the text of the two conditions that Q-43 and Q-44 change (v3)
RUN:   Grep `_monitor_loop|idle_time >= self\.idle` and `boot_camp\.py` over tests
FOUND: test_bf930_speech_defers_idle_dream.py:94 and test_bf1002_full_dream_complete_event.py run the loop;
       test_ad1270_boot_camp_lifecycle.py:235 reads boot_camp.py for clock calls only
HOLDS: yes

CLAIM: no test or script holds the text of the Captain-DM condition that Q-12 moves
RUN:   grep -rnF 'intent.params.get("from") == "hxi_profile"' src tests scripts
FOUND: cognitive_agent.py:7941 only
HOLDS: yes

CLAIM: the new names are free
RUN:   grep -rn "ad1390|AD-1390|TurnStages|begin_stages|loop_late_ms|_scan_lock|_newest_rows|_store_stats|_shard_size|_in_shard" src tests scripts
FOUND: cycle_cause.py:18 and test_ad1393_s1a_cycle_causes.py:98 (the reserved word `call`); unrelated test names in five files
HOLDS: yes

CLAIM: apart from the three nodes of section 1d, no test pins the `count()` that D9 dropped (v5; v4 claimed here that no
       test calls one of the four scans on a memory with a mocked collection, which was wrong)
RUN:   Grep `setattr\([^,]+,\s*"_collection"` over tests, which v4's grep for `_collection = ` could not see; Grep
       `\("count", None\)|calls == \[\("(count|get)"` over tests; a read of the hits
FOUND: two doubles set by monkeypatch: test_episodic_chromadb.py:96 (repointed) and test_ad1259_one_source_of_truth.py:303
       (asserts no order and no `count`); a third is handed over by a stub client, test_episodic_chromadb.py:43-54
       (repointed); test_ad1340_s1_eviction.py:484, :491 pin the eviction; test_ad1187_agent_work_pull.py is another store
HOLDS: yes, as far as text search shows; the full gate of 2026-12-25 found the same three nodes and no other

CLAIM: no test pins a statement index or a fixed-size text window of a changed function
RUN:   grep for `[a:b+N]` slices in tests (18 files) and for `getsource(` of the changed names (9 hits)
FOUND: none of the 18 files reads a changed source file; the 9 hits look for literals or their order
HOLDS: yes, as far as text search shows

CLAIM: nothing else in cognitive_agent.py treats sender "hxi_profile" and "captain" differently in the observation
RUN:   grep -n "hxi_profile" and grep for `"captain"` in cognitive_agent.py
FOUND: `:451` a comment, `:7941`, `:13172`, `:13187` (both senders named together); `_from_captain` reads author_id
HOLDS: yes; T10 rests on it

CLAIM: no production path runs a whole lifecycle inline inside a Captain DM (v2, D14)
RUN:   Grep `\.handle_intent\(` and `(intent_bus|bus)\.(send|broadcast|request)\(` over src/probos
FOUND: 10 calls of handle_intent apart from super() and docstrings; of the send and broadcast sites, inside a turn
       only cognitive_agent.py:2305 (send, answered without a lifecycle), the tool loop's broadcasts and those of
       utility agents' own actions
HOLDS: yes, as far as those names reach and by the role of each file (not each of them was read through); the design
       does not depend on it

CLAIM: own_stages and _logger are free names (v2)
RUN:   Grep `own_stages` over src, tests, scripts; a read of step_timing.py
FOUND: none
HOLDS: yes
```

**Not verified:** anything by execution. In particular: that the 18 stages of T1 appear in exactly that order (read from the code); that Chroma's `update` keeps an extra metadata key (T20 writes the whole row each time, so it does not depend on merging); how long a write on the loop can wait inside SQLite for a running read (the probe saw no error; the base had no such overlap).

## 16. Prior Art and Blind Spots

**Internal.** BF-932 (#1670) gave the sampler, the `dm turn` line and `emit_line`; S0 extends them rather than adding a second measure. BF-932 D1 (`loop_yield.py`) makes long loops yield; it does not help here, because one Chroma call is the long step. AD-818a runs migration pages through `asyncio.to_thread`: the same method, in the same module.

**External.**
- [Chroma cookbook, system constraints](https://cookbook.chromadb.dev/core/system_constraints/): a local client is thread-safe, and not safe for several processes that write to one path. Adopted: threads, one process.
- [Chroma v0.4 notes](https://trychroma.com/project/0.4.0): a coarse lock makes queries safe beside updates and additions. It supports D8's rank 1: ordering writes behind scans again would add nothing.
- [New Relic's event loop diagnostics](https://newrelic.com/blog/apm/python-event-loop-diagnostics) and [loopmon](https://pypi.org/project/loopmon/1.0.1/): lateness is measured by a sleeping task and charged to the transaction that ran. Adopted in shape: our heartbeat already sleeps; S0 charges its lateness to stages.
- Considered, deferred: Chroma's asynchronous client (it needs a server process); per-callback attribution through asyncio debug mode (too costly for a live vessel). No project in `docs/research/reference-projects.md` that is overdue on 2026-12-24 bears on this slice.

**Blind spots.**
- The issue asks for speed; S1 alone makes a turn wait no less for its own scan. The gain for the caller comes when other work's scans no longer stop the turn, the voice frames and the heartbeat. S0's line will show how much of recall was lateness, and so what S2 is worth.
- (v2) A context variable is inherited by whatever runs in the context, so it needs a scope at the same place as its owner. AD-1360 had solved this for the cycle id at the same call; v1 did not follow it.
- Moving the read off the loop widens windows that were zero. Five were found and handled: the hash repair, the micro-dream cursor, `stop()`, and in v3 the boot camp's graduation and the dream monitor's flag. v1 and v2 asked whether a caller kept its *result* in a local; the right question is what the caller had *read before* the scan. A caller added later must not assume the old behaviour; `DECISIONS.md` says so.
- (v5) D9 dropped a store call, and v1 to v4 looked for tests that check the scans' results, not for tests that record the calls. A double can also be put in place by `monkeypatch.setattr` or by a stub client, which a search for an assignment does not see.
- The default thread pool is shared. A burst of other `to_thread` work could make a scan wait for a thread. On the base it would have waited for the loop.
