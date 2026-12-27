# AD-1379 slice 2: a full dream reports in shadow what idleness would do to skill levels, and lowers none

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.1, after review round 1; section 16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.2, after review round 2; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.3, after review round 3; section 18)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.4, after review round 4; section 19)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.5, after review round 5; section 20)
**Status:** v1.5, ready for the rebuild of C0 and C3, and for review round 6 (text only). I executed nothing: every line, count and red or green below comes from reading, except the results that sections 16 to 20 name. **Owning issue:** #1945 (AD-1379), which stays with the backlog after this slice for the Captain's ruling and slice 3. The authored part of the commit body ends with `Refs #1945.`
**Dependencies:** AD-1379 S1 (merges first), BF-1018 and AD-1375 (the vessel clock), AD-1341 S5 (the pattern of an optional dream step). Gates in one batch with `prompts/bf-1145-only-one-full-dream-runs-at-a-time.md`, whose commit goes first.
**Base:** the tree at `G:\tmp\bld-ad1379s1-m2` (main, the batch that gates now, slice 1). Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** AD-1379, existing. No new AD, BF or issue (ceiling, run today: AD-1435, from `git log --all`; not used).
**Kind:** one slice. **Size:** four existing product files, 9 blocks; one new product file. One new test file, 26 nodes. Three existing test files, 1 block each. One setting, off by default.
**Text:** new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

Whether a skill should fade with disuse is the Captain's ruling, and he has no evidence to rule on. The one piece of code for it, `check_decay` (`skill_framework.py:1636`), has no caller and must not get one: it counts a stasis as idleness, and it lowers a level again on every run for the same idle time (S1's contract, section 1).

This slice collects the evidence. Once per full dream, behind a switch that is off, a reader works out which levels idleness **would** lower on the vessel clock, and stores the answer. It writes no level.

## 2. Decisions

S1's sections 2.3 to 2.5 stand. Two of its details change here, with the reason: the switch's name and place (2.4), and how often a new row is written (2.2).

### 2.1 Which store holds the report

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **A table `skill_decay_shadow` in `skills.db`, written by `AgentSkillService`** | It sits beside the records it is about: one file, one backup, and reset tier 2 clears both together, which is right because the evidence is about that crew. The only guard that moves is `store-baseline.yaml`, by one line |
| 2 | Its own file, as `belief_shadow.db` and `deliberation_shadow.db` have | The pattern for a store with its own retention. Here it adds a store class, a declaration, two reset lines and two census counts for a few rows a week |
| 3 | A row in the event log | **Refused.** It keeps 7 days (`config_models/core.py:148`) and the ruling needs about 30. Its ten newest rows also go into crew prompts as recent events (`proactive.py:2358-2367`), so a report nobody has ruled on would reach the crew |
| 4 | A log line only | No evidence over time |

**The table is made at the first report,** not at start: with the switch off, `skills.db` is byte for byte what S1 leaves.

**Why the baseline row and not a declaration.** The store checker says that touching such a store is the moment to declare it. A declaration states backup, restore and retention for all of `skills.db`, which is a review of its own. The last tables added to a listed module took the same way (`trust_key_merges`, `nature_clearances`). Considered, deferred.

### 2.2 One row per answer, not per dream

An idle ship dreams about every ten minutes (`dream_interval_seconds`, 600), so one row per dream is up to 144 a day that say the same.

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **A dream whose answer equals the newest row's adds one to that row's `cycles` and moves its `last_wall`; another answer is a new row** | Every full dream whose report is stored is counted (2.9), nothing is ever deleted, and the table reads as a history: from when to when each answer held |
| 2 | One row per dream, old rows deleted | Needs a retention setting and deletes evidence |
| 3 | One row per dream, all kept | Thousands of equal rows |

The answer is, per record: agent, skill, level now, level it would have, and level it would have on the wall clock. Idle days are not part of it, because they change all the time; the row keeps them as they were when the answer first appeared.

**An empty answer is stored too.** A row that says "nothing would drop" is evidence; no row would not say whether the reader ran.

**The columns:** `id`, `first_wall`, `last_wall`, `cycles`, `examined` (records above FOLLOW and not suspended), `stases` (how many the clock knew), `would_drop`, `spared`, `answer`, `detail`. `stases` is there because a clock that could not start holds no stasis and measures wall time (`cognitive_services.py:673-678`): a row with 0 on a ship that has been stopped must not be trusted.

**Who reads it.** Turned on, a new row is normally followed by one INFO line in the log. The table is the record, not the log. For the ruling, a read-only query, which I bring to the Captain with a recommendation after about 30 active days:

```sql
SELECT datetime(first_wall, 'unixepoch'), datetime(last_wall, 'unixepoch'), cycles, examined, stases, would_drop, spared, detail
FROM skill_decay_shadow ORDER BY id;
```

No route, panel or method for it: until the ruling nobody else needs one.

### 2.3 Where in the dream the reader runs

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **Step 0c, right after the Ship's Archive step and before the return for a dream without episodes** | It reads skill records, not episodes, so a dream with no episodes must still count. It also runs before Step 3, where dream reinforcement would reset idle times once it is wired |
| 2 | Beside memory ageing (Step 12) | Same clock, but skipped when there are no episodes, and after Step 3 |
| 3 | The callback after a dream | It is a plain function, so the write would need a task of its own |

It follows AD-1341 S5 exactly: an attribute that is None by default, a setter, one call, and one line in `finalize.py` that wires it when the switch is on. It runs for every full dream, whoever asked for it.

**Beside the other item of the batch.** This slice touches `dreaming.py` at `:112`, `:252` and `:510`, all in `DreamingEngine`. The admission guard touches `:3262`, `:3386-3396` and `:3480-3490`, in and before `DreamScheduler`. No SEARCH of one contains a line of the other. The guard also makes the count right: with it, no two full dreams write a row at once.

### 2.4 The switch

`dreaming.skill_decay_shadow_enabled`, false. S1 named it `skill_decay.shadow_enabled`; one field in the existing section saves a new model and says where the step runs. When decay goes live in any form, it gets its own section.

It is classified as a research treatment, as the other shadow trials are. Not added to `config/system.yaml`: that file is the operator's own on many checkouts, and the default is what we want.

### 2.5 The rule

One level per whole decay period idle, never below FOLLOW: `check_decay`'s own rule, from the level stored now. Because nothing is written, two runs give the same answer.

| Case | Answer |
|---|---|
| Idle time | `active_age(clock, last_exercised, now)`: a stasis adds 0 |
| The wall figure | `active_age(None, ...)`, stored beside it |
| Listed | a record that would drop, on the active or only on the wall figure. `would_be` equal to `level` means spared because the stasis was left out |
| A decay period of 0 or less | never fades. The manifest allows 0 (`skill_manifest.py:50-54`) and `check_decay` would divide by it. A stored 0 now stays 0 over a restart (2.8) |
| `last_exercised` in the future | not idle |
| No exercise on record, level above FOLLOW | counted from `last_exercised`, which then is when the level was given |
| `last_source` | the source whose own time is the record's `last_exercised`; else null. A level change moves that time too, and then nobody knows |
| No clock, or no skill service | nothing is stored |

### 2.6 S1's two documentation items (R3-1, R3-2)

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **Four small blocks in S1's contract, in the contracts commit** (R-1 to R-4) | Whoever reads the rule reads it right, in the place where it stands |
| 2 | A note in this contract | S1's text would stay too broad, and nobody would look here |

### 2.7 Standing decisions

| Decision | How S2 stays on the right side |
|---|---|
| SD-5, memory is never deleted | No row is deleted, no level is lowered |
| SD-12, SD-13, honesty | The report says what would happen and says that nothing did. It says how many stases the clock knew, and it does not guess a source |
| SD-15, shadow until the Captain rules | Off by default, and it decides nothing when on |

**What needs the Captain:** nothing to build or merge this. Later, his word to turn it on, then the ruling of S1's section 2.4. My recommendation for the first: on, once the batch is on the vessel. It adds one read and one small write to a full dream.

### 2.8 A stored decay period of 0 stays 0 (SF1)

`SkillRegistry` reads a definition back with `row["decay_rate_days"] or 14` (base `:1251`), so a skill that never fades becomes one that fades in 14 days after every restart. An operator can make such a skill today: `routers/skills.py:417` takes any whole number, and the manifest allows 0.

| Rank | Option | Correctness and safety | Compatibility and fit | Reversal and cost |
|---|---|---|---|---|
| **1, chosen** | **(A) Only a missing period reads as 14** | The stored value is what everyone gets, before and after a restart | One line where the row is read; no built-in definition uses 0 | One revert; 2 nodes, 2 mutants |
| 2 | (B) The reader takes the period from the raw column | The report would be right and the library would still show 14 | Two sources for one fact, and SQL of the registry in the record service | More code for less |
| 3 | (D) Refuse 0 where a definition comes in | Consistent, but it takes away a value the manifest names as legal and leaves stored zeros wrong | Changes two entries and a rule | Small |
| 4 | (C) Declare it and file it | The Captain's evidence would name a drop for a skill that never fades. One line repairs it | none | none |

**Everyone who reads the field** (Grep `decay_rate_days` in `*.py`, `*.ts`, `*.tsx`), and what a stored 0 gives them after a restart:

| Reader | Before | Now |
|---|---|---|
| `routers/skills.py:39`, `:391` (registry and library answers) | 14 | 0, as before the restart |
| `SkillLibrary.tsx:133`, `:165` | the form took 14, and saving any edit wrote 14 over the 0 | 0 goes back unchanged; the page shows the period nowhere |
| `check_decay` (`:1653`) | 14 | it divides by 0 and raises, as it already did before a restart. Nothing calls it, and it must not get a caller as it is; its census row now says this too (Q-8) |
| `decay_candidates` (this slice) | a false drop | no period, so not listed |
| `register_skill` (`:1281`) | writes the value it is given | the same |

**Where the meaning stands:** nowhere on the base. The comment of `SkillDefinition.decay_rate_days` now says it: 0 or less, the skill does not fade.

### 2.9 The report is written on a connection of its own (SF2)

