# BF-1018 (#1927), slice 2: a supported way to record a past stasis in the vessel clock's ledger

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (v2: the build of v1 met the hard stop "an existing test needs a change" in F1b. v2 adds block Q-13, one figure of the file-write census, and the group F1f. The design, the product text and the new tests are those of v1.)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (v3: review round 1 of the v2 candidate gave three findings, all repaired here. F1: a ledger removed after the command's first look was created again. F2: a failure after the commit was reported as "Nothing was changed". F3: the retention note described only rows of a boot. Changed blocks: Q-7, Q-8, Q-9, Q-12, Q-K1. New: decisions D11 and D12, tests T9, C8 and C9, mutants M17 to M22, group F1g.)
**Status:** v3, ready for the build and review round 2. Its author executed nothing of the product (section 14, last paragraph). **Owning issue:** #1927, which stays as it is after this slice: its live check L3 must pass at a later start. The authored part of each commit body ends with `Refs #1927.`; only the repository's standing attribution trailer follows it.
**Base:** main `8ec495e93f50aa07b116367d7a0330f5e69b4f72`. Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** none new. No AD, no BF, no issue.
**Kind:** one slice, three commits (contract, change, trackers).
**Size:** product: `src/probos/substrate/vessel_clock.py` (one function, one exception, one result, two small helpers), `src/probos/__main__.py` (one command), the retention note in `src/probos/substrate/storage_declarations.py`. Tests: one new file, and one figure of one existing census. Counts are at the end of section 13.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

The vessel clock leaves a stasis out of memory age only when the stasis is a row of its ledger, and only `VesselClock.start()` writes one (`vessel_clock.py:223-233`). A stasis that no clock saw can never be added.

- **How it happened live.** On 2026-12-18 an older build, which has no vessel clock, started first. It read the 17-day stop from the session record (`probos.log:4032`, "stasis duration: 17d 13h"), and when it stopped it wrote a new session record. The current build then recorded only the 2m 18s between the two (`probos.log:4685`).
- **Effect.** The clock counts 17 days of stasis as active time. Every memory from before the stop is past the 24-hour and the 168-hour tier of dream Step 12, so the dream passes of that run archived 1,147 episodes. The next start goes on at that rate. (That the missing row caused all 1,147 is an inference; the numbers and the 10% cap agree with it.)
- **Reach is ordinary.** Any start of a build from before BF-1018, or a boot on which the clock could not start (`cognitive_services.py:673-678`, "may never be recorded"), loses a stasis the same way.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | The surface | **A flat subcommand, `probos record-stasis --start S --end E [--dry-run] [--data-dir D]`,** handled in `__main__.py`. See the ranking below. |
| D2 | Where the rules and the SQL live | **`record_past_stasis` in `vessel_clock.py`,** beside the schema. The module stays the only writer of the ledger, and the SQL census keeps its one row for it. The command parses, guards and prints. |
| D3 | How a running vessel is detected | **The AD-816 pidfile** (`probos.pid`). The writing run holds it with `acquire_pidfile`, as `probos reset` does, so no vessel can start and load the ledger halfway. A dry run only asks (`assert_no_other_instance`) and leaves no file. `vessel_run.stopped_clean` is no detector: after a crash it reads 0 with nothing running. |
| D4 | The source | **`operator`.** The two others are `heartbeat` and `session_record` (`vessel_clock.py:211`). No product code branches on the stored source (section 15, A1). |
| D5 | The two mark columns | **NULL.** They hold the marks a boot chose its start from. An operator's row was chosen from none. |
| D6 | Backup or transaction | **One transaction, no copy.** `BEGIN IMMEDIATE`, read, check, insert one row, commit. A failure before the commit leaves the ledger as it was. The command makes no copy; the Captain's steps (section 4) take one first, because an added row has no supported removal. On Windows a second program that holds the ledger makes the command wait five seconds (SQLite's default), then answer that the ledger could not be used, exit 1. |
| D7 | A second identical run | **Adds nothing, says so, exit 0.** An exact duplicate is not an error; it is never a second row. |
| D8 | Later than the last-alive mark | **Refused.** The stop the vessel is in is recorded by its next start. A row that reached past the mark would move that start's row, and the time between the mark and the row would be lost from the ledger. |
| D9 | Instants | **ISO 8601 with a UTC offset (`Z`), or wall seconds.** A time without an offset is refused: local time here is seven hours from UTC. A number below 1,000,000,000 is refused, because the compact date `20261201` is a valid number of seconds in 1970 and would remove 56 years. |
| D10 | The live interval | **Not in the code.** Section 4 gives the readings for the Captain. |
| D11 (v3, F1) | A ledger that disappears while the command runs | **Never created again; exit 3 and the text of a missing ledger, whenever it is found missing.** Order: look (no pidfile is touched, and no missing directory is created), take the guard, look again when writing, then connect. The second look is enough for a writing run: `probos reset` removes the ledger only while it holds the same pidfile. A dry run holds nothing, so it connects through BF-906's `read_only=True`, which never creates the file; if that connection fails and the file is gone, the answer is exit 3. Any other database failure stays exit 1. |
| D12 (v3, F2) | What is reported after the commit | **The rows already read plus the added one, in start order.** Nothing is read after the commit, so no failed statement can turn a committed row into "Nothing was changed". Two rows cannot have the same start: every row has a positive length, so they would overlap. |

**D1, ranked.** None adds a dependency, a route or a UI.

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | A flat subcommand | the pattern of `rebuild-episodic`, `backup-reclaim` and `verify-snapshot`: maintenance on the data directory with the vessel down |
| 2 | A group `probos stasis record` | room for more verbs that nobody has asked for |
| 3 | `VesselClock.start()` finds and repairs the gap by itself | it would have to guess from old logs; a wrong guess has no supported removal |
| 4 | An HTTP route on the running vessel | the running clock holds the ledger in memory; it would need a reload path and an authority rule |

**D11, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | A second look under the pidfile for a writing run; the existing read-only connection for a dry run | uses what exists; no shared file changes; covers every supported program that removes the ledger |
| 2 | An existing-only writable mode (`mode=rw`) as one more keyword of the concrete `SQLiteConnectionFactory.connect` | would also cover a ledger deleted by hand in the instant between the second look and the connection; no supported program does that, and it changes a file every store uses |
| 3 | The same in the `ConnectionFactory` protocol | the largest reach: every implementation, wrapper and test double of `connect` |
| 4 | Remove a 0-byte file after the failure | repairs the effect; it is a delete on the data directory, and it can race |
| 5 | Take the pidfile first and look once | `acquire_pidfile` creates a missing data directory and leaves `probos.pid.lock` in it |

`record_past_stasis` with a factory supplied by a caller uses the protocol's `connect(db_path)`, which has no read-only form. A dry run then sends no write, but whether the connection creates a file is that factory's business. No product code supplies one.

**Touching is allowed.** A row may start where another ends. Only shared time is an overlap.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

