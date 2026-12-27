# AD-1379 slice 1: a skill record says whether the skill was ever exercised, and what each exercise was

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 (v1.1, after review round 1; section 16), 2026-12-26 (v1.2, after review round 2; section 17), 2026-12-26 (wording only, after review round 3: R3-1 and R3-2, in sections 2.2 and 17)
**Status:** v1.2, ready for the rebuild and review round 3. I executed nothing: every line, count and red or green below comes from reading. **Owning issue:** #1945 (AD-1379), which stays with the backlog after this slice for slices 2 and 3. The authored part of each commit body ends with `Refs #1945.`; only the repository's standing attribution trailer follows it.
**Dependencies:** AD-428 (skill records), AD-596c (skill bridge), AD-618e (bill step bridge), AD-1378 S2 (violin chain), all in the base.
**Base:** main `3323268ba25fb6c2400aaabb4f0207207a8d3c98`, read at `G:\tmp\pr-main-3323268`. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** AD-1379, existing. No new AD, BF or issue (ceiling today: AD-1435, from `git log --all`; not used).
**Kind:** one slice, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** eight product files, 24 blocks, most of it in `skill_framework.py`. One new test file, 44 nodes. Six existing test files change by one block each. No setting. All counts stand once, at the end of section 11.
**Text:** all new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

A crew member is commissioned with every core and role skill at FOLLOW. The record reads "level 1 (FOLLOW)" whether she has done the thing forty times or never. It also cannot say what an exercise was: work, a lesson, a probe or a dream all add one to `exercise_count`.

**What reading today's tree shows, against the issue's text of 2026-11-29:**

| Issue says | Today |
|---|---|
| `check_decay` at `:1514` has no caller | It is at `skill_framework.py:1522`, and it still has no caller in `src` (section 14) |
| Dream consolidation counts as an exercise | The code does (`dreaming.py:2738`), but **it never runs on the vessel**: `startup/dreaming.py:180-211` builds the engine with no `skill_service` and no `intent_skill_map`, and `_reinforce_skills_for_episodes` returns 0 without them (`dreaming.py:2709-2712`) |
| Unverified: do T2 skills (SKILL.md) track exercise? | **Yes, when the skill names a `probos-skill-id`.** `cognitive_agent.py:8106` and `:8120` call `SkillBridge.record_skill_exercise`, which gives the skill at FOLLOW if needed and counts one exercise. Three of the four files in `config/skills` name one; `leadership-feedback` has an empty id and is not tracked |
| Proven = a qualification bound to the execution profile (AD-1287), re-earned on a model change (AD-1338) | **Neither binding exists for crew.** AD-1287 profiles belong to elastic worker slots, and nothing in `src` constructs `ProfileQualificationStore`. A crew qualification result (`TestResult`, `qualification.py:84-110`) has no model field. AD-1338 (#1565) is planned |

**Three more facts, found while reading:**
1. `last_exercised` is not evidence of an exercise. `acquire_skill` sets it to now with a count of 0 (`:1412`), and `update_proficiency` sets it too (`:1480`).
2. A qualification probe that triggers a SKILL.md counts as ordinary use today: the two calls in `cognitive_agent.py` do not look at `_qualification_test`, which other steps of the same function do (`:8199`, `:8213`, `:8241`).
3. **`check_decay` compounds.** It lowers the stored level and leaves `last_exercised` alone, and works out the drop from that same time on every call. Run daily, a level 4 skill idle for 14 days would fall to 3, then 2 the next day, then 1. It must not be wired as it is (section 2, decision (c)).

## 2. Slicing and decisions

### 2.1 The slices, in build order

| Slice | What it changes | Acceptance | Needs from the Captain |
|---|---|---|---|
| **S1 (this contract)** | Each exercise is stored with its source: work, practice or dream. The record states `latent` or `exercised`, with the reason. Shown on the existing API reads. No prompt, level or gate changes | An old record and a new one both say which they are and why, and never claim proof | Nothing |
| **S2: idle decay in shadow** | A pure reader works out, on the vessel clock, which levels idleness WOULD lower. A report once per full dream cycle, behind a switch that is off by default. No level is written | A stasis of N days adds no idle time; two runs give the same answer (no compounding); no row of `agent_skills` changes | Nothing to build it. His word to switch the shadow on, then the ruling of 2.4 |
| **S3: the crew member's own view, proof, and a first exercise** | Her own skill list says latent, exercised or proven (`proactive.py:2581`, and `standing_orders.py:543`, which reads a profile cached at boot). A passed qualification stores what it was earned on. One onboarding or holodeck path records a first exercise as practice | She can truthfully say "I know about this, but I have not done it yet"; a model change ends "proven"; one drill crosses from start to record | **Two answers:** the wording she reads, because it changes prompts; and what "proven" binds to until AD-1287 reaches crew (my recommendation: the model id and the test's name) |

S1 comes first because S2 needs to know which exercises were real, and S3 needs something true to show. S3 may be split when it is drafted.

### 2.2 Decision (a), representation

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **State derived on read; the source of each exercise stored as a tally in one added column** | One truth. A state cannot disagree with its evidence. A count and its source are written in one row, together |
| 2 | Same derivation, tallies in a new table | An older build would keep them, but every reset, acquire and read must then keep two tables in step |
| 3 | A stored state field | A second copy of a fact, to keep in step at every writer; needs a backfill of old rows |
| 4 | Derived from today's fields only | No storage change, but it cannot tell work from practice, which the issue asks for |

**Existing rows.** `ALTER TABLE ... ADD COLUMN` runs once, when the column is missing. No stored row is rewritten; each reads `{}`. A row with a count of 0 reads latent. A row with a count of 7 reads exercised, "7 with no source on record". Nothing is guessed about the past. An older build run on the same file ignores the column. When it writes a row, that row's tallies go back to `{}`, the count stays, and the record again says that no source is on record.

**Stored sources that cannot be true (v1.1, v1.2).** They are checked once, where a row becomes a record (`_row_to_record`), so every reader and every writer gets checked data.

| Question | Answer |
|---|---|
| What is usable | A JSON object. Each key is `duty`, `practice` or `dream`. Each value holds exactly `count`, a whole number of at least 1, and `last`, a number of at least 0 that can be shown as a date. `exercise_count` is itself a whole number, and the counts together are at most that number. An empty object, an empty text or NULL holds no sources: it reads as `{}` and there is nothing to report |
| One bad entry | Refuses all of them. When they disagree with the count, nothing says which one is wrong |
| What the record reads | The count stands. The sources are `{}`, and the reason says "N with no source on record", or that no exercise is on record when the count reads latent. The record is never dropped, and a read writes nothing |
| The next exercise | Starts from `{}` and writes a clean tally of that one exercise. `record_exercise` needs no new line: the bad text never reaches it. Leaving the bad text in place would mean one more branch, and new exercises with no source |
| Any other write of the record | Replaces the bad text with `{}` as well: one row, one write |
| The log | One WARNING per agent and skill for the life of the service, when sources are refused. It shows the stored value in its quoted Python form, cut at 200 characters. The console reads often, so one per read is noise; none at all would let the next write remove the only trace |

Rejected: checks in the properties only (`record_exercise` would still add to a bad tally); checks in both places (two rules to keep in step; `src` builds a record only from a row or with no sources); a repair at start (rewrites rows); keeping the good entries of a bad tally.

**What SQLite can hand over as `exercise_count` (v1.2).** The column has INTEGER affinity, and beside a whole number `src` only ever writes a whole number. A REAL that something else put there stays REAL when `record_exercise` adds one to it (R3-2). No read changes the stored value.

| Stored | The record reads | Sources beside it | The next exercise |
|---|---|---|---|
| INTEGER, 1 or more | that count, exercised | checked, in whole numbers and so exactly | adds one to the count and to its tally. At 9223372036854775807, the largest whole number SQLite holds, it raises `OverflowError` and writes nothing, as on the base (R3-1) |
| INTEGER, 0 or less | that count, latent | any entry is refused: it is above the count | adds one, starts a clean tally; below 0 that tally too is refused until the count allows it |
| REAL: a fraction, a number beyond 64 bits, plus or minus infinity (SQLite turns any other whole REAL into an INTEGER) | that count; exercised above 0, else latent | **any entry is refused.** A count of exercises is a whole number, and a REAL rounds, so nothing can be added up against it | starts a clean tally each time; it reads as not on record for as long as the counter is REAL |
| TEXT that is no number, BLOB | that value, latent | any entry is refused | fails when it adds one, as on the base |
| NULL (also what SQLite makes of NaN), empty TEXT or BLOB | 0, latent, as on the base | any entry is refused | as for 0 |

**Two older columns.** The new properties also read `exercise_count` and `assessment_history`, which the base's `to_dict` passed on or left out. A count that is text, or a history that is not a list of objects, would end the whole read just as finding 1 did. The properties skip what they cannot read: such a count reads latent, such a history notes no qualification. These checks stand in the properties, not on load, so that no later write changes those two columns.

**`proven` is not a value yet.** Nothing stored would make it true (section 1). A record with a passed qualification says that one is noted and why it does not read as proven. S3 adds the value with its evidence.

### 2.3 Decision (b), the stasis-aware clock (built in S2)

The clock is `VesselClock` (`substrate/vessel_clock.py`), one instance held as `runtime.vessel_clock` (`runtime.py:3092`) and started at `startup/cognitive_services.py:660`. The held-conflict restore gets it as `age=_age` (`agent_working_memory.py:1116`, `open_conflicts.py:405`), and the general form is `active_age(clock, since_wall, now_wall)` (`vessel_clock.py:375`).

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | The reader takes `clock: VesselClock \| None` and computes `active_age(clock, since, now)` | The form AD-1375 gave every other reader. Stored times stay wall-clock |
| 2 | It takes an `age` callable, as `from_records` does | Same result, less plain; useful only where the caller already has one |
| 3 | Shift stored times after each stasis | Rewrites the record; refused by BF-1018's design |

**A stasis of N days adds 0 to a skill's idle time.** With no clock the answer is wall time, as for the other readers; S2 must then report nothing rather than count a stasis.

### 2.4 Decision (c), where decay runs and what it may do (built in S2)