In v1 the report used the service's shared connection. When its commit failed, the transaction stayed on that connection and kept `skills.db` locked for everyone until some later commit.

**Who writes over the shared connection today** (read in `AgentSkillService`; no lock anywhere in the class):

| Writer | Used by | Shape |
|---|---|---|
| `_upsert_record` (`:1876`) | acquire, level change, exercise, suspend, `check_decay` | execute, then commit |
| `add_development_goal` (`:1760`), `clear_development_goal` (`:1796`) | goals | the same |
| `_save_qualification_record` (`:2008`) | start and evaluate a qualification | the same |
| `start` (`:1441`) | startup | alone |

Between its execute and its commit each of them gives way to other tasks. So a rollback of the report on that connection could undo another writer's change, and that writer would then commit nothing and report success.

| Rank | Option | Correctness and safety | Compatibility and fit | Reversal and cost |
|---|---|---|---|---|
| **1, chosen** | **(B) A connection of its own for each report, given up in `finally`** | A report never writes on the shared connection. So undoing one cannot undo another writer's change, and another writer's commit cannot store one | The same factory; no other writer changes. `skills.db` already has two connections, the registry's and the service's | One revert; 1 node, 1 mutant. Cost: one file opened per full dream |
| 2 | (A) Rollback on the shared connection, with a lock over all writers | Right only if all four writers take the lock; one that is added later without it loses data in silence | Changes four existing writers for an optional report | Large for its use |
| 3 | (C) A rollback without the lock | Frees the file and can lose a skill record | Small | Unsafe |
| 4 | (D) A savepoint on the shared connection | It undoes the report's rows and keeps the lock, and another writer's statement may stand inside it | Small | Does not repair it |

**What stays the same.** With the switch off this slice makes no connection and no table (only `save_decay_shadow` makes either). The lock setting is sqlite3's default, as on the shared connection. The store registry and the store census count modules and tables, not connections: one file, one table, no new row. The reads (`decay_candidates`) stay on the shared connection.

**What the code guarantees:**

1. Every write of a report is on a connection of its own, never on the shared one.
2. Once that connection is made, `save_decay_shadow` gives it up in a `finally`. Whether that succeeds is not promised.
3. A report is one INSERT or one UPDATE, then one commit. So its row is stored whole or not at all, and `cycles` counts the reports that were stored. The table is made first, so an empty table can remain.
4. When the step raises an `Exception`, the dream logs the WARNING of Q-3 and goes on. A cancel is not an `Exception`, and that handler does not catch it.

**What two tests show, each for its own case.** U14: after a commit that a reader refused, another connection can write, and the next dream counts from what was stored. U16: a dream cancelled at its UPDATE stored nothing, and one cancelled at its COMMIT stored the whole row. So `cycles` can count a dream that was cancelled. That row is still true, because the dream did find that answer.

**What this contract does not promise:** whether or how long `DreamScheduler.stop()`, a pause or a shutdown waits for a report, in the monitor's dream or in a forced one; what is logged when a dream is cancelled or when giving up the connection fails; when the lock on `skills.db` is free again after such a failure.

## 3. Operation order and commits

The batch's order stands in the other contract, section 3: C0 contracts (with R-1 to R-4), C1 the guard, **C2 this slice**, C3 both trackers, one gate, one PR.