1. **C0, the contract.** Subject: `Build prompt for recording a past stasis (#1927)`. Path: this file.
2. **C1, the change.** Apply Q-12 (the test file) first and run it on the unchanged product: 30 nodes, 30 fail. Then apply Q-1 to Q-11 and Q-13, stage, and run F1 (section 7). Subject: `A past stasis can be recorded in the vessel clock's ledger (#1927)`. Five paths: `src/probos/substrate/vessel_clock.py`, `src/probos/substrate/storage_declarations.py`, `src/probos/__main__.py`, `tests/test_bf1018_s2_record_a_past_stasis.py`, `tests/test_ad1346_admission_file_write_census.py`.
3. **Mutants (section 6)** in a detached scratch worktree of C1, removed afterwards.
4. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: a past stasis can be recorded (#1927)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` if the generator changes them.
5. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**Commit bodies:**
- C0: `The contract of slice 2: an operator command that adds one missing stasis row, with the vessel down.`
- C1: ``The vessel clock leaves a stasis out of memory age only when its ledger holds the stasis, and only a start of the clock writes one. `probos record-stasis --start S --end E` adds one row for a stasis that no clock saw, marked with the source `operator`. It refuses while a vessel runs on the data directory, and it refuses a stasis that overlaps a recorded one, ends in the future or ends after the last-alive mark. A second identical run adds nothing, `--dry-run` writes nothing, and the command never creates a ledger, also when a reset removes it meanwhile. One new test runs the real dream engine's Step 12, with the real activation tracker and clock and a stand-in episode store, over the same ledger before and after the row. The file-write census counts one more `unlink`: the command removes the pidfile it held.``
- C2: `The progress and decision entries of slice 2, and the regenerated ledger pair.`

**May not:** edit `VesselClock.start()`, `stop()` or the schema; edit `pidfile_guard.py`, `activation_tracker.py`, `dreaming.py`, any configuration file, any file under `ui/`, or any existing test beyond the figure and the comment line of Q-13; add a dependency; run the command on, or write to, the live data directory.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run gives anything but 30 failed.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test needs a change other than Q-13.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Inside the envelope:** building, testing and merging the command. It changes no default, setting, schema, authority or approval rule.
- **Only the Captain:** running it on the live ledger. That is an operation against a live production system, and an added row has no supported removal. No agent or orchestrator runs it there, not even with `--dry-run`, before he answers the question on #1927.
- **Also the Captain's:** restoring the 1,147 archived episodes. This slice does not touch them; they stay archived.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

**For the Captain, after the merge and before the next start.** The two instants, as readings:

| Instant | Reading | Source |
|---|---|---|
| **Start: 2026-12-01T07:17:40Z** (1796109460) | the previous session's shutdown | `probos.log:3921`, "ProbOS shutting down..." at 00:17:40 local (UTC-7). The session record is written just before that line (`shutdown.py:1116-1147`); on 2026-12-18 the record said 20:38:02.17Z and the line 13:38:02. |
| **End, best: 2026-12-18T20:33:12Z** (1797625992) | the older build's stasis-recovery instant | `probos.log:4032`, 13:33:12 local. The clock ends a stasis at the same point of the boot, so this is the row it would have written. |
| End, not chosen: 20:33:41Z | the EventLog `started` row (the orchestrator's reading) | 29 seconds of a running vessel would count as stasis |

They give 17 d 13 h 15 m 32 s, which agrees with the logged "17d 13h". The original record is gone: the older build overwrote it, and no `session_last.json` was found in the backup `20261218-203551`. The log has whole seconds, so the start may be up to a second early. Both instants are before the existing row (20:38:02Z).

1. Stop the vessel. Copy `vessel_clock.db` to a safe place.
2. From the build that has this command: `probos record-stasis --start 2026-12-01T07:17:40Z --end 2026-12-18T20:33:12Z --dry-run`. It prints the row it would add and the rows the ledger holds.
3. The same command without `--dry-run`. It prints the row it added and all rows after.
4. Start **that same build**. An older build must not start first, or the present stop is lost in the same way. The present stop, from 2026-12-18 on, is recorded by the start itself.
5. Look at the first hour's archive count (L3 of #1927): in line with ordinary running, not hundreds.

## 5. Tests

One new file, `tests/test_bf1018_s2_record_a_past_stasis.py`: 18 functions, 30 nodes. Real SQLite ledgers under `tmp_path`, written by the real `VesselClock`. The arranged ledger has the live shape: an unrecorded 17-day stop, five minutes of an older build, then the clock's first boot with a 138-second row and one hour of running.

| Id | Test function | Nodes | Claim |
|---|---|---|---|
| T1 | `test_the_added_row_takes_the_missing_days_out_of_every_age` | 1 | the whole row, its source and NULL marks; an age across the stop shrinks by 17 days; a time before the stop maps to itself |
| T2 | `test_step_12_archives_a_memory_from_before_the_stop_until_the_row_is_added` | 1 | the real `DreamingEngine`, `ActivationTracker` and clock over a stand-in episode store (`AsyncMock`, no collection): Step 12 asks the store to evict it in both tiers before the row, in neither after |
| T3 | `test_a_stasis_that_cannot_be_true_is_refused_and_nothing_is_written` | 9: `not_finite`, `compact_date`, `zero_length`, `reversed`, `future`, `overlap_tail`, `overlap_inside`, `overlap_around`, `after_the_mark` | each refusal, for a writing run and a dry run |
| T4 | `test_a_stasis_may_end_where_a_recorded_one_starts` | 1 | touching is no overlap |
| T5 | `test_a_ledger_no_vessel_has_run_on_is_refused` | 1 | no last-alive mark, no row |
| T6 | `test_a_second_run_adds_nothing` | 1 | the same answer, the same ledger |
| T7 | `test_a_dry_run_leaves_the_ledger_byte_for_byte` | 1 | nothing written |
| T8 | `test_the_next_start_records_its_own_stop_beside_the_added_row` | 1 | `start()` is unaffected |
| T9 (v3) | `test_a_supplied_factory_is_asked_through_its_protocol` | 1 | a caller's factory gets the path alone; a dry run through it writes nothing |
| C1 | `test_the_command_adds_the_row_once_and_releases_the_pidfile` | 2: `options-first`, `options-last` | the real `main`; a second run; `--data-dir` in either position |
| C2 | `test_the_command_shows_a_dry_run_and_takes_wall_seconds` | 1 | nothing written |
| C3 | `test_the_command_refuses_while_a_vessel_runs_on_the_data_directory` | 2: `write`, `dry-run` | a live owner of the pidfile; exit 2 |
| C4 | `test_the_command_never_creates_a_ledger` | 1 | exit 3, the directory stays empty |
| C5 | `test_the_command_names_a_refusal_and_releases_the_pidfile` | 1 | exit 1 |
| C6 | `test_the_command_refuses_an_instant_it_would_have_to_guess` | 2: `no_offset`, `no_instant` | exit 2 |
| C7 | `test_the_command_says_when_the_file_is_no_ledger` | 1 | exit 1, no traceback |
| C8 (v3, F1) | `test_the_command_does_not_recreate_a_ledger_that_a_reset_removed` | 2: `write`, `dry-run` | the ledger goes between the first look and the guard's answer; exit 3, no ledger, no pidfile left |
| C9 (v3, F2) | `test_the_command_reports_a_committed_row_when_every_later_statement_fails` | 1 | every statement after the commit fails; exit 0, "Added", and the row is stored |

C8 wraps `acquire_pidfile` or `assert_no_other_instance` in `probos.pidfile_guard`, not in `probos.__main__`: the command imports both inside the function. The wrapper removes the ledger first and then asks the real guard, which is the order of a reset that ends just before.

**Red before: 30 of 30, each on its own.** The file imports modules and `default_factory`, which the base has, not the new names, so it collects on the base. T1 to T9 call `vc.record_past_stasis`, which raises `AttributeError` there (T2 first passes its "before" half, which is the defect). C1 to C9 run the real `main`, which on the base answers "invalid choice" with exit 2: C1, C2, C4, C5, C7, C8 and C9 expect another code, and C3 and C6, which also expect 2, look for words that answer does not hold. Against the v2 candidate three of the four v3 nodes are red (C8 both, C9); T9 is green there, because v2 handed every factory the path alone.

**The v2 tests under v3.** No body of T1 to T8 or C1 to C7 changes. T3, T7, C2 and C3 `dry-run` now use the read-only connection. C4 also holds that a missing ledger is refused before the pidfile is touched: its last line finds the directory empty. The helper of T2 has a longer docstring.

**One existing test changes, by one figure (Q-13).** `test_every_file_with_a_file_write_is_a_row_and_every_row_is_one` in `tests/test_ad1346_admission_file_write_census.py` counts every file-write call under `src` by name. The command's removal of its pidfile (Q-9) is one more `unlink`, so 74 becomes 75. No assertion is weakened: it stays an equality over all names. It is no part of the 30 nodes or of the red-before run.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once in the file named (the script asserts the count before writing). Read and write with universal newlines. One command for every row: `PY -m pytest tests/test_bf1018_s2_record_a_past_stasis.py -q -n 0`. It collects 30 nodes. The count is pytest's number of failed nodes. Against v2, five rows have a new count (M9, M11, M12, M13, M15), M16 has a new Old text, and M17 to M22 are new; every other row is as it was.

**In `src/probos/substrate/vessel_clock.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 a row inside another is let in | `iv.start_wall < end and start < iv.end_wall` | `iv.start_wall < end and start < iv.start_wall` | T3 `overlap_inside`: 1 |
| M2 touching is an overlap | `iv.start_wall < end and start < iv.end_wall` | `iv.start_wall <= end and start < iv.end_wall` | T4: 1 |
| M3 the future check is gone | `if end > now:` | `if False:` | T3 `future` (it meets the mark rule, so other words): 1 |
| M4 the mark rule is gone | `if end > last_alive:` | `if False:` | T3 `after_the_mark`: 1 |
| M5 a ledger with no mark | `if last_alive is None:` | `if False:` | T5: 1 |
| M6 a zero length is let in | `if not start < end:` | `if start > end:` | T3 `zero_length`: 1 |
| M7 a compact date is let in | `if start < EARLIEST_STASIS_WALL:` | `if False:` | T3 `compact_date`: 1 |
| M8 no duplicate rule | `already = any(iv.start_wall == start and iv.end_wall == end for iv in rows)` | `already = False` | T6, C1 both: 3 |
| M9 a dry run writes | `if not dry_run and not already:` | `if not already:` | T7 and C2 (the read-only connection refuses the insert), T9 (the row is written): 3 |
| M10 another source | `OPERATOR_SOURCE = "operator"` | `OPERATOR_SOURCE = "session_record"` | T1, C1 both: 3 |
| M11 nothing is committed | `await db.commit()  # the one row, whole or not at all` | `pass  # the one row, whole or not at all` | T1, T2, T4, T6, T8, C1 both, C9: 8 |
| M17 (F1) a dry run may create the file | `read_only=dry_run` | `read_only=False` | C8 `dry-run`: 1 |
| M18 (F2) the ledger is read after the commit | `rows = sorted([*rows, interval], key=lambda iv: iv.start_wall)` | `rows = await _read_intervals(db)` | C9: 1 |
| M19 (F2) the added row is put last | `sorted([*rows, interval], key=lambda iv: iv.start_wall)` | `[*rows, interval]` | T1, T6: 2 |
| M20 (F1) a supplied factory gets a keyword its protocol lacks | `db = await connection_factory.connect(db_path)` | `db = await connection_factory.connect(db_path, read_only=dry_run)` | T9: 1 |
| N1 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/__main__.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M12 the write takes no pidfile | `stasis_pidfile = acquire_pidfile(data_dir)` | `stasis_pidfile = None` | C3 `write`, C8 `write` (the guard is never asked, so nothing removes the ledger and the row is added): 2 |
| M13 the dry run does not ask | `assert_no_other_instance(data_dir)  # a dry run leaves no file` | `pass  # a dry run leaves no file` | C3 `dry-run`, C8 `dry-run` (likewise: exit 0): 2 |
| M14 a time with no offset | `if instant.tzinfo is None:` | `if False:` | C6 `no_offset`: 1 |
| M15 the pidfile stays | `stasis_pidfile.unlink(missing_ok=True)` | `pass` | C1 both, C5, C8 `write`: 4 |
| M16 no look before the pidfile | `if not stasis_ledger.is_file():  # before the pidfile is touched` | `if False:  # before the pidfile is touched` | C4 (the second look still answers 3, but `probos.pid.lock` is left in the directory): 1 |
| M21 (F1) no look under the pidfile | `if not stasis_ledger.is_file():  # a reset ended before the pidfile was ours` | `if False:  # a reset ended before the pidfile was ours` | C8 `write`: 1 |
| M22 (F1) a dry run that finds no ledger | `if not stasis_ledger.is_file():  # a dry run found it gone, and created none` | `if False:  # a dry run found it gone, and created none` | C8 `dry-run`: 1 |
| N2 no-op control | `def _stasis_instant(text: str) -> float:` | `def _stasis_instant(text: str) -> float:  # control` | 0 |

**No mutant for Q-13.** The candidate without Q-13 is the candidate of v1, and the orchestrator ran F1b on it: 1 failed (that census test, 75 found against 74), 205 passed. The census is an equality, so either side alone is red. A row here would repeat that run, and the one command above does not collect the census file. Q-13 therefore changes no count in this table.

**No mutant for Q-8.** The note is text for a reader; no test pins it (section 15, A7).

**Campaign of record:** one run of the whole table (24 rows) on the C1 of v3. The campaign of the v2 candidate (18 of 18) does not carry over: both product files and the test file differ. Record the C1 tree id, the sha256 of the two product files and of the test file, and the results. If one of them differs later, rerun all rows.

## 7. Focused commands, gate

One process at a time.

**F1 (C1, staged), 35 files in seven groups of five.** F1b is green only with Q-13.
- **F1a, the clock and the command's class rule:** `PY -m pytest tests/test_bf1018_s2_record_a_past_stasis.py tests/test_bf1018_vessel_clock.py tests/test_bf1041_unclean_stop.py tests/test_bf1033_stasis_record_one_instant.py tests/test_bf916_root_options_reach_every_command.py -q -n 0`
- **F1b, censuses that read `vessel_clock.py`, its declaration or its imports:** `PY -m pytest tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1256_store_registry.py tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1270b_architecture_fitness.py -q -n 0`
- **F1c, the neighbouring commands and the pidfile:** `PY -m pytest tests/test_ad819_rebuild_episodic.py tests/test_bf984_rebuild_binding.py tests/test_ad1296_working_dir_ownership.py tests/test_ad816_pidfile_guard.py tests/test_bf892_spawn_env_guard.py -q -n 0`
- **F1d, tests that read the source of `__main__.py`, guard names, layout:** `PY -m pytest tests/test_ad1137_doctor.py tests/test_bf781_isolation_claims.py tests/test_bf938_episode_source_guard.py tests/test_bf925_guard_names.py tests/test_ad1324_srp_layout.py -q -n 0`
- **F1e, the other commands of `main` and the outside-runtime censuses:** `PY -m pytest tests/test_ad1341_s1_reset_and_erase.py tests/test_ad1341_s3_review_cli.py tests/test_ad1341_s6_records_snapshot.py tests/test_ad1346_admission_egress_census.py tests/test_ad1346_admission_effect_census.py -q -n 0`
- **F1f, the other scans that read a changed file for a kind of thing this change adds (a file write, a `.db` name, an import, a SQL write, a call in `__main__.py`); by reading, none moves (section 15, A6):** `PY -m pytest tests/test_ad1344_constitution_write_refusal.py tests/test_ad1265_backup_coverage.py tests/test_layer_boundaries.py tests/test_ad1346_admission_store_writes.py tests/test_ad1340_s1_restore_reset.py -q -n 0`
- **F1g (v3), the read-only connection and the factory: the two tests that record `read_only` callers, the factory's own tests, the one that counts `_open_read_only` in `__main__.py`, and a double of `connect(read_only=...)`; by reading, none moves (section 15, A7):** `PY -m pytest tests/test_bf906_doctor_check.py tests/test_bf901_s3_token_accounting_view.py tests/test_database_abstraction.py tests/test_ad1341_s6_clean_slate.py tests/test_ad1341_s3_veto_store.py -q -n 0`

**F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**What the new write path touches in the censuses:**
- **AD-1346 file writes: one figure moves.** WF1 pins two things. The rows by file do not change: `__main__.py` already has an outside-runtime row (`tests/fixtures/ad1346_file_write_census.py:161`). The points by name do: `stasis_pidfile.unlink(missing_ok=True)` (Q-9) is one more `unlink`, so 74 becomes 75 (Q-13). It is the only point the change adds: the new code opens no file for writing, and `utc_text`'s `replace` has two arguments, which the scan reads as a string method. v1 said that no count changes; that was wrong. v3 adds two `is_file()` calls and a `connect`, which are no points of the scan, so the figure stays 75.
- **BF-906's read-only connection.** One more caller of `read_only=`, in `vessel_clock.py`. No test counts the callers. `scripts/check_architecture_principles.py` counts `sqlite3.connect` and `aiosqlite.connect` only (`:192`); the new call is neither.
- **AD-1346 SQL writes.** The new INSERT is in `vessel_clock.py`, one unscoped row (`ad1346_store_census.py:182`). WC1 counts files, so its 83, 70 and 1 stay. The row's principal says the ship's computer; the new caller is the Captain's command line, outside the runtime. No product module but `__main__.py` calls it.
- **AD-1375 wall-age lines.** The census finds lines of the form `now - <x>_ts` or `now - ...timestamp` in every module. The new code has none.
- **BF-916 B8.** `--data-dir` of the new command defaults to `argparse.SUPPRESS`.

The other files that name the clock (`test_ad1375_s1b`, `s1c`, `test_ad628i_*`, `test_ad598`, `test_bf1019`, `test_ad1393_s3b`, `test_ad1427_s1`, `test_issue1419_failed_start_rollback`) read conversions this slice does not change; the gate runs them.

**Gate (main session):** one full canonical broad gate, `PY scripts/run_test_gate.py --label bf-1018-s2 --receipt logs/gates/bf-1018-s2.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (GPT Diff Reviewer, round 2 of slice 2)

"Item #1927 (BF-1018), slice 2, round 2. Round 1 was NOT READY with three findings; confirm each repair first. F1 (P2, ordinary): a ledger removed after the command's existence check was created again as a 0-byte file, also by `--dry-run`; see property (f). F2 (P2, injected-only): a failed read after the commit was reported as 'Nothing was changed'; see property (n). F3 (P3, ordinary): the retention note described only rows a boot wrote; see property (o). A coverage note of round 1, that the Step 12 test uses a stand-in episode store, is now stated in every claim; see (k) and (l). The vessel clock (`substrate/vessel_clock.py`) maps wall time to vessel-active time from an append-only ledger of stases, and only its `start()` writes a row. A new offline command, `probos record-stasis`, adds one row for a stasis no clock saw. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) The row added is loaded by the next `VesselClock.start()` in start order, and every age across it shrinks by its length; stored timestamps are not changed. (b) The command never writes when the interval overlaps a recorded one, has no positive length, ends in the future or ends after the last-alive mark, or when a value is not finite; touching intervals are allowed. (c) The check and the insert are one transaction; a failure before the commit leaves the ledger as it was. (d) The writing run holds the AD-816 pidfile from before the read until after the commit, and releases it on every exit; a dry run writes nothing and leaves no file. (e) An identical second run adds nothing and exits 0. (f) The command never creates a ledger or a data directory: a ledger missing at the first look, or removed by a `probos reset` that ends before the guard answers, gives exit 3 with the text of a missing ledger and leaves no ledger file and no `probos.pid`, for a writing run and a dry run; a dry run never creates the file at any instant. (g) An instant without a UTC offset is refused, and `Z` instants are read as UTC. (h) `start()`, `stop()`, the schema and the boot row are unchanged; the shared read helper returns what `_load` read before. (i) `--data-dir` works before and after the command word. (j) No other reader depends on the set of source values. (k) The tests run the real `main` and the real clock; the Step 12 test runs the real `DreamingEngine` and `ActivationTracker` over a stand-in episode store; all would fail without the change. (l) The tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. (m) One existing test changes by one figure: the file-write census counts one more `unlink`, which is the removal of the pidfile in `_cmd_record_stasis`, and no assertion is weakened. (n) No SQL statement runs after the commit (only the connection's `close()` does, which has no database work left then); a committed row is reported as added, and the rows shown are those the next read gives, in start order. (o) The retention note holds for both kinds of row: which rows exist, which carry the two marks, and how the ledger grows. (p) A factory supplied to `record_past_stasis` is called with the path alone, as its protocol says. Accepted limits, intended: a ledger deleted by hand, without the pidfile, between a writing run's second look and its connection; a dry run on a ledger whose last writer died inside a commit answers exit 1, because a read-only connection cannot roll that commit back, and it changes nothing; no command removes a row; the command makes no copy of the ledger; episodes already archived stay archived. Out of scope: running the command on the live ledger, any file under `ui/`. Do not read or write the live data directory. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumer that must accept it:** `VesselClock._load` at the next start, and through `to_active` the readers of section 11.

## 9. Implementation

### Q-1: `src/probos/substrate/vessel_clock.py` (base `:19`, the module docstring; commit C1)

SEARCH:
```python
bounds what a crash leaves unknown to one period. Nothing here deletes a row.
```
REPLACE:
```python
bounds what a crash leaves unknown to one period. Nothing here deletes a row.

A stasis that no clock saw (an older build started first, or the clock could not
start) is added later by ``record_past_stasis``, the work of ``probos
record-stasis``: one row with the source ``operator``, with the vessel down. The
next ``start()`` loads it like any other row.
```

### Q-2: `src/probos/substrate/vessel_clock.py` (base `:34`, the imports)

SEARCH:
```python
from dataclasses import dataclass, field
```
REPLACE:
```python
from dataclasses import dataclass, field
from datetime import UTC, datetime
```

### Q-3: `src/probos/substrate/vessel_clock.py` (base `:46`, the constants)

SEARCH:
```python
"""How often a running vessel persists its last-alive mark: the most a crash can leave unknown."""
```
REPLACE:
```python
"""How often a running vessel persists its last-alive mark: the most a crash can leave unknown."""

OPERATOR_SOURCE = "operator"
"""The source of a row that ``record_past_stasis`` added."""

EARLIEST_STASIS_WALL = 1_000_000_000.0
"""2001-09-09, long before any vessel: a smaller start is no wall time (``20261201`` read as seconds is in 1970)."""
```

### Q-4: `src/probos/substrate/vessel_clock.py` (base `:82`, the sources in `StasisInterval`'s docstring)

SEARCH:
```python
    last-alive mark) or ``"session_record"`` (the shutdown time in ``session_last.json``).
```
REPLACE:
```python
    last-alive mark) or ``"session_record"`` (the shutdown time in ``session_last.json``).
    ``"operator"`` marks a row a person added later (``record_past_stasis``).