**What a level controls today,** so what decay would really change: whether a SKILL.md with a minimum level loads (`skill_bridge.py:139`, called at `cognitive_agent.py:6851`, `:8597`, `:8858`); the prerequisites of other skills, which need APPLY (`skill_framework.py:1399`); her communication limits and guidance (`proactive.py:3093`, `cognitive_agent.py:8817`); qualification paths (`skill_framework.py:1791`). The routing multiplier (`mesh/routing.py:100`) is not attached to a service.

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **Shadow: a pure function over the records, run once per full dream cycle, one durable report row, behind `skill_decay.shadow_enabled`, default off** | Counts and reports what it WOULD change; writes no level. Memory ageing already runs in that cycle on that clock |
| 2 | The same report, computed only when somebody asks | Simpler, but leaves no evidence over time to rule on |
| 3 | Its own timer | A second background loop for a once-a-day question |
| 4 | Wire `check_decay` now | Refused: it compounds, it ignores stasis, and it lowers a crew member's record before the Captain has seen what it does |

**The report, per record that would drop:** agent, skill, level now, level it would have, active idle days, wall idle days, and the source of the last exercise; plus totals, and the records spared only because stasis was left out.

**What the Captain decides before anything goes live** (after about 30 active days of shadow): (1) whether idleness lowers the stored level at all, or only marks the skill as rusty beside the level she earned. **I recommend the second:** it keeps what she proved, as memory fades from recall and is never deleted (SD-5). (2) Which exercises count against idleness; I recommend work and practice, not dreams. (3) The rate. Fourteen days a level is fast: a 2025 review of human skill retention puts the loss of half the gain at about 6.5 months for accuracy (section 15).

### 2.5 Decision (d), the source of an exercise

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **A keyword on `record_exercise`: `duty`, `practice` or `dream`; left out means "not stated"** | The caller is the only one who knows. A caller that forgets understates; it can never claim work that nobody did |
| 2 | The same, with `duty` as the default | Four fewer test lines change, but a forgotten caller claims real work: an overclaim by default |
| 3 | Reuse `acquisition_source` | Wrong fact: it says how she first got the skill, once. It keeps that meaning and is not touched |

**Every caller (nine calls in seven files):**

| Caller | Source |
|---|---|
| `dreaming.py:2738` | dream |
| `skill_bridge.py:203`, `:213` | duty; practice when the turn is a qualification probe |
| `proactive.py:3308` (an endorsement) | duty |
| `ward_room_pipeline.py:423` (a post) | duty |
| `sop/jit_bridge.py:224`, `:233` (a bill step) | duty |
| `skills/violin/skill.py:113` (a lesson round) | practice |
| `routers/skills.py:166` (the API) | not stated: the route cannot know. Unchanged |

No holodeck path records an exercise today (section 14). S3 adds the first, as practice.

**All three count as exercised,** as the issue says; the reason keeps them apart. A record with dream exercises only says exactly that.

### 2.6 Across a reset

"Exercised but not proven" does not carry over. The new crew member did not do it. Reset tier 2 clears `skills.db` as before, and the skill nature ledger carries only what was proven. No change here.

### 2.7 Standing decisions

| Decision | How S1 stays on the right side |
|---|---|
| SD-5, memory is never deleted | Nothing is removed; no level is lowered |
| SD-12 (told truthfully what it is), SD-13 (honesty is no setting) | The state is worked out from evidence, never typed in. No source means "no source on record". Not proven is said, with the reason |
| Honest absence | "No exercise is on record ... nothing shows that the agent has done it yet" |
| SD-15, shadow until the Captain rules | S1 decides nothing with the state. Decay waits for S2's shadow |

The crew's own prompts do not change in S1, so no crew member reads the new text yet.

## 3. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `docs(skills): contract for a skill record that says how it was exercised (#1945)` |
| F0 | write Q-9's file only and run it on the unchanged product: 42 failed, 2 passed (T15, T20) |
| C1 | Q-1 to Q-10. Subject: `skills: a record says whether the skill was exercised, and what each exercise was` |
| Checks | section 9, then F1-A and F1-B, then the mutation table, then the review |
| C2 | Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `docs(trackers): record slice 1 of #1945 and regenerate the ledger pair` |
| Gate | merge main first, one full broad gate over the three commits, one PR |

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Each commit body ends with `Refs #1945.` The PR body ends the same way and uses no keyword that would end the issue. Put the date of C2 in its two placeholders.

**May not:** edit a product file other than the eight of Q-1 to Q-8, a configuration file, a standing order or anything under `ui/`; change a prompt a crew member reads; wire `check_decay`; write a level; rewrite a stored row at start.

**Hard stops (to the Architect):**
1. A SEARCH does not match exactly once.
2. F0 gives anything but 42 failed and 2 passed.
3. A premise check of section 9 gives another answer.
4. An existing test outside the six files of Q-10 needs a change to pass.
5. An existing record's level, count, times or history changes when the service starts.

## 4. Consumers

| Consumer | What it gets |
|---|---|
| `GET /api/crew/{id}/skills` (`routers/crew.py:830`), the skill console's read | each record gains `state`, `state_reason`, `exercise_sources` |
| `GET /api/skills/agents/{id}/profile`, `GET` of an ontology post (`routers/ontology.py:194`) | the same, through `SkillProfile.to_dict` |
| `POST .../assess`, `POST .../exercise`, `PATCH` and `POST` of a crew skill | the same, in their answers |
| `skill_readiness`, ACM, roster, gap and routing readers | nothing: they read levels and counts, which do not change |
| `SKILL_EXERCISED` listeners | nothing: the payload is unchanged (T15) |
| The UI | nothing: no file in `ui/src` names a record's exercise fields. The keys are additions |

## 5. Tests

New file `tests/test_ad1379_s1_a_skill_says_whether_it_was_exercised.py`, 21 functions, 44 nodes. T4, T14 and T20 use no database; the others use a real SQLite file in `tmp_path`.

| Node | Proves |
|---|---|
| T1 | a commissioned skill reads latent and says why |
| T2 (3) | an exercise is stored under its source and read back from the database |
| T3 | no source: exercised, and the record says that none is on record |
| T4 | the reason, word for word, for a mixed record |
| T5 | a passed qualification does not read as proven, and a later level change keeps the sources |
| T6 | a table from before the column: both rows read truthfully, nothing stored changes, a second start works |
| T7 | an unknown source is refused and counts nothing |
| T8 | the dream path says dream |
| T9 (2) | the bridge says duty or practice, on the first use (which gives the skill) and on the second |
| T10 | a bill step says duty, first and second use |
| T11 (2) | the seam: one real cognitive turn through the real bridge to the database, for both calls; a qualification probe is practice |
| T12 | violin rounds are practice |
| T13 | the crew console route carries the state |
| T14 | census: nine calls, and only the API route states no source |
| T15 | an exercise moves no level, and the event is as before |
| T16 (17) | one kind of unusable sources each: `GET /api/crew/{id}/skills` over HTTP answers 200 with both records, the bad one reads "1 with no source on record", the good one beside it is untouched, and the stored row is as it was |
| T17 | the next exercise on unusable sources counts once more and starts a clean tally |
| T18 | an empty text gives no warning; two reads of unusable sources then give one, which shows what was stored |
| T19 (3) | a count that is text, and two histories of the wrong kind, do not end the read |
| T20 | the census sees a call written with a space or a line break before its bracket |
| T21 (2) | beside a REAL counter of 1e20, a tally equal to it and a tally one above it: over HTTP both read as not on record and the count stands, and the next exercise starts a clean tally instead of adding to the old one |

**Red on the base:** T1 to T14, T16 to T19 and T21, 42 nodes. T15 and T20 are guards and pass. **Red on the v1 product** (tree `8da06a753bde5b895dcc7400b6e9cf0ad7caa52e`) with the new test file: T16 to T19 and T21, 24 nodes; 20 pass. That second run is the evidence for finding 1 of round 1, since on the base these nodes stop at a missing column or argument. **Red on the v1.1 product** (tree `832f99ad27f0272fb69d2adc2e078c4c88309d2f`) with the new test file: T21, 2 nodes; 42 pass. That run is the evidence for finding 1 of round 2. The file states sources as text (`"duty"`) and imports no new name, so it collects on the base.