| Step | What |
|---|---|
| F0 | on C1: write Q-9's file only and run it: 26 failed, 0 passed |
| C2 | Q-1 to Q-12, then the generated files of section 6. Subject: `skills: a full dream reports in shadow what idleness would do to skill levels`. Body ends `Refs #1945.` |
| Checks | section 8, F1, the mutation table, the review |

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`.

**May not:** wire or change `check_decay`; write a level; add a route, an event or a prompt line; edit `config/system.yaml`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0 other than 26 failed; an existing test outside the three of Q-10 to Q-12 that needs a change; a premise of section 8 with another answer; the census probe asks for a row in the tripwire table.

## 4. Tests

New file `tests/test_ad1379_s2_idleness_is_reported_in_shadow.py`: 16 functions, 26 nodes. U1 to U4 and U13 use no database; U5 to U8, U10, U11 and U14 to U16 use a real SQLite file.

| Node | Proves |
|---|---|
| U1 (3) | a stasis of 0, 10 or 400 days adds no idle time |
| U2 | a record idle only by the wall clock is listed as spared; one idle on neither is not listed |
| U3 (5) | the edges: exactly one period, just under it, the floor, no decay period, a time in the future |
| U4 | the last source is named only when its time is the record's |
| U5 | two dreams give one row that counts two, with its figures; no row of `agent_skills` changes |
| U6 | another answer is a new row, and it starts from the level that is stored |
| U7 | an empty answer is stored; FOLLOW and suspended records are not examined |
| U8 (2) | without a clock, or without a service, nothing is stored |
| U9 | a full dream runs the step once, also with no episodes, and survives its failure |
| U10 (2) | the seam: switch, wiring, scheduler, engine, clock and database together. On: one row. Off: no table |
| U11 | the skill's own decay period is used |
| U12 | `finalize.py` wires it once, and only `skill_decay.py` sets the step |
| U13 | the switch is off by default |
| U14 | a real commit that fails, because a reader holds the file: the dream goes on, another connection can write at once, and the next dream counts from what was stored |
| U15 (2) | a real registry, stopped and started again: a stored 0 stays 0 and nothing is listed; a missing period reads as 14 |
| U16 (2) | a dream cancelled while its UPDATE is on the connection's thread stores nothing; one cancelled while its COMMIT is there stores the whole row. Neither logs the WARNING |

**U16 waits for nothing.** The connection cancels the dream just before it hands the statement over. asyncio raises that cancel at the task's next real wait, which is the statement's own: by then the statement is queued, and its result cannot have come back yet, because it comes through the event loop. The rows are read after the service has stopped. No reader, no lock and no clock is involved.

**On v1's C2:** 2 red (U14 at `BEGIN IMMEDIATE`, "database is locked"; U15 zero, `would_drop` 1 for 0) and 24 green. U15 missing is green there: it holds the default that must stay. **U16 is green on v1's and on v1.1's C2:** it pins the boundary as it is, and shows no defect.

**Red on the base: all 26,** because the module, the setter and the field are missing. That says that the names are new, not that each test discriminates; section 5 shows that.

**Existing tests that move (Q-10 to Q-12):** the field count (`test_ad1270e1`), the dump of `DreamingConfig` (`test_ad1270e2b`), the observation of the default configuration (`test_ad1152`).

**The 35 tests that read source text** (`g1-tests.txt`), for the new lines of both items. The ones that could trip:

| Test | What it reads | Checked |
|---|---|---|
| `test_ad1375_s1a_conclusions_and_census.py` | three regexes, per line | **No new line matches.** The first wants a `-` between `now` and a name ending in `timestamp`, `_ts`, `birth` or `created_at`; the reader calls `active_age` and has no such subtraction. So **no row goes into the tripwire table: a row without a line fails the same test.** The rows go into the two tables the test does not count (Q-8) |
| `test_ad1256_store_registry.py` | tables per listed module | `skill_decay_shadow` is new: Q-7 |
| `test_ad1346_admission_store_census.py` | files with a SQL write | `skill_framework.py` has its row for the whole file (`ad1346_store_census.py:180`); the new module holds no SQL. The counts 83, 12 and 70 stay |
| `test_ad1346_admission_file_write_census.py` | renames and file writes; one in `dream_cycle` | none added |
| `test_ad1156_plan_mode_learning.py` | which functions of `dreaming.py` read episode outcomes | none added |
| `test_ad1270b_architecture_fitness.py`, `test_layer_boundaries.py` | size triggers, imports | `AgentSkillService` is listed for lines and methods already, `DreamingEngine` too; `DreamScheduler` stays under both limits; a top-level module may import any layer |
| `test_ad1265_backup_coverage.py` | `.db` names in quotes | none added |
| `test_ad1195_eventlog_pair_freeze.py`, `test_events.py` | event log pairs, event names | none added |
| `test_bf925_guard_names.py` | `getattr` and `hasattr` on `self` or the runtime | none added |
| `test_ad1343_*`, `test_ad1337_*`, `test_ad1360_s2b_direct_producer_guard.py`, `test_bf938_episode_source_guard.py`, `test_bf987_drain_prunes_finished_tasks.py` | model calls, tool runs, episode producers, task sets | none added |
| `test_ad1428_s2_credit_census.py` | `record_outcome` in `dreaming.py` | untouched |

For the other files of the list I read their search patterns or names only; none concerns these files. F1-C runs all 35.

## 5. Mutation table (scratch worktree of C2; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1379_s2_idleness_is_reported_in_shadow.py -q -n 0`. `\n` is a line break.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| D1 | `skill_decay.py` | `active_age(clock, record.last_exercised, now)` | `active_age(None, record.last_exercised, now)` | 4 | U1 10 and 400, U2, U5 |
| D2 | same | `active_age(None, record.last_exercised, now)` | `active_age(clock, record.last_exercised, now)` | 4 | U1 10 and 400, U2, U5 |
| D3 | same | `return max(1, level - int(idle_days / decay_days))` | `return level - int(idle_days / decay_days)` | 2 | U1 400, U3 floor |
| D4 | same | `if decay_days <= 0:` | `if False:` | 2 | U3 no period, U15 zero |
| D5 | same | `if would_be_wall < level:` | `if would_be < level:` | 2 | U2, U5 |
| D6 | same | `if tally["last"] == record.last_exercised` | `if True` | 1 | U4 |
| D7 | same | `if service is None or vessel_clock is None:` | `if service is None:` | 1 | U8 clock |
| D8 | same | `if service is None or vessel_clock is None:` | `if vessel_clock is None:` | 1 | U8 service |
| D9 | same | `skill_decay_shadow_enabled is not True:` | `skill_decay_shadow_enabled is None:` | 1 | U10 off |
| D10 | `skill_framework.py` | `new = newest is None or newest[1] != answer` | `new = True` | 4 | U5, U14, U16 both |
| D11 | same | `new = newest is None or newest[1] != answer` | `new = newest is None` | 1 | U6 |
| D12 | same | `cycles = cycles + 1` | `cycles = 1` | 3 | U5, U14, U16 commit |
| D13 | same | `WHERE proficiency > 1 AND suspended = 0 ORDER BY` | `ORDER BY` | 1 | U7 |
| D14 | same | `candidates.append((record, defn.decay_rate_days if defn else 14))` | `candidates.append((record, 14))` | 2 | U11, U15 zero |
| D15 | same | `            await db.commit()\n        finally:` | `        finally:` | 10 | U5, U6, U7, U10 on, U11, U14, U15 both, U16 both |
| D16 | `cognitive/dreaming.py` | `if self._skill_decay_shadow is not None:` | `if False:` | 5 | U9, U10 on, U14, U16 both |
| D17 | same | `logger.warning("AD-1379: the skill decay report failed; the dream goes on", exc_info=True)` | `raise` | 2 | U9, U14 |
| D18 | `startup/finalize.py` | `        wire_decay_shadow(runtime, engine)` | `        pass` | 1 | U12 |
| D19 | `config_models/cognition.py` | `skill_decay_shadow_enabled: bool = Field(\n        default=False,` | `skill_decay_shadow_enabled: bool = Field(\n        default=True,` | 1 | U13 |
| D20 | `skill_framework.py` | `decay_rate_days=14 if row["decay_rate_days"] is None else row["decay_rate_days"],` | `decay_rate_days=row["decay_rate_days"] or 14,` | 1 | U15 zero |
| D21 | same | `decay_rate_days=14 if row["decay_rate_days"] is None else row["decay_rate_days"],` | `decay_rate_days=row["decay_rate_days"],` | 1 | U15 missing |
| D22, two replacements in one mutant | same | (1) `        db = await self._connection_factory.connect(self._db_path)` (2) `            await db.close()` | (1) `        db = self._db` (2) `            pass` | 1 | U14 (this is v1's behaviour) |
| D23 | same | `            await db.commit()\n        finally:` | `            await db.commit()\n        except BaseException as gone:\n            if not isinstance(gone, Exception):\n                await db.commit()\n            raise\n        finally:` | 1 | U16 write: a cancel would store what was only written |
| N1 | `skill_decay.py` | `_DAY_SECONDS = 86400.0` | `_DAY_SECONDS = 24 * 3600.0` | 0 | control |

D22 needs both replacements: with the second alone a connection thread stays behind and the test run may not end. Each text stands once in the built file: the two `start` methods have `self._db = await ...` and `stop` has `self._db.close()`. The new comment at base `:663` has no mutant. Neither has the second half of U16 on its own: no small edit takes a row back after its commit; D12 and D15 make that node red.

**Campaign of record:** one run on C2 with its tree id and the sha256 of the five product files and the test file. If one differs later, rerun the rows of that file. For v1.2 the product files are v1.1's: if a campaign on v1.1 is recorded with the same five hashes, only D23 (whole file) and the new test alone under D1 to D22 and N1 (`-k only_from_its_commit_on`) are left to run. v1.4 changes one comment in `skill_framework.py`. When `ast.dump` of that file equals v1.3's, the recorded results of its rows stand: record the new sha256 beside the old one and rerun nothing.

## 6. Generated and baseline files

| File | How | Expected |
|---|---|---|
| `docs/development/config-reference.md` | `PY -P scripts/gen_config_reference.py`, then `--check` | one row after `dream_events_enabled` (base `:304`) |
| `docs/development/config-facade-baseline.yaml` | `PY -P scripts/check_config_facade.py --update-baseline`, then `--check` | six lines, as #2066 moved six: `field_definitions` 1929 to 1930, `canonical_dump_leaves` up by one, `canonical_dump_sha256`, one new field line after base `:1664`, `schema_sha256` of `DreamingConfig` and of `SystemConfig` |
| `docs/development/config-profiles.yaml` | by hand: Q-6, then `PY -P scripts/check_config_profiles.py --check`. Not its `--update-baseline`: a classified flag has a row in `flags` | 463 booleans, 243 off by default, 157 never armed; 220 and 86 stay |
| `docs/development/store-baseline.yaml` | by hand: Q-7, then `PY scripts/check_store_registry.py --check` | one line. The checker lists files with `git ls-files`: stage first |
| `docs/development/stasis-census.md` | by hand: Q-8. **CRLF line ends in a checkout; keep them** | three rows, none in the tripwire table |
| `ad-ledger-snapshot.json`, `open-ads-report.md` | `PY scripts/gen_ad_ledger.py`, in C3 | generated |

## 7. Focused commands

One process at a time on a quiet host. I did not measure pass counts: run F1 on the base first and compare.

- **F1-A, the slice and its neighbours (13 files; the last two read definitions through a real registry):** `PY -m pytest tests/test_ad1379_s2_idleness_is_reported_in_shadow.py tests/test_ad1379_s1_a_skill_says_whether_it_was_exercised.py tests/test_skill_framework.py tests/test_ad428b_skill_advanced.py tests/test_ad628_crew_skill_readiness.py tests/test_ad1341_s5_continuous_promotion.py tests/test_dreaming.py tests/test_bf106_dreaming_di.py tests/test_ad1426_s2_episode_contradictions.py tests/test_bf1018_vessel_clock.py tests/test_bf906_acm_commissioning.py tests/test_ad481_extensions.py tests/test_ad895_skill_library_crud.py -q -n 0`
- **F1-B, the setting (5 files):** `PY -m pytest tests/test_ad1270e1_config_facade.py tests/test_ad1270e2b_cognition_models.py tests/test_ad1152_agentic_correlation.py tests/test_ad1185_config_profiles.py tests/test_ad1326_config.py -q -n 0`
- **F1-C, the readers of source text:** the 35 files of `g1-tests.txt`, with both items applied and staged.
- **F2 (C3):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** `PY scripts/run_test_gate.py --label ad-1379-s2-bf-1145 --receipt logs/gates/ad-1379-s2-bf-1145.receipt.json`, the full gate, at the count **Gate workers** sets.

## 8. Premises to run first (plain scripts, on the built candidate, scratch folder)

| Id | Check | Expected |
|---|---|---|
| P1 | **First.** `files\audit\census_wall_age_probe.py <worktree>` | no line without a row, no row without a line |
| P2 | Copy the live `skills.db` and `vessel_clock.db` to the scratch folder. On the COPIES: start the service and the clock, run the step twice, then compare every row of `agent_skills` before and after | equal; one row in `skill_decay_shadow` with `cycles` 2 and `stases` at least the rows the ledger copy held |
| P3 | On that copy: `examined`, `would_drop`, `spared`, and the length of `detail` | a plain reading for the issue. If `examined` is 0, no crew skill stands above FOLLOW and the shadow has nothing to say yet: tell me, it bears on when to turn it on |
| P4 | `VesselClock(wall_fn=...)` with no path, `start(previous_shutdown_wall=X)` | one interval from X to the wall time, no task left running |
| P5 | `runtime.config.dreaming.skill_decay_shadow_enabled = True` on a `SystemConfig` | accepted, as AD-1341 S5's test does with its own field |
| P6 | The reviewer's `query_registry.py` and `shared_connection.py` on the rebuilt C2 | both now stop at an assertion that expects the defect: the first at `reloaded == 14` (it is 0), the second at `pending is shadow` (nothing is pending) |

**Claims that rest on behaviour I only read:** that a stored float comes back from SQLite and from JSON as the same float, which `last_source` needs (U5 shows it for one value); that a reader inside a transaction lets the write through and stops the commit (U14 checks the WARNING first, and the reviewer's probe showed it); that a report whose commit a reader refused is not stored later (U14's count shows it); that an UPDATE or a COMMIT under way when the cancel arrives runs to its end (U16 checks both; the reviewer's probe showed it for a COMMIT that waits for a reader, and the orchestrator ran it again).

## 9. Review brief for round 1 (GPT Diff Reviewer)

As it was run on v1. Round 2 reviews the delta of section 16; its brief is in the Architect's answer `r1s2g`. Round 3 reviews the delta of section 17; its brief is in the answer `r2s2a`. Round 4 reviews the delta of section 18; its brief is in the answer `brakes2`. Round 5 reviews the delta of section 19; its brief is in the answer `brakes2b`. Round 6 reviews the delta of section 20; its brief is in the answer `brakes2c`.

"Round 1 on slice 2 of #1945 (AD-1379), contract `prompts/ad-1379-s2-idleness-is-reported-in-shadow-and-lowers-no-level.md`, commit C2 only. With `dreaming.skill_decay_shadow_enabled` on (off by default), each full dream works out which skill levels idleness would lower, on the vessel clock, and stores the answer in `skill_decay_shadow` of `skills.db`. The consumers that must accept it are `DreamingEngine.dream_cycle`, the shared connection of `AgentSkillService`, and the read-only query of section 2.2 that the Captain's ruling will rest on. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) No path of this slice writes, deletes or re-dates a row of `agent_skills`, and two runs give the same answer. (b) A recorded stasis of any length adds nothing to a record's idle days, and a record spared only for that reason is listed as spared. (c) With the switch off nothing is wired, no table is made and a dream does what it did. (d) A failure of the step is logged and the dream goes on; a dream without episodes still runs it. (e) Every full dream is counted once: in the newest row when the answer is the same, else in a new row; an empty answer is stored. (f) Nothing of the report reaches a crew prompt, an event or a route. (g) The figures of a row agree with its `detail`, and a last source is named only when its own time is the record's. (h) The census rows, the profile row and the baseline line say what the code does. Declared, not findings: `check_decay` stays without a caller and unchanged; the day figures of a row are those of the first dream with that answer; `examined` and `stases` are those of the last; a clock that failed to start measures wall time, which `stases` lets a reader see; one record that cannot be read ends that dream's report with a WARNING, and the next dream tries again; the table has no declaration of its own (section 2.1); the API's exercise route states no source, so its exercises show none. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 10. Implementation

Blocks apply in document order. R-1 to R-4 belong to C0, Q-1 to Q-12 to C2, Q-K1 and Q-K2 to C3.

### R: `prompts/ad-1379-s1-a-skill-record-says-whether-it-was-ever-exercised-and-how.md` (four blocks, base `:4`, `:71`, `:75`, `:1434`; commit C0)

R-1. SEARCH:
```markdown
2026-12-26 (v1.2, after review round 2; section 17)
```
REPLACE:
```markdown
2026-12-26 (v1.2, after review round 2; section 17), 2026-12-26 (wording only, after review round 3: R3-1 and R3-2, in sections 2.2 and 17)
```

R-2. SEARCH:
```markdown
and `src` only ever writes whole numbers to it. No read
```
REPLACE:
```markdown
and beside a whole number `src` only ever writes a whole number. A REAL that something else put there stays REAL when `record_exercise` adds one to it (R3-2). No read
```

R-3. SEARCH:
```markdown
adds one to the count and to its tally |
```
REPLACE:
```markdown
adds one to the count and to its tally. At 9223372036854775807, the largest whole number SQLite holds, it raises `OverflowError` and writes nothing, as on the base (R3-1) |
```

R-4. SEARCH:
```markdown
With the condition, every sum in both places is over whole numbers, which Python adds exactly. `src` cannot write a REAL counter: the column defaults to 0, `acquire_skill` stores 0 and `record_exercise` adds 1.
```
REPLACE:
```markdown
With the condition, every sum in both places is over whole numbers, which Python adds exactly, for every ordinary record and for every record as it is read. No ordinary record can get a REAL counter: the column defaults to 0, `acquire_skill` stores 0 and `record_exercise` adds 1. A REAL that something else stored is written back as a REAL by the next exercise, and the record which that call returns still subtracts from it in its reason (R3-2).
```

### Q-1: `src/probos/skill_decay.py` (new file)

```python
"""AD-1379 S2 (#1945): what idleness would do to skill levels, in shadow. No level is written.

With ``dreaming.skill_decay_shadow_enabled`` on (off by default), every full dream reads the skill records that
idleness could lower, works out the level each would have, and has ``AgentSkillService.save_decay_shadow`` store the
answer. Idle time is vessel-active: a stasis adds none. The wall-clock figure stands beside it, so that a reader sees
what leaving the stasis out changed. The Captain rules on that evidence before a level is ever lowered.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import TYPE_CHECKING, Any

from probos.substrate.vessel_clock import active_age

if TYPE_CHECKING:
    from probos.skill_framework import AgentSkillRecord, AgentSkillService
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)

_DAY_SECONDS = 86400.0


def _level_after(level: int, idle_days: float, decay_days: int) -> int:
    """One level lower for each whole decay period, never below FOLLOW."""
    return max(1, level - int(idle_days / decay_days))


def idle_report(
    candidates: Iterable[tuple[AgentSkillRecord, int]], clock: VesselClock, now: float,
) -> list[dict[str, Any]]:
    """The records whose level idleness would lower, each given with its skill's decay period in days.

    A line whose ``would_be`` equals its ``level`` is a record spared because the stasis was left out: only the wall
    clock would lower it. Active time is never more than wall time, so the wall figure alone decides who is listed.
    """
    lines: list[dict[str, Any]] = []
    for record, decay_days in candidates:
        if decay_days <= 0:
            continue  # a skill with no decay period does not fade
        level = record.proficiency.value
        active_days = active_age(clock, record.last_exercised, now) / _DAY_SECONDS
        wall_days = active_age(None, record.last_exercised, now) / _DAY_SECONDS
        would_be = _level_after(level, active_days, decay_days)
        would_be_wall = _level_after(level, wall_days, decay_days)
        if would_be_wall < level:
            lines.append({
                "agent_id": record.agent_id,
                "skill_id": record.skill_id,
                "level": level,
                "would_be": would_be,
                "would_be_wall": would_be_wall,
                "active_idle_days": round(active_days, 2),
                "wall_idle_days": round(wall_days, 2),
                # None when no stated source has this time: a level change moves last_exercised too
                "last_source": next(
                    (
                        name for name, tally in record.exercise_sources.items()
                        if tally["last"] == record.last_exercised
                    ),
                    None,
                ),
            })
    return lines


def decay_shadow_step(
    *,
    skills: Callable[[], AgentSkillService | None],
    clock: Callable[[], VesselClock | None],
    wall: Callable[[], float] = time.time,
) -> Callable[[], Awaitable[None]]:
    """The dream step. Service and clock are read at each call, so one that stopped at shutdown is simply absent."""

    async def step() -> None:
        service, vessel_clock = skills(), clock()
        if service is None or vessel_clock is None:
            return  # without the clock a stasis would count as idleness
        now = wall()
        candidates = await service.decay_candidates()
        lines = idle_report(candidates, vessel_clock, now)
        would_drop = sum(line["would_be"] < line["level"] for line in lines)
        new = await service.save_decay_shadow(
            now=now, examined=len(candidates), stases=len(vessel_clock.intervals()), would_drop=would_drop, lines=lines,
        )
        if new:
            logger.info(
                "AD-1379: skill decay in shadow: of %d levels above FOLLOW, idleness would lower %d, and %d more if a "
                "stasis counted. No level was changed",
                len(candidates), would_drop, len(lines) - would_drop,
            )

    return step


def wire_decay_shadow(runtime: Any, engine: Any) -> bool:
    """Give ``engine`` the step when the Captain turned the shadow on; True when wired."""
    if runtime.config.dreaming.skill_decay_shadow_enabled is not True:
        return False
    engine.set_skill_decay_shadow(decay_shadow_step(
        skills=lambda: runtime.skill_service, clock=lambda: runtime.vessel_clock,
    ))
    logger.info("AD-1379: skill decay shadow wired: each full dream reports what idleness would lower, and lowers nothing")
    return True
```

### Q-2: `src/probos/skill_framework.py` (four blocks, base `:663`, `:1171-1172`, `:1251`, `:1684`)

SEARCH:
```python
    decay_rate_days: int = 14   # Days idle before proficiency drops one level
```
REPLACE:
```python
    decay_rate_days: int = 14   # Days idle before proficiency drops one level; 0 or less: the skill does not fade
```

SEARCH:
```python
CREATE INDEX IF NOT EXISTS idx_dev_goals_agent ON agent_development_goals(agent_id);
"""
```
REPLACE:
```python
CREATE INDEX IF NOT EXISTS idx_dev_goals_agent ON agent_development_goals(agent_id);
"""

# AD-1379 S2 (#1945): made at the first report, so a vessel with the shadow off has no such table.
_DECAY_SHADOW_SCHEMA = """
CREATE TABLE IF NOT EXISTS skill_decay_shadow (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_wall REAL NOT NULL,
    last_wall REAL NOT NULL,
    cycles INTEGER NOT NULL,
    examined INTEGER NOT NULL,
    stases INTEGER NOT NULL,
    would_drop INTEGER NOT NULL,
    spared INTEGER NOT NULL,
    answer TEXT NOT NULL,
    detail TEXT NOT NULL
)
"""
```

SEARCH:
```python
            decay_rate_days=row["decay_rate_days"] or 14,
```
REPLACE:
```python
            # AD-1379 S2: only a missing period reads as 14. A stored 0 stays 0: that skill does not fade.
            decay_rate_days=14 if row["decay_rate_days"] is None else row["decay_rate_days"],
```

SEARCH:
```python
    async def get_profile(self, agent_id: str) -> SkillProfile:
```
REPLACE:
```python
    async def decay_candidates(self) -> list[tuple[AgentSkillRecord, int]]:
        """AD-1379 S2: every record idleness could lower (above FOLLOW, not suspended), with its skill's decay period."""
        candidates: list[tuple[AgentSkillRecord, int]] = []
        if not self._db:
            return candidates
        async with self._db.execute(
            "SELECT * FROM agent_skills WHERE proficiency > 1 AND suspended = 0 ORDER BY agent_id, skill_id"
        ) as cur:
            async for row in cur:
                record = self._row_to_record(row)
                defn = self._registry.get_skill(record.skill_id) if self._registry else None
                candidates.append((record, defn.decay_rate_days if defn else 14))
        return candidates

    async def save_decay_shadow(
        self, *, now: float, examined: int, stases: int, would_drop: int, lines: list[dict[str, Any]],
    ) -> bool:
        """AD-1379 S2: store what one full dream found (``skill_decay.idle_report``); True when it is a new row.

        An answer equal to the newest row's adds one to that row's ``cycles``; its day figures stay those of the
        first dream that gave it. Any other answer is a new row. ``agent_skills`` is not touched.
        """
        if not self._db:
            return False
        answer = json.dumps([
            [line[key] for key in ("agent_id", "skill_id", "level", "would_be", "would_be_wall")] for line in lines
        ])
        # A connection of its own, so no write of a report is ever on the shared one. There, undoing a report could
        # undo what another writer has not committed, and another writer's commit could store a failed report.
        db = await self._connection_factory.connect(self._db_path)
        try:
            await db.execute(_DECAY_SHADOW_SCHEMA)
            async with db.execute("SELECT id, answer FROM skill_decay_shadow ORDER BY id DESC LIMIT 1") as cur:
                newest = await cur.fetchone()
            new = newest is None or newest[1] != answer
            if new:
                await db.execute(
                    "INSERT INTO skill_decay_shadow (first_wall, last_wall, cycles, examined, stases, would_drop, "
                    "spared, answer, detail) VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?)",
                    (now, now, examined, stases, would_drop, len(lines) - would_drop, answer, json.dumps(lines)),
                )
            else:
                await db.execute(
                    "UPDATE skill_decay_shadow SET last_wall = ?, cycles = cycles + 1, examined = ?, stases = ? "
                    "WHERE id = ?",
                    (now, examined, stases, newest[0]),
                )
            await db.commit()
        finally:
            await db.close()
        return new

    async def get_profile(self, agent_id: str) -> SkillProfile:
```

### Q-3: `src/probos/cognitive/dreaming.py` (three blocks, base `:112`, `:252`, `:510`)

SEARCH:
```python
    _continuous_promotion: Any = None  # AD-1341 S5: the Ship's Archive dream step; None, the default, runs none
```
REPLACE:
```python
    _continuous_promotion: Any = None  # AD-1341 S5: the Ship's Archive dream step; None, the default, runs none
    _skill_decay_shadow: Any = None  # AD-1379 S2: the skill decay report; None, the default, runs none
```

SEARCH:
```python
        self._continuous_promotion = step
```
REPLACE:
```python
        self._continuous_promotion = step

    def set_skill_decay_shadow(self, step: Any) -> None:
        """AD-1379 S2 (#1945): late-bind the skill decay report (an async callable), run once per full dream cycle.
        Wired only when ``dreaming.skill_decay_shadow_enabled`` is on. It lowers no level."""
        self._skill_decay_shadow = step
```

SEARCH:
```python
                logger.warning("AD-1341 S5: continuous promotion failed; the dream goes on", exc_info=True)
```
REPLACE:
```python
                logger.warning("AD-1341 S5: continuous promotion failed; the dream goes on", exc_info=True)

        # Step 0c: what idleness would do to skill levels (AD-1379 S2), in shadow, default off. Before the no-episode
        # return, because it reads skill records, and before Step 3, where a dream may count as an exercise.
        if self._skill_decay_shadow is not None:
            try:
                await self._skill_decay_shadow()
            except Exception:
                logger.warning("AD-1379: the skill decay report failed; the dream goes on", exc_info=True)
```

### Q-4: `src/probos/startup/finalize.py` (one block, base `:5954`)

SEARCH:
```python
        wire_continuous_promotion(runtime, engine)
```
REPLACE:
```python
        wire_continuous_promotion(runtime, engine)
        # AD-1379 S2 (#1945): the skill decay report, a dream step; off unless dreaming.skill_decay_shadow_enabled
        from probos.skill_decay import wire_decay_shadow

        wire_decay_shadow(runtime, engine)
```

### Q-5: `src/probos/config_models/cognition.py` (one block, base `:157-160`)

SEARCH:
```python
            "default, emits none of them."
        ),
    )
```
REPLACE:
```python
            "default, emits none of them."
        ),
    )
    # AD-1379 S2 (#1945): evidence for the Captain's ruling on skill decay. It writes no level.
    skill_decay_shadow_enabled: bool = Field(
        default=False,
        description=(
            "AD-1379: once per full dream, work out which skill levels idleness would lower and store the answer in "
            "the skill_decay_shadow table of skills.db. Idle time is vessel-active, so a stasis adds none. No level is "
            "changed and nothing is shown to the crew. False, the default, runs nothing and makes no table."
        ),
    )
```

### Q-6: `docs/development/config-profiles.yaml` (three blocks, base `:15-17`, `:21-25`, `:764`)

SEARCH:
```yaml
  measured_at_commit: AD-1421 S1 (issue 2066) adds dm_agentic.own_trace_context_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1362 (issue 1859); every other count is unchanged (that
    entry measured 461, 241, 220, 86 and 155)
```
REPLACE:
```yaml
  measured_at_commit: AD-1379 S2 (issue 1945) adds dreaming.skill_decay_shadow_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1421 S1 (issue 2066); every other count is unchanged (that
    entry measured 462, 242, 220, 86 and 156)
```

SEARCH:
```yaml
  boolean_fields_reachable: 462
  default_false: 242
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 156
```
REPLACE:
```yaml
  boolean_fields_reachable: 463
  default_false: 243
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 157
```

SEARCH:
```yaml
- path: belief_revision.enabled
```
REPLACE:
```yaml
- path: dreaming.skill_decay_shadow_enabled
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1379_s2_idleness_is_reported_in_shadow.py::test_a_forced_dream_stores_one_report_only_when_the_shadow_is_on
    -- armed, a real forced dream over a real skills.db stores one row of what idleness would lower; OFF, nothing is
    wired and no table is made;
    tests/test_ad1379_s2_idleness_is_reported_in_shadow.py::test_two_dreams_give_one_row_and_change_no_skill_record
    -- armed, no skill record changes. Arming it starts the shadow trial of AD-1379 (issue 1945), whose evidence the
    Captain rules on before a level is ever lowered, so no profile arms it; supported cannot (research-treatment).
    The Captain decides when the trial starts.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: belief_revision.enabled
```

### Q-7: `docs/development/store-baseline.yaml` (one block, base `:160-161`)

SEARCH:
```yaml
  - qualification_records
```
REPLACE:
```yaml
  - qualification_records
  - skill_decay_shadow
```

### Q-8: `docs/development/stasis-census.md` (two blocks, base `:89`, `:99`; CRLF)

The tripwire table does not change (section 4). The first row goes into "On the vessel clock", the other two into "Found by other searches". The third records an older reader that the census had not listed.

SEARCH:
```markdown
| `src/probos/cognitive/memory_metabolism.py` | AD-670 `decay` (#2116 B2) | AD-1375 S1c |
```
REPLACE:
```markdown
| `src/probos/cognitive/memory_metabolism.py` | AD-670 `decay` (#2116 B2) | AD-1375 S1c |
| `src/probos/skill_decay.py` | `idle_report`, the idle days that would lower a skill level; a shadow report, no level is written | AD-1379 S2 |
```

SEARCH:
```markdown
| `src/probos/cognitive/episodic.py` | `time.time() - 3600`, `SIMILARITY_WINDOW_MINUTES` | BF-039 rate limit and duplicate window of `store` | W | Flood controls over real time. |
```
REPLACE:
```markdown
| `src/probos/cognitive/episodic.py` | `time.time() - 3600`, `SIMILARITY_WINDOW_MINUTES` | BF-039 rate limit and duplicate window of `store` | W | Flood controls over real time. |
| `src/probos/skill_decay.py` | `active_age(None, record.last_exercised, now)` | `idle_report`, the wall figure stored beside the active one | W | It shows what counting a stasis would have changed, and lowers nothing. |
| `src/probos/skill_framework.py` | `now - record.last_exercised` | `AgentSkillService.check_decay` | F | It has no caller in `src` and must not get one as it is: it also lowers a level again for the same idle time (AD-1379 S1, section 1), and it divides by a decay period of 0. |
```

### Q-9: `tests/test_ad1379_s2_idleness_is_reported_in_shadow.py` (new file)

```python
"""AD-1379 S2 (#1945): a full dream reports in shadow what idleness would do to skill levels, and lowers none.

``probos.skill_decay`` is imported where it is used, so the file also collects on a tree from before the change.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import importlib
import json
import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiosqlite
import pytest

from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
from probos.config import DreamingConfig, SystemConfig
from probos.skill_framework import (
    AgentSkillRecord,
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillRegistry,
)
from probos.substrate.vessel_clock import VesselClock

DAY = 86400.0
B0 = 1_800_000_000.0  # a set wall time, so that every expected value is exact
CREW = "crew-1"
SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
SHADOW = "SELECT cycles, first_wall, last_wall, examined, stases, would_drop, spared FROM skill_decay_shadow ORDER BY id"
DETAIL = "SELECT detail FROM skill_decay_shadow ORDER BY id"
SKILLS = "SELECT * FROM agent_skills ORDER BY agent_id, skill_id"
TABLE = "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'skill_decay_shadow'"


def _decay() -> Any:
    return importlib.import_module("probos.skill_decay")


def _record(skill: str, level: int, last: float, *, suspended: bool = False) -> AgentSkillRecord:
    """A record whose one exercise, in real work, was at ``last``."""
    return AgentSkillRecord(
        agent_id=CREW, skill_id=skill, proficiency=ProficiencyLevel(level), acquired_at=last, last_exercised=last,
        exercise_count=1, suspended=suspended, exercise_sources={"duty": {"count": 1, "last": last}},
    )


async def _clock(stasis_days: float = 0.0) -> VesselClock:
    """A clock in memory that knows one stasis of that length, ended a day before ``B0``; none for 0."""
    clock = VesselClock(wall_fn=lambda: B0 - DAY)
    await clock.start(previous_shutdown_wall=B0 - (1.0 + stasis_days) * DAY if stasis_days else None)
    assert len(clock.intervals()) == (1 if stasis_days else 0)  # premise
    return clock


@contextlib.asynccontextmanager
async def _service(
    path: Path, *records: AgentSkillRecord, registry: Any = None, factory: Any = None,
) -> AsyncIterator[AgentSkillService]:
    service = AgentSkillService(db_path=str(path / "skills.db"), registry=registry, connection_factory=factory)
    await service.start()
    try:
        for record in records:
            await service._upsert_record(record)
        yield service
    finally:
        await service.stop()


async def _rows(path: Path, sql: str) -> list[tuple[Any, ...]]:
    """What the database holds, over a connection of its own."""
    async with aiosqlite.connect(path / "skills.db") as db, db.execute(sql) as cur:
        return [tuple(row) for row in await cur.fetchall()]


def _step(service: AgentSkillService | None, clock: VesselClock | None, wall: list[float]) -> Any:
    return _decay().decay_shadow_step(skills=lambda: service, clock=lambda: clock, wall=lambda: wall[0])


def _engine() -> DreamingEngine:
    """An engine whose dream finds no episodes (the pattern of AD-1341 S5's tests)."""
    engine = DreamingEngine.__new__(DreamingEngine)
    engine.micro_dream = AsyncMock(return_value={"episodes_replayed": 0, "weights_strengthened": 0})  # type: ignore[method-assign]
    engine.episodic_memory = MagicMock(recent=AsyncMock(return_value=[]))
    engine.config = MagicMock(replay_episode_count=5)
    return engine


# U1
@pytest.mark.parametrize(("stasis", "would_be_wall"), [(0.0, 3), (10.0, 3), (400.0, 1)])
async def test_a_stasis_adds_no_idle_time(stasis: float, would_be_wall: int) -> None:
    record = _record("helm", 4, B0 - (15.0 + stasis) * DAY)
    [line] = _decay().idle_report([(record, 14)], await _clock(stasis), B0)
    assert (line["would_be"], line["active_idle_days"]) == (3, 15.0)
    assert (line["would_be_wall"], line["wall_idle_days"]) == (would_be_wall, 15.0 + stasis)


# U2
async def test_a_record_idle_only_by_the_wall_clock_is_reported_as_spared() -> None:
    clock = await _clock(30.0)
    spared, fresh = _record("helm", 4, B0 - 35.0 * DAY), _record("sensors", 4, B0 - 0.5 * DAY)
    [line] = _decay().idle_report([(spared, 14), (fresh, 14)], clock, B0)
    assert (line["skill_id"], line["level"], line["would_be"], line["would_be_wall"]) == ("helm", 4, 4, 2)


# U3
@pytest.mark.parametrize(
    ("level", "idle_days", "decay_days", "would_be"),
    [(4, 14.0, 14, 3), (4, 13.9, 14, None), (2, 400.0, 14, 1), (4, 100.0, 0, None), (3, -2.0, 1, None)],
    ids=["one-period", "just-under", "floor", "no-period", "future"],
)
async def test_the_edges_of_the_rule(level: int, idle_days: float, decay_days: int, would_be: int | None) -> None:
    record = _record("helm", level, B0 - idle_days * DAY)
    lines = _decay().idle_report([(record, decay_days)], await _clock(), B0)
    assert [line["would_be"] for line in lines] == ([] if would_be is None else [would_be])


# U4
async def test_the_last_source_is_named_only_when_its_time_is_the_records() -> None:
    known, moved = _record("helm", 4, B0 - 20.0 * DAY), _record("sensors", 4, B0 - 20.0 * DAY)
    moved.last_exercised += DAY  # a level change moves the time and states no source
    lines = _decay().idle_report([(known, 14), (moved, 14)], await _clock(), B0)
    assert [line["last_source"] for line in lines] == ["duty", None]


# U5
async def test_two_dreams_give_one_row_and_change_no_skill_record(tmp_path: Path) -> None:
    records = (
        _record("helm", 4, B0 - 45.0 * DAY), _record("sensors", 4, B0 - 35.0 * DAY), _record("triage", 3, B0 - 0.5 * DAY),
    )
    wall = [B0]
    async with _service(tmp_path, *records) as service:
        step = _step(service, await _clock(30.0), wall)
        before = await _rows(tmp_path, SKILLS)
        await step()
        wall[0] = B0 + 3600.0
        await step()
        assert await _rows(tmp_path, SKILLS) == before and len(before) == 3
        assert await _rows(tmp_path, SHADOW) == [(2, B0, B0 + 3600.0, 3, 1, 1, 1)]
        [(detail,)] = await _rows(tmp_path, DETAIL)
    drops, spared = json.loads(detail)
    assert drops == {
        "agent_id": CREW, "skill_id": "helm", "level": 4, "would_be": 3, "would_be_wall": 1,
        "active_idle_days": 15.0, "wall_idle_days": 45.0, "last_source": "duty",
    }
    assert (spared["skill_id"], spared["would_be"], spared["active_idle_days"]) == ("sensors", 4, 5.0)


# U6
async def test_another_answer_is_a_new_row_from_the_stored_level(tmp_path: Path) -> None:
    wall = [B0]
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY)) as service:
        step = _step(service, await _clock(), wall)
        await step()
        wall[0] = B0 + 14.0 * DAY
        await step()
        details = [json.loads(detail) for (detail,) in await _rows(tmp_path, DETAIL)]
        cycles = [row[0] for row in await _rows(tmp_path, SHADOW)]
    assert [(line["level"], line["would_be"]) for [line] in details] == [(4, 3), (4, 2)]
    assert cycles == [1, 1]


# U7
async def test_an_empty_answer_is_stored_and_two_kinds_of_record_are_not_examined(tmp_path: Path) -> None:
    records = (_record("helm", 1, B0 - 400.0 * DAY), _record("sensors", 4, B0 - 400.0 * DAY, suspended=True))
    async with _service(tmp_path, *records) as service:
        await _step(service, await _clock(), [B0])()
        assert await _rows(tmp_path, SHADOW) == [(1, B0, B0, 0, 0, 0, 0)]
        assert await _rows(tmp_path, DETAIL) == [("[]",)]


# U8
@pytest.mark.parametrize("missing", ["clock", "service"])
async def test_without_a_clock_or_a_service_nothing_is_stored(tmp_path: Path, missing: str) -> None:
    async with _service(tmp_path, _record("helm", 4, B0 - 400.0 * DAY)) as service:
        clock = None if missing == "clock" else await _clock()
        await _step(None if missing == "service" else service, clock, [B0])()
        assert await _rows(tmp_path, TABLE) == []


# U9
async def test_a_full_dream_runs_the_step_once_and_survives_its_failure(caplog: Any) -> None:
    assert DreamingEngine.__new__(DreamingEngine)._skill_decay_shadow is None  # off unless wired
    works, broken = AsyncMock(return_value=None), AsyncMock(side_effect=RuntimeError("the database is locked"))
    engine = _engine()
    engine.set_skill_decay_shadow(works)
    await engine.dream_cycle()
    engine.set_skill_decay_shadow(broken)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.dreaming"):
        assert await engine.dream_cycle() is not None
    assert (works.await_count, broken.await_count) == (1, 1)
    assert "AD-1379: the skill decay report failed; the dream goes on" in caplog.text


# U10
@pytest.mark.parametrize("enabled", [True, False], ids=["on", "off"])
async def test_a_forced_dream_stores_one_report_only_when_the_shadow_is_on(tmp_path: Path, enabled: bool) -> None:
    config = SystemConfig()
    config.dreaming.skill_decay_shadow_enabled = enabled
    engine = _engine()
    async with _service(tmp_path, _record("helm", 4, time.time() - 15.0 * DAY)) as service:
        runtime = SimpleNamespace(config=config, skill_service=service, vessel_clock=await _clock())
        assert _decay().wire_decay_shadow(runtime, engine) is enabled
        await DreamScheduler(engine).force_dream()
        assert len(await _rows(tmp_path, TABLE)) == int(enabled)
        if enabled:
            [row] = await _rows(tmp_path, SHADOW)
            assert (row[0], *row[3:]) == (1, 1, 0, 1, 0)


# U11
async def test_the_decay_period_of_the_skill_is_used(tmp_path: Path) -> None:
    registry = SimpleNamespace(get_skill=lambda skill_id: SimpleNamespace(decay_rate_days=30))
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY), registry=registry) as service:
        await _step(service, await _clock(), [B0])()
        assert await _rows(tmp_path, SHADOW) == [(1, B0, B0, 1, 0, 0, 0)]


# U12
def test_startup_wires_the_report_once_and_nothing_else_sets_it() -> None:
    tree = ast.parse((SRC / "startup" / "finalize.py").read_text(encoding="utf-8-sig"))
    calls = [
        [ast.unparse(arg) for arg in node.args] for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "wire_decay_shadow"
    ]
    assert calls == [["runtime", "engine"]]
    setters = {
        path.relative_to(SRC).as_posix() for path in SRC.rglob("*.py")
        if ".set_skill_decay_shadow(" in path.read_text(encoding="utf-8-sig")
    }
    assert setters == {"skill_decay.py"}


# U13
def test_the_shadow_is_off_by_default() -> None:
    assert DreamingConfig().skill_decay_shadow_enabled is False


# U14
async def test_a_report_that_cannot_be_stored_leaves_the_database_free(tmp_path: Path, caplog: Any) -> None:
    async def impatient(path: str) -> aiosqlite.Connection:
        db = await aiosqlite.connect(path)
        await db.execute("PRAGMA busy_timeout = 15")
        return db

    engine = _engine()
    factory = SimpleNamespace(connect=impatient)
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY), factory=factory) as service:
        engine.set_skill_decay_shadow(_step(service, await _clock(), [B0]))
        await engine.dream_cycle()
        async with aiosqlite.connect(tmp_path / "skills.db") as reader:
            await reader.execute("BEGIN")
            async with reader.execute("SELECT count(*) FROM agent_skills") as cur:
                assert await cur.fetchone() == (1,)  # until it ends, this reader lets no commit through
            with caplog.at_level(logging.WARNING, logger="probos.cognitive.dreaming"):
                assert await engine.dream_cycle() is not None
            assert "AD-1379: the skill decay report failed; the dream goes on" in caplog.text  # premise
        async with aiosqlite.connect(tmp_path / "skills.db", timeout=0.015) as other:
            await other.execute("BEGIN IMMEDIATE")  # raises when the failed report still holds the file
        await engine.dream_cycle()
        assert [row[0] for row in await _rows(tmp_path, SHADOW)] == [2]  # the failed report left no trace


# U15
@pytest.mark.parametrize(("stored", "would_drop"), [(0, 0), (None, 1)], ids=["zero", "missing"])
async def test_a_stored_decay_period_survives_a_restart(tmp_path: Path, stored: Any, would_drop: int) -> None:
    """0 stays 0, so the skill does not fade; only a missing period reads as 14 days."""
    path = str(tmp_path / "skills.db")
    before, after = SkillRegistry(path), SkillRegistry(path)
    await before.start()
    await before.register_skill(SkillDefinition("helm", "Helm", SkillCategory.ACQUIRED, decay_rate_days=stored))
    await before.stop()
    await after.start()
    try:
        async with _service(tmp_path, _record("helm", 4, B0 - 100.0 * DAY), registry=after) as service:
            await _step(service, await _clock(), [B0])()
            assert await _rows(tmp_path, SHADOW) == [(1, B0, B0, 1, 0, would_drop, 0)]
    finally:
        await after.stop()


# U16
@pytest.mark.parametrize(("statement", "cycles"), [("execute", 1), ("commit", 2)], ids=["write", "commit"])
async def test_a_cancelled_dream_stores_its_report_only_from_its_commit_on(
    tmp_path: Path, caplog: Any, statement: str, cycles: int,
) -> None:
    """The cancel ends the wait for the statement. The statement is on the connection's thread and runs to its end."""
    running: list[asyncio.Task[Any]] = []

    async def connect(path: str) -> aiosqlite.Connection:
        db = await aiosqlite.connect(path)
        real = getattr(db, statement)

        def cancelling(*args: Any) -> Any:
            if running and (not args or args[0].startswith("UPDATE")):
                running.pop().cancel()  # raised at the task's next wait, which is for this statement
            return real(*args)

        setattr(db, statement, cancelling)
        return db

    caplog.set_level(logging.WARNING, logger="probos.cognitive.dreaming")
    engine = _engine()
    factory = SimpleNamespace(connect=connect)
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY), factory=factory) as service:
        engine.set_skill_decay_shadow(_step(service, await _clock(), [B0]))
        await engine.dream_cycle()
        dream = asyncio.create_task(engine.dream_cycle())
        running.append(dream)
        with pytest.raises(asyncio.CancelledError):
            await dream
    assert [row[0] for row in await _rows(tmp_path, SHADOW)] == [cycles]
    assert "the skill decay report failed" not in caplog.text
```

### Q-10: `tests/test_ad1270e1_config_facade.py` (one block, base `:1611`)

SEARCH:
```python
    assert counts["field_definitions"] == 1929  # AD-1421 S1 (#2066): 1928 -> 1929; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1379 S2 (#1945) adds DreamingConfig.skill_decay_shadow_enabled (1929 -> 1930).
    assert counts["field_definitions"] == 1930  # AD-1379 S2 (#1945): 1929 -> 1930; AD-1206 intentionally adds github_repository.
```

### Q-11: `tests/test_ad1270e2b_cognition_models.py` (one block, base `:130`)

SEARCH:
```python
                              'dream_events_enabled': False,
```
REPLACE:
```python
                              'dream_events_enabled': False,
                              'skill_decay_shadow_enabled': False,
```

### Q-12: `tests/test_ad1152_agentic_correlation.py` (one block, base `:435`)

SEARCH:
```python
    assert config["dreaming"].pop("dream_events_enabled") is False
```
REPLACE:
```python
    assert config["dreaming"].pop("dream_events_enabled") is False
    # AD-1379 S2 (#1945) adds the skill decay shadow's switch after this capture. Off, startup wires no dream step; this
    # observation builds no dream engine.
    assert config["dreaming"].pop("skill_decay_shadow_enabled") is False
```

### Q-K1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1945 (YYYY-MM-DD), AD-1379 slice 2 -- a full dream can report what idleness would do to skill levels, and it lowers none.**
- **Why.** Whether an unused skill should fade is the Captain's ruling, and there was no evidence for it. The old code for it counts a stasis as idleness and lowers a level again on every run.
- **Change.** With `dreaming.skill_decay_shadow_enabled` on, each full dream works out which levels idleness would lower and stores the answer in `skill_decay_shadow` of `skills.db`, with the last kind of exercise and the days. A stasis adds no idle time, and records spared for that reason are listed. Dreams with the same answer share one row that counts them.
- **Off by default.** Then nothing runs and no table is made. Turning it on is the Captain's word. No level, prompt, event or route changes either way.
- **Also, with the switch on or off.** A skill whose decay period is 0 (it never fades) keeps the 0 over a restart. Before, it came back as 14 days.
- **Next on #1945.** About 30 active days of reports, the Captain's ruling, and slice 3: her own view, proof, and a first exercise.
- **Contract.** `prompts/ad-1379-s2-idleness-is-reported-in-shadow-and-lowers-no-level.md`. Tests: `tests/test_ad1379_s2_idleness_is_reported_in_shadow.py`.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C3)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1945 -- AD-1379 slice 2: evidence about skill decay is collected before any level moves (YYYY-MM-DD, #1945)
- **The rule.** The report reads levels and never writes one. It starts from the level that is stored, so it cannot compound. Idle time is vessel-active; the wall figure is kept beside it to show what a stasis would have done.
- **Beside the records.** The report is a table of `skills.db`: it is about that crew and leaves with it at a reset. The event log was refused: it keeps seven days, and its newest rows are shown to the crew.
- **One row per answer.** A dream that finds the same adds to the row's count. Nothing is deleted, and an empty answer is stored too.
- **A connection of its own for each report.** The writers of the skill service share one connection without a lock, so undoing a failed report there could undo another writer's change.
- **A decay period of 0 or less means that the skill does not fade.** Only a missing period reads as 14 days.
- **The switch is one field of the dreaming section,** because the step is a dream step. Decay that changes anything would get a section of its own.
- **Rejected.** A store of its own, a row for each dream with a retention time, and wiring `check_decay`.

```

## 11. Acceptance criteria

- [ ] F0 gave 26 failed; every block applied, each SEARCH matched once.
- [ ] A stasis of N days adds no idle time (U1). Two runs give the same answer in one row (U5). No row of `agent_skills` changes (U5, P2).
- [ ] The switch off: nothing wired, no table (U10 off).
- [ ] The census probe is clean and the tripwire table unchanged (P1).
- [ ] After a report whose commit a reader refused, another connection can write (U14); a stored decay period of 0 survives a restart (U15).
- [ ] A dream cancelled at its UPDATE stores nothing; one cancelled at its COMMIT stores the whole row (U16).
- [ ] The new file passes 26 of 26; F1 matches the base plus the 26; only the three test files of Q-10 to Q-12 changed.
- [ ] The mutants give section 5's counts; the campaign recorded.
- [ ] The generated files of section 6 pass their `--check`.
- [ ] #1945 stays with the backlog after the merge.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** in document order R (4 blocks), Q-1 to Q-12, Q-K1, Q-K2. New files: Q-1 (product), Q-9 (test). Blocks: C0 4; C2 18: `skill_framework.py` 4, `dreaming.py` 3, `finalize.py` 1, `cognition.py` 1 (9 product), `config-profiles.yaml` 3, `store-baseline.yaml` 1, `stasis-census.md` 2, tests 3; C3 2. Paths in C2: 14 (4 changed and 1 new product, 5 documents of which 2 generated, 3 changed and 1 new test). Placeholders: the date, twice. Test functions 16, nodes 26, all red before. Mutants 23 (4, 4, 2, 2, 2, 1, 1, 1, 1, 4, 1, 3, 1, 2, 10, 5, 2, 1, 1, 1, 1, 1, 1), controls 1.

## 12. PR paragraph, tracking, what this does not change

> **AD-1379 slice 2 (#1945): a full dream can report what idleness would do to skill levels, and it lowers none.** Whether an unused skill should fade is the Captain's ruling, and there was no evidence for it. With `dreaming.skill_decay_shadow_enabled` on, each full dream works out on the vessel clock which levels idleness would lower and stores the answer in a new table of `skills.db`. A stasis adds no idle time, and records spared for that reason are listed as such. Dreams with the same answer share one row that counts them. The switch is off by default: then nothing runs and no table is made. No level, prompt, event or route changes. With the switch on or off, a skill whose decay period is 0 (it never fades) now keeps the 0 over a restart; before, it came back as 14 days. Refs #1945.

**Tracking.** Q-K1, Q-K2, the ledger pair. After the merge, on #1945: record slice 2 with P3's reading, and ask the Captain for his word on turning the shadow on.

**Not changed:** `check_decay`, every level and what it permits, `record_exercise` and every other writer of the skill service, the crew's prompts, the code of the API and the UI (they show a stored 0 as 0, section 2.8), reset, qualification.

## 13. Verified Against Codebase (2026-12-26, `G:\tmp\bld-ad1379s1-m2`)

| Claim | Evidence |
|---|---|
| `check_decay` compounds and reads wall time | `skill_framework.py:1652-1669` |
| The record's fields, tallies and times; a stated source gets the record's own time | `skill_framework.py:674-688`, `:1617-1622` |
| The service: one connection, rows by name, `_upsert_record` | `skill_framework.py:1441-1453`, `:1876-1889` |
| `active_age`; `intervals()`; `start` without a path sets no task | `vessel_clock.py:375-385`, `:190-192`, `:267-296` |
| The optional dream step to follow | `dreaming.py:112`, `:249-252`, `:504-510`; `knowledge/continuous_promotion.py:74-98`; `finalize.py:5951-5954` |
| The return for a dream without episodes comes right after it | `dreaming.py:512-521` |
| Dream reinforcement is Step 3 | `dreaming.py:526-529` |
| `runtime.skill_service`, `runtime.vessel_clock` | `runtime.py:1231`, `:3601`; `:1616`, `:3092` |
| A clock that failed to start measures partly wall time | `cognitive_services.py:659-678` |
| The event log keeps 7 days and feeds crew prompts | `config_models/core.py:146-150`; `runtime.py:4310-4324`; `proactive.py:2354-2367` |
| The last flag added, and what it moved | `config-profiles.yaml:15-25`, `:618`; `config-facade-baseline.yaml:51`, `:1555`; `test_ad1270e1_config_facade.py:1610-1611`; `test_ad1152_agentic_correlation.py:307`. The last flag of `DreamingConfig`: `cognition.py:150`, `test_ad1270e2b_cognition_models.py:130`, `test_ad1152:435` |
| The census test counts rows of one table only | `test_ad1375_s1a_conclusions_and_census.py:103-111` (it stops at the next heading), `:131-139` (a row without a line fails) |
| A stored 0 reads as 14; 0 is legal on the way in | `skill_framework.py:1251`; `skill_manifest.py:50-54`, `routers/skills.py:417` |
| The writers of the service, one connection, no lock | `skill_framework.py:1441-1453`, `:1760-1807`, `:1876-1889`, `:2008-2019` |
| The factory gives a plain connection with sqlite3's default lock setting | `storage/sqlite_factory.py:36-38` |
| A statement that is queued on the connection's thread runs, also when nobody waits for it any more (2026-12-27, the installed package) | `aiosqlite/core.py:48-75` (one thread, one queue), `:150-160` (queue, then wait) |
| Guarantees 1 to 3 of 2.9 (2026-12-27, `G:\tmp\bld-s2guard`) | `skill_framework.py:1730-1750` |
| Guarantee 4 of 2.9: the handler names `Exception` (same tree) | `dreaming.py:520-524` |
| The service is built once in `src`, with a file | `startup/communication.py:751-753` |
| The store checker compares tables of listed modules | `check_store_registry.py:55-57`; `store-baseline.yaml:156-161` |

## 14. Absence Verified (2026-12-26, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `src` calls `check_decay` | Grep `\.check_decay\(` in `src/**/*.py` and `tests/**/*.py`, with counts | 9 calls in 4 test files (`test_ad1378_s2b_skill.py` 2, `test_ad628_crew_skill_readiness.py` 1, `test_bf917_template_skills_and_recommission.py` 4, `test_skill_framework.py` 2); none in `src` | yes |
| The new names are free | Grep `skill_decay\|decay_shadow` in `*.py`, `*.md`, `*.yaml` | the event `skill_decay` (`event_registry/crew.py:23`) and two tests of it, S1's contract, one archived prompt | yes; no module or table |
| No test pins the tables of `skills.db` | Grep `agent_skills\|skills\.db` in the tree (first 80 lines shown) | no table list seen | for what was shown; the new table is made only by the step |
| No other test pins the dump of `DreamingConfig` | Grep `dream_events_enabled` in `tests` | `test_ad1152:435`, `test_ad1270e2b:130`, a comment in `test_ad1270e1:1598`, its own test file | yes |
| No new line matches the census | I read the three patterns against every line of Q-1 to Q-5, and in v1.1 against the new lines of Q-2 and of the guard's Q-G1 | none | by reading; P1 runs it |
| No writer of the service holds a lock or rolls back | Grep `self\._db\b\|_lock\|commit\(\|rollback` in `skill_framework.py` | commits only: `:1284`, `:1358` and three in `start` of the registry; `:1447`, `:1453`, `:1787`, `:1806`, `:1889`, `:2019` of the service | yes |
| No other reader of the decay period | Grep `decay_rate_days` in `*.py`, `*.ts`, `*.tsx`; Grep `skill_definitions` in `src`, `scripts`, `tests` (`*.py`) | the readers of section 2.8, definitions and tests; the table is read only at `skill_framework.py:1229` | yes |
| No existing test stores a period of 0 or expects 14 for it | the same first search, over `tests` | values 14, 30, 90, and -1 (refused by the manifest) | yes |
| No text of the v1.1 candidate but 2.9 says what a cancel does (2026-12-27) | Grep `cancel`, any case, in `skill_decay.py`, `skill_framework.py`, `stasis-census.md`, the new test file and this contract, in `G:\tmp\bld-s2guard` | one line, `:161` of this contract | yes |

## 15. Prior Art and Blind Spots

**Internal.** AD-1341 S5 (the optional step, followed), AD-1426 and AD-1428 (shadow stores: a report first, a ruling later), AD-1375 (`active_age`). **External:** S1's two searches on how human skills fade (its section 15) bear on the rate, which this slice does not choose. No new search: the rest is plumbing of this repository. No row of `reference-projects.md` was examined.

- **The crew may stand at FOLLOW almost everywhere.** Then the report is empty for a long time. P3 tells us before the switch is turned.
- **A level counts as idle from the day it was given** when no exercise followed. The report shows it with `last_source` null.
- **Two answers that alternate** give a row at each change. That is the history, and it is bounded by exercises and decay periods.
- **An agent that has left** keeps its records until a reset, so it is reported too. A reader sees the id. Considered, deferred: a filter on the living crew.
- **A write between read and store** is harmless: the report is about the moment it read.
- **A skill whose stored 0 was already overwritten** by an edit in the Skill Library after a restart holds 14 now. Nobody can tell it from a chosen 14; the Captain can set it again.
- **The other writers of the service** also leave their transaction behind when their own commit fails, until the next commit. As on the base; considered, deferred.
- Considered, deferred: a route or a panel for the report; a declaration for `skills.db`.

## 16. Revision 1 (v1.1, 2026-12-27, after review round 1)

Round 1 on v1 (sha16 `193135e33dd3ff97`): NOT READY, two P2. The orchestrator reproduced both and had measured v1's red-before as 21 failed, its two new files as 29 passed, and the census as 46 of 46.

| Finding | Decision | What changed |
|---|---|---|
| SF1 (P2, ordinary with the shadow on) | Option A of 2.8: only a missing period reads as 14 | Q-2: blocks 1 (the comment that says what 0 means) and 3 (the row) new. Q-8: one clause. Q-9: U15 (2 nodes). D20, D21 new; D4 1 to 2, D14 1 to 2 |
| SF2 (P2, injected-only, a regression) | Option B of 2.9: a connection of its own for each report | Q-2: the last block, `save_decay_shadow` only. Q-9: U14, and `_service` takes a factory. D22 new; D10 1 to 2, D12 1 to 2, D15 5 to 8, D16 2 to 3, D17 1 to 2; the texts of D10, D11 and D15 |

**Why v1 missed them.** U3 gave the rule its zero directly and U11 used a stand-in for the registry, so no test went through a restart. U9 failed the step before it reached a database.

**Counts, v1 to v1.1:** blocks in C2 16 to 18 (product 7 to 9); functions 13 to 15; nodes 21 to 24; F0 21 red to 24 red; mutants 19 to 22; F1-A 11 files to 13. Text only: Q-K1, Q-K2, the PR paragraph. Unchanged: Q-1, Q-3 to Q-7, Q-10 to Q-12, R, paths in C2 (14), and every generated or baseline file, because v1.1 adds no setting, no table, no module and no import to the product. The one word stem that new code cannot avoid is in the call `db.close()`.

## 17. Revision 2 (v1.2, 2026-12-27, after review round 2)

Round 2 on v1.1 (sha16 `f0ddd8469a898ada`): SF1 and SF2 are settled, properties (a) to (g) hold. NOT READY on one P3, F1, reach ordinary, no regression: 2.9 said that a cancelled dream stores nothing. The orchestrator ran the reviewer's probe again: `DreamScheduler.stop()` during the COMMIT, a whole second cycle stored, no report, no WARNING, connection given up, skill records unchanged.

| Rank | Option | Correctness and safety | Compatibility and fit | Reversal and cost |
|---|---|---|---|---|
| **1, chosen** | **(A) Say what happens at each await, and pin the boundary** | The stored row is whole and true, and no skill record is touched. The claim was wrong, not the behaviour | No product change | Text and one test |
| 2 | (B) Shield the write, so that a started report always finishes | Still not "a cancel stores nothing": it stores more. The shielded part needs a task of its own that someone must wait for | More of the report would run after the cancel, with its own waits for a lock | New product code and its tests |
| 3 | (C) Take the row back after a cancel | A rollback cannot undo a commit. A second write would have to restore the old row's figures, during a shutdown, and can fail or be cancelled itself | It would delete true evidence, against 2.2 | More code than the write it undoes |
| 4 | (D) Interrupt the connection at a cancel | It races with a commit that is about to end, so the outcome stays uncertain | A second path for one rare case | A test that depends on timing |

**What changed.** Section 2.9: the last paragraph is now a failure paragraph, a cancel table and what follows from it. Section 2.2: two half-sentences that said the same more widely (every dream is counted; every new row has its INFO line). Q-9: `import asyncio` and U16 (1 function, 2 nodes) at the end. D23 new; D10 2 to 4, D12 2 to 3, D15 8 to 10, D16 3 to 5. Sections 3, 4, 5, 8, 9, 11, 13 and 14 follow.

**Counts, v1.1 to v1.2:** functions 15 to 16; nodes 24 to 26; F0 24 red to 26 red; mutants 22 to 23. Unchanged: all blocks (C0 4, C2 18, C3 2), all 14 paths of C2, every product file, every generated or baseline file, Q-K1, Q-K2 and the PR paragraph.

## 18. Revision 3 (v1.3, 2026-12-27, after review round 3)

Round 3 on v1.2 (sha16 `8af13bb723cbb9ac`): F1 is settled and every executed property holds. NOT READY on one P3, F2, reach ordinary, no regression: 2.9 gave `DreamScheduler.stop()` a maximum of 5 seconds. That figure is the setting for a lock, not a limit. The reviewer measured a stop of 5.507 seconds, and the orchestrator 5.5.

**Decision at the brake:** continue, text only. The design holds. This contract promises no shutdown time, because nothing in the code enforces one.

**What changed.** Section 2.9: the lock wait was named as a setting, and the paragraph after the cancel table was rewritten without a figure. Section 17: the same figure in option B. Q-K1: its clause about the lock was reworded. The header and section 9 followed. Section 19 replaces these texts.

**Unchanged:** every product and test file, all blocks but the one sentence of Q-K1, all counts, all mutants. The campaign of record stands while its hashes match.

## 19. Revision 4 (v1.4, 2026-12-27, after review round 4)

Round 4 on v1.3 (sha16 `a8177211dc54469a`): F2 is settled. NOT READY on three P3, no regression. The orchestrator reproduced each.

| Finding | Reach | The sentence that was false |
|---|---|---|
| F3 | ordinary | that `stop()` waits for the dream: a forced dream runs in its caller's task |
| F4 | ordinary | that an error at giving up the connection is logged: a second cancel there is not |
| F5 | injected-only | that a failed report always frees the file: not when giving up the connection fails |

**Decision at the second brake:** continue, with the design line "suspect". The suspect choice was to describe every cancel, stop and give-up in prose. It replaces option A of section 17 as to the text; U16 stays. The mechanism stands.

**What changed.** Section 2.9 now holds four guarantees, two tested cases and a list of what is not promised. The cancel table is gone. Sections 2.2, 4, 5, 8, 9, 11, 13, 17 and 18, Q-K1 and one comment in Q-2 follow.

**Unchanged:** every statement of code, every test file, all counts, all mutants.

## 20. Revision 5 (v1.5, 2026-12-27, after review round 5)

Round 5 on v1.4 (sha16 `d97598dd433d61c7`): F3 and F5 are settled, and the four guarantees of 2.9 hold. NOT READY on one P3, F6, reach ordinary, no regression: a sentence of Q-K1 left out the condition that guarantee 4 of 2.9 states. It is the fact of F4 in a second place.

**Decision at the third brake:** continue, by deletion only. The design line is "suspect", with the choice that section 19 names.

**What changed.** Deleted: that sentence of Q-K1, and the words in 2.3 that said the same. The header and section 9 name this revision and its review.

**Unchanged:** every file of `src` and `tests`, every block but Q-K1, all counts, all mutants.