```

### Q-5: `src/probos/substrate/vessel_clock.py` (base `:101-102`, after `StasisInterval`)

SEARCH:
```python
    def seconds(self) -> float:
        return self.end_wall - self.start_wall
```
REPLACE:
```python
    def seconds(self) -> float:
        return self.end_wall - self.start_wall


class PastStasisRefused(ValueError):
    """``record_past_stasis`` refused the interval; its text says why. Nothing was written."""


@dataclass(frozen=True)
class PastStasisResult:
    """What ``record_past_stasis`` did. ``rows`` is the ledger after it, oldest first.

    ``added`` is False for a dry run and when the ledger already held the same interval
    (``already_recorded``).
    """

    interval: StasisInterval
    added: bool
    already_recorded: bool
    rows: tuple[StasisInterval, ...]


def utc_text(wall_ts: float) -> str:
    """A wall timestamp as UTC text to the second, such as ``2026-12-01T07:17:40Z``."""
    return datetime.fromtimestamp(wall_ts, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


async def _read_intervals(db: Any) -> list[StasisInterval]:
    """Every row of the ledger, oldest first."""
    cursor = await db.execute(
        "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall, id",
    )
    return [StasisInterval(float(r[0]), float(r[1]), str(r[2])) for r in await cursor.fetchall()]
```

### Q-6: `src/probos/substrate/vessel_clock.py` (base `:276-280`, `_load` reads through the helper)

SEARCH:
```python
        cursor = await self._db.execute(
            "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall, id",
        )
        rows = await cursor.fetchall()
        self._intervals = [StasisInterval(float(r[0]), float(r[1]), str(r[2])) for r in rows]
```
REPLACE:
```python
        self._intervals = await _read_intervals(self._db)
```

### Q-7: `src/probos/substrate/vessel_clock.py` (base `:344-345`, the end of the file)

SEARCH:
```python
        return now_wall - since_wall
    return clock.to_active(now_wall) - clock.to_active(since_wall)
```
REPLACE:
```python
        return now_wall - since_wall
    return clock.to_active(now_wall) - clock.to_active(since_wall)


async def record_past_stasis(
    db_path: str,
    start_wall: float,
    end_wall: float,
    *,
    dry_run: bool = False,
    connection_factory: "ConnectionFactory | None" = None,
    wall_fn: Callable[[], float] = time.time,
) -> PastStasisResult:
    """BF-1018 (#1927): add one stasis that no clock recorded to the ledger at ``db_path``.

    For the operator's command, with the vessel down: a running clock holds its rows in
    memory and would not see the new one. The caller makes sure that no vessel runs on the
    data directory and that the ledger exists.

    Refused with ``PastStasisRefused``, and nothing written: a value that is not finite, a
    start that is no wall time, a start at or after the end, an end in the future, time shared
    with a recorded stasis, a ledger no vessel has run on, and an end after the last-alive
    mark, because the next ``start()`` records the stop the vessel is in. An interval the
    ledger already holds is not added again. The check and the insert are one transaction,
    and nothing is read after the commit. A database failure propagates.

    With no ``connection_factory``, a dry run goes through BF-906's read-only connection, which
    never creates the file. A supplied factory is asked for its ordinary connection, because the
    protocol has no other; a dry run then still sends no write.
    """
    now, start, end = _finite(wall_fn()), _finite(start_wall), _finite(end_wall)
    if now is None or start is None or end is None:
        raise PastStasisRefused("the start, the end and the wall clock must be finite numbers")
    if start < EARLIEST_STASIS_WALL:
        raise PastStasisRefused(
            "the start is no wall time of a vessel; give an instant such as 2026-12-01T07:17:40Z"
        )
    if not start < end:
        raise PastStasisRefused("a stasis must start before its end")
    if end > now:
        raise PastStasisRefused("the stasis ends in the future")
    interval = StasisInterval(start, end, OPERATOR_SOURCE)
    db: Any
    if connection_factory is None:
        from probos.storage.sqlite_factory import default_factory

        db = await default_factory.connect(db_path, read_only=dry_run)
    else:
        db = await connection_factory.connect(db_path)
    try:
        if not dry_run:
            await db.execute("BEGIN IMMEDIATE")  # no other writer between the check and the insert
        rows = await _read_intervals(db)
        already = any(iv.start_wall == start and iv.end_wall == end for iv in rows)
        if not already:
            cursor = await db.execute("SELECT last_alive_wall FROM vessel_alive WHERE id = 1")
            mark = await cursor.fetchone()
            last_alive = _finite(mark[0]) if mark else None
            if last_alive is None:
                raise PastStasisRefused("the ledger holds no last-alive mark, so no vessel has run on it")
            for iv in rows:
                if iv.start_wall < end and start < iv.end_wall:
                    raise PastStasisRefused(
                        f"the stasis overlaps the recorded one from {utc_text(iv.start_wall)} to "
                        f"{utc_text(iv.end_wall)} ({iv.source})"
                    )
            if end > last_alive:
                raise PastStasisRefused(
                    f"the stasis ends after the last-alive mark {utc_text(last_alive)}; the next start "
                    "records the stop the vessel is in"
                )
        if not dry_run and not already:
            await db.execute(
                "INSERT INTO stasis_interval (start_wall, end_wall, source, recorded_at) VALUES (?, ?, ?, ?)",
                (start, end, OPERATOR_SOURCE, now),
            )
            await db.commit()  # the one row, whole or not at all
            # No read here: if it failed, a committed row would be reported as a failure.
            rows = sorted([*rows, interval], key=lambda iv: iv.start_wall)
        return PastStasisResult(interval, not dry_run and not already, already, tuple(rows))
    finally:
        await db.close()  # without a commit SQLite rolls the transaction back
```

### Q-8: `src/probos/substrate/storage_declarations.py` (base `:29-35`, the retention note)

SEARCH:
```python
            "follows a stop, one vessel_alive row the heartbeat updates in "
            "place, and one vessel_run row (BF-1041) that start() sets to "
            "running and a stop() that saves its final mark sets to stopped "
            "clean. Each interval row keeps the two marks its start was "
            "chosen from. Deleting an interval would make every earlier memory "
            "older in vessel-active time, so the module holds no DELETE FROM. "
            "Growth is one small row per restart."
```
REPLACE:
```python
            "follows a stop, one row per past stasis an operator adds with "
            "probos record-stasis, one vessel_alive row the heartbeat updates in "
            "place, and one vessel_run row (BF-1041) that start() sets to "
            "running and a stop() that saves its final mark sets to stopped "
            "clean. A row that a boot wrote keeps the two marks its start was "
            "chosen from; a row an operator added has none. Deleting an "
            "interval would make every earlier memory older in vessel-active "
            "time, so the module holds no DELETE FROM. Growth is at most one "
            "small row per restart, and one per past stasis an operator adds."
```

### Q-9: `src/probos/__main__.py` (base `:2590-2591`, the handler, before `_cmd_migrate`)

SEARCH:
```python
def _cmd_migrate(args: argparse.Namespace) -> int:
    """Handle ``probos migrate <openclaw|hermes> ...`` (AD-808)."""
```
REPLACE:
```python
def _stasis_instant(text: str) -> float:
    """BF-1018 (#1927): one ``--start`` or ``--end`` as wall seconds: a number, or ISO 8601 with a UTC offset."""
    from datetime import datetime

    try:
        return float(text)
    except ValueError:
        pass
    try:
        instant = datetime.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} is neither wall seconds nor an ISO 8601 instant such as 2026-12-01T07:17:40Z"
        ) from None
    if instant.tzinfo is None:
        raise argparse.ArgumentTypeError(f"{text!r} names no UTC offset; end a UTC time with Z")
    return instant.timestamp()