**Existing tests that move (Q-10):** four pins of the call's arguments (`test_ad437`, `test_ad654a`, `test_ad596c`, `test_ad618e`) and two stand-ins whose `record_exercise` takes two arguments (`test_ad428b`, `test_ad1378_s2b_skill`). Without Q-10 one test in each fails.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1379_s1_a_skill_says_whether_it_was_exercised.py -q -n 0`. M15 and M16 also run the file named in the last column.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| M1 | `skill_framework.py` | `return "exercised" if isinstance(self.exercise_count, (int, float)) and self.exercise_count > 0 else "latent"` | `return "exercised"` | 4 | T1, T6, T13, T19 count |
| M2 | same | `tally["count"] += 1` | `tally["count"] = 1` | 4 | T9 both, T10, T12 |
| M3 | same | `json.dumps(record.exercise_sources)` | `"{}"` | 32 | T2 (3), T5, T8, T9 both, T10, T11 both, T12, T13, T16 (17), T17, T21 both |
| M4 | same | `if unstated > 0:` | `if unstated > 1:` | 20 | T3, T4, T16 (17), T17 |
| M5 | same | `if "exercise_sources" not in columns:` | `if True:` | 1 | T6 |
| M6 | same | `isinstance(entry, dict) and entry.get("source") == "qualification" for entry in self.assessment_history` | `False for entry in self.assessment_history` | 1 | T5 |
| M7 | same | `ExerciseSource(source).value` | `getattr(source, "value", source)` | 1 | T7 |
| M8 | `dreaming.py` | `source=ExerciseSource.DREAM` | `source=ExerciseSource.DUTY` | 1 | T8 |
| M9 | `skill_bridge.py` | `ExerciseSource.PRACTICE if practice else ExerciseSource.DUTY` | `ExerciseSource.DUTY` | 2 | T9 probe, T11 probe |
| M10 | `skill_bridge.py` | `                await self._service.record_exercise(agent_id, entry.skill_id, source=source)` | the same without `, source=source` | 5 | T9 both, T11 both, T14 |
| M11 | `cognitive_agent.py` | `skill_entries[0], practice=_practice)` | `skill_entries[0])` | 1 | T11 probe |
| M12 | `cognitive_agent.py` | `_aug_entry, practice=_practice)` | `_aug_entry)` | 1 | T11 probe |
| M13 | `jit_bridge.py` | `                await self._skill_service.record_exercise(agent_id, mapping.skill_id, source=ExerciseSource.DUTY)` | the same without `, source=ExerciseSource.DUTY` | 2 | T10, T14 |
| M14 | `violin/skill.py` | `source=ExerciseSource.PRACTICE` | `source=ExerciseSource.DUTY` | 1 | T12 |
| M15 | `proactive.py` | `source=ExerciseSource.DUTY` | `source=ExerciseSource.DREAM` | 1 | none here; `tests/test_ad437_action_space.py`, its endorsement test |
| M16 | `ward_room_pipeline.py` | `source=ExerciseSource.DUTY` | `source=ExerciseSource.DREAM` | 1 | none here; `tests/test_ad654a_async_dispatch.py::TestWardRoomPostPipeline::test_pipeline_records_skill_exercise` |
| M17 | `skill_framework.py` | ` or left < 0` | nothing | 3 | T16 count above, T16 counts together above, T17 |
| M18 | same | `count < 1` | `count < 0` | 1 | T16 zero count |
| M19 | same | `type(count) is not int` | `False` | 1 | T16 count true |
| M20 | same | `type(last) not in (int, float)` | `False` | 1 | T16 last true |
| M21 | same | `len(tally) != 2` | `False` | 1 | T16 extra field |
| M22 | same | `ExerciseSource(name)` | `pass` | 1 | T16 unknown source |
| M23 | same | `_day(last)` | `pass` | 3 | T16 last NaN, last infinite, last huge |
| M24 | same | `KeyError, ` | nothing | 1 | T16 no last |
| M25 | same | `if key not in self._unusable_sources:` | `if True:` | 1 | T18 |
| M26 | same | `isinstance(entry, dict) and ` | nothing | 1 | T19 history entry |
| M27 | same | `isinstance(self.assessment_history, list) and ` | nothing | 1 | T19 history null |
| M28 | same | `isinstance(self.exercise_count, (int, float)) and ` | nothing | 1 | T19 count |
| M29 | the new test file | `if "record_exercise" not in text:` | `if ".record_exercise(" not in text:` | 1 | T20 |
| M30 | `skill_framework.py` | `type(exercise_count) is not int` | `False` | 2 | T21 both |
| M31 | same | `json.loads(stored or "{}")` | `json.loads(stored)` | 1 | T18 |
| N1 | `skill_framework.py` | `self.exercise_count > 0 else` | `self.exercise_count >= 1 else` | 0 | control, no change of meaning |

No row removes `last < 0`: Windows refuses a time before 1970 by itself and other systems do not, so its count depends on the host. The check makes the answer the same on both.

M10 and M13: the first call in each file reads `record = await ...` with fewer leading spaces, so the 16-space text stands once.

**Campaign of record:** one run of this table on C1, with the C1 tree id and the sha256 of the eight product files and the test file. If one of them differs later, rerun the rows of that file, and all rows if it is `skill_framework.py` or the test file.

## 7. Focused commands, gate

One process at a time on a quiet host. I did not measure pass counts: run F1 on the base first and compare.

- **F0:** the command of section 6 on the unchanged product: 42 failed, 2 passed. The same command on the v1 product: 24 failed, 20 passed; on the v1.1 product: 2 failed, 42 passed.
- **Expected for F1 on v1.2,** from the orchestrator's v1 totals plus the 25 nodes added since: F1-A 826 passed and 1 skipped, F1-B 362 passed.
- **F1-A, the skill records and their callers (22 files):** `PY -m pytest tests/test_ad1379_s1_a_skill_says_whether_it_was_exercised.py tests/test_skill_framework.py tests/test_ad428b_skill_advanced.py tests/test_ad437_action_space.py tests/test_ad596c_skill_bridge.py tests/test_ad618e_cognitive_jit_bridge.py tests/test_ad654a_async_dispatch.py tests/test_ad1378_s2b_skill.py tests/test_ad1378_s2b_nature.py tests/test_ad628_crew_skill_readiness.py tests/test_ad626_skill_activation.py tests/test_ad631_skill_effectiveness.py tests/test_ad887_skill_library_unification.py tests/test_ad895_skill_library_crud.py tests/test_ad902_skill_management.py tests/test_ad1011_skill_coverage.py tests/test_ad566f_qual_skill_bridge.py tests/test_bf906_acm_commissioning.py tests/test_bf906_doctor_check.py tests/test_bf917_template_skills_and_recommission.py tests/test_bf1070_service_record_live_rank_and_active_skills.py tests/test_acm.py -q -n 0`
- **F1-B, the turn and the structure guards (9 files):** `PY -m pytest tests/test_cognitive_agent.py tests/test_ad1034_cognitive_spine.py tests/test_ad1248_slice_a_crossing.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py tests/test_ad1256_store_registry.py tests/test_ad1346_admission_store_census.py tests/test_phantom_api_precheck_method_calls.py -q -n 0`
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** `PY scripts/run_test_gate.py --label ad-1379-s1 --receipt logs/gates/ad-1379-s1.receipt.json`, the full gate, at the count **Gate workers** sets.

**Generated files.** S1 moves only the ledger pair (`ad-ledger-snapshot.json`, `open-ads-report.md`), by `PY scripts/gen_ad_ledger.py`. It adds no setting, so `config-reference.md` and `config-facade-baseline.yaml` do not move. It adds a column and no table, so `store-baseline.yaml` (which lists table names, `:156-161`) does not move. **For S2, which adds a switch:** `PY scripts/gen_config_reference.py`, then `PY scripts/check_config_facade.py --update-baseline`, and the profile classification that `check_config_profiles.py` asks for.

## 8. Review briefs (GPT Diff Reviewer)

### 8.1 Round 3, a DELTA review of v1.2

"Round 3 on slice 1 of #1945 (AD-1379), a delta review: the staged v1.2 against the round 2 tree `832f99ad27f0272fb69d2adc2e078c4c88309d2f`. Contract `prompts/ad-1379-s1-a-skill-record-says-whether-it-was-ever-exercised-and-how.md`, section 17 for what changed and section 2.2 for the rule. Review the repairs and only those. Three files may differ from round 2: `src/probos/skill_framework.py` (one condition in `_usable_sources`), the new test file (T18, T21 and the type of one helper argument) and the contract. The consumers that must accept it are `GET /api/crew/{id}/skills` and `record_exercise`. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Rerun your round 2 probe B (the REAL counter of 1e20 with a tally one above it, the two key orders, the next exercise) and probe A (the malformed texts). Probe B states the old outcome in its assertions, so change those: each such record must now show its count with no source on record in either key order, and the next exercise must store a tally of 1. Verify these properties. (a) Beside an `exercise_count` that is not a whole number, no source is shown on a read or added to, whatever the tally, and the read answers as the base did. (b) Beside a whole-number count, the check is exact whatever the size and the key order, and an ordinary record reads word for word as in round 2. (c) A read changes neither column. (d) Every tally that `record_exercise` writes beside a whole-number count that was 0 or more is usable on the next read. (e) An empty text or NULL in `exercise_sources` reads as no sources without a warning, and every refused value gives one warning per agent and skill for the life of the service. (f) T21 fails on the round 2 product and passes here. Declared, not findings: everything declared in rounds 1 and 2, except that the log line shows the quoted form of the stored value cut at 200 characters, not its first 200 characters; a fractional counter loses its sources too, because a count of exercises is whole and `src` writes no other; beside a REAL or negative counter an exercise stores a clean tally that later reads refuse, while the record object that `record_exercise` returns still holds that one exercise (no route passes a source); a REAL counter that is too large to grow by one does not grow, and an exercise on a TEXT or BLOB counter fails, both as on the base; what HTTP makes of an infinite or BLOB counter is as on the base. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

### 8.2 Round 2, as sent

"Round 2 on slice 1 of #1945 (AD-1379), a delta review: the staged v1.1 against the round 1 tree `8da06a753bde5b895dcc7400b6e9cf0ad7caa52e`. Contract `prompts/ad-1379-s1-a-skill-record-says-whether-it-was-ever-exercised-and-how.md`, section 16 for what changed and section 2.2 for the rule. Review the repairs and only those; only `src/probos/skill_framework.py`, the new test file and the contract may differ from round 1. The consumers that must accept it are `GET /api/crew/{id}/skills` and `record_exercise`. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) Whatever valid SQLite text stands in `exercise_sources`, the route answers 200 with every record, and a record with unusable sources reads its true count with no source on record. (b) No tally that exceeds `exercise_count`, alone or together, is shown or added to; the next exercise writes a clean tally and one more count. (c) A read writes nothing to the database, and no record is dropped. (d) Every tally that `record_exercise` itself writes is usable, so an ordinary record reads word for word as in round 1. (e) A text in `exercise_count` or a history of the wrong kind does not end a read that the base answered, and neither column is changed by the check. (f) Unusable sources give one warning per agent and skill for the life of the service. (g) The census of T14 sees a call whatever the layout before its bracket, and its nine calls are the same. (h) The test header claims nothing about where a test reads its evidence. Declared, not findings: everything declared in round 1; a tally that is well formed and within the count is believed, as every other stored value is; one bad entry refuses all sources of that record, also when a newer build wrote a source this build does not know; any write of such a record replaces the bad text, and the log line keeps its first 200 characters; the latest date that counts as showable is the host's; the census counts attribute calls by name, so a call through an alias or `getattr` escapes it, and none exists; a malformed `proficiency`, or a history that is not JSON, ends the read on the base too. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

### 8.3 Round 1, as sent

"Round 1 on slice 1 of #1945 (AD-1379), contract `prompts/ad-1379-s1-a-skill-record-says-whether-it-was-ever-exercised-and-how.md`. The change stores what each skill exercise was (duty, practice or dream) and derives `latent` or `exercised`, with a reason, on every read of a skill record. The consumers that must accept it are the skill console route `GET /api/crew/{id}/skills` and an existing `skills.db` written by the base. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) Starting the service on a base `skills.db` adds one column once, changes no stored value, and a second start works. (b) The state follows only from `exercise_count`, and the reason only from stored tallies, so no record claims an exercise that no caller recorded; the tallies never add up to more than the count on any path in `src`. (c) No text or value says that a skill is proven. (d) Each of the nine calls of `record_exercise` states the source that its code path really is, and the API route states none; a qualification probe is practice on both calls in `cognitive_agent.py`. (e) A failure to record still never stops a turn, a post, a bill step, a dream or a lesson. (f) No level, gate, event payload, prompt or setting changes. (g) The six changed existing tests changed only the argument they pin or accept. Declared, not findings: two exercises of the same skill recorded at the same moment can lose one, on the base too, and the count and its tally are then lost together; `check_decay` stays without a caller and is wrong as written (section 1, for slice 2); dream reinforcement is not wired on the vessel; the crew member's own prompt text is slice 3. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 9. Premises to run first (plain scripts, on the built candidate, scratch folder)

