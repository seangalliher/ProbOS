# AD-1393 S3b (#1973, slice 3b of AD-1393): the replay of the attention policy for any parameter set, the would-block report by thread, and self-initiated multi-turn activities v1

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 1, below)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 2, below)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 3, below)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 4, below)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 5, below)
**Status:** Revision 5, text only: applied (the PROGRESS entry's parenthetical becomes a pointer; section 5). Revision 4's delta (the route docstring and the PROGRESS entry; section 7) and Revision 3's delta (journal.py's three reads, the replay module's `replay` and `replay_report`, the route, the test file, the trackers) are built. **Base:** origin/main `d4fdc705b144b340a5cef24f31819fcadc9ef951` plus S2b and S3a of this batch. **Batch:** AD-1393 S2b (`prompts/ad-1393-s2b-crew-attention-conversation.md`), S3a (`prompts/ad-1393-s3a-shadow-attention-policy.md`), S3b (this); built in that order, one broad gate for the three. **Dependencies:** S3a (its policy, ledger, `WouldBe`, `would_be_from_row`, `ShadowParams.with_overrides`, the table `crew_attention_shadow` and its writer); S1a and S1b (`cycle_causes`, `cycle_posts`); S2a (`MAX_THREADS`, `MAX_WINDOW_HOURS`); BF-1018's vessel clock (`runtime.vessel_clock.intervals()`, read only). Nothing from S2b: S2b and S3a move the anchors' line numbers (section 7 gives both), not their text. **Size (measured on the oracle build, Revision 3):** about 355 lines of code (replay module 169, journal reads 107, routes 67, imports 12) plus trackers 10, and 425 lines of tests; about 790 in all. **Tests:** 18 functions, 31 cases, in `tests/test_ad1393_s3b_attention_replay_report.py`; no existing test changes. **Applies to:** the batch tip with S3a committed (`b7f9ff1e4ec60d786331497cbf31a1555f09ee1e`); S3a's files do not change.
**Allocates:** no AD or BF number (AD-1393 is #1973).

### Revision 1 (2026-12-17)

The orchestrator's oracle call: section 7 was applied with Edit and Write, exactly as drafted, to the scratch tree `G:\tmp\b1973-oracle3b` (the batch tip with S2b committed plus S3a's candidate), and every test named below was run there with `d:/ProbOS/.venv/Scripts/pytest.exe ... -o pythonpath=G:/tmp/b1973-oracle3b/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/b1973-oracle3b`. A probe test (`G:\tmp\arch-probe-s3b\test_probe_origin.py`, same options) asserted that `probos`, `probos.cognitive.crew_attention_replay` and `probos.routers.journal` were imported from `G:/tmp/b1973-oracle3b/src/`: 1 passed.

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | Case count 23 to 24 in the header, section 6, section 5's PROGRESS text and section 13 | R1 to R6 are 6 single cases; J1 to J3 3 and J4 2; H1 6, H2 1, H3 2, H4 2, H5 1; E1 1: 24. The draft's 23 was a miscount | the file as drafted: `24 passed`; the revised file: `24 passed`; Grep `^(async )?def test_\|@pytest.mark.parametrize` on the built file: 20 (16 functions, 4 parametrized) |
| 2 | H2, H5 and E1 no longer read the clock: a helper `_pin_clock` sets the router module's `time` to `SimpleNamespace(time=lambda: NOW)` with `monkeypatch`, and E1 builds the shadow with `clock=lambda: NOW - 60.0`; `import time` is gone | the orchestrator's rule: no test reads the clock. Every test was green as drafted; the clock reads were the defect, not a value | the revised file: `24 passed`; Grep `time\.time\|ensure_future` and the three rejected substrings (case-insensitive) on the built test file: 0 |
| 3 | H2 gains a warm-up cycle 100 s before the hour's window (`w`, thread `tw`); its expectations become `rows_read` 4, `evaluated` 3, default `admit` 3, tight `{"admit": 0, "defer": 3, ...}`, reasons `{"reaction_bucket": 3}`, threads `t0, t1, t2` | M24 (the route reads from `since` with no warm-up) was killed by no test; with the warm-up row the tight burst is empty before the window opens | M24 applied to the oracle router: H2 fails; restored: 24 passed. The new values are confirmed by the run (the revised H2 passes with them), and M23 (overrides ignored) still fails H2 |
| 4 | Mutation table: M24 counted and killed by H2; 23 counted mutants | item 3 | each of the 23 run on the oracle tree, one at a time, then restored (section 8 lists the killing tests seen); the uncounted `returns` `>=` mutant run too: survives, as section 8 says |
| 5 | Section 7's line citations give both bases: `journal.py:1308-1312` (main `:1201-1205`), `routers/journal.py:18` (main `:12`) and `:89-90` (main `:83-84`); section 9's "Files other lanes edit often" says the new routes land between S2a's and S2b's | S2b's import lines and route, and S3a's journal methods, sit above or after the anchors | each SEARCH matched once in the oracle tree (the Edit tool refuses a non-unique match); Grep on the oracle tree: `Journal decision points query failed` 1309, `async def get_stats` 1312; `git show d4fdc705:src/probos/routers/journal.py`: deps import on line 12 |
| 6 | The route docstring says ``cycles`` is "the ``cycle_causes`` rows AD-1393 S1a records", not "every recorded cycle since AD-1393 S1a"; the PR and DECISIONS texts likewise say the window's rows | the route reads only the window and its warm-up (`since - WARMUP_SECONDS`), at most 50,000 rows | the oracle router edited the same way; the file still passes (24 passed after the edit) |
| 7 | Section 15's wardroom grep no longer quotes the router's keyword argument that holds a rejected substring | the contract is committed with the batch, and the public-text scan reads it | Grep of the three rejected substrings, case-insensitive, on this file after the revision: 0 |
| 8 | Focused command adds `test_layer_boundaries.py`, `test_ad1270a_startup_receipts.py`, `test_ad1343_stop_seam_inventory.py`, `test_ad1343_agent_stop.py`, `test_ad1346_admission_effect_census.py` and `test_bf940_s3_route_serialisation.py` | a new module and two new routes are what those censuses read | all run on the oracle tree, green (section 15, Revision 1 additions); no new section is needed: no test outside this file changes |

### Revision 2 (2026-12-17)

S3a's Revision 3 tightens `ShadowParams` (S3a's D3 and section 5): every value is an int or a float from 0 to `MAX_PARAMETER` (10^12), so NaN and infinity, which `json.loads` reads from `NaN`, `Infinity` and `1e309`, and an int past a float's range are refused. Before it, this slice's route answered 200 for those, replayed with the value and echoed a non-finite parameter, and an int such as 10^400 raised `OverflowError` in the ledger once rows existed (the orchestrator's probe). This slice's code does not change: the route already turns a `ValueError` from `with_overrides` into a 422 (section 3). Read-backs ran in the scratch tree `G:\tmp\b1973-oracle3b2` (the batch tip, S3a's candidate with its Revision 3 blocks, this slice's candidate with this revision), with `d:/ProbOS/.venv/Scripts/pytest.exe <files> -o pythonpath=G:/tmp/b1973-oracle3b2/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/b1973-oracle3b2`; a probe asserted that `probos` and `probos.routers.journal` were imported from that tree.

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | H1 gains three cases at the end of its list: `params` `{"free_floor": NaN}` (`query6`), `{"spend_window_seconds": Infinity}` (`query7`) and `{"reaction_burst_tokens": 1000000000001}` (`query8`), each a 422. `query1` and `query4` keep their ids, so M21 and M22 still name them | the route is the one caller that passes overrides (Grep `with_overrides` in `src`: `routers/journal.py:128`), so its end-to-end cases carry S3a's new refusal; the empty journal of H1 answered 200 for each before S3a's Revision 3 | the file: 27 passed (`--collect-only`: 16 functions, H1 `query0` to `query8`); with S3a's mutants on the oracle's policy line, each restored: the cap removed fails `query7` and `query8`; `value < 0 or value > MAX_PARAMETER` (NaN through) fails `query6`; the cap for ints only (infinity through) fails `query7` (S3a's M30, M31, M32) |
| 2 | Review property 9, section 12, acceptance, the tracker and PR texts say what the route now holds: every `params` it accepts is replayed and echoed as parsed; every other is a 422 | the review's finding 3, end to end | the probe drove the route over a journal holding shadow and cycle rows inside the window, for 313 `params` texts, each with `source=shadow`, `source=cycles` and `source=cycles&cost=measured` (939 requests): 243 answered 200 and 696 answered 422; none answered 500 or raised. The texts: each of the 13 fields at `0`, `1`, `1000000000000`, `1000000000001`, `-1`, `1.0`, `0.5`, `1e12`, `1e-320`, `-0.0`, `1E-400`, `NaN`, `Infinity`, `-Infinity`, `1e309`, `true`, `false`, `null`, `"5"`, `{}`, `[1]`, `0.1000000000000000055511151231257827` and `1.0000000000000001`; then `{}`, duplicate keys, an escaped key (`free\u005ffloor`), a byte-order mark, `NaN` and `[]` alone, strings of 1,980 and 1,990 characters, 1,000 nested lists, 992 nested lists as a value, 330 nested objects, an int of 1,971 digits, every field at its bound, and the four bucket fields at the bound. Each 200 body held finite numbers only, `available` true and `evaluated` above 0, and its `params` equalled the defaults updated with the parsed request, with the same types. What differs from the request's text is JSON's own parsing: a float below the smallest double (`1E-400`) reads as 0.0, digits past a double's precision are rounded (`0.1000000000000000055511151231257827` echoes 0.1), `1e12` echoes `1000000000000.0`, and of duplicate keys the last is kept |

Unmutated: this file 27 passed; S3a's file, this file and `tests/test_ad1185_config_profiles.py` 179 passed; the 16-file focused command 598 passed (Revision 1's 591, plus these 3 cases and S3a's 4 new ones). A Grep of the three rejected substrings and of `time\.time|ensure_future`, case-insensitive, on the built test file: 0. A probe case (`G:\tmp\arch-probe-s3b2\test_probe_blocks.py`) found section 4's block equal to the oracle's test file, with CRLF line ends read as LF (the Windows checkout writes CRLF; no lone CR).

### Revision 3 (2026-12-17)

Round 1 of the Diff Reviewer (`gpt-6.1-sol`) returned NOT READY with two P2 findings, both reproduced: (1) the constant 24-hour warm-up does not reproduce the online ledger: in a saturated regime the token buckets never refill to their burst, so a replay that starts anywhere but where the online ledger started never meets it again (the reviewer's ASGI probe: 138 of 146 with the default route, 0 of 6 recurring; the orchestrator's pure probe: 14 of 147); (2) the conversation query evaluated each opening's first-reply `MIN(...)` once per candidate return post, so its work grew with the square of a thread's posts. Read-backs ran in the scratch tree `G:\tmp\b1973-oracle3b3` (the batch tip with S3a committed, tree of S3a's commit `b7f9ff1e4`, plus this slice's candidate revised as below), with `d:/ProbOS/.venv/Scripts/pytest.exe <files> -o pythonpath=G:/tmp/b1973-oracle3b3/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/b1973-oracle3b3`; every probe asserted that `probos` was imported from `G:\tmp\b1973-oracle3b3\src`. Probes: `G:\tmp\arch-probe-s3b3\` (`test_probe_sql.py`, `test_probe_mutants.py`, `test_probe_cost.py`, `test_probe_preflight.py`, `test_probe_lines.py`, `test_probe_blocks.py`). S3a's files do not change.

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | The two replay reads lose `since`: `get_crew_attention_shadow_rows(until, *, limit)` and `get_crew_attention_cycle_rows(until, *, limit)` return the newest `limit` rows before `until`, of any age the journal keeps, oldest first (`ORDER BY ... DESC ... LIMIT`, then reversed). The route reads `read(until, limit=MAX_REPLAY_ROWS)`; `WARMUP_SECONDS` is gone | finding 1: the replay starts at the oldest row the journal keeps instead of 24 hours before the window; a read over the limit drops the oldest rows, never the window's end | J1: `limit=2` returns `second, late` (the newest two, oldest first); J2: the 30.0 row at `until` is not read and `limit=2` returns `c1, c2`; plans (`EXPLAIN QUERY PLAN`, SQLite 3.50.4): `SEARCH crew_attention_shadow USING INDEX idx_crew_attention_shadow_at (at<?)`, `SEARCH c USING INDEX idx_cycle_causes_started_at (started_at<?)` |
| 2 | `replay(..., boots=())` starts a new empty ledger at the first would-be at or after each boot; `replay_report(..., limit=MAX_REPLAY_ROWS, boots=())` reports `replay_start` (the first row's time), `restarts` (boots after the first row and up to the last), `first_restart`, and `truncated` against the `limit` it is given. The route passes `[interval.end_wall for interval in runtime.vessel_clock.intervals()]` (empty without a clock) and its own `MAX_REPLAY_ROWS` | finding 1 across restarts: the online shadow's ledger starts empty at each boot (S3a B3), and the BF-1018 vessel clock records each boot after a stop as a stasis's `end_wall` (`substrate/vessel_clock.py:146-148`, `:219-221`); it starts in phase 4 (`startup/cognitive_services.py:660`), before finalize builds the shadow (`startup/finalize.py:4503`), so every row of a run is after its boot and every row of the run before is before it | E2 (S3a's own `CrewAttentionShadow` in two runs, its writer, then the route over 294 reactions 590 s apart): boot recorded 147 of 147; boot unrecorded 73 of 147; only the newest 200 rows (`MAX_REPLAY_ROWS` patched on the router) `truncated` true, `replay_start` at the 95th row, 144 of 147 (the three window rows before the boot). Before the boots were added, the single-run form of E2 gave 147 of 147 with the whole history and 14 of 147 with the newest 200 rows, matching the orchestrator's 14 of 147 |
| 3 | The conversation query computes each opening's `replies`, `dm_replies` and first crew reply once in a CTE (`WITH opened AS (...)`, the same opening join, filter, order and limit), and counts `returns` against `opened.first_reply` | finding 2 | `test_probe_sql.py` on the journal's own schema, with this section's SQL: 150 replies and 150 returns, old about 621,000 VM instructions, new about 15,000; 300: 2,457,000 against 30,000; 1,600: 69,268,000 (0.609 s) against 163,000 (0.0021 s); 3,200: 276,777,000 (2.695 s) against 326,000 (0.0039 s); the rows equal in every case. 5,000 openings with three replies and three returns each, through the journal (`test_probe_cost.py`): 0.057 s. Plan: `CO-ROUTINE opened` with its three correlated subqueries, then `SCAN opened` with one correlated subquery for `returns` (Revision 2's plan nests the first-reply subquery under the `returns` one) |
| 4 | J5 (new): one conversation of 200 replies and 200 returns; SQLite's VM instructions counted with a progress handler every 1,000 (no clock); bound 200 ticks | a deterministic test that fails on the old shape | the new query: 18 ticks; the candidate's `get_multi_turn_activity_counts` swapped in whole: J5 fails (only J5); M35 (the correlated `MIN` put back in `returns`): J5 fails |
| 5 | No `MATERIALIZED` hint | the hint needs SQLite 3.35; a Linux build may be older, and a syntax error would make every activity read `available: false` | with the hint removed, and with the outer `ORDER BY` also removed (M36), J5 still passes (SQLite 3.50.4 keeps the CTE apart); J5 fails if a SQLite ever merges it |
| 6 | The other two reads checked for the same pattern | the review's request | plans: the shadow read has no subquery; the cycle read has one correlated `SUM` per cycle row through `idx_journal_correlation_id`, whose work grows with the journal rows of that cycle (linear overall); the games read has none (`GROUP BY` with temporary B-trees) |
| 7 | Cost at the bound measured | the review's request | `test_probe_cost.py`, 60,000 rows of each source and 180,000 journal rows: the route 0.38 to 0.56 s for `hours` 1 and 168 (it reads the same 50,000 rows), body 792 to 4,991 bytes; the shadow read 0.21 s and the cycle read 0.24 s; `replay_report` 0.25 and 0.27 s; a journal `record` issued during the cycle read waited 0.24 s |
| 8 | Tests: R5 asserts `replay_start`, `truncated` under a `limit` and boots (two between rows, two outside them); J1, J2 and J4 call the new signatures; H2's warm-up cycle moves to 25 hours before the window and asserts `replay_start` and `truncated`; `_client` takes a clock; `_notice` takes a thread; E2 (new, 3 cases) and J5 (new). 18 functions, 31 cases | items 1 to 4 | the file: 31 passed; Grep of the three rejected substrings and of `time\.time|ensure_future`, case-insensitive, on it: 0 |
| 9 | Mutation table: M1, M2 and M24 relocated (M24 now bounds the cycle read at the old 25 hours); M33 relocated; new M26 to M35 and M37 to M45; M36 not counted (equivalent on 3.50.4). 42 counted | every new line of logic has a row | `test_probe_mutants.py`: unmutated 31 passed; each of the 43 rows applied, the file run, the file restored (sha256 equal after): 42 killed, M36 survived (section 8) |
| 10 | D3, D4, D5, D8, sections 2, 4, 5, 6, 9 to 14 and 17, the tracker and PR texts | items 1 to 7; no public sentence is wider than the code | read against the route docstring (`routers/journal.py`, section 3) and the measurements above |

Unmutated on the oracle: this file 31 passed; S3a's file 33 passed; the 16-file focused command 602 passed (598 plus 4 new cases); the 15 config-pin and manifest-reader files of S3a's section 9 2084 passed, 1 skipped; the nine preflight checks of `scripts/run_test_gate.py` `_preflight_specs` (import-origin, config-reference, config-profiles, config-facade, ad-ledger, seam-contracts, architecture-fitness, store-registry, compile) each exit 0. A probe case (`test_probe_blocks.py`) found section 2's and section 4's blocks equal to the oracle's files and sections 1 and 3 applied to S3a's commit equal to the oracle's `journal.py` and `routers/journal.py`, with CRLF read as LF.

### Revision 4 (2026-12-17)

Round 2 of the Diff Reviewer (`gpt-6.1-sol`) found both round-1 findings settled and returned NOT READY on two P3 findings about the public text: (A) the PROGRESS entry promised agreement after the first recorded boot "when no row of a run is missing", leaving out D4's other conditions (the reviewer's probe: a later boot unrecorded, 61 of 100 after `first_restart`); (B) D4's conditions left out a row of the run before a boot at exactly the boot's time: `replay` starts the new ledger at the first row at or after a boot (`crew_attention_replay.py:68`, `would_be.at >= pending[passed]`), so that row is replayed on the new ledger (the reviewer's probe with S3a's shadow, its writer and a real `VesselClock`: 6 of 12 from `first_restart` on). Text only: no logic line, test or mutation row changes; `>=` stays; S3a does not change. Functions 18, cases 31, counted mutants 42: unchanged. Read-backs in the oracle tree `G:\tmp\b1973-oracle3b4` (the committed tip with S3a final plus S3b's Revision 3 candidate, edited as below), with `d:/ProbOS/.venv/Scripts/pytest.exe <files> -o pythonpath=G:/tmp/b1973-oracle3b4/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/b1973-oracle3b4`. Probes: `G:\tmp\arch-probe-s3b4\` (`test_probe_blocks4.py`, `test_probe_origin4.py`).

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | One condition, the same in every place that lists D4's: "every boot is later than every row of the run before it". The route docstring (section 3) gains it with what the replay does at a tie ("a row at a boot's time is replayed on the new ledger"), one line more; D4 gains it with its reason (the vessel clock stamps a boot in phase 4, `startup/cognitive_services.py:660`, before finalize builds the shadow, `startup/finalize.py:4503`, so only a wall clock that did not advance across a restart leaves a row of the run before at or after the boot) and the deferral (telling such a row apart needs a run id, deferred with the boot column, section 2) | finding B | `test_probe_origin4.py`: the router is imported from the oracle's `src` and its docstring holds the condition: 1 passed |
| 2 | The PROGRESS entry's parenthetical states the whole set: "while every boot is recorded, every boot is later than every row of the run before it, no row of a run is missing before its last and the wall clock never stepped back". Same bullet count and heading | finding A | `tests/test_bf1049_progress_entry_sections.py` with the S3b file: 46 passed (31 and 15) |
| 3 | Section 14 step 3 names all four causes of a share below 1.0 after `first_restart`; B7 adds the tie (the vessel clock still records such a boot when its last-alive mark is earlier, `vessel_clock.py:216-221`) | the same set everywhere | text only; not built |

Searched for every statement of the guarantee (Grep `first restart\|first recorded boot\|no row of a run\|repeat\|agreement\|wall clock`, case-insensitive, on this file and on the oracle's `PROGRESS.md`, `DECISIONS.md`, `routers/journal.py`, `crew_attention_replay.py` and the S3b test file). The conditions are listed in D4, the route docstring and the PROGRESS entry, now identical; review property 6 and section 14 refer to D4. Left as they are: the DECISIONS entry and the PR text (they state the share and no guarantee); the replay module's docstring ("equal ... only from a point where both ledgers started empty": a necessary condition, no stronger than the code); E2's test comments (they describe that case, where every condition holds). Considered, deferred: a pinned tie case in R5 (a row at exactly a boot replayed on the new ledger). It would pin `>=` against `>`, which no counted row of section 8 mutates (M38 to M40 mutate the reset, the `while` and the sort; whether any test kills `>` was not run), so it would add a mutant row as well as a case; this revision admits neither, and the tie is now stated as a condition, not promised.

Unmutated on the oracle: the S3b file 31 passed; with `tests/test_bf1049_progress_entry_sections.py` 46 passed. `test_probe_blocks4.py` 4 passed: section 2's and section 4's blocks equal the oracle's files; section 3's three REPLACE blocks appear in the oracle's `routers/journal.py` and the edited paragraph's lines are at most 117 characters (the file's line 116, 124 characters, predates this slice's edit); section 5's two blocks (with `2026-12-NN` read as the oracle's `2026-12-17`) appear in its `PROGRESS.md` and `DECISIONS.md`; the three rejected substrings, case-insensitive, appear in neither tracker block, nor the docstring paragraph, nor this file; `time\.time|ensure_future` in neither the test file nor the changed text. CRLF read as LF. Not rerun (the orchestrator reruns them): the mutation campaign, the focused command, the config pins.

### Revision 5 (2026-12-17)

Round 3 of the Diff Reviewer (`gpt-6.1-sol`, text delta) returned NOT READY on one P3 finding of ordinary reach, not a regression: the PROGRESS entry and its template in section 5 promised agreement after the first recorded boot without "at the shadow's parameters" (the reviewer's probe through the real shadow, writer, journal, vessel clock and route: recorded defaults 4 of 4; `params={"reaction_burst_tokens":0}` 0 of 4 with every other condition holding). The parenthetical restated D4's conditions in a third place and drew a finding in rounds 2 and 3; it is replaced by a pointer, so the conditions are stated only in D4 and the route docstring. Text only: no logic line, test or mutation row changes. Functions 18, cases 31, counted mutants 42: unchanged.

## 0. What this slice takes and leaves

S2b's section 0 holds the batch's cut. This slice takes S3a's interfaces (S3a's section 5) and the S1 tables, and adds two read-only routes. It leaves for later slices: game completion and game type (D7), notebook-topic returns (decision 5 of 2026-11-30 deferred them), the workspace and habituation policy of the #1972 design note (a second `AttentionPolicy` that this replay can run once it exists), and any enforcement (AD-1395 to AD-1398, out of the queue until the shadow week is reviewed).

## 1. Problem

S3a records one shadow decision per would-be cycle at two seams, under one provisional parameter set. The issue asks for more: "a report lists what it would have blocked, so the Captain can see whether that's echo or real discussion (for example the 2026-11-28 stasis investigation)", and decision 6 of 2026-11-30 asks that "the report replays the same policy over S1's log for any parameter set and lists would-block decisions by thread id, linked to the existing thread view". Issue scope 2 also lists "self-initiated multi-turn activities (count, kinds, completion)", which no reader computes (decision 5 defines v1: games and conversations).

## 2. Solution

- **New `cognitive/crew_attention_replay.py`** (pure): `would_be_from_cycle`, `replay` (with a new ledger at each boot it is given), `would_block_report`, `replay_report`, `activity_report`.
- **`cognitive/journal.py`:** three reads: `get_crew_attention_shadow_rows` and `get_crew_attention_cycle_rows` (the newest rows before a time, of any age, each cycle with its measured uncached tokens), `get_multi_turn_activity_counts`.
- **`routers/journal.py`:** `GET /api/journal/crew-attention/replay?hours=N&source=shadow|cycles&cost=estimated|measured&params={json}` and `GET /api/journal/crew-attention/activities?hours=N`. The replay route passes the boots the vessel clock recorded.

Heavier designs not taken:
- **A stored replay result or a background replayer:** the Captain runs a replay a few times while reviewing; one replay is one bounded read and dictionary arithmetic (D5).
- **A POST body for the parameters:** the replay changes nothing, and a GET with one JSON query parameter keeps it a read; the parameters are validated by `ShadowParams` itself (S3a).
- **Recording `GAME_COMPLETED` now** (for game completion): a new listener and table, and the event carries no thread id to join on (`recreation/turns.py:371-377`); deferred (D7).
- **A ledger checkpoint or a boot column in S3a's table** (Revision 3): would make the replay's start exact without the vessel clock, but changes S3a's committed table and writer; the vessel clock already records each boot. Considered, deferred.

## 3. Decisions

- **D1 Two sources, one policy.** `source=shadow` replays the rows S3a's shadow wrote (the inputs it saw at the two seams); `source=cycles` replays `cycle_causes` rows (every cycle that ran, from every entry, since S1a's deploy on 2026-12-09), so the would-block report over the baseline already recorded is readable without the S3a setting turned on. Both build `WouldBe` values and run S3a's `AttentionPolicy.evaluate` and `AttentionLedger.record`, in time order (`at, rowid` for shadow rows; `started_at, cycle_id` for cycles).
- **D2 Cost.** `cost=estimated` (the default) charges S3a's class estimates; `cost=measured` charges each cycle's uncached tokens (`SUM(total_tokens)` over the journal rows carrying its id, `cached = 0`, as S2a's D5 counts them). `measured` needs `source=cycles` (shadow rows hold estimates only) and is refused with 422 otherwise. A measured replay is an oracle: it charges at admission a cost known only after the cycle ran (S3a B4).
- **D3 History and boots** (Revision 3). Each replay reads the newest `MAX_REPLAY_ROWS` rows before the window's end, of any age the journal keeps (14 days, `config_models/emergence.py:381`), oldest first, and runs one ledger from the first row (`replay_start`), with a new empty ledger from the first row at or after each boot the vessel clock recorded (the `end_wall` of each stasis in `runtime.vessel_clock.intervals()`, BF-1018), as the online shadow's ledger starts empty at each boot (S3a B3). It reports the decisions at or after the window's start. For `source=cycles` the same boots apply: an in-memory policy would start empty at each boot too. Revision 3 replaced a 24-hour warm-up: the token buckets forget their start only when they refill to their burst, and an agent offered more than the refill (52,000 tokens every 590 s against 174,000 an hour) never refills, so no warm-up of any set length converges.
- **D4 Agreement.** For `source=shadow`, the report compares each replayed decision with the decision the row recorded (`agreement`: compared, same, share), with `replay_start`, `truncated`, `restarts` and `first_restart`. At the shadow's parameters the replay repeats every decision from `first_restart` on, and from `replay_start` when that row is its run's first (`truncated` false and the run's first rows not pruned), as long as every boot is recorded, every boot is later than every row of the run before it (Revision 4), no row of a run is missing before its last (a row S3a's buffer `dropped`, or a write that failed mid-run; rows still buffered at a stop are a run's last and do not matter) and the wall clock never stepped back (rows are replayed in `at, rowid` order). The second condition: `replay` starts the new ledger at the first row at or after a boot (`crew_attention_replay.py`, `replay`, `would_be.at >= pending[passed]`), so a row of the run before at exactly the boot's time, or after it, is replayed on the new ledger and the online one did not do so (the reviewer's probe, a tie: 6 of 12 from `first_restart` on). The vessel clock stamps a boot in phase 4 (`startup/cognitive_services.py:660`), before finalize builds the shadow (`startup/finalize.py:4503`), so every row of a run is later than its boot; a row of the run before is at or after the boot only when the wall clock did not advance across the restart. Telling such a row apart needs a run id in S3a's table, deferred with the boot column (section 2). Measured through S3a's shadow, its writer and the route (E2, two runs of 150 and 144 reactions, 147 in the window): the boot recorded, 147 of 147; unrecorded, 73 of 147; the newest 200 rows only, 144 of 147. With overrides, `agreement` counts the decisions the new parameters would keep. Adopted from GitLab's Labkit migration, which counts agreement and divergence of a new limiter against the live one ([issue 602804](https://gitlab.com/gitlab-org/gitlab/-/issues/602804)).
- **D5 Bounds and cost.** `hours` 1 to 168 (S2a's `MAX_WINDOW_HOURS`). A replay reads at most `MAX_REPLAY_ROWS` (50,000) rows, newest first and returned oldest first, so a cut drops the oldest rows and never the window's end; `truncated` is true when the read returned the limit. About 3.1k cycle rows and up to about 5k shadow rows a day (decision 7 of 2026-11-30, estimates): 14 days are about 43k cycle rows and up to about 70k shadow rows, so a shadow replay can be cut. Measured (Revision 3, SQLite 3.50.4, 60,000 rows of each source, 180,000 journal rows): the route 0.38 to 0.56 s for any `hours` (it reads the same rows), its body 0.8 to 5.0 KB; the read holds the journal's connection 0.21 s (shadow) or 0.24 s (cycles), and a journal `record` issued during it waited 0.24 s. The cycle read's token sum uses `idx_journal_correlation_id` (`journal.py:56`), so its work grows with the journal rows of each cycle. The activity read finds each opening's first crew reply once, in a CTE, so its work grows with the posts of each thread: a conversation of 3,200 replies and 3,200 returns takes about 326,000 VM instructions (0.004 s), against 277 million (2.7 s) for the correlated form of Revision 2; 5,000 openings of six posts each, 0.057 s. `capped` is true when either activity list returned `MAX_ACTIVITY_ROWS` (5,000).
- **D6 The would-block report.** Totals by decision and by reason; per thread, the would-bes with that thread id, how many were not `admit` (`blocked`), the decisions and reasons among them, how many agents (a count, not ids), the first and last time, and `thread_url` (`/api/wardroom/threads/{id}`, the existing thread view, `routers/wardroom.py:21`, `:296`). Threads with at least one block, most blocks first (ties by id), at most `MAX_THREADS` (20, S2a); `threads_blocked` counts them all.
- **D7 Multi-turn activities v1** (decision 5 of 2026-11-30), crew-wide only (the epic: free-time metrics are crew-level health signals, never per-agent performance):
  - **Games:** threads named by `free/game` cycles (`move_required`, `cycle_cause.py:130-131`; the thread id comes from the move's params, `activation/dispatcher.py:241-248`, `recreation/turns.py:252`): threads, moves, threads with two or more players. Games the Captain starts (`routers/recreation.py:123`) are counted too: no stored field tells who started a game. Completion and game type are not recorded in a table: `GAME_COMPLETED` is grandfathered as not persisted (`event_persistence.py:268`) and carries no thread id; the report gives `completion: null`.
  - **Conversations:** a thread whose opening `cycle_posts` row was made by its author's own `free` cycle; a crew reply is a post in it by another author made by that author's own cycle (the S2a rule that a post counts for a cycle only when its author is the cycle's agent, `cycle_posts.py:15-17`), which leaves out the Captain's and system posts (they carry no cycle of their author); a return is a post by the opener after the first crew reply. A conversation (decision 5) has at least one crew reply and at least one return. Its kind is `dm` when a crew reply came from a `priority/crew_dm` cycle (a notice in a DM channel, `cycle_cause.py:120-121`), else `thread`.
- **D8 Failure.** Log-and-degrade, as S2a's D7: each read returns None without a started journal or when a statement raises (logged at DEBUG), and the route answers `available: false` with its window and parameters. Without a vessel clock (`runtime.vessel_clock` None) the replay has no boots. A parameter set `ShadowParams` refuses (since S3a's Revision 3 that includes a NaN, an infinity and a value above 10^12), a `params` that is not a JSON object, or `cost=measured` with `source=shadow` is a 422. Every `params` the route accepts is replayed and echoed as parsed (Revision 2).
- **D9 Privacy.** Ids, classes, times and counts; no text. The activity report names no agent; the would-block report names threads and counts agents.

## 4. Consumers

| Consumer | Effect |
|---|---|
| `GET /api/journal/crew-attention/replay`, `/activities` (new) | the one callers of the new reads and functions (AV1) |
| S3a's policy and ledger | called, not changed |
| BF-1018's vessel clock | read through its public `intervals()` (as `cognitive/drill_due_checker.py:104` does), not changed |
| HXI | none; a would-block view would be the HXI lane's (section 12) |

## 5. Interface

```python
# src/probos/cognitive/journal.py (CognitiveJournal)
async def get_crew_attention_shadow_rows(self, until: float, *, limit: int) -> list[dict[str, Any]] | None: ...
async def get_crew_attention_cycle_rows(self, until: float, *, limit: int) -> list[dict[str, Any]] | None: ...
# -> [{"cycle_id", "agent_id", "cause", "sub_kind", "intent_id", "trigger_thread_id", "trigger_post_id",
#      "trigger_author_id", "duty_id", "started_at", "tokens"}]
async def get_multi_turn_activity_counts(self, since: float, until: float, *, limit: int) -> dict[str, Any] | None: ...
# -> {"games": [{"thread_id", "moves", "players"}], "conversations": [{"thread_id", "created_at", "replies", "dm_replies", "returns"}]}

# src/probos/cognitive/crew_attention_replay.py
SOURCE_SHADOW, SOURCE_CYCLES, COST_ESTIMATED, COST_MEASURED, MAX_REPLAY_ROWS (50_000), MAX_ACTIVITY_ROWS (5_000),
THREAD_VIEW ("/api/wardroom/threads/{thread_id}")
def would_be_from_cycle(row: Mapping[str, Any], *, measured: bool) -> WouldBe: ...
def replay(would_bes: Iterable[WouldBe], params: ShadowParams, *, since: float,
           boots: Sequence[float] = ()) -> list[tuple[WouldBe, Decision]]: ...
def would_block_report(pairs: Sequence[tuple[WouldBe, Decision]], *, recorded: Sequence[str] | None = None) -> dict[str, Any]: ...
def replay_report(rows: Sequence[Mapping[str, Any]], params: ShadowParams, *, source: str, measured: bool, since: float,
                  limit: int = MAX_REPLAY_ROWS, boots: Sequence[float] = ()) -> dict[str, Any]: ...
def activity_report(counts: Mapping[str, Any]) -> dict[str, Any]: ...
```

Replay body: `{"hours", "window", "source", "cost", "params", "available"}` and, when available, `{"rows_read", "truncated", "replay_start", "restarts", "first_restart", "evaluated", "decisions", "reasons", "threads", "threads_blocked", "agreement"}`. Activities body: `{"hours", "window", "available"}` and, when available, `{"games", "conversations", "capped"}`.

## 6. Tests

`tests/test_ad1393_s3b_attention_replay_report.py`: 18 functions, 31 cases (Revision 2 adds H1's `query6` to `query8`; Revision 3 adds J5 and E2's three cases).

| Id | Test | Cases |
|---|---|---|
| R1 | `test_replay_warms_on_rows_before_the_window_and_reports_only_those_in_it` | 1 |
| R2 | `test_the_would_block_report_ranks_threads_by_blocks_and_links_each` | 1 |
| R3 | `test_agreement_counts_the_recorded_decisions_the_replay_repeats` | 1 |
| R4 | `test_a_measured_cost_can_defer_a_reaction_the_estimate_admits` | 1 |
| R5 | `test_the_replay_report_compares_shadow_rows_and_not_cycle_rows` | 1 |
| R6 | `test_the_activity_report_counts_games_and_conversations_and_names_no_agent` | 1 |
| J1 | `test_the_shadow_rows_read_is_windowed_ordered_and_limited` | 1 |
| J2 | `test_the_cycle_rows_read_sums_each_cycles_uncached_tokens` | 1 |
| J3 | `test_the_activity_read_groups_game_moves_and_finds_conversations_opened_in_free_time` | 1 |
| J5 | `test_the_activity_read_finds_each_conversations_first_reply_once` | 1 |
| J4 | `test_the_reads_unstarted_or_raising_give_none` | 2 |
| H1 | `test_the_replay_route_refuses_a_bad_parameter_set_source_or_cost` | 9 |
| H2 | `test_the_replay_route_over_cycles_changes_its_decisions_with_an_override` | 1 |
| H3 | `test_without_a_journal_both_routes_report_unavailable` | 2 |
| H4 | `test_hours_outside_one_to_168_are_refused_on_both_routes` | 2 |
| H5 | `test_the_activities_route_reports_the_window` | 1 |
| E1 | `test_a_replay_of_what_the_online_shadow_recorded_repeats_every_decision` | 1 |
| E2 | `test_a_saturated_history_longer_than_a_day_is_repeated_from_each_recorded_boot` | 3 |

A real `CognitiveJournal` on `tmp_path`; the routes through httpx's `ASGITransport` in the test's own loop (S2a's H tests). No test reads the clock: H2, H5, E1 and E2 pin the router's clock at `NOW` with `monkeypatch`; E1 and E2 pass the shadow its own `clock`, and E2 builds an unpersisted `VesselClock` with its own `wall_fn`. H2's first cycle, 25 hours before the window, is read and not reported. E1 crosses the seam: S3a's own `CrewAttentionShadow.observe` on router-shaped intents (a reaction, a reaction to it, a second reply in the thread, a Captain post), `flush()` through S3a's writer, then this slice's route with `source=shadow` repeats each decision (`agreement.share` 1.0). E2 crosses it over 48 hours in two shadow runs: complete with the boot recorded (147 of 147), with the boot unrecorded, and with the read cut to 200 rows. J5 counts SQLite VM instructions, not time. No LLM runs, nothing sleeps, no live data is read.

## 7. Implementation

### Section 1: `src/probos/cognitive/journal.py`

SEARCH (matches once: `journal.py:1308-1312` with S2b and S3a present; `:1201-1205` on main):
```python
        except Exception:
            logger.debug("Journal decision points query failed", exc_info=True)
            return []

    async def get_stats(self) -> dict[str, Any]:
```
REPLACE:
```python
        except Exception:
            logger.debug("Journal decision points query failed", exc_info=True)
            return []

    async def get_crew_attention_shadow_rows(
        self, until: float, *, limit: int,
    ) -> list[dict[str, Any]] | None:
        """AD-1393 S3b (#1973): the newest ``limit`` ``crew_attention_shadow`` rows with ``at`` before ``until``, of any
        age the journal keeps, returned oldest first (ties in write order). One SELECT; None without a started journal
        or when it raises (logged at DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id,
                          duty_id, decision, reason, cost_tokens, params
                   FROM crew_attention_shadow
                   WHERE at < ?
                   ORDER BY at DESC, rowid DESC
                   LIMIT ?""",
                (until, limit),
            )
            return [dict(row) for row in reversed(await cursor.fetchall())]
        except Exception:
            logger.debug("AD-1393 S3b: crew attention shadow rows query failed", exc_info=True)
            return None

    async def get_crew_attention_cycle_rows(
        self, until: float, *, limit: int,
    ) -> list[dict[str, Any]] | None:
        """AD-1393 S3b (#1973): the newest ``limit`` ``cycle_causes`` rows with ``started_at`` before ``until``, of any age
        the journal keeps, returned oldest first (ties by cycle id), each with ``tokens``: the uncached ``total_tokens``
        of the journal rows carrying its id. One SELECT; None without a started journal or when it raises (logged at
        DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT c.cycle_id, c.agent_id, c.cause, c.sub_kind, c.intent_id, c.trigger_thread_id,
                          c.trigger_post_id, c.trigger_author_id, c.duty_id, c.started_at,
                          COALESCE((SELECT SUM(j.total_tokens) FROM journal j
                                    WHERE j.correlation_id = c.cycle_id AND j.cached = 0), 0) AS tokens
                   FROM cycle_causes c
                   WHERE c.started_at < ?
                   ORDER BY c.started_at DESC, c.cycle_id DESC
                   LIMIT ?""",
                (until, limit),
            )
            return [dict(row) for row in reversed(await cursor.fetchall())]
        except Exception:
            logger.debug("AD-1393 S3b: crew attention cycle rows query failed", exc_info=True)
            return None

    async def get_multi_turn_activity_counts(
        self, since: float, until: float, *, limit: int,
    ) -> dict[str, Any] | None:
        """AD-1393 S3b (#1973): the window's self-initiated multi-turn activities, v1 (games and conversations).

        * ``games``: up to ``limit`` threads named by ``free``/``game`` cycles started in ``[since, until)``, by first
          move: moves and distinct players.
        * ``conversations``: up to ``limit`` threads created in the window whose opening ``cycle_posts`` row was made by
          its author's own ``free`` cycle, oldest first, each with ``replies`` (posts by another author made by that
          author's own cycle), ``dm_replies`` (those made by a ``priority``/``crew_dm`` cycle) and ``returns`` (posts by
          the opener after the first such reply). Each opening's first reply is found once, in the CTE, so the work
          grows with the posts of each thread, not with their square.

        Two SELECT statements; None without a started journal or when one raises (logged at DEBUG). Ids, times and
        counts only.
        """
        if not self._db:
            return None
        crew_reply = (
            "FROM cycle_posts r JOIN cycle_causes rc ON rc.cycle_id = r.cycle_id AND rc.agent_id = r.author_id "
            "WHERE r.thread_id = o.thread_id AND r.kind = 'post' AND r.author_id != o.author_id"
        )
        try:
            cursor = await self._db.execute(
                """SELECT trigger_thread_id AS thread_id, COUNT(*) AS moves, COUNT(DISTINCT agent_id) AS players
                   FROM cycle_causes
                   WHERE cause = 'free' AND sub_kind = 'game' AND trigger_thread_id != ''
                     AND started_at >= ? AND started_at < ?
                   GROUP BY trigger_thread_id
                   ORDER BY MIN(started_at)
                   LIMIT ?""",
                (since, until, limit),
            )
            games = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                f"""WITH opened AS (
                        SELECT o.thread_id AS thread_id, o.author_id AS author_id, o.created_at AS created_at,
                               (SELECT COUNT(*) {crew_reply}) AS replies,
                               (SELECT COUNT(*) {crew_reply} AND rc.sub_kind = 'crew_dm') AS dm_replies,
                               (SELECT MIN(r.created_at) {crew_reply}) AS first_reply
                        FROM cycle_posts o JOIN cycle_causes c ON c.cycle_id = o.cycle_id AND c.agent_id = o.author_id
                        WHERE o.kind = 'thread' AND c.cause = 'free' AND o.created_at >= ? AND o.created_at < ?
                        ORDER BY o.created_at
                        LIMIT ?)
                    SELECT thread_id, created_at, replies, dm_replies,
                           (SELECT COUNT(*) FROM cycle_posts b
                             WHERE b.thread_id = opened.thread_id AND b.kind = 'post' AND b.author_id = opened.author_id
                               AND b.created_at > opened.first_reply) AS returns
                    FROM opened
                    ORDER BY created_at""",
                (since, until, limit),
            )
            conversations = [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1393 S3b: multi-turn activity query failed", exc_info=True)
            return None
        return {"games": games, "conversations": conversations}

    async def get_stats(self) -> dict[str, Any]:
```

The f-string composes constant SQL text only; every value is a bound parameter. The CTE needs SQLite 3.8.3 (2014); no `MATERIALIZED` hint (3.35), so an older Linux SQLite reads it too (Revision 3, item 5).

### Section 2: new `src/probos/cognitive/crew_attention_replay.py`

```python
"""AD-1393 S3b (#1973): the replay of the crew attention policy over recorded rows, the would-block report by thread,
and the self-initiated multi-turn activities of a window.

Pure: the rows and the window are passed in; this module imports no clock and no I/O library.

* ``would_be_from_cycle`` turns a ``cycle_causes`` row with its measured tokens into a ``WouldBe``;
  ``crew_attention_policy.would_be_from_row`` turns a ``crew_attention_shadow`` row into one.
* ``replay`` runs AD-1393 S3a's ``AttentionPolicy`` and ``AttentionLedger`` over would-bes in the order given, on a
  ledger that starts empty, and empty again at each boot it is given (the online shadow's ledger starts empty at each
  boot, AD-1393 S3a), and returns the decisions of those at or after ``since``; earlier ones only fill the ledger.
  Its decisions equal the online ones only from a point where both ledgers started empty: the token buckets forget
  their start only once they refill to their burst, which an agent offered more than the refill never does.
* ``would_block_report`` counts decisions and reasons and lists the threads with the most decisions that are not
  ``admit``, each with the path of the thread's existing API view; with recorded decisions it counts how many the
  replay repeats.
* ``activity_report`` counts game threads and conversations crew-wide. It names no agent: free-time figures are
  crew-level health signals (the crew attention budget epic, #1972).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Final

from probos.cognitive.crew_attention_metrics import MAX_THREADS
from probos.cognitive.crew_attention_policy import (
    DECISION_ADMIT,
    DECISIONS,
    AttentionLedger,
    AttentionPolicy,
    Decision,
    ShadowParams,
    WouldBe,
    would_be_from_row,
)

SOURCE_SHADOW: Final = "shadow"
SOURCE_CYCLES: Final = "cycles"
COST_ESTIMATED: Final = "estimated"
COST_MEASURED: Final = "measured"
#: The most rows one replay reads: the newest before the window's end, so a cut drops the oldest.
MAX_REPLAY_ROWS: Final = 50_000
#: The most game threads, and the most conversations, one activity read returns.
MAX_ACTIVITY_ROWS: Final = 5_000
#: The existing Ward Room API view of one thread.
THREAD_VIEW: Final = "/api/wardroom/threads/{thread_id}"


def would_be_from_cycle(row: Mapping[str, Any], *, measured: bool) -> WouldBe:
    """The would-be cycle a ``cycle_causes`` row records; with ``measured`` its cost is the row's ``tokens``."""
    return WouldBe(
        at=row["started_at"], agent_id=row["agent_id"], cause=row["cause"], sub_kind=row["sub_kind"],
        intent_id=row["intent_id"], thread_id=row["trigger_thread_id"], trigger_post_id=row["trigger_post_id"],
        trigger_author_id=row["trigger_author_id"], duty_id=row["duty_id"],
        cost_tokens=int(row["tokens"]) if measured else None,
    )


def replay(
    would_bes: Iterable[WouldBe], params: ShadowParams, *, since: float, boots: Sequence[float] = (),
) -> list[tuple[WouldBe, Decision]]:
    """Evaluate and record each would-be in the order given (oldest first) on a new ledger, and on a new one again from
    the first would-be at or after each time in ``boots``; the pairs of those at or after ``since``."""
    policy, ledger = AttentionPolicy(params), AttentionLedger(params)
    pending, passed = sorted(boots), 0
    reported: list[tuple[WouldBe, Decision]] = []
    for would_be in would_bes:
        if passed < len(pending) and would_be.at >= pending[passed]:
            ledger = AttentionLedger(params)
            while passed < len(pending) and would_be.at >= pending[passed]:
                passed += 1
        decision = policy.evaluate(ledger, would_be)
        ledger.record(would_be, decision)
        if would_be.at >= since:
            reported.append((would_be, decision))
    return reported


def _count(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1


def would_block_report(
    pairs: Sequence[tuple[WouldBe, Decision]], *, recorded: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Decisions and reasons over ``pairs``, the threads with the most decisions that are not ``admit`` (ties by id,
    at most ``MAX_THREADS``), and, given ``recorded`` (one recorded decision per pair, in order), the agreement."""
    decisions = {word: 0 for word in DECISIONS}
    reasons: dict[str, int] = {}
    threads: dict[str, dict[str, Any]] = {}
    for would_be, decision in pairs:
        _count(decisions, decision.decision)
        _count(reasons, decision.reason)
        if not would_be.thread_id:
            continue
        entry = threads.setdefault(would_be.thread_id, {
            "thread_id": would_be.thread_id, "evaluated": 0, "blocked": 0, "decisions": {}, "reasons": {},
            "agents": set(), "first_at": would_be.at, "last_at": would_be.at,
        })
        entry["evaluated"] += 1
        entry["first_at"] = min(entry["first_at"], would_be.at)
        entry["last_at"] = max(entry["last_at"], would_be.at)
        if decision.decision != DECISION_ADMIT:
            entry["blocked"] += 1
            _count(entry["decisions"], decision.decision)
            _count(entry["reasons"], decision.reason)
            entry["agents"].add(would_be.agent_id)
    ranked = sorted((t for t in threads.values() if t["blocked"] > 0), key=lambda t: (-t["blocked"], t["thread_id"]))
    agreement = None
    if recorded is not None:
        same = sum(1 for (_, decision), word in zip(pairs, recorded) if decision.decision == word)
        agreement = {"compared": len(recorded), "same": same,
                     "share": round(same / len(recorded), 4) if recorded else None}
    return {
        "evaluated": len(pairs),
        "decisions": decisions,
        "reasons": dict(sorted(reasons.items())),
        "threads": [
            {**{k: v for k, v in t.items() if k != "agents"}, "agents": len(t["agents"]),
             "thread_url": THREAD_VIEW.format(thread_id=t["thread_id"])}
            for t in ranked[:MAX_THREADS]
        ],
        "threads_blocked": len(ranked),
        "agreement": agreement,
    }


def replay_report(
    rows: Sequence[Mapping[str, Any]], params: ShadowParams, *, source: str, measured: bool, since: float,
    limit: int = MAX_REPLAY_ROWS, boots: Sequence[float] = (),
) -> dict[str, Any]:
    """The replay of ``rows`` (shadow rows for ``SOURCE_SHADOW``, else cycle rows, oldest first, read with ``limit``) at
    ``params``, with a new ledger at the first row and at each of ``boots`` after it, and its report; shadow rows also
    give the agreement with the decisions they recorded. ``replay_start`` is the first row's time (None without rows);
    ``truncated`` is True when ``limit`` rows were read, so older rows the replay did not see may exist; ``restarts``
    counts the boots after the first row and up to the last, and ``first_restart`` is the earliest of them."""
    if source == SOURCE_SHADOW:
        would_bes = [would_be_from_row(row) for row in rows]
        recorded: list[str] | None = [row["decision"] for row in rows if row["at"] >= since]
    else:
        would_bes = [would_be_from_cycle(row, measured=measured) for row in rows]
        recorded = None
    inside = sorted(b for b in boots if would_bes and would_bes[0].at < b <= would_bes[-1].at)
    report = would_block_report(replay(would_bes, params, since=since, boots=boots), recorded=recorded)
    return {"rows_read": len(rows), "truncated": len(rows) >= limit,
            "replay_start": would_bes[0].at if would_bes else None, "restarts": len(inside),
            "first_restart": inside[0] if inside else None, **report}


def activity_report(counts: Mapping[str, Any]) -> dict[str, Any]:
    """Crew-wide counts of game threads and conversations (AD-1393 S3b D7). Game completion is not recorded (None)."""
    games, opened = counts["games"], counts["conversations"]
    conversations = [c for c in opened if c["replies"] > 0 and c["returns"] > 0]
    dm = sum(1 for c in conversations if c["dm_replies"] > 0)
    return {
        "games": {
            "threads": len(games),
            "moves": sum(g["moves"] for g in games),
            "with_two_or_more_players": sum(1 for g in games if g["players"] >= 2),
            "completion": None,
        },
        "conversations": {
            "opened_in_free_time": len(opened),
            "answered": sum(1 for c in opened if c["replies"] > 0),
            "conversations": len(conversations),
            "kinds": {"dm": dm, "thread": len(conversations) - dm},
        },
        "capped": len(games) >= MAX_ACTIVITY_ROWS or len(opened) >= MAX_ACTIVITY_ROWS,
    }
```

### Section 3: `src/probos/routers/journal.py`

SEARCH (matches once: `routers/journal.py:5-9`):
```python
import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, Query
```
REPLACE:
```python
import json
import logging
import time
from dataclasses import asdict
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
```

SEARCH (matches once: `routers/journal.py:18` with S2b present; `:12` on main):
```python
from probos.routers.deps import get_runtime
```
REPLACE:
```python
from probos.cognitive.crew_attention_policy import ShadowParams
from probos.cognitive.crew_attention_replay import (
    COST_MEASURED,
    MAX_ACTIVITY_ROWS,
    MAX_REPLAY_ROWS,
    SOURCE_SHADOW,
    activity_report,
    replay_report,
)
from probos.routers.deps import get_runtime
```

SEARCH (matches once: `routers/journal.py:89-90` with S2b present, `:83-84` on main; S2b's route follows these lines and is not part of the block, so the two new routes land between S2a's and S2b's):
```python
    counts = await journal.get_crew_attention_counts(since, until) if journal else None
    return {"hours": hours, **crew_attention_report(counts, since=since, until=until)}
```
REPLACE:
```python
    counts = await journal.get_crew_attention_counts(since, until) if journal else None
    return {"hours": hours, **crew_attention_report(counts, since=since, until=until)}


@router.get("/crew-attention/replay")
async def journal_crew_attention_replay(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    source: Literal["shadow", "cycles"] = Query("shadow"),
    cost: Literal["estimated", "measured"] = Query("estimated"),
    params: str = Query("{}", max_length=2000),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1393 S3b (#1973): the attention policy replayed over the last ``hours`` at a parameter set, and what it
    would have blocked, by thread.

    ``source`` is ``shadow`` (the rows AD-1393 S3a's shadow recorded; the report compares its decisions with theirs) or
    ``cycles`` (the ``cycle_causes`` rows AD-1393 S1a records). ``cost`` is ``estimated`` or, with ``cycles``, ``measured``.
    ``params`` is a JSON object of ``ShadowParams`` overrides. The replay reads the newest ``MAX_REPLAY_ROWS`` rows
    before the window's end, of any age the journal keeps (``truncated`` says the read was cut, so older rows were not
    seen), and runs the ledger from the first (``replay_start``), starting it empty again at each boot the vessel clock
    recorded (the end of each stasis, BF-1018; ``restarts``, ``first_restart``), as the online shadow's ledger does.
    From the first restart on, or from ``replay_start`` when that row is its run's first, the shadow's decisions are
    repeated at its parameters while every boot is recorded, every boot is later than every row of the run before it
    (a row at a boot's time is replayed on the new ledger), no row of a run is missing before its last and the wall
    clock never stepped back (rows are replayed in time order). 422 for a parameter set ``ShadowParams`` refuses or
    ``measured`` with ``shadow``; ``available`` is False without a started journal or when its read raises an
    Exception. Changes nothing.
    """
    if source == SOURCE_SHADOW and cost == COST_MEASURED:
        raise HTTPException(status_code=422, detail="cost=measured needs source=cycles")
    try:
        overrides = json.loads(params)
        if type(overrides) is not dict:
            raise ValueError("params must be a JSON object")
        chosen = ShadowParams().with_overrides(overrides)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    until = time.time()
    since = until - hours * 3600.0
    base = {"hours": hours, "window": {"since": since, "until": until}, "source": source, "cost": cost,
            "params": asdict(chosen)}
    journal = runtime.cognitive_journal
    rows = None
    if journal:
        read = journal.get_crew_attention_shadow_rows if source == SOURCE_SHADOW else journal.get_crew_attention_cycle_rows
        rows = await read(until, limit=MAX_REPLAY_ROWS)
    if rows is None:
        return {**base, "available": False}
    clock = runtime.vessel_clock
    boots = [interval.end_wall for interval in clock.intervals()] if clock else []
    report = replay_report(rows, chosen, source=source, measured=cost == COST_MEASURED, since=since,
                           limit=MAX_REPLAY_ROWS, boots=boots)
    return {**base, "available": True, **report}


@router.get("/crew-attention/activities")
async def journal_crew_attention_activities(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1393 S3b (#1973): self-initiated multi-turn activities of the last ``hours``, crew-wide (games and
    conversations, v1). ``available`` is False without a started journal or when its read raises an Exception."""
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    counts = await journal.get_multi_turn_activity_counts(since, until, limit=MAX_ACTIVITY_ROWS) if journal else None
    base = {"hours": hours, "window": {"since": since, "until": until}}
    if counts is None:
        return {**base, "available": False}
    return {**base, "available": True, **activity_report(counts)}
```

`json.loads` raises `json.JSONDecodeError`, a subclass of ValueError; `ShadowParams` raises ValueError (S3a). `str` input over 2,000 characters is a 422 from FastAPI. `runtime.vessel_clock` is set at boot (`runtime.py:3082`) and None after shutdown (`startup/shutdown.py:2192`); `VesselClock.intervals()` returns every recorded stasis, oldest first (`substrate/vessel_clock.py:146-148`).

### Section 4: new `tests/test_ad1393_s3b_attention_replay_report.py`

The file registers no shared pytest state; the journal ends with its own `stop()`. The substrings the public-text scan rejects stay out of the file.

```python
"""AD-1393 S3b (#1973): the replay of the attention policy, the would-block report and multi-turn activities v1.

R tests use the pure functions; J tests a real ``CognitiveJournal`` on ``tmp_path``; H and E tests the routes through
httpx's ASGI transport in the test's own loop. E1 and E2 replay what AD-1393 S3a's own shadow recorded. No LLM runs,
nothing sleeps, no live data is read, and no test reads the clock: a route test that needs rows inside the window pins
the router's clock at ``NOW`` (and E1 and E2 the shadow's). J5 counts SQLite's VM instructions, not time.
"""

from __future__ import annotations

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.cognitive.crew_attention_policy import Decision, ShadowParams, WouldBe, shadow_row
from probos.cognitive.crew_attention_replay import (
    activity_report,
    replay,
    replay_report,
    would_be_from_cycle,
    would_block_report,
)
from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
from probos.cognitive.cycle_cause import CycleCause
from probos.cognitive.journal import CognitiveJournal
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.substrate.vessel_clock import VesselClock
from probos.types import IntentMessage

REPLAY = "/api/journal/crew-attention/replay"
ACTIVITIES = "/api/journal/crew-attention/activities"
P = ShadowParams()
NOW = 1_800_000_000.0


def _pin_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(journal_router, "time", SimpleNamespace(time=lambda: NOW))


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@asynccontextmanager
async def _client(journal: Any, clock: VesselClock | None = None) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(
        cognitive_journal=journal, ward_room=None, vessel_clock=clock,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


def _wb(at: float, cause: str = "reaction", *, agent: str = "a1", thread: str = "", author: str = "",
        sub_kind: str = "", cost: int | None = None) -> WouldBe:
    return WouldBe(at=at, agent_id=agent, cause=cause, sub_kind=sub_kind, thread_id=thread,
                   trigger_author_id=author, cost_tokens=cost)


def _cycle_row(cycle_id: str, at: float, *, agent: str = "a1", cause: str = "reaction", thread: str = "",
               tokens: int = 0, sub_kind: str = "") -> dict[str, Any]:
    return {"cycle_id": cycle_id, "agent_id": agent, "cause": cause, "sub_kind": sub_kind, "intent_id": "",
            "trigger_thread_id": thread, "trigger_post_id": "", "trigger_author_id": "", "duty_id": "",
            "started_at": at, "tokens": tokens}


async def _cause(journal: CognitiveJournal, cycle_id: str, *, agent: str, cause: str, at: float,
                 sub_kind: str = "", thread: str = "") -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id=agent, agent_type="crew",
        cause=CycleCause(cause=cause, sub_kind=sub_kind, trigger_thread_id=thread),
        started_at=at, ended_at=at + 1.0, outcome="answered",
    )


async def _post(journal: CognitiveJournal, post_id: str, *, kind: str, thread: str, author: str, cycle_id: str,
                at: float) -> None:
    await journal.record_cycle_post(SimpleNamespace(
        post_id=post_id, kind=kind, cycle_id=cycle_id, thread_id=thread, parent_id="", author_id=author, created_at=at,
    ))


def _notice(agent: str, *, author: str, captain: bool = False, thread: str = "t1") -> IntentMessage:
    return IntentMessage(intent="ward_room_notification", target_agent_id=agent, params={
        "thread_id": thread, "author_id": author, "is_captain": captain, "was_mentioned": False,
        "is_dm_channel": False, "trigger_post_id": "p",
    })


class _RaisingDb:
    async def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: crew_attention_shadow")


# -- R: the pure replay and reports ------------------------------------------------------------------------------


def test_replay_warms_on_rows_before_the_window_and_reports_only_those_in_it() -> None:
    warm = [_wb(float(n), thread=f"w{n}") for n in range(5)]
    late = _wb(10.0, thread="late")
    warmed = replay([*warm, late], P, since=10.0)
    cold = replay([late], P, since=10.0)
    assert [(wb.thread_id, d.reason) for wb, d in warmed] == [("late", "reaction_bucket")]
    assert [d.reason for _, d in cold] == ["reaction"]


def test_the_would_block_report_ranks_threads_by_blocks_and_links_each() -> None:
    pairs = [
        (_wb(1.0, thread="b", agent="x"), Decision("defer", "once_per_thread")),
        (_wb(2.0, thread="b", agent="y"), Decision("digest", "reaction_to_reaction")),
        (_wb(3.0, thread="b", agent="y"), Decision("admit", "reaction")),
        (_wb(4.0, thread="a", agent="x"), Decision("drop", "loop_signature")),
        (_wb(5.0, thread="a", agent="x"), Decision("drop", "loop_signature")),
        (_wb(6.0, thread="c"), Decision("admit", "reaction")),
        (_wb(7.0), Decision("defer", "reaction_bucket")),
    ] + [(_wb(8.0, thread=f"z{n:02d}"), Decision("defer", "reaction_bucket")) for n in range(25)]
    report = would_block_report(pairs)
    assert report["evaluated"] == 32 and report["decisions"] == {"admit": 2, "defer": 27, "digest": 1, "drop": 2}
    assert [t["thread_id"] for t in report["threads"][:3]] == ["a", "b", "z00"]
    first, second = report["threads"][0], report["threads"][1]
    assert (first["blocked"], first["agents"], first["reasons"]) == (2, 1, {"loop_signature": 2})
    assert (second["evaluated"], second["blocked"], second["agents"]) == (3, 2, 2)
    assert first["thread_url"] == "/api/wardroom/threads/a"
    assert len(report["threads"]) == 20 and report["threads_blocked"] == 27 and report["agreement"] is None


def test_agreement_counts_the_recorded_decisions_the_replay_repeats() -> None:
    pairs = [(_wb(1.0), Decision("admit", "reaction")), (_wb(2.0), Decision("defer", "reaction_bucket"))]
    assert would_block_report(pairs, recorded=["admit", "admit"])["agreement"] == {"compared": 2, "same": 1, "share": 0.5}
    assert would_block_report([], recorded=[])["agreement"] == {"compared": 0, "same": 0, "share": None}


def test_a_measured_cost_can_defer_a_reaction_the_estimate_admits() -> None:
    rows = [_cycle_row("c1", 1.0, thread="t1", tokens=300_000), _cycle_row("c2", 2.0, thread="t2", tokens=10)]
    estimated = replay([would_be_from_cycle(r, measured=False) for r in rows], P, since=0.0)
    measured = replay([would_be_from_cycle(r, measured=True) for r in rows], P, since=0.0)
    assert [d.reason for _, d in estimated] == ["reaction", "reaction"]
    assert [d.reason for _, d in measured] == ["reaction_bucket", "reaction"]
    assert measured[1][1].cost_tokens == 10


def test_the_replay_report_compares_shadow_rows_and_not_cycle_rows() -> None:
    rows = [shadow_row(_wb(at, thread="t"), Decision(word, "x"), seam="ward_room", params_version="provisional-1")
            for at, word in ((5.0, "admit"), (15.0, "admit"), (16.0, "admit"))]
    shadow = replay_report(rows, P, source="shadow", measured=False, since=10.0)
    cycles = replay_report([_cycle_row("c", 15.0, thread="t")], P, source="cycles", measured=False, since=10.0)
    assert (shadow["rows_read"], shadow["evaluated"], shadow["truncated"], shadow["replay_start"]) == (3, 2, False, 5.0)
    assert replay_report(rows, P, source="shadow", measured=False, since=10.0, limit=3)["truncated"] is True
    assert replay_report([], P, source="cycles", measured=False, since=10.0)["replay_start"] is None
    # Boots at 10.0 and 12.0 fall between the rows at 5.0 and 15.0: one new ledger at 15.0, so 16.0 is a second reply
    # within 600 s again. The boots at 1.0 and 99.0 are outside the rows and are not counted.
    booted = replay_report(rows, P, source="shadow", measured=False, since=10.0, boots=(99.0, 12.0, 10.0, 1.0))
    assert (booted["restarts"], booted["first_restart"]) == (2, 10.0)
    assert booted["reasons"] == {"once_per_thread": 1, "reaction": 1}
    # The warm-up row at 5.0 is admitted, so 15.0 and 16.0 are second replies in t within 600 s: both deferred,
    # against the two admits the rows recorded.
    assert shadow["agreement"] == {"compared": 2, "same": 0, "share": 0.0}
    assert shadow["reasons"] == {"once_per_thread": 2}
    assert cycles["agreement"] is None and cycles["evaluated"] == 1


def test_the_activity_report_counts_games_and_conversations_and_names_no_agent() -> None:
    report = activity_report({
        "games": [{"thread_id": "g1", "moves": 3, "players": 2}, {"thread_id": "g2", "moves": 1, "players": 1}],
        "conversations": [
            {"thread_id": "T1", "created_at": 1.0, "replies": 1, "dm_replies": 0, "returns": 1},
            {"thread_id": "T2", "created_at": 2.0, "replies": 1, "dm_replies": 1, "returns": 0},
            {"thread_id": "T4", "created_at": 3.0, "replies": 0, "dm_replies": 0, "returns": 0},
            {"thread_id": "T5", "created_at": 4.0, "replies": 2, "dm_replies": 2, "returns": 1},
        ],
    })
    assert report["games"] == {"threads": 2, "moves": 4, "with_two_or_more_players": 1, "completion": None}
    assert report["conversations"] == {"opened_in_free_time": 4, "answered": 3, "conversations": 2,
                                       "kinds": {"dm": 1, "thread": 1}}
    assert report["capped"] is False and "agent_id" not in repr(report)


# -- J: the journal's reads --------------------------------------------------------------------------------------


async def test_the_shadow_rows_read_is_windowed_ordered_and_limited(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        rows = [shadow_row(_wb(at, agent=agent), Decision("admit", "reaction"), seam="ward_room", params_version="p")
                for at, agent in ((20.0, "late"), (10.0, "first"), (10.0, "second"), (5.0, "early"), (30.0, "out"))]
        await journal.record_crew_attention_shadow(rows)
        read = await journal.get_crew_attention_shadow_rows(30.0, limit=10)
        limited = await journal.get_crew_attention_shadow_rows(30.0, limit=2)
    assert [r["agent_id"] for r in read] == ["early", "first", "second", "late"]
    # The limit keeps the newest rows, so a cut drops the oldest and never the end of the window.
    assert [r["agent_id"] for r in limited] == ["second", "late"]
    assert set(read[0]) == set(rows[0])


async def test_the_cycle_rows_read_sums_each_cycles_uncached_tokens(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cause(journal, "c2", agent="a2", cause="duty", at=20.0)
        await _cause(journal, "c1", agent="a1", cause="reaction", at=10.0, thread="t1")
        await _cause(journal, "c0", agent="a1", cause="free", at=5.0)
        await _cause(journal, "c3", agent="a1", cause="duty", at=30.0)  # at the end: not read
        for entry, cycle, tokens, cached in (("e1", "c1", 100, False), ("e2", "c1", 50, False), ("e3", "c1", 999, True),
                                             ("e4", "c0", 7, False)):
            await journal.record(entry_id=entry, timestamp=11.0, agent_id="a1", total_tokens=tokens, cached=cached,
                                 correlation_id=cycle)
        read = await journal.get_crew_attention_cycle_rows(30.0, limit=10)
        limited = await journal.get_crew_attention_cycle_rows(30.0, limit=2)
    assert [(r["cycle_id"], r["tokens"], r["trigger_thread_id"]) for r in read] == [
        ("c0", 7, ""), ("c1", 150, "t1"), ("c2", 0, ""),
    ]
    assert [r["cycle_id"] for r in limited] == ["c1", "c2"]


async def test_the_activity_read_groups_game_moves_and_finds_conversations_opened_in_free_time(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        for cycle, agent, at, thread in (("m1", "a1", 10.0, "g1"), ("m2", "a2", 11.0, "g1"), ("m3", "a1", 12.0, "g1"),
                                         ("m4", "a1", 13.0, "g2"), ("m0", "a1", 1.0, "g0")):
            await _cause(journal, cycle, agent=agent, cause="free", sub_kind="game", at=at, thread=thread)
        await _cause(journal, "x9", agent="a1", cause="free", sub_kind="x", at=14.0, thread="g9")  # not a game move
        # T1: opened in a1's free cycle; a2 replies in its own reaction cycle; a1 returns.
        await _cause(journal, "cf1", agent="a1", cause="free", at=20.0)
        await _post(journal, "T1", kind="thread", thread="T1", author="a1", cycle_id="cf1", at=20.0)
        await _cause(journal, "r1", agent="a2", cause="reaction", at=21.0)
        await _post(journal, "p1", kind="post", thread="T1", author="a2", cycle_id="r1", at=22.0)
        # A post by a8 that carries a2's cycle (S1b D2): not a reply by its author's own cycle.
        await _post(journal, "p1b", kind="post", thread="T1", author="a8", cycle_id="r1", at=22.5)
        await _cause(journal, "r2", agent="a1", cause="reaction", at=23.0)
        await _post(journal, "p2", kind="post", thread="T1", author="a1", cycle_id="r2", at=24.0)
        # T2: opened in a3's free cycle; a4 replies from a crew DM cycle; no return.
        await _cause(journal, "cf3", agent="a3", cause="free", at=30.0)
        await _post(journal, "T2", kind="thread", thread="T2", author="a3", cycle_id="cf3", at=30.0)
        await _cause(journal, "d4", agent="a4", cause="priority", sub_kind="crew_dm", at=31.0)
        await _post(journal, "p3", kind="post", thread="T2", author="a4", cycle_id="d4", at=32.0)
        # T3: opened in a duty cycle (not counted). T4: free, but the only reply is the Captain's (no cycle of its own).
        await _cause(journal, "cd5", agent="a5", cause="duty", at=40.0)
        await _post(journal, "T3", kind="thread", thread="T3", author="a5", cycle_id="cd5", at=40.0)
        await _cause(journal, "cf6", agent="a6", cause="free", at=50.0)
        await _post(journal, "T4", kind="thread", thread="T4", author="a6", cycle_id="cf6", at=50.0)
        await _post(journal, "p4", kind="post", thread="T4", author="captain", cycle_id="hxi-1", at=51.0)
        # T6: an opening post by a7 that carries a1's free cycle: not opened by its author's own cycle.
        await _post(journal, "T6", kind="thread", thread="T6", author="a7", cycle_id="cf1", at=55.0)
        counts = await journal.get_multi_turn_activity_counts(10.0, 100.0, limit=10)
    assert counts["games"] == [{"thread_id": "g1", "moves": 3, "players": 2}, {"thread_id": "g2", "moves": 1, "players": 1}]
    assert [(c["thread_id"], c["replies"], c["dm_replies"], c["returns"]) for c in counts["conversations"]] == [
        ("T1", 1, 0, 1), ("T2", 1, 1, 0), ("T4", 0, 0, 0),
    ]


async def test_the_activity_read_finds_each_conversations_first_reply_once(tmp_path: Path) -> None:
    # One conversation: 200 crew replies and 200 returns, alternating. SQLite's VM instructions are counted with a
    # progress handler called every 1,000 of them (no clock): finding the opening's first reply once keeps the read
    # linear in the thread's posts; finding it again for each candidate return (the shape before Revision 3) does not.
    async with _journal(tmp_path) as journal:
        await _cause(journal, "cf", agent="a1", cause="free", at=10.0)
        await _cause(journal, "rx", agent="a2", cause="reaction", at=10.0)
        await _post(journal, "T", kind="thread", thread="T", author="a1", cycle_id="cf", at=10.0)
        for n in range(200):
            await _post(journal, f"r{n}", kind="post", thread="T", author="a2", cycle_id="rx", at=11.0 + 2 * n)
            await _post(journal, f"b{n}", kind="post", thread="T", author="a1", cycle_id=f"x{n}", at=12.0 + 2 * n)
        ticks: list[int] = []

        def tick() -> int:
            ticks.append(1)
            return 0

        db = journal._db  # the owning class's own test: count the VM instructions of its statements
        await db.set_progress_handler(tick, 1000)
        counts = await journal.get_multi_turn_activity_counts(0.0, 100.0, limit=10)
        await db.set_progress_handler(None, 0)
    assert [(c["replies"], c["dm_replies"], c["returns"]) for c in counts["conversations"]] == [(200, 0, 200)]
    assert len(ticks) < 200, len(ticks)


@pytest.mark.parametrize("state", ["unstarted", "raising"])
async def test_the_reads_unstarted_or_raising_give_none(state: str) -> None:
    journal = CognitiveJournal(db_path=None)
    if state == "raising":
        journal._db = _RaisingDb()  # the owning class's own test: a SELECT that raises
    assert await journal.get_crew_attention_shadow_rows(1.0, limit=1) is None
    assert await journal.get_crew_attention_cycle_rows(1.0, limit=1) is None
    assert await journal.get_multi_turn_activity_counts(0.0, 1.0, limit=1) is None


# -- H: the routes -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("query", [
    {"params": "x"}, {"params": "[1]"}, {"params": '{"nope": 1}'}, {"params": '{"free_floor": 2}'},
    {"source": "shadow", "cost": "measured"}, {"source": "other"},
    # Revision 2: JSON reads NaN and Infinity as floats; S3a's Revision 3 refuses them and an int above its bound.
    {"params": '{"free_floor": NaN}'}, {"params": '{"spend_window_seconds": Infinity}'},
    {"params": '{"reaction_burst_tokens": 1000000000001}'},
])
async def test_the_replay_route_refuses_a_bad_parameter_set_source_or_cost(tmp_path: Path, query: dict[str, str]) -> None:
    async with _journal(tmp_path) as journal, _client(journal) as client:
        response = await client.get(REPLAY, params=query)
    assert response.status_code == 422


async def test_the_replay_route_over_cycles_changes_its_decisions_with_an_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pin_clock(monkeypatch)
    async with _journal(tmp_path) as journal:
        # One cycle 25 hours before the hour's window (read, since the replay starts at the oldest row it reads, and not
        # reported), then three in it.
        await _cause(journal, "w", agent="a1", cause="reaction", at=NOW - 3600.0 - 90_000.0, thread="tw")
        for n in range(3):
            await _cause(journal, f"c{n}", agent="a1", cause="reaction", at=NOW - 300.0 + n, thread=f"t{n}")
        async with _client(journal) as client:
            default = (await client.get(REPLAY, params={"hours": 1, "source": "cycles"})).json()
            tight = (await client.get(REPLAY, params={
                "hours": 1, "source": "cycles",
                "params": '{"reaction_burst_tokens": 52000, "reaction_tokens_per_hour": 0}',
            })).json()
    assert default["available"] is True and (default["rows_read"], default["evaluated"]) == (4, 3)
    assert (default["replay_start"], default["truncated"]) == (NOW - 3600.0 - 90_000.0, False)
    assert default["decisions"]["admit"] == 3 and default["params"]["free_floor"] == 0.2
    # The warm-up cycle empties the one-reaction burst, which never refills, so all three in the window are deferred.
    assert tight["decisions"] == {"admit": 0, "defer": 3, "digest": 0, "drop": 0}
    assert tight["reasons"] == {"reaction_bucket": 3} and tight["params"]["reaction_burst_tokens"] == 52000
    assert [t["thread_id"] for t in tight["threads"]] == ["t0", "t1", "t2"]


@pytest.mark.parametrize("route", [REPLAY, ACTIVITIES])
async def test_without_a_journal_both_routes_report_unavailable(route: str) -> None:
    async with _client(None) as client:
        body = (await client.get(route)).json()
    assert body["available"] is False and body["hours"] == 24
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(24 * 3600.0)


@pytest.mark.parametrize("route", [REPLAY, ACTIVITIES])
async def test_hours_outside_one_to_168_are_refused_on_both_routes(route: str) -> None:
    async with _client(None) as client:
        assert (await client.get(route, params={"hours": 169})).status_code == 422
        assert (await client.get(route, params={"hours": 0})).status_code == 422


async def test_the_activities_route_reports_the_window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _pin_clock(monkeypatch)
    async with _journal(tmp_path) as journal:
        await _cause(journal, "m1", agent="a1", cause="free", sub_kind="game", at=NOW - 60.0, thread="g1")
        await _cause(journal, "m2", agent="a2", cause="free", sub_kind="game", at=NOW - 7200.0, thread="g0")
        async with _client(journal) as client:
            body = (await client.get(ACTIVITIES, params={"hours": 1})).json()
    assert body["available"] is True and body["games"]["threads"] == 1 and body["games"]["completion"] is None


# -- E: across S3a's shadow, its writer and this slice's route ----------------------------------------------------


async def test_a_replay_of_what_the_online_shadow_recorded_repeats_every_decision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pin_clock(monkeypatch)
    async with _journal(tmp_path) as journal:
        shadow = CrewAttentionShadow(journal=journal, clock=lambda: NOW - 60.0)
        shadow.observe(_notice("a2", author="a0"), seam="ward_room")      # admit: reaction
        shadow.observe(_notice("a1", author="a2"), seam="ward_room")      # digest: a reaction to a2's reaction
        shadow.observe(_notice("a2", author="a0"), seam="ward_room")      # defer: a2's second reply in t1
        shadow.observe(_notice("a3", author="captain", captain=True), seam="ward_room")  # admit: bypass
        assert await shadow.flush() == 4
        async with _client(journal) as client:
            body = (await client.get(REPLAY, params={"hours": 1, "source": "shadow"})).json()
    assert body["available"] is True and body["rows_read"] == 4
    assert body["agreement"] == {"compared": 4, "same": 4, "share": 1.0}
    assert body["decisions"] == {"admit": 2, "defer": 1, "digest": 1, "drop": 0}
    assert body["threads"][0]["thread_id"] == "t1" and body["threads"][0]["blocked"] == 2


@pytest.mark.parametrize("history", ["complete", "boot_unrecorded", "cut"])
async def test_a_saturated_history_longer_than_a_day_is_repeated_from_each_recorded_boot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, history: str,
) -> None:
    # 294 reactions of a1, 590 s apart over 48 hours, each in a new thread: 52,000 tokens each against a refill of
    # 174,000 an hour, so a1's bucket never refills to its burst, and a ledger that starts anywhere but where the
    # shadow's started never meets the shadow's decisions again. The vessel stops after the 150th (its last heartbeat
    # 30 s before that row: an unclean stop) and boots 100 s before the 151st, with a new shadow and an empty ledger.
    _pin_clock(monkeypatch)
    if history == "cut":
        monkeypatch.setattr(journal_router, "MAX_REPLAY_ROWS", 200)
    at = [NOW - 60.0 - 590.0 * (293 - n) for n in range(294)]
    boot = at[150] - 100.0
    clock = VesselClock(wall_fn=lambda: boot)
    await clock.start(previous_shutdown_wall=at[149] - 30.0)
    times = iter(at)
    async with _journal(tmp_path) as journal:
        for first, last in ((0, 150), (150, 294)):
            shadow = CrewAttentionShadow(journal=journal, clock=times.__next__)
            for n in range(first, last):
                shadow.observe(_notice("a1", author="a0", thread=f"t{n}"), seam="ward_room")
            assert await shadow.flush() == last - first
        async with _client(journal, None if history == "boot_unrecorded" else clock) as client:
            body = (await client.get(REPLAY, params={"hours": 24, "source": "shadow"})).json()
    assert body["evaluated"] == 147
    if history == "complete":
        # Both runs are read from their first rows and the boot is recorded: every decision is repeated.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (294, False, at[0])
        assert (body["restarts"], body["first_restart"]) == (1, boot)
        assert body["agreement"] == {"compared": 147, "same": 147, "share": 1.0}
        assert body["reasons"] == {"reaction": 84, "reaction_bucket": 63}
    elif history == "boot_unrecorded":
        # No vessel clock: the replay carries the first run's ledger into the second, and they part.
        assert (body["rows_read"], body["truncated"], body["restarts"], body["first_restart"]) == (294, False, 0, None)
        assert body["agreement"] == {"compared": 147, "same": 73, "share": 0.4966}
    else:
        # The newest 200 rows: the first run is read from its 95th row, so its three rows in the window may part;
        # from the boot on every decision is repeated.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (200, True, at[94])
        assert (body["restarts"], body["first_restart"]) == (1, boot)
        assert body["agreement"] == {"compared": 147, "same": 144, "share": 0.9796}
```

Notes for the Builder on this file:
- R1: five reactions at 52,000 empty the 260,000 burst; ten seconds refill about 480 tokens, so the late one is short (`reaction_bucket`); on a cold ledger it is admitted.
- R5: the row at 5.0 is before `since` and is admitted; 15.0 and 16.0 fall within 600 s of it, so both are `once_per_thread`, against the `admit` each row recorded. With boots at 10.0 and 12.0 (both between 5.0 and 15.0), one new ledger starts at 15.0, which is admitted, and 16.0 is `once_per_thread`; boots at 1.0 and 99.0 lie outside the rows and are not counted. The boots are passed unsorted on purpose.
- J1, J2: the reads return the newest rows before `until`, oldest first; `limit=2` keeps the newest two.
- J3 holds three rows that the right query leaves out: `x9` (a free cycle that is not a game move), `p1b` (a post that carries another agent's cycle) and `T6` (an opening post that carries another agent's free cycle).
- J5: 18 ticks on the oracle (SQLite 3.50.4); Revision 2's correlated form fails it. `journal._db` is the aiosqlite connection; `set_progress_handler` is aiosqlite's.
- H2: the cycle `w` 25 hours before the hour's window is read (`rows_read` 4, `replay_start` its time) and not reported (`evaluated` 3). With the default parameters it and the three later cycles are all admitted; with a 52,000 burst and no refill it empties the bucket, so the three in the window are `reaction_bucket`. A read bounded at the old 24-hour warm-up (M24) would admit the first of the three.
- H2, H5, E1 and E2 pin the router's clock with `monkeypatch.setattr(journal_router, "time", ...)`, the router module's own `time` name (the route calls `time.time()`); E1 passes `clock=` to S3a's shadow, so its four rows sit at `NOW - 60` inside the hour; E2 passes each of its two shadows the next times of one list and builds an unpersisted `VesselClock` whose `wall_fn` returns the boot (no database, no heartbeat task).
- E2[`cut`] patches the router's `MAX_REPLAY_ROWS` (the route passes it both to the read and to `replay_report`), so `truncated` is true at 200 rows.

### Section 5: trackers

`PROGRESS.md`, after the AD-1393 S3a entry:

```markdown
**AD-1393 S3b (2026-12-NN), #1973 -- the attention policy can be replayed over the shadow rows or over every recorded cycle at any parameter set, with a would-block report by thread; self-initiated multi-turn activities v1 are counted crew-wide.**
- **The change.** `GET /api/journal/crew-attention/replay?hours=N&source=shadow|cycles&cost=estimated|measured&params={json}`: S3a's policy and ledger run over the newest 50,000 rows before the window's end, of any age the journal keeps, with the ledger starting empty again at each boot the vessel clock recorded, as the online shadow's does; the report gives where the replay started, whether the read was cut and how many boots it crossed. Totals by decision and reason; the 20 threads with the most decisions that are not `admit`, each with its `/api/wardroom/threads/{id}` path; for shadow rows, the share of recorded decisions the replay repeats; at the shadow's parameters the route's description and the contract's D4 list when that share is exact, and with other `params` it counts the decisions the new parameters would keep. `source=cycles` replays `cycle_causes` (recorded since 2026-12-09), so it reads without the S3a setting on; `cost=measured` charges each cycle's uncached tokens. A `params` that S3a's `ShadowParams` refuses (a NaN, an infinity or a value above 10^12 among them) is a 422. `GET /api/journal/crew-attention/activities?hours=N`: game threads (moves, threads with two or more players) and conversations opened in free time (answered; with a reply and a return; DM or thread), each opening's first reply found once. New `cognitive/crew_attention_replay.py`; three SELECT reads on the journal.
- **Not in this change.** Game completion and game type (`GAME_COMPLETED` is not persisted and carries no thread id); notebook-topic returns; a workspace or habituation policy; enforcement. No write; no setting; no UI. Guard `tests/test_ad1393_s3b_attention_replay_report.py` (18 tests, 31 cases). Contract `prompts/ad-1393-s3b-attention-replay-report.md`.
```

`DECISIONS.md`, after the AD-1393 S3a block:

```markdown
### AD-1393 S3b -- replay, would-block report and multi-turn activities v1 (2026-12-NN, #1973)

- *Scope.* New `cognitive/crew_attention_replay.py`; `cognitive/journal.py` (three reads); `routers/journal.py` (`/crew-attention/replay`, `/crew-attention/activities`). Contract `prompts/ad-1393-s3b-attention-replay-report.md`.
- *Replay.* One policy, two sources: S3a's shadow rows (with agreement against their recorded decisions) or `cycle_causes` rows (recorded since S1a). The replay reads the newest 50,000 rows before the window's end, of any age, and starts its ledger empty at the first row and again at each boot the vessel clock recorded (BF-1018), as the online shadow's ledger starts empty at each boot; a warm-up of set length was rejected because a bucket that never refills to its burst never forgets where it started. Measured cost needs the cycles source and charges a cost known only after the cycle ran. The parameters are validated by S3a's `ShadowParams` alone: a set it refuses (a NaN, an infinity, a value above 10^12) is a 422, and an accepted set is replayed and echoed as parsed. Rejected: a stored replay result, a POST body for the parameters, recording `GAME_COMPLETED` in this slice, a ledger checkpoint or boot column in S3a's table.
- *Activities v1.* Crew-wide counts only, no agent named. A conversation is a thread opened by its author's own free cycle with a reply by another author's own cycle and a later post by the opener; DM when a reply came from a crew-DM cycle. Games are threads named by `free/game` cycles; the Captain's games are counted too. Each opening's first reply is found once, so the read's work grows with a thread's posts, not their square.
```

The Builder writes the merge date for `NN`. No `roadmap.md` row.

## 8. Mutation table

The campaign of record runs on the frozen candidate. Each mutant is one edit; each is killed by the test named.

| Id | Mutant | Killed by |
|---|---|---|
| M1 | shadow rows read: `ORDER BY at DESC, rowid DESC` to `ORDER BY at DESC, rowid` | J1, E1 |
| M2 | shadow rows read: `at < ?` to `<=` | J1 (`out` at 30.0) |
| M3 | cycle rows read: drops `AND j.cached = 0` | J2 |
| M4 | cycle rows read: `COALESCE(..., 0)` to `COALESCE(..., NULL)` (None for a cycle without rows) | J2 |
| M5 | games read: `sub_kind = 'game'` replaced by `sub_kind != ''` | J3 (`g9`) |
| M6 | games read: `COUNT(DISTINCT agent_id)` to `COUNT(agent_id)` | J3 (`g1` players) |
| M7 | conversations read: drops `AND c.agent_id = o.author_id` in the opening join | J3 (`T6`) |
| M8 | conversations read: `crew_reply` drops `AND rc.agent_id = r.author_id` | J3 (`p1b`: T1's replies become 2) |
| M9 | conversations read: the `c.cause = 'free'` filter dropped | J3 (`T3`) |
| M11 | `replay`: reports every pair (no `since` filter) | R1, R5, H2, E2 |
| M12 | `replay`: a new ledger per would-be | R1, R5, H2, E1, E2 |
| M13 | `would_block_report`: ranks by `evaluated` instead of `blocked` | R2 (`b` has 3 evaluated, `a` 2) |
| M14 | `would_block_report`: ties by id descending (`key=(blocked, thread_id), reverse=True`) | R2, H2 |
| M15 | `would_block_report`: no `[:MAX_THREADS]` | R2 |
| M17 | agreement compares `decision.reason` with the recorded word instead of `decision.decision` | R3, E1, E2 |
| M18 | `would_be_from_cycle`: `measured` ignored | R4 |
| M19 | `replay_report`: `recorded` over every row (no `since` filter) | R5, E2 |
| M20 | `activity_report`: a conversation needs only a reply | R6 |
| M21 | route: `measured` with `shadow` accepted | H1[`query4`] |
| M22 | route: a JSON list accepted as no overrides | H1[`query1`] |
| M23 | route: overrides not applied (`ShadowParams()` used) | H2, H1[`query2`, `query3`, `query6` to `query8`] |
| M24 | cycle rows read bounded at the old warm-up for one hour (`WHERE c.started_at < ?1 AND c.started_at >= ?1 - 90000.0`) | H2 (Revision 3: the cycle `w` 25 hours before the window) |
| M25 | activities route: `if journal else None` dropped | H3[`activities`] |
| M26 | shadow rows read: returned newest first (no `reversed`) | J1, E1, E2 |
| M27 | shadow rows read: `ORDER BY at, rowid` (keeps the oldest; the reversal stays) | J1, E1, E2 |
| M28 | cycle rows read: `ORDER BY c.started_at, c.cycle_id` (keeps the oldest) | J2, H2 |
| M29 | cycle rows read: returned newest first (no `reversed`) | J2, H2 |
| M30 | cycle rows read: `c.started_at < ?` to `<=` | J2 (`c3` at 30.0) |
| M31 | `replay_report`: `truncated` against `MAX_REPLAY_ROWS` instead of `limit` | R5, E2[`cut`] |
| M32 | `replay_report`: `replay_start` is the last would-be's time | R5, H2, E2 |
| M33 | route: `limit=MAX_REPLAY_ROWS` not passed to `replay_report` | E2[`cut`] |
| M34 | shadow rows read bounded at the old warm-up for 24 hours (`WHERE at < ?1 AND at >= ?1 - 172800.0`) | E2[`complete`], E2[`boot_unrecorded`] |
| M35 | conversations read: `returns` compares with the correlated `MIN(...)` again instead of `opened.first_reply` | J5 |
| M37 | conversations read: `first_reply` takes `MAX` instead of `MIN` | J5 (returns 1, not 200) |
| M38 | `replay`: no new ledger at a boot (`ledger = AttentionLedger(params)` inside the loop replaced by `pass`) | R5, E2[`complete`], E2[`cut`] |
| M39 | `replay`: `while` to `if` (one boot passed per would-be) | R5 (two boots between 5.0 and 15.0) |
| M40 | `replay`: boots not sorted (`list(boots)`) | R5 (passed unsorted) |
| M41 | `replay_report`: `restarts` counts every boot (`inside = sorted(boots)`) | R5 |
| M42 | `replay_report`: `first_restart` is the latest boot inside | R5 |
| M43 | route: boots from `start_wall` instead of `end_wall` | E2[`complete`], E2[`cut`] (the stasis starts 30 s before the first run's last row) |
| M44 | route: `boots=boots` not passed to `replay_report` | E2[`complete`], E2[`cut`] |
| M45 | `replay_report`: `boots` not passed to `replay` | R5, E2[`complete`], E2[`cut`] |

Not counted: M36 (the outer `ORDER BY created_at` dropped from the conversations read; no `MATERIALIZED` hint either way): run, survives: SQLite 3.50.4 keeps the CTE apart without it, and J5 would fail on a SQLite that merged it; `returns` with `>=` instead of `>` (J3 and J5 have no opener post at a first reply's exact time; survives in Revision 1's run, not rerun); agents counted over admitted would-bes too (R2's thread `b` gives 2 either way; not run). Counted: M1 to M9, M11 to M15, M17 to M35, M37 to M45: 42 mutants (there is no M10 or M16).

Revision 1, run on the oracle tree (`G:\tmp\b1973-oracle3b`), each mutant alone and then restored: the 23 rows of that revision were killed (see Revision 1 note). Revision 2: no row changes.

Revision 3, run on `G:\tmp\b1973-oracle3b3` by `G:\tmp\arch-probe-s3b3\test_probe_mutants.py` (each row applied within its function, the file run serially, the file restored; sha256 of the four files equal before and after: journal.py `42847565ea3e...`, replay module `a92b2fb9dc7b...`, routers/journal.py `d60da037be44...`, test file `69236df35387...` at the run; afterwards only the route's docstring changed, and the file was rerun green, 31 passed): the tests each one failed are those listed in the table (killers seen: M1 J1, E1; M2 J1; M3 J2; M4 J2; M5 to M9 J3; M11 R1, R5, H2, E2 x3; M12 R1, R5, H2, E1, E2 x3; M13 R2; M14 R2, H2; M15 R2; M17 R3, E1, E2 x3; M18 R4; M19 R5, E2 x3; M20 R6; M21 H1[`query4`]; M22 H1[`query1`]; M23 H2, H1 x5; M24 H2; M25 H3[`activities`]; M26 J1, E1, E2 x3; M27 J1, E1, E2 x3; M28 J2, H2; M29 J2, H2; M30 J2; M31 R5, E2[`cut`]; M32 R5, H2, E2[`complete`], E2[`cut`]; M33 E2[`cut`]; M34 E2[`complete`], E2[`boot_unrecorded`]; M35 J5; M37 J5; M38 R5, E2[`complete`], E2[`cut`]; M39 R5; M40 R5; M41 R5; M42 R5; M43 E2[`complete`], E2[`cut`]; M44 E2[`complete`], E2[`cut`]; M45 R5, E2[`complete`], E2[`cut`]). Revision 2's whole `get_multi_turn_activity_counts` swapped in fails J5 only. This is not the campaign of record: the orchestrator reruns every row on the frozen candidate. Rows whose locators changed in Revision 3: M1, M2, M24, M33 (and M23's killers grew); every row is to be rerun, since all four files changed.

## 9. Phases, focused command and gate

1. **P0** HEAD holds S3a's commit of this batch; each SEARCH block matches exactly once (`routers/journal.py:89-90` matches once with S2b's route after it).
2. **P1** Section 1; run J1 to J5.
3. **P2** Section 2; run R1 to R6.
4. **P3** Section 3; run H1 to H5, E1 and E2.
5. **P4** Section 5 (trackers).
6. **P5** Focused command, then the mutation campaign on the frozen files (record the base tree and each file's sha256).

Focused command:
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1393_s3b_attention_replay_report.py tests/test_ad1393_s3a_shadow_attention_policy.py tests/test_ad1393_s2a_crew_attention_metrics.py tests/test_ad1393_s2b_crew_attention_conversation.py tests/test_ad1393_s1a_cycle_causes.py tests/test_ad1393_s1b_cycle_posts.py tests/test_cognitive_journal.py tests/test_ad1152_agentic_correlation.py tests/test_ad1270e1_config_facade.py tests/test_layer_boundaries.py tests/test_ad1270a_startup_receipts.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1343_agent_stop.py tests/test_ad1346_admission_effect_census.py tests/test_bf940_s3_route_serialisation.py tests/test_ad1270b_architecture_fitness.py -q -n 0
```

On the oracle tree (Revision 1) these ran green, in seven calls: 24 (this file); 192 (S3a, S2a, S2b, S1a, S1b, journal); 174 (the two config pins); 3 (layer boundaries); 73 (startup receipts, the stop seam inventory, `test_ad1343_seam_registry.py` and the effect census); 70 (route serialisation, agent stop); 63 (architecture fitness, about 97 s serial). `test_ad1343_seam_registry.py` was run as well and may be added to the command. Revision 2, on `G:\tmp\b1973-oracle3b2` in one serial call: 598 passed. Revision 3, on `G:\tmp\b1973-oracle3b3` in one serial call: 602 passed (in 142 s). S3a's section 9 config-pin and manifest-reader command (15 files) on the same tree: 2084 passed, 1 skipped; the nine preflight checks exit 0.

Broad gate, once for the batch, by the orchestrator (S2b's section 9).

Restart: needed for the new routes (the Captain's). `ui/`: none. Schema: none.

**Files other lanes edit often.** `cognitive/journal.py` (S2b and S3a of this batch edit other places; this slice's anchor, before `get_stats`, is touched by neither); `routers/journal.py` (S2b's route already follows S2a's; this slice inserts directly after S2a's route, so its two routes land between S2a's and S2b's; the order of the routes in the file does not matter); `PROGRESS.md`, `DECISIONS.md`.

## 10. Review properties (for the Diff Reviewer)

1. The three reads are SELECT statements only; the slice adds no write, table, setting or task.
2. The replay calls S3a's `AttentionPolicy.evaluate` and `AttentionLedger.record` and no other decision code; the pure module imports no clock and no I/O library.
3. (Revision 3) The route reads the newest `MAX_REPLAY_ROWS` rows before `until`, with no lower bound, and reports from `since`; it passes the same `MAX_REPLAY_ROWS` to `replay_report` as `limit`, and the `end_wall` of every interval of `runtime.vessel_clock.intervals()` (none without a clock) as `boots`; `measured` with `shadow` and a refused parameter set are 422s.
4. The activity report names no agent; the would-block report gives agent counts, not ids.
5. A conversation's replies count only posts made by their author's own cycle (`rc.agent_id = r.author_id`).
6. Each public sentence is no wider than the code it cites (the Captain's games are counted; completion is null; the replay repeats the shadow's decisions only under D4's conditions, which the route docstring states).
7. No text the build writes contains the substrings the public-text scan rejects.
8. No test reads the clock: H2, H5, E1 and E2 pin the router module's `time` with `monkeypatch` (undone at the test's end), E1 and E2 give the shadow its own `clock`, E2's `VesselClock` gets its own `wall_fn`, and J5 counts VM instructions.
9. (Revision 2) Every `params` the route accepts is replayed and echoed as parsed (`asdict(chosen)` of the `ShadowParams` built from it, finite numbers only); every other ends in a 422: a text that is not a JSON object, a name that is not a parameter, a value `ShadowParams` refuses (a non-number, a bool, a NaN, an infinity, a value outside 0 to 10^12, a float for an int parameter), or a text over 2,000 characters.
10. (Revision 3) `replay` starts a new empty ledger at the first would-be at or after each boot (sorted), passing every boot at or before that would-be; `replay_report`'s `restarts` and `first_restart` count only boots after the first row and at or before the last.
11. (Revision 3) The conversation read computes each opening's first crew reply once (the CTE) and counts `returns` against it; `replies`, `dm_replies` and `returns` mean what J3 pins; J5 bounds the read's VM instructions deterministically, and the candidate's correlated form fails it.

## 11. PR body (this slice's part of the batch PR; see S2b's section 11)

```markdown
S3b -- replay, would-block report, multi-turn activities v1 (read-only)
- `GET /api/journal/crew-attention/replay?hours=N&source=shadow|cycles&cost=estimated|measured&params={json}`: S3a's policy replayed at any parameter set over the newest 50,000 rows before the window's end, with the ledger starting empty again at each boot the vessel clock recorded, as the online shadow's does (the report says where the replay started, whether the read was cut and how many boots it crossed); totals by decision and reason; the 20 threads with the most would-block decisions, each with its `/api/wardroom/threads/{id}` path; for shadow rows, the share of recorded decisions the replay repeats. `source=cycles` replays `cycle_causes` rows (recorded since 2026-12-09), so it reads without the S3a setting on. A parameter set S3a refuses (a NaN, an infinity, a value above 10^12, an unknown name) is a 422; an accepted one is echoed as parsed.
- `GET /api/journal/crew-attention/activities?hours=N`: game threads and conversations opened in free time, crew-wide; no agent named. Game completion is not recorded yet. Each opening's first reply is found once, so a long thread costs linear work.
```

## 12. What This Does NOT Change

- S3a's policy, ledger, table, hooks, setting and files; the S1 writers; S2a's and S2b's routes. The `ShadowParams` validation this route relies on is S3a's, as tightened by S3a's Revision 3 (no NaN, no infinity, nothing above 10^12); this slice adds no validation of its own beyond "a JSON object".
- BF-1018's vessel clock: read through `intervals()`, not changed.
- Any dispatch, admission or trust decision: no code outside the two new routes calls the new functions (AV1).
- `ui/`, configuration, the event registry. A would-block view for the Captain is the HXI lane's: it would read `/crew-attention/replay` (section 5 shapes) and link each `thread_url` to the HXI's own thread view.

## 13. Acceptance Criteria

- [ ] Sections 1 to 3 applied as written; each SEARCH matched once.
- [ ] 18 functions, 31 cases pass in the new file; the focused command passes (built on S3a's commit).
- [ ] 42 of 42 counted mutants killed, campaign recorded with the base tree and file hashes.
- [ ] No test in the new file reads the clock or calls `asyncio.ensure_future` (Grep `time\.time|ensure_future` on it: none).
- [ ] Review properties 1 to 11 hold.
- [ ] Trackers updated (Section 5).
- [ ] Build-time checks: grep the built files, the PR text and the tracker text, case-insensitively, for the three substrings the public-text scan rejects; expected none.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. After the merge (the Captain's)

1. Deploy and restart.
2. Without the S3a setting: `curl -s "http://127.0.0.1:18900/api/journal/crew-attention/replay?hours=168&source=cycles"` gives the would-block report over the baseline already recorded; `&cost=measured` charges real tokens. A thread from the 2026-11-28 stasis investigation is older than the journal's 14-day retention (`config_models/emergence.py:381`) and so is not in the replay; the same pattern in a recent long discussion is the test case.
3. With the S3a setting on for a while: `...&source=shadow` and its `agreement.share`, with `restarts` and `first_restart`: the decisions from `first_restart` on are repeated under D4's conditions; a share below 1.0 after it points at an unrecorded boot, a boot not later than a row of the run before it, a missing row or a wall-clock step back.
4. `curl -s "http://127.0.0.1:18900/api/journal/crew-attention/activities?hours=168"`.
5. Time the longest replay: `curl -s -o NUL -w "%{time_total}" ".../replay?hours=168&source=cycles&cost=measured"` (the oracle measured 0.38 to 0.56 s at 50,000 rows, D5).

## 15. Verified Against Codebase (2026-12-17, `d4fdc705`)

```
grep -n "Journal decision points query failed\|async def get_stats" src/probos/cognitive/journal.py
  1202, 1205
grep -n "idx_journal_correlation_id\|cached           INTEGER\|total_tokens" src/probos/cognitive/journal.py   (schema)
  56; journal columns cached and total_tokens (S2a's tokens SQL reads j.cached = 0 and j.total_tokens, journal.py:1122-1127)
grep -n "trigger_thread_id  TEXT\|started_at         REAL NOT NULL\|cycle_id           TEXT PRIMARY KEY" src/probos/cognitive/journal.py
  196, 201, 189
grep -n "post_id     TEXT PRIMARY KEY\|kind        TEXT NOT NULL\|idx_cycle_posts_thread" src/probos/cognitive/journal.py
  216, 217, 227
grep -n "^import logging\|^import time\|^from typing import Any\|^from fastapi import APIRouter, Depends, Query\|^from probos.routers.deps import get_runtime\|counts = await journal.get_crew_attention_counts" src/probos/routers/journal.py
  5, 6, 7, 9, 12, 83
grep -n "^MAX_THREADS: Final = 20\|^MAX_WINDOW_HOURS: Final = 168" src/probos/cognitive/crew_attention_metrics.py
  35, 37
grep -n "\"/api/wardroom\"\|@router.get(\"/threads/{thread_id}\")" src/probos/routers/wardroom.py
  21 (the router's path, "/api/wardroom"), 296
grep -n "elif name == \"move_required\":\|cause, sub_kind, thread = CAUSE_FREE, \"game\"\|elif params.get(\"is_dm_channel\") is True:" src/probos/cognitive/cycle_cause.py
  130, 131, 120
grep -n "intent=event.event_type,\|\*\*event.payload," src/probos/activation/dispatcher.py
  242, 244
grep -n "\"thread_id\": game_info.get(\"thread_id\", \"\")\|self._emit(EventType.GAME_COMPLETED" src/probos/recreation/turns.py
  252, 371
grep -n "\"GAME_COMPLETED\"," src/probos/event_persistence.py ; grep -n "^GRANDFATHERED" src/probos/event_persistence.py
  268 ; 119
grep -n "author_id=\"captain\"" src/probos/routers/recreation.py
  123
grep -n "retention_days: int = 14" src/probos/config_models/emergence.py
  381
grep -n "S2 counts a post as a cycle's only when\|author_id\` is the cycle" src/probos/cognitive/cycle_posts.py
  15-17
```

S3a's names (`ShadowParams`, `WouldBe`, `Decision`, `AttentionPolicy`, `AttentionLedger`, `would_be_from_row`, `shadow_row`, `CrewAttentionShadow`, `record_crew_attention_shadow`, the table) are introduced by S3a in this batch (S3a's sections 4 to 6); they are not on main at `d4fdc705`.

Revision 1 additions (the oracle tree `G:\tmp\b1973-oracle3b`: the batch tip with S2b committed plus S3a's candidate):
```
Grep "Journal decision points query failed|async def get_stats" src/probos/cognitive/journal.py   (before section 1)
  1309, 1312
Read src/probos/routers/journal.py   (before section 3)
  5-9 the import lines of the first block; 18 "from probos.routers.deps import get_runtime"; 89-90 S2a's last two lines; 93 S2b's route
git show d4fdc705:src/probos/routers/journal.py | head -14
  12 "from probos.routers.deps import get_runtime"
Read src/probos/cognitive/crew_attention_policy.py
  23-27 DECISION_* and DECISIONS; 89-98 with_overrides (unknown name, a non-int for an int field, ShadowParams' own checks: ValueError);
  101-117 WouldBe; 125-133 Decision; 280-297 shadow_row, would_be_from_row
Read src/probos/cognitive/crew_attention_shadow.py
  45-52 __init__(*, journal, params=None, policy=None, clock=time.time); 81-90 flush() -> int
Grep "async def record_crew_attention_shadow|async def record_cycle_cause|async def record_cycle_post" src/probos/cognitive/journal.py
  667, 609, 646
Grep "\.prune\(" src/probos/cognitive/journal.py
  none: start() prunes nothing, so rows at NOW = 1_800_000_000.0 stay
Grep "retention_days: int = 14" src/probos/config_models/emergence.py ; Grep "18900" src/probos/__main__.py
  381 ; 880, 4713
Grep "AD-1393 S3a" PROGRESS.md ; DECISIONS.md
  439 ; 413
pytest (options in the Revision 1 note) tests/test_ad1393_s3b_attention_replay_report.py
  24 passed (as drafted; and after Revision 1)
```

Revision 3 additions (the oracle tree `G:\tmp\b1973-oracle3b3`: the batch tip with S3a committed plus this slice):
```
Read src/probos/cognitive/crew_attention_policy.py
  177-185 bucket_level: full at first, refilled at its hourly rate up to its burst (min(burst, level + rate * dt)); 207-217 record charges an admit
Read src/probos/cognitive/crew_attention_shadow.py
  53-56 one AttentionLedger per CrewAttentionShadow; 71-73 a full buffer drops its oldest row ("dropped")
Read src/probos/startup/finalize.py
  4503 shadow = CrewAttentionShadow(journal=journal)   (built in finalize, no params: the defaults)
Read src/probos/substrate/vessel_clock.py
  15-19 one stasis_interval row per boot that follows a stop; 94-95 start_wall, end_wall; 146-148 intervals(): every recorded stasis, oldest first;
  186-188 a first boot, or a start at or after now, records nothing; 219-221 the interval ends at the boot's wall time
Read src/probos/startup/cognitive_services.py
  660 boot_stasis = await vessel_clock.start(previous_shutdown_wall=_shutdown_wall)   (phase 4, before finalize)
Grep "self.vessel_clock = VesselClock" src/probos/runtime.py ; Grep "runtime.vessel_clock = None" src/probos/startup/shutdown.py
  3082 ; 2192
Grep "clock.intervals()" src/probos
  cognitive/drill_due_checker.py:104 (an existing reader); routers/journal.py (this slice)
Grep "async def set_progress_handler" D:/ProbOS/.venv/Lib/site-packages/aiosqlite/core.py
  322
Grep "idx_crew_attention_shadow_at|idx_cycle_causes_started_at" src/probos/cognitive/journal.py
  251, 206
EXPLAIN QUERY PLAN (SQLite 3.50.4) on the journal's schema
  shadow read: SEARCH crew_attention_shadow USING INDEX idx_crew_attention_shadow_at (at<?)
  cycle read: SEARCH c USING INDEX idx_cycle_causes_started_at (started_at<?); CORRELATED SCALAR SUBQUERY: SEARCH j USING INDEX idx_journal_correlation_id
  conversations (Revision 2): CORRELATED SCALAR SUBQUERY 3 (first reply) nested under 4 (returns)
  conversations (Revision 3): CO-ROUTINE opened (three correlated subqueries), SCAN opened, one correlated subquery for returns
```

## 16. Absence Verified (2026-12-17)

```
AV1 CLAIM: the new names are free, and the routes are the one callers of the new reads and functions
    RUN:   Grep "get_crew_attention_shadow_rows|get_crew_attention_cycle_rows|get_multi_turn_activity_counts|crew_attention_replay|crew-attention/replay|crew-attention/activities" src tests ui/src
    FOUND: none (at d4fdc705). Revision 3, on the oracle: src/probos/cognitive/journal.py (the definitions), src/probos/routers/journal.py
           (the one caller), tests/test_ad1393_s3b_attention_replay_report.py; nothing in ui/src; WARMUP_SECONDS nowhere
    HOLDS: yes
AV2 CLAIM: GAME_COMPLETED is not persisted by the event router
    RUN:   Grep "GAME_COMPLETED" src/probos
    FOUND: event_persistence.py:268 (in GRANDFATHERED, event_persistence.py:119: "Best effort: absence is never evidence", :31),
           event_registry/collective.py:33 (the member), recreation/turns.py:371 (the emit), startup/finalize.py:6507-6529 (a listener
           that cleans working memory), ward_room_router.py:967, proactive.py:3883 (comments)
    HOLDS: yes: no table records it, so completion stays null in v1
AV3 CLAIM: no stored field tells a game the Captain started from one the crew started
    RUN:   Grep "game_id|challenger" src/probos/cognitive/cycle_cause.py ; read the cycle_causes schema (journal.py:188-204)
    FOUND: none; the schema has no game or starter column
    HOLDS: yes (D7)
AV4 CLAIM: S3a's table records no boot or run, so the boots come from the vessel clock (Revision 3)
    RUN:   Read SHADOW_COLUMNS, src/probos/cognitive/crew_attention_policy.py:56-59; Grep "boot|session|run_id" in it
    FOUND: at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id, duty_id, decision, reason,
           cost_tokens, params; params holds PARAMS_VERSION ("provisional-1", :49), not a run
    HOLDS: yes
AV5 CLAIM: nothing else consumes the changed signatures or the new report keys (Revision 3)
    RUN:   Grep "WARMUP_SECONDS|replay_report\(|get_crew_attention_(shadow|cycle)_rows|replay_start|first_restart" src ; same in tests, ui/src
    FOUND: crew_attention_replay.py (definition), journal.py (definitions), routers/journal.py (the one caller); the S3b test file; ui/src none
    HOLDS: yes
```

## 17. Prior Art and Blind Spots

Internal: decision 6 of 2026-11-30 (replay for any parameter set, by thread, linked to the thread view; the stasis investigation as the test case); decision 5 (multi-turn activities v1: games and conversations; notebook-topic returns deferred); S3a's contract (its interfaces, D2 the counterfactual ledger, B3 the cold ledger, B4 estimated cost); BF-1018's vessel clock (each boot after a stop recorded as a stasis), which gives the replay its known empty states; the design note on #1972 (comment 7444769828): a workspace or habituation policy is a second `AttentionPolicy` this replay can run over the same rows, measured against the flat rules here before either is enforced; considered, deferred to the slice that builds it.

External: GitLab Labkit's agreement and divergence counters ([issue 602804](https://gitlab.com/gitlab-org/gitlab/-/issues/602804)) adopted as `agreement` (D4); recorded with the batch's searches in S3a's section 17. Revision 3 adopts the event-sourcing rule that derived state is rebuilt by replaying events from a known state, the stream's start or a snapshot ([Fowler, Event Sourcing](https://martinfowler.com/eaaDev/EventSourcing.html)): here the known states are the empty ledgers at each boot, since no snapshot is recorded. No further search: the replay is S3a's policy run over local rows.

Blind spots:
- **B1 The stasis investigation is out of retention.** It was on 2026-11-28; S1a began recording on 2026-12-09 and the journal keeps 14 days, so neither source holds it (section 14, step 2).
- **B2 Replay inputs differ from the online inputs.** `source=cycles` holds cycles from every entry (DM sweep, drill notices, `move_required`, `direct_message`) that the two hooks do not see, and times at cycle start rather than at the hook; its decisions are not the online shadow's.
- **B3 A cut drops the oldest rows** (Revision 3). At 50,000 rows the read keeps the newest; `truncated` says so and `replay_start` says where it began. The run the cut lands in is replayed from a non-empty state until the next recorded boot (E2[`cut`]: 3 of 147 parted, all before the boot). Retention pruning does the same to the oldest run without `truncated`.
- **B4 A conversation's reply needs a cycle of its author.** A crew reply whose post event lost its cycle id (`unbound`) is not counted; S2b's coverage shows how often post events are lost.
- **B5 Measured cost is an oracle** (D2).
- **B6 An unrecorded boot** (Revision 3). The vessel clock records nothing on a first boot or when the wall clock moved back (`vessel_clock.py:186-188`), and a database failure at its start is logged and degrades (`startup/cognitive_services.py:673`); the replay then carries one run's ledger into the next (E2[`boot_unrecorded`]: 73 of 147).
- **B7 Missing rows and clock steps** (Revision 3). A row S3a's buffer dropped (`crew_attention_shadow.py:71-73`) or a write that failed mid-run leaves the replay's ledger different from the online one for the rest of that run; rows ordered by `at` differ from the shadow's order if the wall clock stepped back. S3a's `stats()` counts `dropped` and `lost`; the route cannot see them. (Revision 4) A wall clock that did not advance across a restart leaves a row of the run before at or after the boot; the vessel clock still records that boot when its last-alive mark is earlier than the boot (`vessel_clock.py:216-221`), and the replay starts the new ledger at that row (D4).