def _cmd_record_stasis(args: argparse.Namespace) -> int:
    """Handle ``probos record-stasis`` (BF-1018, #1927): add one past stasis to the vessel clock's ledger.

    For a stasis no clock saw, such as one that an older build started after. The rules and the row are
    ``record_past_stasis``'s. The vessel must be down: a writing run holds the AD-816 pidfile from before the
    read until after the commit, as ``probos reset`` does; a dry run only asks who holds it. The command never
    creates a ledger: it looks before it takes the pidfile, which would create a missing directory, and again once
    it holds the pidfile, because a reset may have ended in between. A dry run reads only.

    Exit codes: 0 added, already recorded or dry run; 1 refused, or the ledger cannot be used; 2 a vessel runs on
    the data directory, or its files cannot be locked; 3 no ledger.
    """
    import sqlite3 as _sqlite3

    from probos.pidfile_guard import (
        AnotherInstanceRunning,
        PidfileLockUnavailable,
        acquire_pidfile,
        assert_no_other_instance,
    )
    from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, PastStasisRefused, record_past_stasis, utc_text

    console = Console(soft_wrap=True)

    def _say(text: str) -> None:
        console.print(text, markup=False, emoji=False, highlight=False)

    data_dir = (getattr(args, "data_dir", None) or _default_data_dir()).resolve()
    stasis_ledger = data_dir / VESSEL_CLOCK_DB

    def _no_ledger() -> int:
        _say(f"record-stasis: no vessel clock ledger at {stasis_ledger}; nothing was changed.")
        return 3

    if not stasis_ledger.is_file():  # before the pidfile is touched
        return _no_ledger()
    dry_run = bool(getattr(args, "dry_run", False))
    stasis_pidfile: Path | None = None
    try:
        if dry_run:
            assert_no_other_instance(data_dir)  # a dry run leaves no file
        else:
            stasis_pidfile = acquire_pidfile(data_dir)
            if not stasis_ledger.is_file():  # a reset ended before the pidfile was ours
                return _no_ledger()
        result = asyncio.run(record_past_stasis(str(stasis_ledger), args.start, args.end, dry_run=dry_run))
    except (AnotherInstanceRunning, PidfileLockUnavailable) as exc:
        _say(f"record-stasis: {exc}")
        _say("record-stasis works with the vessel down. Nothing was changed.")
        return 2
    except PastStasisRefused as exc:
        _say(f"record-stasis refused: {exc}. Nothing was changed.")
        return 1
    except _sqlite3.Error as exc:
        if not stasis_ledger.is_file():  # a dry run found it gone, and created none
            return _no_ledger()
        _say(f"record-stasis: the ledger {stasis_ledger} cannot be used: {exc}. Nothing was changed.")
        return 1
    finally:
        if stasis_pidfile is not None:
            try:
                stasis_pidfile.unlink(missing_ok=True)
            except OSError as exc:  # it names a finished process, which the next start removes
                _say(f"record-stasis: the pidfile {stasis_pidfile} was not removed: {exc}")

    def _row(start: float, end: float, source: str) -> str:
        return f"{utc_text(start)} to {utc_text(end)}  {(end - start) / 3600.0:.2f} h  {source}"

    added = _row(result.interval.start_wall, result.interval.end_wall, result.interval.source)
    if result.already_recorded:
        _say("Already recorded; nothing was added.")
    elif result.added:
        _say(f"Added: {added}")
    else:
        _say(f"Would add: {added}")
        _say("Dry run; nothing was changed.")
    _say(f"The ledger holds {len(result.rows)} row(s):")
    for iv in result.rows:
        _say(f"  {_row(iv.start_wall, iv.end_wall, iv.source)}")
    return 0


def _cmd_migrate(args: argparse.Namespace) -> int:
    """Handle ``probos migrate <openclaw|hermes> ...`` (AD-808)."""
```

### Q-10: `src/probos/__main__.py` (base `:4697`, the parser)

SEARCH:
```python
    # --- probos qa run-contracts (AD-713 / better-agents) ---
```
REPLACE:
```python
    # --- probos record-stasis (BF-1018, #1927) ---
    record_stasis_parser = subparsers.add_parser(
        "record-stasis",
        help="Add one past stasis the vessel clock never saw to its ledger, with the vessel down (BF-1018)",
    )
    record_stasis_parser.add_argument(
        "--start", type=_stasis_instant, required=True, metavar="INSTANT",
        help="When the vessel stopped: ISO 8601 with a UTC offset (2026-12-01T07:17:40Z), or wall seconds",
    )
    record_stasis_parser.add_argument(
        "--end", type=_stasis_instant, required=True, metavar="INSTANT",
        help="When the vessel started again, in the same form",
    )
    record_stasis_parser.add_argument(
        "--dry-run", action="store_true", help="Check the stasis and show the row; write nothing",
    )
    record_stasis_parser.add_argument(
        "--data-dir", type=Path, default=argparse.SUPPRESS,  # BF-916: a --data-dir before the command is kept
        help="Data directory (default: platform path)",
    )

    # --- probos qa run-contracts (AD-713 / better-agents) ---