| Id | Check | Expected |
|---|---|---|
| P1 | **First.** Copy the live `skills.db` (under `%LOCALAPPDATA%\ProbOS\data`) to the scratch folder, start `AgentSkillService` on the COPY, and compare the nine old columns of every row before and after | equal; the column list gains `exercise_sources`; every value of it is `{}` |
| P2 | On that copy, count the states over all records | a plain reading for the issue: how much of the crew's skill list is latent today |
| P3 | `ExerciseSource("duty") == "duty"` and `json.dumps({ExerciseSource.DUTY.value: 1})` | `True`, `{"duty": 1}` |
| P4 | `time.strftime("%Y-%m-%d", time.gmtime(1798243200))` | `2026-12-26` (T4 rests on it) |
| P5 | Start the BASE service on the copy that the candidate has started, record one exercise, then read it with the candidate | works; that row reads "with no source on record" for its whole count |
| P6 | For slice 2: level 4, `last_exercised` 15 days ago, `check_decay(now)`, then `check_decay(now + 86400)` | level 3, then 2: it compounds |

**Claims that rest on behaviour I only read:** that SQLite gives old rows the default of an added column (P1); that the base's `INSERT OR REPLACE` with nine named columns resets the tenth to its default (P5); the compounding (P6); that `intent.params` carries `_qualification_test` to `_run_cognitive_lifecycle` unchanged (T11 passes it in directly, and the same function already reads it there); that the vessel's dream engine has no skill service.

## 10. Implementation

The eight product files and the six test files have CRLF line ends in the checkout I read. The build script must match line ends as the file has them; with plain LF the multi-line anchors match nothing.

### Q-1: `src/probos/skill_framework.py` (nine blocks)

Block 1 (base `:604`).

SEARCH:
```python
    SHAPE = 7     # Expert+: sets direction for the domain
```
REPLACE:
```python
    SHAPE = 7     # Expert+: sets direction for the domain


class ExerciseSource(str, _Enum):
    """AD-1379 S1 (#1945): what an exercise of a skill was. All count; they are not the same evidence."""
    DUTY = "duty"           # Real work: a post, a bill step, a skill used in an ordinary turn
    PRACTICE = "practice"   # A lesson, a drill, a qualification probe or a holodeck run
    DREAM = "dream"         # Replayed while dreaming


_EXERCISE_LABELS: dict[ExerciseSource, str] = {
    ExerciseSource.DUTY: "in real work",
    ExerciseSource.PRACTICE: "in practice",
    ExerciseSource.DREAM: "replayed in dreams",
}


def _day(at: float) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(at))


def _usable_sources(stored: Any, exercise_count: Any) -> dict[str, dict[str, Any]] | None:
    """AD-1379 S1: a row's ``exercise_sources``, or None when they cannot be true of a record with this count.

    One bad entry refuses them all: when they disagree with the count, nothing says which one is wrong.
    """
    try:
        sources = json.loads(stored or "{}")
        left = exercise_count
        for name, tally in sources.items():
            ExerciseSource(name)
            count, last = tally["count"], tally["last"]
            left -= count
            if (
                type(exercise_count) is not int  # a REAL counter rounds, so no tally can be checked against it
                or len(tally) != 2 or type(count) is not int or count < 1 or left < 0
                or type(last) not in (int, float) or last < 0
            ):
                return None
            _day(last)
        return sources
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, OSError, RecursionError):
        return None  # not JSON, not the expected shape, an unknown source, or a time that no date can show
```

Block 2 (base `:644`).

SEARCH:
```python
        # [{timestamp, level, source, notes}]
```
REPLACE:
```python
        # [{timestamp, level, source, notes}]
    # AD-1379 S1: {ExerciseSource value: {"count", "last"}}. An exercise with no stated source is only in exercise_count.
    exercise_sources: dict[str, dict[str, Any]] = field(default_factory=dict)
```

Block 3 (base `:656-658`).

SEARCH:
```python
            "acquisition_source": self.acquisition_source,
            "suspended": self.suspended,
        }
```
REPLACE:
```python
            "acquisition_source": self.acquisition_source,
            "suspended": self.suspended,
            "state": self.state,
            "state_reason": self.state_reason,
            "exercise_sources": self.exercise_sources,
        }

    @property
    def state(self) -> str:
        """AD-1379 S1: ``"latent"`` (no exercise on record) or ``"exercised"``. Derived on read, never stored.

        There is no ``"proven"``: nothing stored ties a passed qualification to the model and execution
        profile that passed it, so a pass must not read as proof.
        """
        return "exercised" if isinstance(self.exercise_count, (int, float)) and self.exercise_count > 0 else "latent"

    @property
    def state_reason(self) -> str:
        """AD-1379 S1: why the record is in its ``state``, from what is stored and nothing else."""
        if self.state == "latent":
            reason = (
                "No exercise is on record: the model may be able to do this, and nothing shows that the agent has done it yet."
            )
        else:
            parts: list[str] = []
            unstated = self.exercise_count
            for source, label in _EXERCISE_LABELS.items():
                tally = self.exercise_sources.get(source.value)
                if tally:
                    parts.append(f"{tally['count']} {label} (last {_day(tally['last'])})")
                    unstated -= tally["count"]
            if unstated > 0:
                parts.append(f"{unstated} with no source on record")
            reason = f"Exercises on record: {', '.join(parts)}."
        if isinstance(self.assessment_history, list) and any(
            isinstance(entry, dict) and entry.get("source") == "qualification" for entry in self.assessment_history
        ):
            reason += (
                " A qualification is noted in its history, but not the model and profile that passed it, "
                "so the skill does not read as proven."
            )
        return reason
```

Block 4 (base `:1332`, the end of `AgentSkillService.__init__`).

SEARCH:
```python
        self._event_emitter: Callable[[Any, dict[str, Any]], None] | None = None
```
REPLACE:
```python
        self._event_emitter: Callable[[Any, dict[str, Any]], None] | None = None
        # AD-1379 S1: (agent, skill) pairs already warned about, so that a console that reads often logs once
        self._unusable_sources: set[tuple[str, str]] = set()
```