```

### Q-11: `src/probos/__main__.py` (base `:4846`, the dispatch)

SEARCH:
```python
        sys.exit(_cmd_rebuild_episodic(args))
```
REPLACE:
```python
        sys.exit(_cmd_rebuild_episodic(args))

    if args.command == "record-stasis":  # BF-1018 (#1927)
        import sys
        sys.exit(_cmd_record_stasis(args))
```

### Q-12: `tests/test_bf1018_s2_record_a_past_stasis.py` (new file)

```python
"""BF-1018 slice 2 (#1927): a stasis that no vessel clock saw can be added to its ledger.

On 2026-12-18 an older build, which has no vessel clock, started first after a 17-day stop. The clock never
recorded that stop, counted it as active time, and the dream's Step 12 archived memories in a burst. Each test
builds a ledger of that shape with the real clock under tmp_path; no test reads or writes the vessel's data
directory. The new names are reached through the module, so every test runs, and fails, without the change.
"""

from __future__ import annotations

import asyncio
import sqlite3
import subprocess
import sys
from pathlib import Path
from subprocess import Popen as _Popen
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos import __main__ as cli
from probos import pidfile_guard
from probos.cognitive.activation_tracker import ActivationTracker
from probos.storage.sqlite_factory import default_factory
from probos.substrate import vessel_clock as vc
from probos.types import Episode

HOUR = 3600.0
DAY = 86400.0
STOP = 1_700_000_000.0  # 2023-11-14T22:13:20Z: the crew's last session ends
RESUME = STOP + 17 * DAY  # the older build starts; nothing records the stop
OLD_STOP = RESUME + 300.0  # the older build ends and leaves a new session record
BOOT = OLD_STOP + 138.0  # the clock's first boot
LAST = BOOT + HOUR  # its clean stop: the last-alive mark
NOW = LAST + 6 * DAY  # the vessel is down
STOP_TEXT, RESUME_TEXT = "2023-11-14T22:13:20Z", "2023-12-01T22:13:20Z"


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


async def _boot(ledger: Path, wall: _Wall, previous_shutdown: float | None = None) -> vc.VesselClock:
    clock = vc.VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start(previous_shutdown_wall=previous_shutdown)
    return clock


async def _live_shape(ledger: Path) -> None:
    """The ledger of 2026-12-18: one short row, and nothing about the 17 days before it."""
    wall = _Wall(BOOT)
    clock = await _boot(ledger, wall, OLD_STOP)
    wall.t = LAST
    await clock.stop()
    assert _walls(ledger) == [(OLD_STOP, BOOT)]  # premise


def _query(ledger: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(ledger), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _walls(ledger: Path) -> list[tuple]:
    return _query(ledger, "SELECT start_wall, end_wall FROM stasis_interval ORDER BY start_wall")


async def _record(ledger: Path, start: float, end: float, *, dry_run: bool = False) -> Any:
    return await vc.record_past_stasis(str(ledger), start, end, dry_run=dry_run, wall_fn=_Wall(NOW))


# --- the ledger and the clock ------------------------------------------------------------------------


async def test_the_added_row_takes_the_missing_days_out_of_every_age(tmp_path: Path) -> None:
    """T1."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    formed = STOP - 2 * HOUR
    clock = await _boot(ledger, _Wall(LAST))
    before = clock.active_elapsed(formed, LAST)
    await clock.stop()
    assert before == 2 * HOUR + 17 * DAY + 300.0 + HOUR  # premise: the stop counts as active time

    result = await _record(ledger, STOP, RESUME)

    assert (result.added, result.already_recorded) == (True, False)
    assert [(iv.start_wall, iv.end_wall) for iv in result.rows] == [(STOP, RESUME), (OLD_STOP, BOOT)]
    columns = "start_wall, end_wall, source, heartbeat_wall, session_shutdown_wall, recorded_at"
    assert _query(ledger, f"SELECT {columns} FROM stasis_interval ORDER BY id") == [
        (OLD_STOP, BOOT, "session_record", None, OLD_STOP, BOOT),
        (STOP, RESUME, "operator", None, None, NOW),
    ]
    clock = await _boot(ledger, _Wall(LAST))
    try:
        assert clock.active_elapsed(formed, LAST) == before - 17 * DAY
        assert clock.to_active(formed) == formed  # a time before the stop maps to itself
        assert clock.wall_cutoff(24 * HOUR, LAST) < formed  # younger than the standard tier's 24 hours
    finally:
        await clock.stop()


async def _step_12_reasons(ledger: Path, log: Path, formed: float) -> list[str]:
    """One dream at ``LAST`` over the ledger; the reasons Step 12 gave for evicting the memory formed at ``formed``.

    The engine, the tracker, the clock and the ledger are real. The episode store is a stand-in that answers which
    ids are older than a cutoff and records what it is asked to evict.
    """
    from probos.cognitive.dreaming import DreamingEngine
    from probos.config import DreamingConfig

    clock = await _boot(ledger, _Wall(LAST))
    tracker = ActivationTracker(db_path=str(log), clock=clock)
    await tracker.start()
    router = MagicMock()
    router.all_weights.return_value = {}
    router.get_weight.return_value = 0.5
    router.strengthen.return_value = None
    router.weaken.return_value = None
    trust = MagicMock()
    trust.raw_scores.return_value = {}
    trust.consolidate = AsyncMock(return_value=[])

    async def older_than(cutoff: float) -> list[str]:
        return ["ep-before-the-stop"] if formed < cutoff else []

    replayed = Episode(
        user_input="after the stop", timestamp=LAST - 60.0, agent_ids=["agent-001"],
        source="direct", outcomes=[{"intent": "test_intent", "success": True}],
    )
    memory = AsyncMock()
    memory._collection = None  # no pool count and no importance map: the plain activation rule
    memory.recent = AsyncMock(return_value=[replayed])
    memory.get_stats = AsyncMock(return_value={"total": 1})
    memory.evict_by_ids = AsyncMock(return_value=1)
    memory.get_episode_ids_older_than = AsyncMock(side_effect=older_than)
    engine = DreamingEngine(
        router=router, trust_network=trust, episodic_memory=memory,
        config=DreamingConfig(activation_enabled=True, aggressive_prune_enabled=True), activation_tracker=tracker,
    )
    try:
        await engine.dream_cycle()
    finally:
        await tracker.stop()
        await clock.stop()
    assert memory.get_episode_ids_older_than.await_count == 2  # premise: Step 12 asked for both tiers
    calls = memory.evict_by_ids.await_args_list
    return [call.kwargs["reason"] for call in calls if call.args[0] == ["ep-before-the-stop"]]


async def test_step_12_archives_a_memory_from_before_the_stop_until_the_row_is_added(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T2, the burst in miniature."""
    monkeypatch.setattr("probos.cognitive.activation_tracker.time", SimpleNamespace(time=lambda: LAST))
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    formed = STOP - 2 * HOUR

    before = await _step_12_reasons(ledger, tmp_path / "before.db", formed)
    assert before == ["activation_decay", "activation_decay_aggressive"]  # the defect

    assert (await _record(ledger, STOP, RESUME)).added
    assert await _step_12_reasons(ledger, tmp_path / "after.db", formed) == []


@pytest.mark.parametrize(
    ("start", "end", "words"),
    [
        pytest.param(float("nan"), RESUME, "finite", id="not_finite"),
        pytest.param(20231114.0, RESUME, "no wall time", id="compact_date"),
        pytest.param(STOP, STOP, "before its end", id="zero_length"),
        pytest.param(RESUME, STOP, "before its end", id="reversed"),
        pytest.param(LAST, NOW + 1.0, "in the future", id="future"),
        pytest.param(STOP, OLD_STOP + 1.0, "overlaps", id="overlap_tail"),
        pytest.param(OLD_STOP + 10.0, BOOT - 10.0, "overlaps", id="overlap_inside"),
        pytest.param(STOP, BOOT + 10.0, "overlaps", id="overlap_around"),
        pytest.param(BOOT + 10.0, LAST + 1.0, "after the last-alive mark", id="after_the_mark"),
    ],
)
async def test_a_stasis_that_cannot_be_true_is_refused_and_nothing_is_written(
    tmp_path: Path, start: float, end: float, words: str,
) -> None:
    """T3."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    for dry_run in (False, True):
        with pytest.raises(vc.PastStasisRefused, match=words):
            await _record(ledger, start, end, dry_run=dry_run)
    assert _walls(ledger) == [(OLD_STOP, BOOT)]


async def test_a_stasis_may_end_where_a_recorded_one_starts(tmp_path: Path) -> None:
    """T4."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)

    assert (await _record(ledger, STOP, OLD_STOP)).added

    clock = await _boot(ledger, _Wall(LAST))
    try:
        assert clock.to_active(OLD_STOP) == STOP and clock.to_active(BOOT) == STOP  # one unbroken stasis
        assert clock.active_elapsed(STOP, LAST) == HOUR
    finally:
        await clock.stop()


async def test_a_ledger_no_vessel_has_run_on_is_refused(tmp_path: Path) -> None:
    """T5."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    conn = sqlite3.connect(str(ledger))
    conn.execute("DELETE FROM vessel_alive")  # arrange: the mark was lost
    conn.commit()
    conn.close()

    with pytest.raises(vc.PastStasisRefused, match="no last-alive mark"):
        await _record(ledger, STOP, RESUME)

    assert _walls(ledger) == [(OLD_STOP, BOOT)]


async def test_a_second_run_adds_nothing(tmp_path: Path) -> None:
    """T6."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    first = await _record(ledger, STOP, RESUME)
    stored = _query(ledger, "SELECT * FROM stasis_interval ORDER BY id")

    second = await _record(ledger, STOP, RESUME)

    assert (first.added, second.added, second.already_recorded) == (True, False, True)
    assert second.rows == first.rows
    assert _query(ledger, "SELECT * FROM stasis_interval ORDER BY id") == stored


async def test_a_dry_run_leaves_the_ledger_byte_for_byte(tmp_path: Path) -> None:
    """T7."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    content = ledger.read_bytes()

    result = await _record(ledger, STOP, RESUME, dry_run=True)

    assert (result.added, result.already_recorded, len(result.rows)) == (False, False, 1)
    assert (result.interval.start_wall, result.interval.end_wall) == (STOP, RESUME)
    assert ledger.read_bytes() == content


async def test_the_next_start_records_its_own_stop_beside_the_added_row(tmp_path: Path) -> None:
    """T8."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    await _record(ledger, STOP, RESUME)

    clock = await _boot(ledger, _Wall(NOW), LAST)
    try:
        assert clock.boot_stasis is not None
        assert (clock.boot_stasis.start_wall, clock.boot_stasis.end_wall) == (LAST, NOW)
        assert clock.active_elapsed(STOP, NOW) == 300.0 + HOUR  # the two runs, and no stop
    finally:
        await clock.stop()
    assert _walls(ledger) == [(STOP, RESUME), (OLD_STOP, BOOT), (LAST, NOW)]


async def test_a_supplied_factory_is_asked_through_its_protocol(tmp_path: Path) -> None:
    """T9. ``ConnectionFactory.connect`` takes the path alone; a dry run still writes nothing."""
    ledger = tmp_path / vc.VESSEL_CLOCK_DB
    await _live_shape(ledger)
    asked: list[str] = []

    class _Factory:
        async def connect(self, db_path: str) -> Any:
            asked.append(db_path)
            return await default_factory.connect(db_path)

    result = await vc.record_past_stasis(
        str(ledger), STOP, RESUME, dry_run=True, connection_factory=_Factory(), wall_fn=_Wall(NOW),
    )

    assert asked == [str(ledger)]
    assert (result.added, len(result.rows)) == (False, 1)
    assert _walls(ledger) == [(OLD_STOP, BOOT)]


# --- the command, through the real main --------------------------------------------------------------


def _run_main(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> Any:
    """Run the real ``main`` on ``argv``; return its exit code. The platform data directory is never selected."""

    def _no_platform_directory() -> Path:
        pytest.fail("the platform data directory was selected")

    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)  # no repository .env into the worker
    monkeypatch.setattr(asyncio, "set_event_loop_policy", lambda policy: None)  # main sets one on Windows
    monkeypatch.setattr(cli, "_default_data_dir", _no_platform_directory)
    monkeypatch.setattr("sys.argv", ["probos", *argv])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    return exited.value.code


def _data_dir(tmp_path: Path) -> tuple[Path, Path]:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    ledger = data_dir / vc.VESSEL_CLOCK_DB
    asyncio.run(_live_shape(ledger))
    return data_dir, ledger


@pytest.mark.parametrize("leading", [True, False], ids=["options-first", "options-last"])
def test_the_command_adds_the_row_once_and_releases_the_pidfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], leading: bool,
) -> None:
    """C1."""
    data_dir, ledger = _data_dir(tmp_path)
    named = ["--data-dir", str(data_dir)]
    command = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT]
    argv = [*named, *command] if leading else [*command, *named]

    assert _run_main(monkeypatch, argv) == 0

    said = capsys.readouterr().out
    assert f"Added: {STOP_TEXT} to {RESUME_TEXT}  408.00 h  operator" in said
    assert "The ledger holds 2 row(s):" in said
    stored = _query(ledger, "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall")
    assert stored == [(STOP, RESUME, "operator"), (OLD_STOP, BOOT, "session_record")]

    assert _run_main(monkeypatch, argv) == 0

    assert "Already recorded; nothing was added." in capsys.readouterr().out
    assert _walls(ledger) == [(STOP, RESUME), (OLD_STOP, BOOT)]
    assert not (data_dir / "probos.pid").exists()


def test_the_command_shows_a_dry_run_and_takes_wall_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C2."""
    data_dir, ledger = _data_dir(tmp_path)
    content = ledger.read_bytes()
    argv = ["record-stasis", "--start", str(STOP), "--end", str(RESUME), "--dry-run", "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 0

    said = capsys.readouterr().out
    assert f"Would add: {STOP_TEXT} to {RESUME_TEXT}" in said and "The ledger holds 1 row(s):" in said
    assert ledger.read_bytes() == content
    assert [path.name for path in data_dir.iterdir()] == [vc.VESSEL_CLOCK_DB]


@pytest.mark.parametrize("extra", [[], ["--dry-run"]], ids=["write", "dry-run"])
def test_the_command_refuses_while_a_vessel_runs_on_the_data_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], extra: list[str],
) -> None:
    """C3. The owner is a live process that imports nothing from probos (the model is tests/test_bf916_*.py)."""
    data_dir, ledger = _data_dir(tmp_path)
    owner = _Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    try:
        (data_dir / "probos.pid").write_text(str(owner.pid), encoding="utf-8")
        argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir), *extra]
        code = _run_main(monkeypatch, argv)
    finally:
        assert owner.stdin is not None
        owner.stdin.close()
        try:
            owner.wait(timeout=30)
        except subprocess.TimeoutExpired:
            owner.kill()
            owner.wait(timeout=30)

    assert code == 2
    assert "with the vessel down" in capsys.readouterr().out
    assert _walls(ledger) == [(OLD_STOP, BOOT)]
    assert (data_dir / "probos.pid").read_text(encoding="utf-8") == str(owner.pid)  # the vessel's, left alone


def test_the_command_never_creates_a_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C4."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 3

    assert "no vessel clock ledger" in capsys.readouterr().out
    assert list(data_dir.iterdir()) == []


def test_the_command_names_a_refusal_and_releases_the_pidfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C5."""
    data_dir, ledger = _data_dir(tmp_path)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", str(OLD_STOP + 1.0), "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 1

    assert "overlaps the recorded one" in capsys.readouterr().out
    assert _walls(ledger) == [(OLD_STOP, BOOT)]
    assert not (data_dir / "probos.pid").exists()


@pytest.mark.parametrize(
    ("text", "words"),
    [
        pytest.param("2023-11-14T22:13:20", "names no UTC offset", id="no_offset"),
        pytest.param("yesterday", "neither wall seconds nor an ISO 8601 instant", id="no_instant"),
    ],
)
def test_the_command_refuses_an_instant_it_would_have_to_guess(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], text: str, words: str,
) -> None:
    """C6."""
    data_dir, ledger = _data_dir(tmp_path)
    argv = ["record-stasis", "--start", text, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 2

    assert words in capsys.readouterr().err
    assert _walls(ledger) == [(OLD_STOP, BOOT)]


def test_the_command_says_when_the_file_is_no_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C7."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    ledger = data_dir / vc.VESSEL_CLOCK_DB
    content = b"this is no database. " * 100
    ledger.write_bytes(content)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 1

    assert "cannot be used" in capsys.readouterr().out
    assert ledger.read_bytes() == content


@pytest.mark.parametrize("extra", [[], ["--dry-run"]], ids=["write", "dry-run"])
def test_the_command_does_not_recreate_a_ledger_that_a_reset_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], extra: list[str],
) -> None:
    """C8. A ``probos reset`` ends after the command's first look at the ledger and before its guard answers."""
    data_dir, ledger = _data_dir(tmp_path)
    name = "assert_no_other_instance" if extra else "acquire_pidfile"
    guard = getattr(pidfile_guard, name)

    def after_a_reset(directory: Path) -> Any:
        ledger.unlink()
        return guard(directory)

    monkeypatch.setattr(pidfile_guard, name, after_a_reset)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir), *extra]

    assert _run_main(monkeypatch, argv) == 3

    assert "no vessel clock ledger" in capsys.readouterr().out
    assert not ledger.exists()
    assert not (data_dir / "probos.pid").exists()


class _SilentAfterCommit:
    """A real connection on which every statement after a commit fails."""

    def __init__(self, db: Any) -> None:
        self._db = db
        self._committed = False

    async def execute(self, sql: str, *parameters: Any) -> Any:
        if self._committed:
            raise sqlite3.OperationalError("no statement is served after the commit")
        return await self._db.execute(sql, *parameters)

    async def commit(self) -> None:
        await self._db.commit()
        self._committed = True

    async def close(self) -> None:
        await self._db.close()


def test_the_command_reports_a_committed_row_when_every_later_statement_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """C9."""
    data_dir, ledger = _data_dir(tmp_path)
    connect = default_factory.connect

    async def silent_after_commit(db_path: str, *, read_only: bool = False) -> Any:
        return _SilentAfterCommit(await connect(db_path, read_only=read_only))

    monkeypatch.setattr(default_factory, "connect", silent_after_commit)
    argv = ["record-stasis", "--start", STOP_TEXT, "--end", RESUME_TEXT, "--data-dir", str(data_dir)]

    assert _run_main(monkeypatch, argv) == 0

    said = capsys.readouterr().out
    assert "Added:" in said and "The ledger holds 2 row(s):" in said and "Nothing was changed" not in said
    assert _walls(ledger) == [(STOP, RESUME), (OLD_STOP, BOOT)]
```

### Q-13: `tests/test_ad1346_admission_file_write_census.py` (base `:181-183`, WF1's count of `unlink`; commit C1, applied with Q-1 to Q-11)

SEARCH:
```python
        # AD-1332 S1 (#1535) (swe_harness/apply_patch.py): unlink +1 (remove_file), replace +1 and open +1 (write_atomic's
        # "xb" temporary file).
        "unlink": 74,