Block 5 (base `:1352-1362`, the end of `_emit` and `AgentSkillService.start`; the registry's `start` has the same body, so the anchor begins in `_emit`).

SEARCH:
```python
                event_type,
                exc_info=True,
            )

    async def start(self) -> None:
        if self._db_path:
            self._db = await self._connection_factory.connect(self._db_path)
            await self._db.execute("PRAGMA foreign_keys = ON")
            self._db.row_factory = aiosqlite.Row
            await self._db.executescript(_SCHEMA)
            await self._db.commit()
```
REPLACE:
```python
                event_type,
                exc_info=True,
            )

    async def start(self) -> None:
        if self._db_path:
            self._db = await self._connection_factory.connect(self._db_path)
            await self._db.execute("PRAGMA foreign_keys = ON")
            self._db.row_factory = aiosqlite.Row
            await self._db.executescript(_SCHEMA)
            await self._db.commit()
            # AD-1379 S1: added once to a table from before it. No stored row is rewritten; each reads '{}'.
            async with self._db.execute("PRAGMA table_info(agent_skills)") as cur:
                columns = {row["name"] async for row in cur}
            if "exercise_sources" not in columns:
                await self._db.execute("ALTER TABLE agent_skills ADD COLUMN exercise_sources TEXT DEFAULT '{}'")
                await self._db.commit()
```

Block 6 (base `:1369-1370`).

SEARCH:
```python
    def _row_to_record(self, row) -> AgentSkillRecord:
        return AgentSkillRecord(
```
REPLACE:
```python
    def _row_to_record(self, row) -> AgentSkillRecord:
        sources = _usable_sources(row["exercise_sources"], row["exercise_count"] or 0)
        if sources is None:
            sources = {}  # AD-1379 S1: the count stands, and its sources read as not on record
            key = (row["agent_id"], row["skill_id"])
            if key not in self._unusable_sources:
                self._unusable_sources.add(key)
                logger.warning(
                    "AD-1379: the stored exercise sources of agent %s for skill %s are not usable and read as not on "
                    "record. The exercise count stands, and the next write of the record replaces them. Stored: %.200r",
                    *key, row["exercise_sources"],
                )
        return AgentSkillRecord(
```

Block 7 (base `:1379`).

SEARCH:
```python
            assessment_history=json.loads(row["assessment_history"] or "[]"),
```
REPLACE:
```python
            assessment_history=json.loads(row["assessment_history"] or "[]"),
            exercise_sources=sources,
```

Block 8 (base `:1502-1508`).

SEARCH:
```python
    async def record_exercise(self, agent_id: str, skill_id: str) -> AgentSkillRecord | None:
        """Record that an agent exercised a skill (resets decay timer)."""
        record = await self._get_record(agent_id, skill_id)
        if not record:
            return None
        record.last_exercised = time.time()
        record.exercise_count += 1
```
REPLACE:
```python
    async def record_exercise(
        self, agent_id: str, skill_id: str, *, source: ExerciseSource | str | None = None,
    ) -> AgentSkillRecord | None:
        """Record that an agent exercised a skill (resets decay timer).

        AD-1379 S1: ``source`` says what the exercise was. A caller that cannot say leaves it out, and the
        record then reads "with no source on record". An unknown source raises ``ValueError`` and counts nothing.
        """
        stated = None if source is None else ExerciseSource(source).value
        record = await self._get_record(agent_id, skill_id)
        if not record:
            return None
        record.last_exercised = time.time()
        record.exercise_count += 1
        if stated is not None:
            tally = record.exercise_sources.setdefault(stated, {"count": 0})
            tally["count"] += 1
            tally["last"] = record.last_exercised
```

Block 9 (base `:1768-1773`).

SEARCH:
```python
            "exercise_count, acquisition_source, suspended, assessment_history) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (record.agent_id, record.skill_id, record.proficiency.value,
             record.acquired_at, record.last_exercised, record.exercise_count,
             record.acquisition_source, int(record.suspended),
             json.dumps(record.assessment_history)),
```
REPLACE:
```python
            "exercise_count, acquisition_source, suspended, assessment_history, exercise_sources) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (record.agent_id, record.skill_id, record.proficiency.value,
             record.acquired_at, record.last_exercised, record.exercise_count,
             record.acquisition_source, int(record.suspended),
             json.dumps(record.assessment_history), json.dumps(record.exercise_sources)),
```

### Q-2: `src/probos/cognitive/dreaming.py` (two blocks, base `:2713-2714`, `:2738`)

SEARCH:
```python
        seen: set[tuple[str, str]] = set()
        reinforced = 0
```
REPLACE:
```python
        from probos.skill_framework import ExerciseSource

        seen: set[tuple[str, str]] = set()
        reinforced = 0
```

SEARCH:
```python
                    await self._skill_service.record_exercise(aid, skill_id)
```
REPLACE:
```python
                    await self._skill_service.record_exercise(aid, skill_id, source=ExerciseSource.DREAM)
```

### Q-3: `src/probos/cognitive/skill_bridge.py` (three blocks, base `:188-191`, `:203`, `:213-214`)

SEARCH:
```python
        agent_id: str,
        entry: CognitiveSkillEntry,
    ) -> None:
        """Record that an agent activated a cognitive skill.
```
REPLACE:
```python
        agent_id: str,
        entry: CognitiveSkillEntry,
        *,
        practice: bool = False,
    ) -> None:
        """Record that an agent activated a cognitive skill.

        AD-1379 S1: it counts as real work, or as practice with ``practice`` (a qualification probe).
```

SEARCH:
```python
            record = await self._service.record_exercise(agent_id, entry.skill_id)
```
REPLACE:
```python
            from probos.skill_framework import ExerciseSource

            source = ExerciseSource.PRACTICE if practice else ExerciseSource.DUTY
            record = await self._service.record_exercise(agent_id, entry.skill_id, source=source)
```

SEARCH:
```python
                await self._service.record_exercise(agent_id, entry.skill_id)
                logger.info(
```
REPLACE:
```python
                await self._service.record_exercise(agent_id, entry.skill_id, source=source)
                logger.info(
```

### Q-4: `src/probos/cognitive/cognitive_agent.py` (three blocks, base `:8099`, `:8106`, `:8120`)

SEARCH:
```python
        # AD-596c: Record cognitive skill exercise (fire-and-forget)
```
REPLACE:
```python
        # AD-1379 S1: a skill used while answering a qualification probe is practice, not real work.
        _practice = bool(intent.params.get("_qualification_test"))

        # AD-596c: Record cognitive skill exercise (fire-and-forget)
```

SEARCH:
```python
                        _bridge.record_skill_exercise(self.id, skill_entries[0])
```
REPLACE:
```python
                        _bridge.record_skill_exercise(self.id, skill_entries[0], practice=_practice)
```

SEARCH:
```python
                            _bridge.record_skill_exercise(self.id, _aug_entry)
```
REPLACE:
```python
                            _bridge.record_skill_exercise(self.id, _aug_entry, practice=_practice)
```

### Q-5: `src/probos/sop/jit_bridge.py` (three blocks, base `:16`, `:224`, `:233-234`)

SEARCH:
```python
from probos.skill_framework import ProficiencyLevel
```
REPLACE:
```python
from probos.skill_framework import ExerciseSource, ProficiencyLevel
```

SEARCH:
```python
            record = await self._skill_service.record_exercise(agent_id, mapping.skill_id)
```
REPLACE:
```python
            record = await self._skill_service.record_exercise(agent_id, mapping.skill_id, source=ExerciseSource.DUTY)
```

SEARCH:
```python
                await self._skill_service.record_exercise(agent_id, mapping.skill_id)
                logger.info(
```
REPLACE:
```python
                await self._skill_service.record_exercise(agent_id, mapping.skill_id, source=ExerciseSource.DUTY)
                logger.info(
```

### Q-6: `src/probos/proactive.py` (one block, base `:3308`)

SEARCH:
```python
                        await rt.skill_service.record_exercise(agent.id, "communication")
```
REPLACE:
```python
                        from probos.skill_framework import ExerciseSource

                        await rt.skill_service.record_exercise(agent.id, "communication", source=ExerciseSource.DUTY)
```

### Q-7: `src/probos/ward_room_pipeline.py` (one block, base `:423`)

SEARCH:
```python
                await _rt.skill_service.record_exercise(agent.id, "communication")
```
REPLACE:
```python
                from probos.skill_framework import ExerciseSource

                await _rt.skill_service.record_exercise(agent.id, "communication", source=ExerciseSource.DUTY)
```

### Q-8: `src/probos/skills/violin/skill.py` (two blocks, base `:22`, `:113`)

SEARCH:
```python
from probos.skill_framework import AgentSkillService, ProficiencyLevel, SkillCategory, SkillDefinition
```
REPLACE:
```python
from probos.skill_framework import AgentSkillService, ExerciseSource, ProficiencyLevel, SkillCategory, SkillDefinition
```

SEARCH:
```python
            exercised = await self._skills.record_exercise(agent_id, VIOLIN_BY_EAR.skill_id)
```
REPLACE:
```python
            exercised = await self._skills.record_exercise(agent_id, VIOLIN_BY_EAR.skill_id, source=ExerciseSource.PRACTICE)
```

### Q-9: `tests/test_ad1379_s1_a_skill_says_whether_it_was_exercised.py` (new file)

```python
"""AD-1379 S1 (#1945): a skill record says whether the skill was ever exercised, and what each exercise was.

Sources are written as text, so the file also collects on a tree from before the change.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest
from fastapi import FastAPI

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.skill_bridge import SkillBridge
from probos.routers.crew import crew_developmental_skills
from probos.routers.crew import router as crew_router
from probos.routers.deps import get_runtime
from probos.skill_framework import AgentSkillRecord, AgentSkillService, ProficiencyLevel
from probos.skills.violin.skill import VIOLIN_BY_EAR, ViolinSkillChain
from probos.sop.jit_bridge import BillJITBridge
from probos.types import IntentMessage

CREW = "crew-1"
SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
OLD_COLUMNS = (
    "agent_id, skill_id, proficiency, acquired_at, last_exercised, exercise_count, acquisition_source, "
    "suspended, assessment_history"
)
OLD_TABLE = """
CREATE TABLE agent_skills (
    agent_id TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    proficiency INTEGER DEFAULT 1,
    acquired_at REAL DEFAULT 0,
    last_exercised REAL DEFAULT 0,
    exercise_count INTEGER DEFAULT 0,
    acquisition_source TEXT DEFAULT 'commissioning',
    suspended INTEGER DEFAULT 0,
    assessment_history TEXT DEFAULT '[]',
    PRIMARY KEY (agent_id, skill_id)
)
"""


@contextlib.asynccontextmanager
async def started(path: Path) -> AsyncIterator[AgentSkillService]:
    service = AgentSkillService(db_path=str(path / "skills.db"))
    await service.start()
    try:
        yield service
    finally:
        await service.stop()


async def held(service: AgentSkillService, skill_id: str, agent_id: str = CREW) -> AgentSkillRecord:
    """The record as the database holds it."""
    return next(r for r in await service.get_all_records(agent_id) if r.skill_id == skill_id)


async def held_when_exercised(service: AgentSkillService, skill_id: str, agent_id: str) -> AgentSkillRecord:
    """The record once its first exercise is stored: the turn records it in a task of its own."""
    for _ in range(500):
        for record in await service.get_all_records(agent_id):
            if record.skill_id == skill_id and record.exercise_count > 0:
                return record
        await asyncio.sleep(0.01)
    raise AssertionError(f"no exercise of {skill_id} was stored")


# T1
async def test_a_commissioned_skill_is_latent_and_says_why(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        data = (await held(service, "sensors")).to_dict()
    assert data["state"] == "latent"
    assert data["state_reason"] == (
        "No exercise is on record: the model may be able to do this, and nothing shows that the agent has done it yet."
    )
    assert data["exercise_sources"] == {}


# T2
@pytest.mark.parametrize(
    ("source", "label"), [("duty", "in real work"), ("practice", "in practice"), ("dream", "replayed in dreams")]
)
async def test_an_exercise_is_stored_under_its_source(tmp_path: Path, source: str, label: str) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source=source)
        record = await held(service, "sensors")
    assert record.exercise_count == 1
    assert record.exercise_sources == {source: {"count": 1, "last": record.last_exercised}}
    assert record.state == "exercised"
    assert record.state_reason.startswith(f"Exercises on record: 1 {label} (last ")


# T3
async def test_an_exercise_with_no_source_is_counted_and_said_so(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors")
        data = (await held(service, "sensors")).to_dict()
    assert (data["state"], data["exercise_count"], data["exercise_sources"]) == ("exercised", 1, {})
    assert data["state_reason"] == "Exercises on record: 1 with no source on record."


# T4
def test_the_reason_keeps_the_sources_apart() -> None:
    today = 1_798_243_200.0  # 2026-12-26, 00:00 UTC
    record = AgentSkillRecord(
        agent_id=CREW,
        skill_id="sensors",
        exercise_count=7,
        exercise_sources={
            "dream": {"count": 2, "last": today - 2 * 86400},
            "duty": {"count": 3, "last": today},
            "practice": {"count": 1, "last": today - 86400},
        },
    )
    assert record.state_reason == (
        "Exercises on record: 3 in real work (last 2026-12-26), 1 in practice (last 2026-12-25), "
        "2 replayed in dreams (last 2026-12-24), 1 with no source on record."
    )


# T5
async def test_a_passed_qualification_does_not_read_as_proven(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source="duty")
        await service.update_proficiency(CREW, "sensors", ProficiencyLevel.ASSIST, source="qualification")
        record = await held(service, "sensors")
    assert record.proficiency is ProficiencyLevel.ASSIST
    assert record.state == "exercised"
    assert record.state_reason.endswith("so the skill does not read as proven.")
    assert record.exercise_sources["duty"]["count"] == 1  # another write keeps what was recorded


# T6
async def test_a_table_from_before_the_column_reads_truthfully(tmp_path: Path) -> None:
    path = str(tmp_path / "skills.db")
    rows = [
        (CREW, "never_done", 1, 100.0, 100.0, 0, "commissioning", 0, "[]"),
        (CREW, "often_done", 3, 100.0, 900.0, 4, "mentoring", 0, '[{"source": "captain", "level": 3}]'),
    ]
    async with aiosqlite.connect(path) as db:
        await db.execute(OLD_TABLE)
        await db.executemany(f"INSERT INTO agent_skills ({OLD_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        await db.commit()

    for _start in range(2):  # the second start finds the column
        async with started(tmp_path) as service:
            never, often = await held(service, "never_done"), await held(service, "often_done")
            assert never.to_dict()["state"] == "latent"
            assert often.to_dict()["state"] == "exercised"
            assert often.state_reason == "Exercises on record: 4 with no source on record."

    async with aiosqlite.connect(path) as db:
        cursor = await db.execute(f"SELECT {OLD_COLUMNS} FROM agent_skills ORDER BY skill_id")
        assert [tuple(row) for row in await cursor.fetchall()] == rows


# T7
async def test_an_unknown_source_is_refused_and_counts_nothing(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        with pytest.raises(ValueError):
            await service.record_exercise(CREW, "sensors", source="holiday")
        assert (await held(service, "sensors")).exercise_count == 0


# T8
async def test_a_dream_says_dream(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        engine = DreamingEngine(
            router=None, trust_network=None, episodic_memory=None, config=None,
            skill_service=service, intent_skill_map={"scan": "sensors"},
        )
        assert await engine._reinforce_skills_for_episodes([SimpleNamespace(agent_ids=[CREW], intent_type="scan")]) == 1
        record = await held(service, "sensors")
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {"dream": 1}


# T9
@pytest.mark.parametrize(("practice", "source"), [(False, "duty"), (True, "practice")], ids=["work", "probe"])
async def test_the_bridge_says_work_or_practice_on_every_use(tmp_path: Path, practice: bool, source: str) -> None:
    async with started(tmp_path) as service:
        bridge = SkillBridge(None, None, service)
        entry = SimpleNamespace(name="scan-well", skill_id="sensors")
        await bridge.record_skill_exercise(CREW, entry, practice=practice)  # she holds none: it is given, then exercised
        await bridge.record_skill_exercise(CREW, entry, practice=practice)
        record = await held(service, "sensors")
    assert record.exercise_count == 2
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {source: 2}


# T10
async def test_a_bill_step_is_work_on_every_use(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        jit = BillJITBridge(
            skill_bridge=SkillBridge(None, None, service),
            catalog=SimpleNamespace(list_entries=lambda: []),
            skill_service=service,
        )
        step = {"bill_id": "bill", "step_id": "step", "action": "cognitive_skill", "agent_id": CREW}
        for _ in range(2):
            await jit.on_step_completed({"type": "bill_step_completed", "data": step})
        record = await held(service, "duty_execution")
    assert record.exercise_count == 2
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {"duty": 2}


class _Turn(CognitiveAgent):
    """A real agent whose model steps are stand-ins, so that one real cycle runs without a model."""

    agent_type = "skill_state_test"
    instructions = "Skill state test agent."

    async def perceive(self, intent: Any) -> dict:
        return {"params": {}, "correlation_id": "", "memories": []}

    async def _recall_relevant_memories(self, intent: Any, observation: dict) -> dict:
        return observation

    async def decide(self, observation: dict) -> dict:
        return {"llm_output": ""}

    async def act(self, decision: dict) -> dict:
        return {"success": True, "result": "ok"}

    async def report(self, result: dict) -> dict:
        return {"success": True, "result": "ok"}


# T11
@pytest.mark.parametrize(
    ("params", "source"),
    [({"text": "scan"}, "duty"), ({"text": "scan", "_qualification_test": True}, "practice")],
    ids=["work", "probe"],
)
async def test_a_turn_records_work_and_a_probe_records_practice(tmp_path: Path, params: dict, source: str) -> None:
    async with started(tmp_path) as service:
        agent = _Turn()
        agent._skill_bridge = SkillBridge(None, None, service)
        agent._augmentation_skills_used = [SimpleNamespace(name="write-well", skill_id="writing")]
        await agent._run_cognitive_lifecycle(
            IntentMessage(intent="direct_message", params=params),
            "Scan well.",
            [SimpleNamespace(name="scan-well", skill_id="sensors")],
        )
        matched = await held_when_exercised(service, "sensors", agent.id)
        augmented = await held_when_exercised(service, "writing", agent.id)
    for record in (matched, augmented):
        assert {k: v["count"] for k, v in record.exercise_sources.items()} == {source: 1}


# T12
async def test_violin_rounds_are_practice(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        chain = ViolinSkillChain(skills=service, harness=None, bridge=None, timeline=lambda: None)
        lesson = {"lesson_id": "lesson-1", "agent_id": CREW}
        await chain.opened(lesson)
        await chain.round_completed(lesson)
        await chain.round_completed(lesson)
        record = await held(service, VIOLIN_BY_EAR.skill_id)
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {"practice": 2}


# T13
async def test_the_crew_console_read_carries_the_state(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.acquire_skill(CREW, "writing")
        await service.record_exercise(CREW, "writing", source="practice")
        answer = await crew_developmental_skills(
            CREW, runtime=SimpleNamespace(skill_service=service, skill_registry=None)
        )
    skills = {item["skill_id"]: item for item in answer["skills"]}
    assert {name: item["state"] for name, item in skills.items()} == {"sensors": "latent", "writing": "exercised"}
    assert skills["writing"]["exercise_sources"]["practice"]["count"] == 1
    assert skills["writing"]["state_reason"].startswith("Exercises on record: 1 in practice (last ")


def sources_stated(text: str) -> list[bool]:
    """For each call of ``record_exercise`` in a source text: does it state a source?"""
    if "record_exercise" not in text:
        return []
    return [
        any(keyword.arg == "source" for keyword in node.keywords)
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "record_exercise"
    ]


# T14
def test_every_caller_states_a_source_but_the_api_route() -> None:
    """A new caller must say what its exercise was, or be added here with a reason why it cannot."""
    found = {p.relative_to(SRC).as_posix(): sources_stated(p.read_text(encoding="utf-8")) for p in SRC.rglob("*.py")}
    assert {name: calls for name, calls in found.items() if calls} == {
        "cognitive/dreaming.py": [True],
        "cognitive/skill_bridge.py": [True, True],
        "proactive.py": [True],
        "routers/skills.py": [False],  # the route is told an exercise happened, not what it was
        "skills/violin/skill.py": [True],
        "sop/jit_bridge.py": [True, True],
        "ward_room_pipeline.py": [True],
    }


# T15
async def test_an_exercise_moves_no_level_and_its_event_is_as_before(tmp_path: Path) -> None:
    events: list[tuple[str, dict[str, Any]]] = []
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors", proficiency=ProficiencyLevel.APPLY)
        service.set_event_emitter(lambda event, payload: events.append((event.name, payload)))
        await service.record_exercise(CREW, "sensors")
        record = await held(service, "sensors")
    assert record.proficiency is ProficiencyLevel.APPLY
    assert events == [
        (
            "SKILL_EXERCISED",
            {
                "agent_id": CREW,
                "skill_id": "sensors",
                "to_level": 3,
                "source": "exercise",
                "timestamp": record.last_exercised,
                "reason": "recorded_exercise",
            },
        )
    ]


UNUSABLE = {
    "count above": '{"duty": {"count": 2, "last": 100.0}}',
    "counts together above": '{"duty": {"count": 1, "last": 100.0}, "dream": {"count": 1, "last": 100.0}}',
    "no last": '{"duty": {"count": 1}}',
    "extra field": '{"duty": {"count": 1, "last": 100.0, "note": NaN}}',
    "not an object": "[1]",
    "tally not an object": '{"duty": 1}',
    "negative count": '{"duty": {"count": -1, "last": 100.0}}',
    "zero count": '{"duty": {"count": 0, "last": 100.0}}',
    "count true": '{"duty": {"count": true, "last": 100.0}}',
    "last true": '{"duty": {"count": 1, "last": true}}',
    "last NaN": '{"duty": {"count": 1, "last": NaN}}',
    "last infinite": '{"duty": {"count": 1, "last": Infinity}}',
    "last huge": '{"duty": {"count": 1, "last": 1e18}}',
    "last negative": '{"duty": {"count": 1, "last": -86400.0}}',
    "unknown source": '{"holiday": {"count": 1, "last": 100.0}}',
    "not JSON": "{",
    "too deep": "[" * 100_000,
}


async def overwrite(path: Path, column: str, value: str | float) -> None:
    """Put a value in the ``sensors`` row past the service, as a hand edit or another build could."""
    async with aiosqlite.connect(str(path / "skills.db")) as db:
        await db.execute(f"UPDATE agent_skills SET {column} = ? WHERE skill_id = 'sensors'", (value,))
        await db.commit()


async def console_read(service: AgentSkillService) -> dict[str, dict[str, Any]]:
    """The crew member's skills by id, as the console gets them over HTTP."""
    app = FastAPI()
    app.include_router(crew_router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(skill_service=service, skill_registry=None)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        answer = await client.get(f"/api/crew/{CREW}/skills")
    assert answer.status_code == 200
    return {item["skill_id"]: item for item in answer.json()["skills"]}


# T16
@pytest.mark.parametrize("stored", list(UNUSABLE.values()), ids=list(UNUSABLE))
async def test_unusable_sources_read_as_not_on_record(tmp_path: Path, stored: str) -> None:
    async with started(tmp_path) as service:
        for skill_id in ("sensors", "writing"):
            await service.acquire_skill(CREW, skill_id)
            await service.record_exercise(CREW, skill_id, source="practice")
        await overwrite(tmp_path, "exercise_sources", stored)
        skills = await console_read(service)
    assert skills["sensors"]["exercise_count"] == 1
    assert skills["sensors"]["exercise_sources"] == {}
    assert skills["sensors"]["state_reason"] == "Exercises on record: 1 with no source on record."
    assert skills["writing"]["state_reason"].startswith("Exercises on record: 1 in practice (last ")
    async with aiosqlite.connect(str(tmp_path / "skills.db")) as db:
        cursor = await db.execute("SELECT exercise_count, exercise_sources FROM agent_skills WHERE skill_id = 'sensors'")
        assert await cursor.fetchone() == (1, stored)  # the read changed nothing


# T17
async def test_an_exercise_on_unusable_sources_starts_a_clean_tally(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source="duty")
        await overwrite(tmp_path, "exercise_sources", UNUSABLE["count above"])
        await service.record_exercise(CREW, "sensors", source="practice")
        record = await held(service, "sensors")
    assert record.exercise_count == 2
    assert record.exercise_sources == {"practice": {"count": 1, "last": record.last_exercised}}
    assert record.state_reason.endswith(", 1 with no source on record.")


# T18
async def test_unusable_sources_are_warned_about_once(tmp_path: Path, caplog: Any) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        with caplog.at_level(logging.WARNING, logger="probos.skill_framework"):
            await overwrite(tmp_path, "exercise_sources", "")
            await held(service, "sensors")  # an empty text holds nothing to report
            await overwrite(tmp_path, "exercise_sources", UNUSABLE["not an object"])
            await held(service, "sensors")
            await held(service, "sensors")
    warnings = [record.getMessage() for record in caplog.records if record.name == "probos.skill_framework"]
    assert len(warnings) == 1
    assert "agent crew-1 for skill sensors" in warnings[0] and "'[1]'" in warnings[0]


# T19
@pytest.mark.parametrize(
    ("column", "value", "state"),
    [
        ("assessment_history", "[1]", "exercised"),
        ("assessment_history", "null", "exercised"),
        ("exercise_count", "many", "latent"),
    ],
    ids=["history entry", "history null", "count"],
)
async def test_other_columns_of_the_wrong_kind_do_not_end_the_read(
    tmp_path: Path, column: str, value: str, state: str
) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source="duty")
        await overwrite(tmp_path, column, value)
        assert (await console_read(service))["sensors"]["state"] == state


# T20
def test_the_census_sees_a_call_in_any_layout() -> None:
    assert sources_stated("service.record_exercise ('crew', 'skill')\n") == [False]
    assert sources_stated("service.record_exercise\\\n    ('crew', 'skill', source='duty')\n") == [True]


# T21
@pytest.mark.parametrize("count", [10**20, 10**20 + 1], ids=["equal", "one above"])
async def test_sources_beside_a_counter_that_rounds_read_as_not_on_record(tmp_path: Path, count: int) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await overwrite(tmp_path, "exercise_count", 1e20)  # beyond 64 bits, so SQLite keeps it as REAL
        await overwrite(tmp_path, "exercise_sources", f'{{"duty": {{"count": {count}, "last": 100.0}}}}')
        before = (await console_read(service))["sensors"]
        await service.record_exercise(CREW, "sensors", source="practice")
        after = (await console_read(service))["sensors"]
    for skill in (before, after):
        assert skill["exercise_count"] == 1e20
        assert skill["exercise_sources"] == {}
        assert skill["state_reason"] == "Exercises on record: 1e+20 with no source on record."
    async with aiosqlite.connect(str(tmp_path / "skills.db")) as db:
        cursor = await db.execute("SELECT exercise_sources FROM agent_skills WHERE skill_id = 'sensors'")
        stored = (await cursor.fetchone())[0]
    assert stored.startswith('{"practice": {"count": 1, "last": ')  # a clean tally; the old one is gone
```

### Q-10: six existing tests, one block each

`tests/test_ad437_action_space.py` (base `:259`)

SEARCH:
```python
            "agent-123", "communication"
```
REPLACE:
```python
            "agent-123", "communication", source="duty"
```

`tests/test_ad654a_async_dispatch.py` (base `:827`)

SEARCH:
```python
            "agent-001", "communication",
```
REPLACE:
```python
            "agent-001", "communication", source="duty",
```

`tests/test_ad596c_skill_bridge.py` (base `:221`)

SEARCH:
```python
    bridge._service.record_exercise.assert_called_once_with("agent_1", "skill_a")
```
REPLACE:
```python
    bridge._service.record_exercise.assert_called_once_with("agent_1", "skill_a", source="duty")
```

`tests/test_ad618e_cognitive_jit_bridge.py` (base `:166`)

SEARCH:
```python
        skill_service.record_exercise.assert_awaited_once_with("agent_1", "duty_execution")
```
REPLACE:
```python
        skill_service.record_exercise.assert_awaited_once_with("agent_1", "duty_execution", source="duty")
```

`tests/test_ad428b_skill_advanced.py` (base `:365`)

SEARCH:
```python
    async def record_exercise(self, agent_id: str, skill_id: str) -> None:
```
REPLACE:
```python
    async def record_exercise(self, agent_id: str, skill_id: str, *, source: Any = None) -> None:
```

`tests/test_ad1378_s2b_skill.py` (base `:1026`)

SEARCH:
```python
        async def record_exercise(self, agent_id: str, skill_id: str) -> Any:
```
REPLACE:
```python
        async def record_exercise(self, agent_id: str, skill_id: str, *, source: Any = None) -> Any:
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1945 (YYYY-MM-DD), AD-1379 slice 1 -- a skill record says whether the skill was ever exercised, and what each exercise was.**
- **Cause.** A crew member holds every core and role skill at FOLLOW from her first day. The record read the same whether she had done the thing forty times or never, and work, a lesson, a qualification probe and a dream all added one to the same count.
- **Change.** Each exercise is stored with its source: real work, practice or dream. The record states `latent` or `exercised` and why, on the existing skill reads of the API. Records from before the change say that their exercises have no source on record. A restart adds one column to `skills.db` and rewrites no row; no new setting. Tests: `tests/test_ad1379_s1_a_skill_says_whether_it_was_exercised.py`. Contract `prompts/ad-1379-s1-a-skill-record-says-whether-it-was-ever-exercised-and-how.md`.
- **Unchanged.** Every level, what a level permits, the events, and what the crew read about themselves. No skill reads as proven yet. Idle decay still has no caller: it comes next, in shadow. Slices 2 and 3 stay on #1945.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1945 -- AD-1379 slice 1: a skill's state is worked out from evidence, never stored (YYYY-MM-DD, #1945)
- **(a) Derived, not stored.** The state follows from the exercise count, and the reason from a tally per source kept in the same row. A stored state could disagree with its evidence. Old rows are not rewritten and say that no source is on record.
- **Not proven, and it says so.** A crew qualification does not record the model or profile that passed it, so a pass is mentioned and does not count as proof. Slice 3 adds `proven` together with that evidence.
- **(b) One clock.** Idle time will be measured with the vessel clock's `active_age`, so a stasis adds none. Stored times stay wall-clock.
- **(c) Decay in shadow first.** `check_decay` is not wired: run daily it would lower a level again each day for the same idle time. Slice 2 reports what idleness would change, behind a switch that is off by default. The Captain rules on that evidence.
- **(d) The caller says what an exercise was.** Work, practice or dream. A caller that says nothing is recorded as not stated, so forgetting can only understate. `acquisition_source` keeps its meaning: how the skill was first given.
- **Rejected.** A stored state field; real work as the default source; wiring decay live.

```

## 11. Acceptance criteria

- [ ] F0 gave 42 failed and 2 passed, the new file on the v1 product 24 failed and 20 passed, and on the v1.1 product 2 failed and 42 passed; every Q block applied, each SEARCH matched once.
- [ ] Unusable stored sources: the console read answers 200 with every record, the count stands, and the next exercise starts a clean tally (T16 to T19, T21).
- [ ] P1 on a copy of the live `skills.db`: every old value equal, one column added.
- [ ] A commissioned skill reads `latent` with its reason (T1); an old row with a count reads `exercised`, no source on record (T6).
- [ ] A real turn, a probe, a dream, a bill step and a violin round are each stored as what they were (T8 to T12).
- [ ] The crew console route carries the state (T13).
- [ ] No text or value claims proof (T5); no level or event changes (T15).
- [ ] The new file collects 44 nodes and passes; F1-A and F1-B match the base plus the 44; only the six test files of Q-10 changed.
- [ ] The mutants give section 6's counts; the campaign recorded.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #1945 stays with the backlog for slices 2 and 3 after the merge.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 12 `Q-` headings in document order (Q-1 to Q-10, Q-K1, Q-K2): 32 SEARCH/REPLACE blocks and 1 new file (Q-9). Blocks per file: `skill_framework.py` 9, `dreaming.py` 2, `skill_bridge.py` 3, `cognitive_agent.py` 3, `jit_bridge.py` 3, `proactive.py` 1, `ward_room_pipeline.py` 1, `violin/skill.py` 2 (24 product); six existing test files 1 each (6); `PROGRESS.md` 1, `DECISIONS.md` 1 (2). Paths per commit: C0 1; C1 15 (8 product, 1 new test, 6 existing tests); C2 4. Placeholders: the date in C2 (2). New test functions 21, new nodes 44. Red-before: 42 failed, 2 passed on the base; 24 failed, 20 passed on the v1 product; 2 failed, 42 passed on the v1.1 product. Mutants 31, controls 1 (M1 to M16: 4, 4, 32, 20, 1, 1, 1, 1, 2, 5, 1, 1, 2, 1, 1, 1; M17 to M31: 3, 1, 1, 1, 1, 1, 3, 1, 1, 1, 1, 1, 1, 2, 1; N1: 0). F1: 2 groups, 31 files (A 22, B 9). F2: 2 files.

## 12. PR paragraph, tracking, what this does not change

> **AD-1379 slice 1 (#1945): a skill record says whether the skill was ever exercised, and what each exercise was.** A crew member holds every core and role skill at FOLLOW from her first day, and the record read the same whether she had done the thing or not. Each exercise is now stored with its source: real work, practice (a lesson or a qualification probe) or dream. The record states `latent` or `exercised`, with the reason, on the existing skill reads of the API. Records from before the change say that their exercises have no source on record; no stored row is rewritten. Stored sources that cannot be true of a record read as not on record, with one warning, and never end the read. No skill reads as proven, because a crew qualification does not yet record the model that passed it. No level, gate, event, prompt or setting changes. Six existing tests changed only the argument they pin or accept. Slices 2 (idle decay in shadow, on the vessel clock) and 3 (the crew member's own view, proof, and a first exercise in onboarding or the holodeck) stay on #1945. Refs #1945.

**Tracking.** Q-K1, Q-K2 and the regenerated ledger pair. Both entries start with `#1945`, so AD-1379 is not reported as finished. No roadmap row. After the merge, on #1945: record slice 1 as done, with P2's reading, and correct the issue's facts from the table in section 1.

**Not changed:** levels and what they permit; `check_decay`; `acquisition_source`; qualification; who may read; the violin lesson beyond the one word that says a round is practice; the crew's prompts; the UI; anything the reset does.

## 13. Verified Against Codebase (2026-12-26; main `3323268ba`, read at `G:\tmp\pr-main-3323268`)

| Claim | Evidence |
|---|---|
| Record fields, `to_dict` | `skill_framework.py:633-658` |
| Table, nine columns; no other schema for it | `skill_framework.py:1051-1062` |
| An added column after start has a precedent in the file | `skill_framework.py:1121-1144` |
| `acquire_skill` sets `last_exercised` with count 0 | `skill_framework.py:1407-1415` |
| `record_exercise`, `check_decay`, the upsert | `skill_framework.py:1502`, `:1522`, `:1762-1775` |
| `check_decay` works out the drop from an unchanged time | `skill_framework.py:1540-1555`: `record.proficiency` is written, `last_exercised` is not |
| T2 use is recorded | `cognitive_agent.py:8099-8124`, `skill_bridge.py:186-223` |
| A probe is marked in `intent.params`, read in the same function | `cognitive_agent.py:7943`, `:8199`; set at `qualification_tests.py:59` |
| Dream reinforcement needs two things the vessel does not give | `dreaming.py:2709-2712`; `startup/dreaming.py:180-211`; `config/system.yaml:16` (`intent_skill_map: {}`) |
| The bill step bridge is wired | `startup/finalize.py:5922-5934` |
| Violin rounds | `skills/violin/skill.py:106-122` |
| The clock | `vessel_clock.py:375-385`; `runtime.py:3092`; `agent_working_memory.py:1116`; `open_conflicts.py:400-407` |
| The crew member reads levels only | `proactive.py:2580-2583`, shown at `cognitive_agent.py:11860-11862`; `standing_orders.py:543` |
| Console route | `routers/crew.py:830-859` |
| Test mode | `pyproject.toml:194`, `asyncio_mode = "auto"` |

## 14. Absence Verified (2026-12-26, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `src` calls `check_decay` | Grep `check_decay` in `src` | `skill_framework.py:978` (a comment), `:1522` (the definition) | yes; tests call it in four files |
| Nine calls of `record_exercise` in `src` | Grep `\.record_exercise\(` in `src` | 10 lines in 7 files; one is a docstring (`dreaming.py:2701`) | yes; T14 counts them by AST |
| No holodeck path records an exercise | Grep `record_exercise` in `src/probos/holodeck` | none | yes |
| Nothing constructs the AD-1287 store | Grep `ProfileQualificationStore\(` in `src` | none | yes |
| A crew qualification result records no model | Grep `model`, `model_id`, `model_name` (whole words) in `cognitive/qualification.py` | none | yes, for that file; a test's own `details` could hold one, and I did not read each |
| Nothing attaches a skill service to the dream engine or the router later | Grep `set_skill_service\(` and `_skill_service\s*=` in `src` | setters in `mesh/routing.py` and `ontology`; the only calls are the ontology's | yes |
| No UI file reads the exercise fields | Grep `exercise_count`, `acquisition_source`, `last_exercised` in `ui/src` and `scripts` | none | yes |
| Only one `AgentSkillService` is built in `src` | Grep `AgentSkillService\(` | `startup/communication.py:753` | yes |
| No test outside Q-10 pins the call's arguments | Grep `record_exercise` in `tests` | the six of Q-10; the other wrappers in `test_ad1378_s2b_skill.py` pass `*args, **kwargs` | yes |

## 15. Prior Art and Blind Spots

**Internal.** The `ALTER TABLE` steps in the same file (followed, but the column is looked up instead of swallowing the error). AD-1375's `active_age` form for S2. In `docs/research`, seven files hold the words "latent", "dormant" or "exercis"; I counted them and did not read them, so I do not claim that none bears on this.

**External, two searches, titles and extracts only.** [Arthur et al. 1998](https://www.gwern.net/doc/psychology/spaced-repetition/1998-arthur.pdf): loss grows with the time of nonuse and shrinks with overlearning. A [2025 review in Psychological Bulletin](https://pubmed.ncbi.nlm.nih.gov/40455501/) puts the loss of half the gain at about 6.5 months for accuracy and 13 for speed. **Adapted for S2:** evidence for the Captain's choice of rate, not a rule, since a model's weights do not fade. [Open Badges 3.0](https://www.imsglobal.org/spec/ob/v3p0/impl) attaches evidence to each achievement. **Adapted:** the state always comes with its evidence. Its signed credentials: not needed here.

**Blind spots considered.**
- Two exercises of one skill at the same moment can lose one, on the base too (read, add, write). The count and its tally are lost together, so the record stays consistent.
- `acquire_skill` on a held skill resets the count, and now the tallies with it: one row, one write.
- A Ward Room post counts as work for `communication`, also a purely social one. It is real communication; the record says no more than that.
- The API's assess route accepts any `source` text, "qualification" included. That is one more reason why the word alone is not proof.
- A probe of a skill she never used now reads "exercised, 1 in practice". That is true, and the reason says which kind it was.
- Considered, deferred: a source in the `SKILL_EXERCISED` event; the UI; a lock around the read and write.

## 16. Revision 1 (v1.1, 2026-12-26, after review round 1)

Round 1 on tree `8da06a753bde5b895dcc7400b6e9cf0ad7caa52e` was NOT READY on three findings. All three are repaired here; nothing is left over to file.

| Finding | Reading | Repair |
|---|---|---|
| F1, P2, injected-only, a regression | Upheld. v1 took the decoded column as it was (`skill_framework.py:1440` in that tree) and `state_reason` trusted it (`:699-703`) | Checked in `_row_to_record`; the rule stands in section 2.2. Q-1 blocks 1, 3, 4, 6, 7; T16 to T18; M17 to M25 |
| The same class, found while repairing F1 | v1's `state` and `state_reason` also failed on a count that is text (`:686`) and on a history that is not a list of objects (`:707`). The base answered both | Q-1 block 3; T19; M26 to M28 |
| F2, P3 | Upheld. The filter wanted a bracket right after the name | The census is a function that looks for the bare name first; T20; M29 |
| F3, P3, size | Upheld. The sentence before it was as broad (T4 and T14 open no database), so it goes too. The note on collection stays, word for word | Q-9 header |

**Who can write such a column.** No code in `src`: `record_exercise` is the only one that adds to a tally, and it adds to the count in the same write; an older build puts the column back to its default. A hand edit, a restore or a later build can.

**Evidence for the new lines** (v1 tree and base): `src` builds an `AgentSkillRecord` in two places, `_row_to_record` and `acquire_skill` (Grep `AgentSkillRecord\(`: v1 `:1430`, `:1468`), and the second gives no sources. No test names `_row_to_record` or builds the service without its `__init__` (Grep `_row_to_record|AgentSkillService\.__new__` in `tests`: none; the two subclasses in `test_ad1378_s2b_skill.py:965`, `:1023` define no `__init__`). In the base `skill_framework.py`, the anchors of blocks 4, 6 and 7 each stand once (`:1332`, `:1369-1370`, `:1379`), and `KeyError` and `_day` do not occur. The route has no dependency but `get_runtime` (`routers/crew.py:36`, `:838-841`).

**Unchanged:** the other seven product files, the six existing tests, the trackers, the commits and their subjects. The PR paragraph gains one sentence.

**What to run again:** F0; the new file on the v1 product; F1-A and F1-B; P1 and P5, because every read now passes the check; the mutation table in full, once, on v1.1 (it had not run on v1). P3, P4 and P6 stand. P2 waits as before.

## 17. Revision 2 (v1.2, 2026-12-26, after review round 2)

Round 2 on tree `832f99ad27f0272fb69d2adc2e078c4c88309d2f` was NOT READY on three findings, all injected-only. The product changes by one condition. Nothing is left over to file.

| Finding | Reading | Decision |
|---|---|---|
| R2-1, P2, a regression | Upheld. The check subtracted whole numbers from a counter that SQLite kept as REAL, and the excess rounded away | **Refuse any source beside a counter that is not a whole number.** One condition in `_usable_sources` (Q-1 block 1); T21; M30 |
| R2-2, P3 | The reading is right, the claim was too wide. An empty text holds no trace that a later write could remove | **Claim narrowed** (2.2, "What is usable"): empty or NULL is no sources, not unusable sources. No product line; T18 pins it; M31 |
| R2-3, P3 | The reading is right, the claim was inexact | **Claim narrowed** (2.2, "The log"): the quoted form, cut at 200 characters. No product line, no test |

**Why not the reviewer's repair for R2-1** (add the counts up and compare the total with the counter). It stops the case reported and leaves two of the same family. A tally equal to a counter of 1e20 passes; the next exercise makes it one more, while the counter cannot grow, so a tally above the counter is written and returned. And `state_reason` still subtracts from the REAL counter to say how many have no source. With the condition, every sum in both places is over whole numbers, which Python adds exactly, for every ordinary record and for every record as it is read. No ordinary record can get a REAL counter: the column defaults to 0, `acquire_skill` stores 0 and `record_exercise` adds 1. A REAL that something else stored is written back as a REAL by the next exercise, and the record which that call returns still subtracts from it in its reason (R3-2).

**Why no code for R2-2 and R2-3.** For R2-2, reading NULL and empty text as unusable is one word less in the code, but it reports a loss where nothing was lost. For R2-3, a slice before the quoting would need its own guard for a value that is not TEXT, on a path that must never end the read.

**The sweep: every sentence on a total, a limit or a sum.** 2.2 "What is usable", "What the record reads", "The next exercise" and "The log" are corrected, and a table says what each kind of counter reads. In section 16, "it adds to the count in the same write" holds for a whole-number counter; beside a REAL one the add can round away, and the sources then read as not on record. The briefs of 8.2 and 8.3 stay as sent; where they speak of a total or of 200 characters, 2.2 is the rule. The trackers and the PR paragraph make no such claim and do not move.

**Changed:** Q-1 block 1 (one line added, one line gains `or`); Q-9 (one argument type, T18, T21). Every other block, the commits, the trackers, the six existing tests and the PR paragraph are as in v1.1.

**What to run again:** the series has not run on v1.1, so it runs once and in full on v1.2: F0, the new file on the v1 and v1.1 products, F1-A, F1-B, P1, P5 and the whole mutation table.