```
REPLACE:
```python
        # AD-1332 S1 (#1535) (swe_harness/apply_patch.py): unlink +1 (remove_file), replace +1 and open +1 (write_atomic's
        # "xb" temporary file).
        # BF-1018 S2 (#1927) (__main__.py): unlink +1 (the record-stasis command removes its pidfile).
        "unlink": 75,
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1927 (YYYY-MM-DD), BF-1018 slice 2 -- a stasis the vessel clock never saw can be recorded.**
- **Cause.** The clock leaves a stasis out of memory age only when its ledger holds the stasis, and only a start of the clock wrote one. On 2026-12-18 an older build, which has no clock, started first after 17 days, so the ledger never got that stop and the dream passes that followed archived 1,147 episodes.
- **Change.** `probos record-stasis --start S --end E` adds one row, marked `operator`, with the vessel down. It refuses while a vessel runs on the data directory, and it refuses a stasis that overlaps a recorded one, ends in the future or ends after the last-alive mark. A second identical run adds nothing, `--dry-run` writes nothing, and the command never creates a ledger. No UI change, no new setting. Tests: `tests/test_bf1018_s2_record_a_past_stasis.py`; its Step 12 test runs the real dream engine, activation tracker and clock over a stand-in episode store. Contract `prompts/bf-1018-s2-record-a-past-stasis-in-the-vessel-clock.md`.
- **Not in this slice.** The row itself: running the command on the live ledger is the Captain's decision, and so is restoring the archived episodes. The live check of #1927 is still to pass.
- **The Captain sees.** Nothing until he runs the command. After it, the next start should archive at the ordinary rate instead of hundreds in the first hour.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1927 -- BF-1018 slice 2: a person may add a past stasis, and nobody may remove one (YYYY-MM-DD, #1927)
- **The rule.** The ledger stays append-only. A stasis that no clock saw is added as one row with the source `operator`, by an offline command, with the vessel down. The row may not share time with another, and it may not reach past the last-alive mark, because the next start records the stop the vessel is in.
- **The vessel's own row stays its own.** `VesselClock.start()` does not change, and it never guesses a missing stasis from logs or other stores: a wrong row has no supported removal.
- **Time is given in UTC.** An instant without an offset is refused, because reading local time as UTC would move a stasis by hours without a sign.
- **Rejected.** An HTTP route on the running vessel: the running clock holds its rows in memory. A copy of the ledger made by the command: the insert is one transaction, and the operator's steps take the copy.

```

## 10. PR body paragraph

> **BF-1018 slice 2 (#1927): a stasis the vessel clock never saw can be recorded.** The vessel clock leaves a stasis out of memory age only when its ledger holds the stasis, and only `VesselClock.start()` wrote a row. On 2026-12-18 an older build without the clock started first after 17 days, so that stop is missing, it counts as active time, and dream Step 12 archived 1,147 episodes. `probos record-stasis --start S --end E [--dry-run] [--data-dir D]` adds one row with the source `operator`. A writing run holds the pidfile that a vessel holds, so it refuses while a vessel runs. It refuses a stasis that shares time with a recorded one, has no length, ends in the future or ends after the last-alive mark; a second identical run adds nothing. The check and the insert are one transaction, and no statement runs after the commit, so a failed read cannot report a committed row as missing. The command never creates a ledger, also when a reset removes it while the command starts; a dry run uses a read-only connection. The tests run the real `main` and the real clock. The Step 12 test runs the real dream engine and activation tracker over a stand-in episode store: the engine asks the store to evict a memory from before the stop until the row is added, and not after. Each mutant of the contract's table is detected. One existing test changes, by one figure: the file-write census counts one more `unlink`, the command's removal of the pidfile it held. No schema, setting or UI file changes, and the boot path is as before. Not in this change: running the command on the live ledger, and restoring archived episodes; both are the Captain's. Refs #1927.

## 11. What this does not change

- **The boot path.** `start()`, `stop()`, the heartbeat, the schema and the boot row. `_load` reads the same rows through a helper.
- **Stored times.** No episode, access record or log time is migrated. A consumer converts when it computes an age.
- **Who reads the new row, all by reading `to_active` at the next start:**

| Consumer | Where | Effect of a row added later |
|---|---|---|
| Activation | `activation_tracker.py:71-73` (its clock) | an access before the stop is younger, so activation is higher |
| Step 12, standard and aggressive tier | `dreaming.py:1698`, `:1735`, through `age_cutoff` (`activation_tracker.py:299-307`) | the cutoff moves earlier, so a memory leaves the tier (T2) |
| Access-log retention | `activation_tracker.py:309-319` | the cutoff moves earlier, so records are kept longer |
| AD-573 working-memory restore | `finalize.py:6853`, `agent_working_memory.py` | an entry from before the stop is younger |
| The AD-1375 readers (recall, retrieval practice, metabolism, drills) | `active_age`, `to_active` | the same direction |
| Phase 4's stasis duration | `cognitive_services.py:660-688` | **none:** it is the boot's own interval, not a sum of the ledger |

- **The 1,147 archived episodes.** They stay archived. Access records that retention has already deleted stay deleted.
- **A wrong row (a limit).** No command removes one; the way back is the copy from section 4.
- **The connection factory and its protocol.** `sqlite_factory.py` and `protocols.py` stay as they are.
- **A dry run after a crash inside a commit (a limit).** SQLite leaves a rollback journal beside the ledger then, and a read-only connection cannot apply it. The dry run answers exit 1 and changes nothing. The next start of the vessel, or a writing run, applies it.
- **A ledger deleted by hand during a writing run (a limit).** Only a program that ignores the pidfile can do it; the command could then leave an empty file. `probos reset` cannot.
- **A stasis with no mark in the ledger (a limit).** A ledger no vessel has run on is refused (T5).
- **An older build that starts first (a limit).** It still loses a stasis; this slice makes the loss repairable, it does not prevent it.
- **The README's list of operator commands** names some and not all (`crew-token` and `archive` are not in it either).
- **The census's other pins.** The rows by file, the coverage kinds and every other name's figure stay as they are; so does its fixture.
- **Shared files:** the tracker files, by top insertion; regenerate the ledger pair after any merge. The census figure of Q-13 is shared too: if main moves it before this slice merges, the merged value is main's figure plus one, both comment lines stay, and F1b runs again.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2). Both entries start with `#1927`, so `scripts/gen_ad_ledger.py` reads neither as an entry head. `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row.

- **After the merge:** one comment on #1927 with the merge commit and the five steps of section 4. The issue stays as it is until L3 passes at a later start.

## 13. Acceptance criteria

- [ ] The red-before run gave 30 failed; every Q block applied, each SEARCH matched once.
- [ ] Step 12 asks the (stand-in) episode store to evict a memory from before an unrecorded stop in both tiers before the row and in neither after (T2).
- [ ] A ledger removed while the command starts is not created again, for a writing run and a dry run (C8); a row that was committed is reported as added (C9).
- [ ] The retention note describes both kinds of row (Q-8).
- [ ] Every refusal leaves the ledger as it was, for a writing run and a dry run (T3, T5, C3, C5, C6).
- [ ] A second run adds nothing (T6, C1); a dry run writes nothing (T7, C2); no ledger is created (C4).
- [ ] The next start still records its own stop (T8).
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] F1a to F1g green on the staged tree; the one existing test changed is the census of Q-13, by one figure and its comment line.
- [ ] The live data directory was not written.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #1927 has the comment of section 12 and stays as it is.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 15 `Q-` headings in document order (Q-1 to Q-13, Q-K1, Q-K2): 14 SEARCH/REPLACE blocks and 1 new file. Blocks per file: `vessel_clock.py` 7, `storage_declarations.py` 1, `__main__.py` 3, the new test file 1, the census test 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 5; C2 4 (2 if the generator changes nothing). Placeholders: the date in C2 (2). New test functions 18, new nodes 30, existing tests edited 1 (one figure, one new comment line). Mutants 22, no-op controls 2 (24 rows). F1: 35 files, seven groups. Scripts outside the repository: 0.

## 14. Verified Against Codebase (2026-12-24; `8ec495e93`, this worktree)

```
src/probos/substrate/vessel_clock.py:49-65    the three tables; the two mark columns may be NULL
vessel_clock.py:150-161,288-296               to_active, from_active, _index over the rows in start order
vessel_clock.py:211,217-219,223-244           the two sources; the start is clamped to the last recorded end; the one INSERT
vessel_clock.py:276-286                       _load: rows ordered by start_wall, so a row added later takes its place
vessel_clock.py:335-345                       active_age
src/probos/pidfile_guard.py:230-312           acquire_pidfile (creates the directory), assert_no_other_instance
src/probos/__main__.py:898-901,3302-3317,3441-3450   the vessel and `probos reset` take the same pidfile; reset's release
__main__.py:2427-2461,2590                    _cmd_rebuild_episodic, the pattern; the insertion point
__main__.py:4672-4697,4844-4848               its parser and its dispatch
pidfile_guard.py:199-227                      the takeover lock: creates the directory; probos.pid.lock is never removed
src/probos/storage/sqlite_factory.py:12-42    default_factory over aiosqlite; read_only=True is mode=ro, never creates, not in the protocol
src/probos/protocols.py:361-371               ConnectionFactory.connect(self, db_path) and nothing else
src/probos/substrate/storage_declarations.py:27-36   the retention note; its text exists nowhere else
src/probos/__main__.py:2891                   vessel_clock.db is a file of reset tier 2
tests/test_bf906_doctor_check.py:383-411      read_only=True: a missing file raises sqlite3.OperationalError and is not created
src/probos/startup/cognitive_services.py:626-693     Phase 4: start(), the failure that "may never be recorded"
src/probos/startup/shutdown.py:1116-1124,1147 the session record is written before "ProbOS shutting down..."
src/probos/cognitive/dreaming.py:343-347,1666-1773   Step 12; no collection gives no importance map
src/probos/cognitive/activation_tracker.py:229-261,299-319   at least one candidate per tier; age_cutoff; retention
src/probos/config_models/cognition.py:131-165 24 h, 168 h, thresholds -2.0 and 0.0
tests/test_bf916_root_options_reach_every_command.py:39-62,119-134,251-269   the model for C1 to C7; B8
tests/test_bf1018_vessel_clock.py:396-443     the model for T2's engine
tests/fixtures/ad1346_store_census.py:182,187; ad1346_file_write_census.py:161,227   the census rows
tests/test_ad1346_admission_store_census.py:98-118   WC1's counts, by file
tests/test_ad1346_admission_file_write_census.py:161-197   WF1: rows by file, kinds, points by name; "unlink": 74 at :183, once
tests/fixtures/ad1346_file_write_census.py:39,88     `unlink` as an attribute call is a point, in any file under src
tests/test_ad1344_constitution_write_refusal.py:744-748,887   its write census reads agents, tools and named cognitive files, not __main__.py
tests/test_ad1375_s1a_conclusions_and_census.py:28-32,114-139   the wall-age search
live, read only: logs/probos.log:3921,3929,3948,3952,4032,4575,4594,4605,4684,4685; session_last.json (the run of 13:40)
```

**What differs from the premise as given:** the backup `20261218-203551` holds no `session_last.json` (a file search and a search for `shutdown_time_utc` in its `.json` files found nothing), so the start instant comes from the log alone.

**The orchestrator's runs of the v1 candidate** (tree `058314c993a3982f460d039317e56e6ea649a398`; his readings, 2026-12-24): red-before 26 failed of 26; the 26 nodes on the candidate 26 passed; F1a 89 passed; F1b 1 failed and 205 passed (the census of Q-13); F1c 157 passed; F1d 182 passed; F1e 149 passed and 1 skipped (a POSIX-only case); the architecture check and the ledger check pass; F2's two test files 79 passed. v2 adds only Q-13 to that candidate's C1.

**The orchestrator's runs of the v2 candidate** (tree `2644df3785d351efc664290a3816ed90951f64ea` over main `300395760e205772ad550a1a2c18ab80b34da33f`; his readings, 2026-12-24): red-before 26 of 26; the 26 nodes pass; F1a 89, F1b 206, F1c 157, F1d 182, F1e 149 (and 1 skipped), F1f 204, F2 79 passed; the architecture check passes; the campaign 18 of 18 exact. Between the base of this contract and `300395760` main changed `perception/consumer.py`, `perception/supervisor.py`, one new test file and the two trackers (`git diff --stat`): no file of C1.

**Review round 1 of the v2 candidate** (`gpt-6.1-sol`; NOT READY, size findings 0): F1, F2 and F3 as in section 8. The author of v3 read three of its probes (`probe_ledger_disappearance.py`, `probe_cli_boundary.py`, `probe_metadata_consumer.py`) and ran none.

**Executed for v3.** No pytest and nothing of the product: file reads, repository searches (section 15, A7), `git log` and `git diff --stat`. No scratch script was written. The 30 nodes, the 30 red before and the mutant cells come from reading the test code and the change.

**Executed for v2.** No pytest and nothing of the product: file reads, repository searches (section 15, A6) and `git log`. No scratch script was written.

**Executed while drafting v1.** Nothing of the product and no pytest: file reads, repository searches, `git log`, `git ls-files`, `gh issue view 1927`, and reads of the live log and of the live `session_last.json`. No scratch script was written and no database was opened: the ledger's row is the orchestrator's reading, and the log agrees with it. Every count (26 nodes, 26 red before, the mutant cells) comes from reading the test code and the change.

## 15. Absence Verified (2026-12-24)

```
A1  CLAIM: no product code branches on the stored source
    RUN:   grep "session_record" over src/probos and ui/src (py, ts, tsx); grep "vessel_clock|VesselClock|stasis_interval" over *.py
    FOUND: vessel_clock.py:82,211 (the docstring and the choice), cognitive_services.py:683 (a constructor argument),
           shutdown.py:1116,1124 (a local variable of that name)
    HOLDS: yes, by search
A2  CLAIM: nothing but VesselClock.start() writes a stasis_interval row
    RUN:   grep "stasis_interval" over *.py
    FOUND: one INSERT, vessel_clock.py:227; every other hit is a parameter, an attribute or a comment
    HOLDS: yes
A3  CLAIM: no command does this today
    RUN:   grep "add_parser" over src/probos/__main__.py
    FOUND: init, setup, doctor, pairing, channel, crew-token, migrate, verify-snapshot, backup-reclaim, rebuild-episodic, qa,
           serve, reset, archive, and their verbs
    HOLDS: yes
A4  CLAIM: no test lists every command of main, except B8 of BF-916, which walks the real parser
    RUN:   grep "_cmd_(rebuild_episodic|backup_reclaim|verify_snapshot|migrate)" and "__main__\.py" over tests and scripts
    FOUND: the files of F1c to F1e and seven others whose hits are a docstring, a comment or another command
           (test_ad1025b, test_ad1196, test_ad1278, test_ad1340_s1, test_bf141, test_ad1341_s3_erasure_cascade, logger_levels.py)
    HOLDS: yes, by search; the gate is the check by execution
A5  CLAIM: no session_last.json in the backup of 2026-12-18
    RUN:   file search "**/session_last.json" and grep "shutdown_time_utc" in *.json under data/backups/20261218-203551
    FOUND: nothing
    HOLDS: yes, within that folder; no other backup was searched
A6  CLAIM: WF1's `unlink` figure is the only pin of an existing test that this change moves (v2)
    RUN 1: grep "rglob(|os.walk(|src_sources|ls-files|walk_packages|iter_modules" over tests; the body of each scan of all of src read
    FOUND: each looks for its own names, none of which the new text holds, except the scans of RUN 2 to RUN 6
    RUN 2: grep '"unlink"' over tests and scripts (15 files), then the file-write scans among them
    FOUND: test_ad1346_admission_file_write_census (moves: 74 to 75) and test_ad1344 (its scope leaves out __main__.py and
           substrate/); the rest are the census's fixture and 12 files that patch or name `unlink` for their own subject
    RUN 3: grep "__main__.py" and "probos.__main__" over tests
    FOUND: pins on __main__.py: the AD-1346 effect, egress, store and file-write rows; BF-892's launches (F1c); BF-938 and
           BF-781 (F1d); BF-984's and AD-1340 S1's EpisodicMemory constructions (F1c, F1f); BF-877's shells; AD-1341's
           erase_entry, record_generation, veto_source, record_nature_clearance and record_snapshot names; the importers of the
           doctor and of provider_setup. The new command adds no launch, socket, shell, construction or name of these
    RUN 4: SQL and `.db` scans (test_ad1346_admission_store_census, _store_writes, _store_family_census, test_ad1265)
    FOUND: the first counts files; the second keys on the files of STORE_WRITE_SCOPES; the third reads ChromaDB and JetStream
           calls; the last reads quoted `.db` names, and the new text has none
    RUN 5: grep "vessel_clock|storage_declarations|stasis_interval|VesselClock" over tests and scripts (27 files); grep
           "heartbeat updates in" over the repository without prompts and Reviews
    FOUND: no test lists the module's exports or the retention note's text; the note exists once, in the declaration itself
    RUN 6: grep "format_help|print_help|--help|_SubParsersAction" over tests
    FOUND: no golden of the root help. BF-916 walks the real parser (F1a); test_dotenv runs --help and test_ad1378_s2b_nature
           runs `reset --help`, for other subjects
    HOLDS: yes, by search. The runs of F1a to F1e on the v1 candidate agree: one failure, this one
A7  CLAIM: nothing that v3 adds moves another pin of an existing test
    RUN 1: grep "read_only=" over *.py
    FOUND: product callers: __main__.py (_open_read_only), admission/report.py, doctor/checks/crew_enrollment_check.py and
           token_accounting_check.py. Tests that record the value: test_bf906_doctor_check:462 and
           test_bf901_s3_token_accounting_view:333, each on a double placed in its own check module (F1g)
    RUN 2: grep "connect|is_file|exists" over tests/fixtures/ad1346_*, tests/test_ad1346_*, test_ad1344_constitution*,
           test_layer_boundaries, test_ad1265*, test_ad1324*; the name sets of ad1346_file_write_census.py:39-59 read
    FOUND: the effect census names network clients (websockets.connect, nats.connect, asyncio.open_connection), no database
           connect; the file-write scan's sets hold neither `is_file` nor `connect`; the lists with "connect" in
           test_ad1346_admission_service:113, _shadow_recorder:179 and _ticket_offers:392 are for admission files
    RUN 3: grep '"is_file"', '"acquire_pidfile"', '"assert_no_other_instance"' and .count( of these names over tests and scripts
    FOUND: test_ad1302_s1, test_ad1328_s2a_gate and test_bf918 name `is_file` for their own subject; the allow list of
           phantom_api_ast_helper.py:104 holds it; no count
    RUN 4: grep "default_factory", "sqlite_factory", "SQLiteConnectionFactory" and ".connect(" inside string literals over tests
    FOUND: import lists and source texts for other modules (test_ad1346_admission_service:103,108, test_ad1287_profile_*:979,
           test_ad1325_economic_calibration:1082, test_ad1159:1028) and samples for the architecture check and the impact selector
    RUN 5: grep "_open_read_only" over the repository
    FOUND: test_ad1341_s6_clean_slate:440-450 counts its calls in a reset (F1g); this change does not use that helper
    RUN 6: grep "retention_note" over tests, scripts and src; grep "one small row per restart", "two marks", "row per boot",
           "per restart" and "substrate.vessel-clock" over the repository without prompts and Reviews
    FOUND: whole notes are pinned only for other stores (test_ad1196:1970, test_ad1197:389, test_ad1206:563, and by words
           test_ad1192:3604, test_ad1325_boundaries:361, both workforce.work-items); test_ad1256 reads every declaration by
           rule, not by text (F1b). The vessel clock's note exists once
    RUN 7: grep "pidfile_guard|acquire_pidfile|assert_no_other_instance" over tests
    FOUND: test_ad816, test_ad1296 (F1c), test_ad1341_s1 (F1e), test_bf916 (F1a), the file-write fixture's row for
           pidfile_guard.py, and file_durations.json; none counts callers
    RUN 8: grep for a pinned line count of __main__.py over tests
    FOUND: none
    HOLDS: yes, by search
A8  CLAIM: no other text of this change says that a row belongs to a restart or keeps the marks
    RUN:   read of Q-1 (the module docstring and its base text), Q-4 (StasisInterval's docstring), Q-5 and Q-7
    FOUND: the docstring says what `start()` writes and Q-1 adds the operator's row; Q-4 names the third source; the comment at
           base `:225` is about the boot's own INSERT
    HOLDS: yes; Q-1 and Q-4 stay as they were
```

**Not verified:**
- By the author, anything by execution: F1a to F1g on the v3 candidate, F2 on the new tree, the mutation table, the broad gate. The runs of the v1 and v2 candidates in section 14 are the orchestrator's.
- The limit of a dry run after a crash inside a commit (section 11) comes from SQLite's documented behaviour of a read-only connection with a hot journal; no test covers it.
- The EventLog row 20:33:41Z and the ledger's row (the orchestrator's readings).
- The number of nodes in F1g's files, and whether the generator changes the ledger pair for C2.
- That the first hour after the row is quiet on the live vessel. That is L3.

## 16. Prior Art and Blind Spots

- **Internal.** BF-1018 slice 1 made the ledger append-only and conversion a matter of reading; both kept. AD-816 and AD-1341 S1 gave the guard and the pattern of holding it. AD-819 gave the shape of an offline maintenance command. BF-916 gave the rule for `--data-dir`. BF-906 gave the read-only connection that a dry run uses (v3).
- **External.** None searched: this is ProbOS's own bookkeeping, with no outside analogue. No row of `docs/research/reference-projects.md` was examined or updated.
- **Blind spots, each decided.** (1) A compact date is a number: refused (D9). (2) A row for the stop the vessel is in would disturb the next start: refused (D8). (3) A vessel that starts while the command writes: the pidfile is held (D3). (4) An older build that starts first again: a step for the Captain (section 4, step 4); preventing it would need a change to builds that already exist. (5) A stasis a crash left unrecorded for up to one heartbeat is not this command's business: the clock already bounds it. (6) Time between the older build's stop and the current build's start is a row already; the interval of section 4 ends before it, and the five minutes the older build ran stay active time. (7) A census can pin a count of calls beside its rows by file; v1 read only the rows. v2 enumerates the scans by what they count (section 15, A6). (8) A look at a file is only true when it is made, and SQLite's default connection creates what is missing: v2 looked once, before the guard (D11). (9) A step after the commit can fail like any other: v2 read there (D12).
