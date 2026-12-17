# AD-1393 S3a (#1973, slice 3a of AD-1393): the shadow attention policy at the Ward Room router and the proactive loop, recorded and changing nothing

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 1, below)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 2, below)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (Revision 3, below)
**Status:** Revision 3, ready for the Builder's delta (the policy's parameter bound, the wiring moved before the proactive loop, the config-profile manifest row, four hunks in the new test file). **Base:** origin/main `d4fdc705b144b340a5cef24f31819fcadc9ef951`. **Batch:** AD-1393 S2b (`prompts/ad-1393-s2b-crew-attention-conversation.md`), S3a (this), S3b (`prompts/ad-1393-s3b-attention-replay-report.md`); built in that order, one broad gate for the three. **Dependencies:** AD-1393 S1a (`classify_cause`, `CycleCause`), S1b, S2a (merged). Nothing from S2b. S3b reads this slice's table, types and policy. **Size (measured on the built candidate, Revision 1; Revision 3 measured on its oracle tree):** about 530 lines of code (policy 300, shadow 113, journal 70, hooks 13, wiring 28, config 7) and about 465 lines of tests (the new file 456 after Revision 3, the emergence snapshot 2, the two config pins 5), plus regenerated config docs and a 15-line manifest row with six changed census lines; about 1,010 in all, over the 600-line guide (section 0). The three new files alone are 869 lines. **Tests:** 22 functions, 33 cases, in `tests/test_ad1393_s3a_shadow_attention_policy.py`; three existing tests change: `tests/test_ad1270e2h_emergence_models.py` (one dict entry), `tests/test_ad1152_agentic_correlation.py` (one pop line, Section 2a) and `tests/test_ad1270e1_config_facade.py` (one count, Section 2b); `docs/development/config-profiles.yaml` gains the setting's row (Section 2c). **Changed paths:** 16 (7 source, 4 tests, 3 documents, 2 trackers: `config_models/emergence.py`, `cognitive/journal.py`, `ward_room_router.py`, `proactive.py`, `startup/finalize.py` modified and `cognitive/crew_attention_policy.py`, `cognitive/crew_attention_shadow.py` new; the new test file and the three changed tests; `config-reference.md`, `config-facade-baseline.yaml`, `config-profiles.yaml`; `PROGRESS.md`, `DECISIONS.md`).
**Allocates:** no AD or BF number (AD-1393 is #1973).

### Revision 1 (2026-12-17)

Ten findings from the Builder's phase A and the orchestrator's first phase B runs, all defects of this contract (the orchestrator's audit found the build equal to the blocks). Read-backs were run against the scratch candidate `G:\tmp\b1973-camp3a` through a probe directory `G:\tmp\arch-probe-s3a\` whose `conftest.py` puts the camp's `src` first on `sys.path` and loads the camp's `tests/conftest.py` (the effect of `PYTHONPATH=camp\src`; the bridge refuses a command that starts with an environment assignment). The probe's import of `probos.cognitive.crew_attention_shadow` proves the camp's source was loaded: `D:\ProbOS\src` has no such module.

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | Case count 30 to 29 in the header, section 6, section 9's tracker text and section 13 | P1 3 + P10 5 + W1 3 + 18 single cases = 29 | the candidate file on the camp: `1 failed, 28 passed`; the revised copy: 29 passed (36 with 7 probe cases); Grep `^(async )?def test_` on the revised copy: 21 |
| 2 | S2's `caplog` annotation (pytest's log-capture class) becomes `caplog: Any` (`Any` is already imported) | the annotation held a rejected substring | S2 passes in the revised copy; a stdlib count over the revised file finds 0 of each rejected substring (the built file: 1) |
| 3 | The `_wire_crew_attention_shadow` docstring and D9 now say what the code does: the journal's type is `CognitiveJournal` or a subclass (`issubclass(type(journal), CognitiveJournal)`), so a `MagicMock`, even one built with `spec=CognitiveJournal`, is refused. The code is unchanged | a subclass is a real journal (the tests' `_StuckJournal` is one); the type test is there to refuse mocks, which `isinstance` would accept when built with `spec=` | probe: `isinstance(MagicMock(spec=CognitiveJournal), CognitiveJournal)` is True and `issubclass(type(...), CognitiveJournal)` is False, also for `create_autospec(..., instance=True)` and a bare `MagicMock()`; the camp's `_wire_crew_attention_shadow` returns None for a `spec=` mock and builds the shadow for a subclass |
| 4 | Section 5 lists `PRIORITY_LANE_SUB_KINDS` and `CAPTAIN_AUTHOR` | both are public constants of the module block | Grep on the camp's `crew_attention_policy.py`: lines 45 and 47 |
| 5 | W1 and E1 spawn with `asyncio.create_task(coro, name=name)` in place of `asyncio.ensure_future(coro)` | `engineering-principles.md:88`: "Never use `asyncio.ensure_future()`". The reference rule (`:87`) was kept: both lambdas append the task to `spawned`, and each test cancels and gathers it | W1 (3 cases) and E1 pass in the revised copy; the stdlib count finds 0 `ensure_future` |
| 6 | Sizes in the header and section 0 | the estimates were low | line counts of the camp's files: policy 297, shadow 113, test file 416 (420 after this revision) |
| 7 | `_route` returns only the notices its own call dispatched (`call_args_list[already:]`); D1's expectation of 6 stays | the premise was right and the read was wrong: the mock's `call_args_list` keeps the first call's 3 notices, so the second call returned 6 and D1 summed 3 + 6 = 9. The router's guards pass every target in both calls (a3 is mentioned; `cooldown=0`; an empty `round_participants`; no post recorded for BF-236) | D1 passes in the revised copy, all four variants; mutants run against D1 with the camp's router changed in memory: M1 killed by the equality assertion (`[]` against six notices), M2 by `AttributeError: 'NoneType' object has no attribute 'observe'` (variant `absent`), M3 by `TimeoutError` from `wait_for` (variant `on`, the stuck journal); the unchanged router copy passes |
| 8 | New Sections 2a and 2b: `test_ad1152_agentic_correlation.py` pops `cognitive_journal.crew_attention_shadow` with its default asserted (the golden file stays); `test_ad1270e1_config_facade.py` counts 1917 field definitions, with a comment line. Both files join the focused command and section 15 | the added field moves the default-dump digest and the baseline's field count; those two files are the only tests that pin either (Grep `default_config_sha256\|surface_counts\|field_definitions` in `tests/`: those two and the golden JSON) | AD-1152: probe that pops the field at the top of `_captured_path_representation` and then calls the file's own `test_default_off_matches_pinned_base` and both cases of `test_default_off_golden_pins_only_descriptor_owner_platform`: 3 passed; without the pop the first one raises AssertionError. AD-1270e1: read, not run (the test reads the committed baseline through `_REPO_ROOT`, so a copy outside the camp reads another file): the camp's regenerated baseline has `field_definitions: 1917` (line 51) |
| 9 | Section 3's expected generator diff is now complete | the baseline changes in five lines and gains one, all from the one field | stdlib diff of the camp's two documents against this base: baseline +6/-5 (lines 50, 51, 56, 1184, 3488 changed; one row after 1189), reference +1 (after 2353). The orchestrator's "+7" is the same diff with the `+++` header counted |
| 10 | Mutation table: M29 (the setting's default) and a note on `isinstance`; section 10 gains property 9; section 13 matches | the new pin lines guard the default; the type test's reason is now stated | M26 and M27 run against the revised W1 with the camp's `finalize.py` changed in memory: both killed (`[] == ['crew-attention-shadow-flush']`; a shadow built without a journal); M29 is predicted from W1's last line and is not run here |

### Revision 2 (2026-12-17)

The campaign on the Revision 1 candidate killed 25 of 28 rows; M7, M12 and M15 survived: each changed a line no assertion decided. Two hunks in the new test file (section 10); no source block changes. Function and case counts stay 21 and 29; the file grows from 420 to 423 lines. Read-backs ran through `G:\tmp\arch-probe-s3a\rev2\`: `_harness.py` writes the camp's test file with the two hunks applied (each old text found once) to `rev2_tests.py`, and for each mutant a one-line edit of the camp's `crew_attention_policy.py` (old text found once) to `rev2\<id>_src\crew_attention_policy.py`, bound as `probos.cognitive.crew_attention_policy` (with `crew_attention_shadow` re-imported against it) before the tests import. A probe case asserts the module's `__file__` is the mutated copy and that `crew_attention_shadow.AttentionPolicy` is the mutated class. The probe also asserted the camp's test file and policy module are byte-equal to the candidate's in `D:\ProbOS-worktrees\ad1393-b`.

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | P2 decides its four mentions at one instant (0 s) and refills at 3600 s, not at 0 to 3 s and 3603 s | at 0 to 3 s the third mention finds 52,000 plus about 29 tokens of refill, so `<` and `<=` agree (`crew_attention_policy.py:239`). At one instant the third finds exactly its cost (156,000 - 2 x 52,000) and is admitted; the fourth finds 0; an hour later the bucket holds exactly 52,000 (`:182`) and admits | M7 (`<=`): P2 fails at `assert words == ...`, `At index 2 diff: 'priority_bucket' != 'priority_lane'`; the original 29 cases pass under M7 |
| 2 | P2 asserts `ledger.spent("a1", "priority", 0.0) == 3 * P.priority_cost_tokens` after the four | no test read the ledger after a non-admitted decision (`record`, `:208`). The mutant's second effect, the bucket draw (`:212-214`), never runs for a non-admit: every defer, digest and drop decision is built without a bucket (`:240`, `:258`, `:262`, `:264`, `:266`). So the spend is the one observable value, and P2's refill admits under the mutant too | M15 (`if decision.cls:`): P2 fails with `assert 208000 == (3 * 52000)`; the original 29 pass under M15 |
| 3 | P5 records a reaction would-be by the agent id `captain` in the thread (at 15 s) before a3 reacts to the Captain's post (at 20 s) | the ledger held no reaction keyed by (`t`, `captain`), so `reacted_within` was False with or without `by_agent` (`:259`). Decision: test it, not record it as equivalent. The shadow takes its agent ids from notice targets, and no supported path makes `captain` a target, so the guard is defence in depth today. But it is the rule written at `:259`: a trigger by the Captain is never a reaction to a reaction, whatever the ledger holds. One line pins it, and it keeps the counted set at 28 | M12: P5 fails at the a3 line, `assert 'digest' == 'admit'`; the original 29 pass under M12 |

Unmutated: the revised file passes 29 of 29 against the camp (30 with the probe case). A stdlib count over it finds 0 of each rejected substring. Grep `^(async )?def test_`: 21. A probe case extracts this contract's section 10 block and finds it equal to `rev2_tests.py`, byte for byte. Each mutant was run in its own session, with the whole revised file and the original file side by side: 1 failed, 58 passed, and the one failure is the named test. Not run: the full 28-row campaign; only these three rows were run.

### Revision 3 (2026-12-17)

The Diff Reviewer's round 1 on the Revision 2 candidate (`G:\tmp\b1973-camp3a`) returned four findings, each confirmed by the orchestrator. Every change below was made first in the scratch tree `G:\tmp\b1973-oracle3b2` (the batch tip plus the S3a and S3b candidates) exactly as the blocks now read, and run there with `d:/ProbOS/.venv/Scripts/pytest.exe <files> -o pythonpath=G:/tmp/b1973-oracle3b2/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/b1973-oracle3b2`. A probe (`G:\tmp\arch-probe-s3b2\test_probe_rev3.py`) asserted that `probos`, `crew_attention_policy` and `routers.journal` were imported from `G:/tmp/b1973-oracle3b2/src` (`D:\ProbOS\src` has no `crew_attention_policy`).

| # | Change | Reason | Executed read-back |
|---|---|---|---|
| 1 | New Section 2c: the `flags:` row `cognitive_journal.crew_attention_shadow` (`kind: research-treatment`, `profiles: []`, evidence E1, D1 and D2) and the census header (454 / 234 / 220 / 86 / 148, with its `measured_at_commit` text). `tests/test_ad1185_config_profiles.py` joins the focused command; section 9 lists the files that read the manifest | Finding 1: `check_config_profiles.py --check` (gate preflight `config-profiles`, `run_test_gate.py:1233`) refuses a default-False flag in neither list. Kind: the setting starts a measurement (the shadow week of #1973) and changes no dispatch, as `belief_revision.enabled` (AD-1426 S1) starts its shadow trial; it is no product feature and no security control | the probe's census walk (the checker's own `default_false_flags()` walk, plus a count of every bool and of the default-False paths `config/system.yaml` sets True through `load_config`): `boolean_fields_reachable=454 default_false=234 default_true=220 armed=86 never_armed=148`, its default-False list equal to the checker's. The nine preflight commands of `_preflight_specs` (`run_test_gate.py:1225-1257`), run in the oracle tree by the probe with `PYTHONPATH` at its `src`: import-origin 0, config-reference 0, config-profiles 0 (`classified=62, frozen=172, default-OFF flags=234`), config-facade 0 (`fields=1917`), ad-ledger 0, seam-contracts 0, architecture-fitness 0, store-registry 0, compile 0. The 15 test files that read the manifest or import the checker: 2084 passed, 1 skipped |
| 2 | Section 9: `_wire_crew_attention_shadow` is called just before `# --- Proactive Cognitive Loop (Phase 28b) ---`, unconditionally, and its value is kept for the router's `attention_shadow=`; the call before `# --- AD-515` is gone. D9, property 3 and section 9's conflict note say so. New test W2 reads `finalize_startup`'s syntax tree: one wiring call, a direct statement of the function body assigned to `_attention_shadow`, on a line before the one `await proactive_loop.start()`, and the router's `attention_shadow=` is that name | Finding 2: `_think_loop` runs `_run_cycle()` before its first sleep (`proactive.py:1112`), so the first thinks after `start()` (`finalize.py:4746` on the batch tip) ran with `runtime.crew_attention_shadow` unset. Consumers (Grep `crew_attention_shadow\|_wire_crew_attention_shadow` in the oracle's `src`): `proactive.py:1474` reads the runtime attribute per think; `finalize.py` holds the one call and the router argument; nothing else. The flush task still goes to the AD-824 registry (`runtime._background_tasks`, created in `ProbOSRuntime.__init__`, `runtime.py:1571`), which the shutdown sweep cancels; spawning it earlier changes neither | W2 passes unmutated (file: 33 passed). Mutants, each by editing the oracle's `finalize.py` and restoring it: the call moved back before `# --- AD-515` (M33) fails W2 only (`assert 1430 < 263`; 32 passed); the router handed `None` (M28, now counted) fails W2 only; the call nested under the proactive `if` (M34) fails W2 only (`assert [] == [['_attention_shadow']]`). `tests/test_ad1270a_startup_receipts.py` (which runs `finalize_startup` and checks its order of wiring calls) passes in the focused command |
| 3 | Section 5: `MAX_PARAMETER = 10**12`; `__post_init__` refuses `type(value) not in (int, float) or not 0 <= value <= MAX_PARAMETER`; the class docstring says so. P10 gains `bad5` (NaN), `bad6` (infinity) and `bad7` (`MAX_PARAMETER + 1`) at the end of its list | Finding 3: NaN and infinity passed `value < 0`; an int past a float's range passed and raised `OverflowError` in `bucket_level`. The bound: the largest default is 260,000 tokens, a day of the whole crew is about 117M tokens (`crew-attention-budget-research.md:7`), a year is 3.2e7 s and `free_floor` is at most 1, so 1e12 is thousands of times past any meaningful value; at the bound `rate * dt / 3600` stays below 1e22, a finite float. An int is compared as an int (no float conversion); NaN fails `0 <= value`, infinity fails `value <= MAX_PARAMETER` | P10: 8 passed. Mutants on the oracle's policy line, each restored: the cap removed (M30) fails `bad6`, `bad7` and S3b's H1 `query7`, `query8`; `value < 0 or value > MAX_PARAMETER` (M31, NaN through) fails `bad5` and H1 `query6`; the cap checked for ints only (M32, infinity through) fails `bad6` and H1 `query7`. Extremes the rule allows: 28 parameter sets (each field at 0 or 1 and at its bound, both buckets with rates and bursts at the bound, every field at its bound) replayed over 400 would-bes of every cause, `replay_report` over the shadow rows, `json.dumps(..., allow_nan=False)` of the report and of `asdict(params)`: no exception, no non-finite number. Through S3b's route over a filled journal, 313 `params` texts x 3 source/cost choices: 243 answers 200, 696 answer 422, no 500, every 200 body finite and its `params` equal to the defaults updated by the parsed request with the same types (S3b's Revision 2 lists the texts) |
| 4 | D5: the operation bound is amortized | Finding 4: `_expire` pops every spend entry past the window in one call, so a call after a quiet day does work in proportion to what expired. The claim appeared only in D5 (Grep `five dictionary\|six dictionary\|dictionary or deque` in the oracle's `src/probos/cognitive` and in this contract's tracker blocks: D5 only) | probe: 80 admitted duty charges at 0 to 79 s, then a free would-be one window later: the agent's spend deque holds 80 before `evaluate`, 0 after it, 1 after `record` and 1 after the next `evaluate` (sums `{'duty': 0, 'free': 23000}`) |
| 5 | J2 pins `time.time` with `monkeypatch` at a constant `now` instead of reading the clock | the batch's rule: no test reads the clock; J2 was the one place in this file that did (`prune` takes its cutoff from `time.time()`, `journal.py:385` on the oracle tree) | J2 passes; M24 and M25 re-run against it on the oracle's `journal.py`: each fails J2 only (32 passed) |

Unmutated, in the oracle tree: the new file 33 passed (22 functions, 33 cases, from `--collect-only`); the S3a, S3b and `test_ad1185` files together 179 passed; S3a's 22-file focused command 1083 passed (Revision 2's 960 plus 4 new cases plus 119 in `test_ad1185`); S3b's 16-file command 598 passed. A Grep of the three rejected substrings, case-insensitive, on the new test file, the policy module and S3b's test file: 0 each; `time\.time\|ensure_future` on the new test file: 0. A probe (`G:\tmp\arch-probe-s3b2\test_probe_blocks.py`, 5 passed) found section 5's and section 10's blocks equal to the oracle's files, Section 2c's three pairs applied to the candidate's unchanged `config-profiles.yaml` equal to the oracle's, and the candidate's `finalize.py` with Revision 2's call removed and section 9's new pair applied equal to the oracle's; each comparison after turning CRLF line ends into LF (the Windows checkouts write CRLF; the files hold no lone CR).

## 0. The cut, and why this slice is over the guide

The batch keeps S2a's section 0 cut (S2b's section 0 has the table). This slice is about 950 lines as built (Revision 1 measurement; the first draft estimated 660) against S2a's estimate of 580, because the policy carries 13 validated parameters and seven rules, and the tests that prove dispatch is identical (rule (d) of this batch) need a router and a proactive loop built per variant. It stays one slice: the hooks without the table record nothing, and the table without the hooks has no writer; neither half is a change the Captain can use alone. If review finds it too large, the split line is: **S3a-1**, the pure `crew_attention_policy.py` and its P tests (about 490 lines), and **S3a-2**, the table, the shadow, the hooks, the setting, the config pins and the S, J, D, W, E tests (about 460), built in that order in the same batch.

What this slice gives S3b (the shared interfaces live here): `ShadowParams` (with `with_overrides`), `WouldBe`, `Decision`, `AttentionLedger`, `AttentionPolicy`, `would_be_from_cause`, `shadow_row`, `would_be_from_row`, `PARAMS_VERSION`, the decision and reason words, the table `crew_attention_shadow` and its columns.

## 1. Problem

Issue scope 3 asks for a shadow scheduler: the three-class budget of AD-1395 and the reaction admission rules of AD-1396, evaluated on every would-be cycle, logging `admit` / `defer` / `digest` / `drop` with its reason, and changing nothing. Nothing evaluates such a policy today: the router's loop guards are a thread post cap, a DM exchange limit, a per-agent cooldown, once per round and the BF-236 round dedup (`ward_room_router.py:680-754`), none of which counts tokens; the proactive loop chooses duty or free time and throttles free thinks at three times the cooldown (`proactive.py:1419-1433`). AD-1346's shadow statements sit at the same two seams (`ward_room_router.py:707`, `proactive.py:1178`) and record only the stop's outcome.

## 2. Solution

- **New `cognitive/crew_attention_policy.py`** (pure): `ShadowParams` (provisional, D3), `WouldBe`, `Decision`, `AttentionLedger` (per-agent spend per class over a window, two token buckets, per-thread memory) and `AttentionPolicy.evaluate(ledger, would_be) -> Decision`; `AttentionLedger.record(would_be, decision)`.
- **New `cognitive/crew_attention_shadow.py`** (online): `CrewAttentionShadow.observe(intent, seam=...)` classifies the intent with S1a's `classify_cause`, evaluates, records in the ledger and buffers one row; `flush()` writes the buffer through the journal; `run()` flushes every 30 s. `observe_attention(shadow, intent, seam=...)` is the statement each seam adds.
- **`cognitive/journal.py`:** a new table `crew_attention_shadow`, created if missing; `record_crew_attention_shadow(rows)` (one `executemany`); the same retention and row cap in `prune`.
- **Two hooks:** `ward_room_router.py` just before a notice joins `eligible` (after every guard); `proactive.py` `_think_for_agent` just after the `proactive_think` intent is built (after the duty-or-free choice and the qualification gate).
- **The setting** `cognitive_journal.crew_attention_shadow: bool = False` (`config_models/emergence.py`), read once by `startup/finalize.py`.

Heavier designs not taken:
- **Inside `AdmissionService.decide`** (rejected by decision 6 of 2026-11-30): that service reads no configuration, and AD-1346 M5 can host a pure policy as an account policy later.
- **Charging measured tokens online.** The cost of a cycle is known only after it runs (a journal join, S2a D1); the online ledger charges an estimate at admission, as an enforcing scheduler would. S3b's replay can charge measured cost (D2).
- **An event per decision** for a listener to write: a new event name in `src/probos/event_registry/` (a file the HXI lane edits), bus overhead per notice, and the HXI's event stream for a number nobody watches live.
- **Per-agent settings.** The shadow changes nothing, so turning it on for some agents protects nothing; S3b's report filters by thread.

## 3. Decisions

- **D1 Classes.** A would-be cycle takes the cause `classify_cause` gives its intent (`cycle_cause.py:71-146`), so a shadow row and the `cycle_causes` row of the cycle that follows agree on class and S3b can replay either. The policy's ledger classes are `duty`, `free`, `reaction` (AD-1395's three) and `priority` (the lane).
- **D2 The ledger is counterfactual.** It charges a cycle's cost only when the decision is `admit`: it models the world where the policy enforces. The real cycle runs whatever the decision. A `WouldBe.cost_tokens` of None charges the parameters' estimate (online, always); S3b sets it to a cycle's measured tokens.
- **D3 Provisional parameters** (`PARAMS_VERSION = "provisional-1"`, stored on each row):

| Parameter | Value | Why |
|---|---|---|
| `reaction_cost_tokens` | 52,000 | the epic's mean reaction cycle (`issue-1972`: "A reaction cycle averages about 4.5 calls and 52k tokens") |
| `priority_cost_tokens` | 52,000 | mentions and DMs reach the agent as the same notification intent |
| `proactive_cost_tokens` | 23,000 | the epic's mean proactive cycle ("about 1.5 calls and 23k") |
| `reaction_tokens_per_hour` | 174,000 | half the measured reaction spend per agent (decision 6: "half the agent's trailing reaction spend"): 117M tokens a day over 14 agents is about 348k an hour (`crew-attention-budget-research.md:7`); a constant because a trailing value needs history the online shadow does not have at boot (B3) |
| `reaction_burst_tokens` | 260,000 | five reactions back to back: "may react to a lively thread" (AD-1395, RFC 2697) |
| `priority_tokens_per_hour` | 52,000 | one mention or crew DM an hour sustained: the "small bucket" of decision 6 and AD-1395 |
| `priority_burst_tokens` | 156,000 | three back to back |
| `free_floor` | 0.2 | AD-1395's starting floor ("start near 20%") |
| `spend_window_seconds` | 86,400 | the floor is a share of a day's spend |
| `thread_window_seconds` | 600 | AD-1396's "once per thread per window"; 600 s is the router's BF-198 window (`ward_room_router.py:746`) |
| `chain_window_seconds` | 600 | how recent the trigger author's own reaction must be to make this a reaction to a reaction |
| `loop_window_seconds` | 300 | the loop signature's window |
| `loop_max_notices` | 20 | about one and a half rounds of a 14-agent crew in five minutes |

  Every value is an int or a float (not a bool) from 0 to `MAX_PARAMETER` (10^12), so a NaN or an infinite float is refused; `free_floor` is at most 1 and `loop_max_notices` at least 1; `with_overrides` also refuses a value for an int parameter that is not exactly an int (Revision 3). The bound is thousands of times past any meaningful value (the largest default is 260,000 tokens; a day of the whole crew is about 117M tokens; a year is 3.2e7 s), and at it every product the ledger computes is a finite float.

- **D4 The rules,** in order (`AttentionPolicy.evaluate`):
  1. `priority` with sub-kind `mention` or `crew_dm`: `admit:priority_lane` while the agent's priority bucket holds the cost, else `defer:priority_bucket`.
  2. Other `priority` (`captain`, `dm`) and `call`: `admit:bypass`, charged to `priority`, no bucket.
  3. `free` with sub-kind `game`: `admit:bypass`, charged to `free` (the epic: game moves are charged to free time). `move_required` reaches neither hook (B2); S3b's replay sees game cycles.
  4. Other `free`: `admit:free_floor` when the agent's free spend in the window is below `free_floor` of its total (or the total is 0), else `admit:free_borrow`. Free time is not deferred by this policy (AD-1395: work-conserving; free time is protected, not capped).
  5. `duty`: `admit:duty` (AD-1395's deadline admission needs a declared cost and deadline, which duties do not carry yet).
  6. `reaction`, when the thread id is set: `drop:loop_signature` when the thread holds `loop_max_notices` reaction would-bes (any decision) in `loop_window_seconds`; else `digest:reaction_to_reaction` when the trigger's author is an agent (not `captain`, not empty) who had a reaction would-be in this thread within `chain_window_seconds`; else `defer:once_per_thread` when this agent had an admitted reaction in this thread within `thread_window_seconds`. Then, with or without a thread: `defer:reaction_bucket` when the reaction bucket lacks the cost, else `admit:reaction`.
  7. Anything else (`other`): `admit:unclassed`, charged to nothing.
- **D5 Hook cost and failure.** With the setting off, each hook is one attribute read (the proactive one through `getattr(..., None)`) and one exact type check (`observe_attention`). With it on: `classify_cause` (about a dozen dict reads, `cycle_cause.py:106-146`), then `evaluate` and `record`, each a constant number of dictionary and deque operations plus the entries it expires, and one dict appended to a deque. The expiry is amortized (Revision 3): each admitted charge is appended to its agent's spend deque once and popped at most once, and each reaction would-be is appended to its thread's notice deque once and popped at most once; so one call pops what expired since that agent's (or thread's) last read, at most the charges admitted for the agent in one `spend_window_seconds` (or the thread's notices in one `loop_window_seconds`), and a later call pops nothing more. Measured: 80 charges one window old are all popped by the next `evaluate` (the deque goes from 80 to 0), and the call after that pops none. A thread map's bound (`MAX_KEYS`, D10) drops at most one key per write. No await, no I/O, no lock. `observe` contains every `Exception`: the first is logged at WARNING and later ones at DEBUG, each counted in `failures`; the seam goes on with its own next statement.
- **D6 Dispatch identical.** `observe_attention` returns None and its result is not read; the two hooks are expression statements. D1 to D3 tests run the same routing and the same think with the shadow absent, on with the real policy, on with a policy that returns `drop` for everything, and on with a policy that raises, and compare what reached `dispatch_async` and `handle_intent`.
- **D7 The table** `crew_attention_shadow` in the cognitive journal database: `at`, `seam`, `agent_id`, `cause`, `sub_kind`, `intent_id`, `thread_id`, `trigger_post_id`, `trigger_author_id`, `duty_id`, `decision`, `reason`, `cost_tokens`, `params`; indexes on `at` and `thread_id`. No text of a post, a prompt or a reply. Created if missing at journal start; pruned by the journal's prune loop with `retention_days` and `max_rows`, oldest `at` first (`journal.py:345-460`). About 5k rows a day (decision 7 of 2026-11-30, an estimate).
- **D8 Buffer and flush.** Rows wait in a deque of at most 10,000 (the oldest is dropped past that, counted in `dropped`); `run()` writes them every 30 s through `record_crew_attention_shadow`, which returns how many it wrote (0 when the write raised, counted in `lost`). The flush task is spawned with `runtime._spawn_background` (the AD-824 registry, `runtime.py:4133-4191`, as `finalize.py:1034` does), so the shutdown sweep cancels it; rows buffered at that moment are not written.
- **D9 The setting** `cognitive_journal.crew_attention_shadow`, default false, in `CognitiveJournalConfig` (`config_models/emergence.py:378-383`), because the shadow writes to that journal and needs it. `_wire_crew_attention_shadow` builds the shadow only when the setting `is True` and the runtime's `cognitive_journal` (present when `cognitive_journal.enabled`) has the type `CognitiveJournal` or a subclass of it, tested as `issubclass(type(journal), CognitiveJournal)` so that a `MagicMock`, even one built with `spec=CognitiveJournal` (which passes `isinstance`), is refused (Revision 1, item 3); it sets `runtime.crew_attention_shadow` (None otherwise) and returns the shadow for the router's constructor. `finalize_startup` calls it once, unconditionally, just before the proactive loop's block (Revision 3): `_think_loop` runs a cycle before its first sleep (`proactive.py:1112`), so a shadow wired after `proactive_loop.start()` would miss the thinks of that first cycle; the router, built later, takes the same instance. No per-agent form. Turning it on is the Captain's decision after merge (`config/system.yaml`, restart).
- **D10 Bounds.** Maps keyed by thread hold at most `MAX_KEYS` (10,000) keys; the key written longest ago goes first. Maps keyed by agent are bounded by the crew. Reads expire entries older than their window, which changes no answer.
- **D11 Names.** `observe_attention`, not `*_shadow_at`: the AD-1343 seam census records calls by callee name (`tests/fixtures/ad1343_seam_census.py:35-42`, `shadow_at` among them); a new name keeps that census unchanged. No callee in the new modules is in its recorded set (`report`, `decide`, `act`, `stop`, `handle_intent` and the others of `ad1343_seam_registry.py:70-89`).

## 4. Consumers

| Consumer | Effect |
|---|---|
| `WardRoomRouter._route_to_agents` | one statement before `eligible.append`; the notice, the cap, the dispatch and the round count are unchanged (D1 test) |
| `ProactiveCognitiveLoop._think_for_agent` | one statement after the intent is built; the retry, the result handling and the posts are unchanged (D2 test) |
| `CognitiveJournal.prune` | one more table under the same retention and cap |
| AD-1393 S3b | reads the table and calls the policy (its own contract) |
| HXI | none (no route, no event) |

## 5. Interface

```python
# src/probos/cognitive/crew_attention_policy.py
DECISION_ADMIT, DECISION_DEFER, DECISION_DIGEST, DECISION_DROP, DECISIONS
REASON_BYPASS, REASON_DUTY, REASON_FREE_FLOOR, REASON_FREE_BORROW, REASON_REACTION, REASON_PRIORITY_LANE,
REASON_LOOP_SIGNATURE, REASON_REACTION_TO_REACTION, REASON_ONCE_PER_THREAD, REASON_REACTION_BUCKET,
REASON_PRIORITY_BUCKET, REASON_UNCLASSED
BUCKET_REACTION, BUCKET_PRIORITY, PRIORITY_LANE_SUB_KINDS (("mention", "crew_dm")), CAPTAIN_AUTHOR ("captain"),
PARAMS_VERSION ("provisional-1"), MAX_KEYS (10_000), MAX_PARAMETER (10**12, Revision 3), SHADOW_COLUMNS
@dataclass(frozen=True) class ShadowParams: ...                       # D3; with_overrides(Mapping[str, object]) -> ShadowParams
@dataclass(frozen=True) class WouldBe: at, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id,
                                       trigger_author_id, duty_id, cost_tokens: int | None; by_agent (property)
@dataclass(frozen=True) class Decision: decision, reason, cls, cost_tokens, bucket
class AttentionLedger: __init__(params); spent; total_spent; bucket_level; thread_notices; reacted_within;
                       admitted_within; record(would_be, decision) -> None
class AttentionPolicy: __init__(params); params; evaluate(ledger, would_be) -> Decision
def would_be_from_cause(cause: Any, *, agent_id: str, at: float) -> WouldBe
def shadow_row(would_be: WouldBe, decision: Decision, *, seam: str, params_version: str) -> dict[str, Any]
def would_be_from_row(row: Mapping[str, Any]) -> WouldBe

# src/probos/cognitive/crew_attention_shadow.py
ATTENTION_SEAM_WARD_ROOM ("ward_room"), ATTENTION_SEAM_PROACTIVE ("proactive"), FLUSH_INTERVAL_SECONDS (30.0), MAX_BUFFERED_ROWS (10_000)
class CrewAttentionShadow: __init__(*, journal, params=None, policy=None, clock=time.time); observe(intent, *, seam) -> None;
                           async flush() -> int; async run(interval=FLUSH_INTERVAL_SECONDS) -> None; stats() -> dict[str, int]
def observe_attention(shadow: object, intent: object, *, seam: str) -> None

# src/probos/cognitive/journal.py
async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int

# src/probos/config_models/emergence.py  (CognitiveJournalConfig)
crew_attention_shadow: bool = False
```

## 6. Tests

`tests/test_ad1393_s3a_shadow_attention_policy.py`: 22 functions, 33 cases (P1 3, P10 8, W1 3, the other 19 one each; Revision 3 adds P10's `bad5` to `bad7` and W2). Three existing tests change with the setting: Sections 2, 2a and 2b; Section 2c adds the setting's manifest row, which `tests/test_ad1185_config_profiles.py` reads.

| Id | Test | Cases |
|---|---|---|
| P1 | `test_the_captain_a_dm_and_a_call_bypass_and_are_charged_to_priority` | 3 |
| P2 | `test_mentions_and_crew_dms_draw_on_a_small_bucket_that_refills` | 1 |
| P3 | `test_reactions_draw_on_a_bucket_with_a_burst_of_five_that_refills` | 1 |
| P4 | `test_a_second_admitted_reaction_in_a_thread_within_the_window_is_deferred` | 1 |
| P5 | `test_a_reaction_to_an_agents_reaction_goes_to_digest_and_to_the_captain_does_not` | 1 |
| P6 | `test_a_thread_past_the_loop_signature_drops_reactions` | 1 |
| P7 | `test_free_time_is_admitted_at_the_floor_or_borrowing_and_a_game_bypasses` | 1 |
| P8 | `test_duty_is_admitted_and_an_other_cause_is_unclassed_and_uncharged` | 1 |
| P9 | `test_spend_older_than_the_window_leaves_the_ledger` | 1 |
| P10 | `test_parameters_refuse_a_bad_value_or_override` | 8 |
| P11 | `test_a_would_be_from_a_router_notice_round_trips_through_its_row` | 1 |
| P12 | `test_a_thread_map_drops_its_oldest_key_past_the_bound` | 1 |
| S1 | `test_observe_buffers_one_row_with_the_decision_and_the_seam` | 1 |
| S2 | `test_observe_contains_a_raising_policy_and_logs_the_first_failure_at_warning` | 1 |
| S3 | `test_flush_writes_the_rows_and_a_full_buffer_drops_its_oldest` | 1 |
| J1 | `test_a_journal_from_before_s3a_gains_the_table_and_keeps_its_rows` | 1 |
| J2 | `test_prune_applies_retention_and_the_row_cap_to_the_shadow_table` | 1 |
| D1 | `test_router_dispatch_is_identical_with_the_shadow_absent_on_dropping_or_raising` | 1 |
| D2 | `test_proactive_think_is_identical_with_the_shadow_absent_on_dropping_or_raising` | 1 |
| W1 | `test_the_wiring_builds_the_shadow_only_when_the_setting_is_true_and_a_journal_exists` | 3 |
| E1 | `test_a_captain_post_routed_by_the_router_lands_in_the_shadow_table` | 1 |
| W2 | `test_startup_wires_the_shadow_before_the_proactive_loop_starts_and_hands_it_to_the_router` | 1 |

W2 (Revision 3) reads `finalize_startup`'s syntax tree (`ast.parse(inspect.getsource(...))`), not its text or line numbers: driving a function of more than 1,400 lines (the router is built about 1,430 lines into it) to the proactive loop's start needs most of a runtime, while the order is a property of the function's own code. J2 pins `time.time` with `monkeypatch` (Revision 3).

P tests use the pure policy and ledger with explicit times. S, J, E tests use a real `CognitiveJournal` on `tmp_path`, read back through a second connection (`aiosqlite.connect` as an async context manager). D1 uses the router built as `tests/test_bf236_dispatch_dedup_gate.py:13-62` builds it, with a recording `dispatch_async`, and a journal whose write never returns (an `asyncio.Event` that is not set), awaited under `asyncio.wait_for(..., 5.0)`: the hook does not await the store. D2 uses the proactive loop as `tests/test_duty_schedule.py:162-199` builds it. E1 crosses the seam: the wiring's own shadow, handed to a router, a Captain post routed, `flush()`, and the row read from the journal file. No LLM runs, nothing sleeps, no live data is read.

## 7. Implementation

### Section 1: `src/probos/config_models/emergence.py`

SEARCH (matches once: `config_models/emergence.py:378-383`):
```python
class CognitiveJournalConfig(BaseModel):
    """Cognitive Journal — append-only LLM reasoning trace store (AD-431)."""
    enabled: bool = True
    retention_days: int = 14         # Keep journal entries for N days (0 = keep forever)
    max_rows: int = 500_000          # Hard cap on total rows (0 = no cap)
    prune_interval_seconds: float = 3600.0
```
REPLACE:
```python
class CognitiveJournalConfig(BaseModel):
    """Cognitive Journal — append-only LLM reasoning trace store (AD-431)."""
    enabled: bool = True
    retention_days: int = 14         # Keep journal entries for N days (0 = keep forever)
    max_rows: int = 500_000          # Hard cap on total rows (0 = no cap)
    prune_interval_seconds: float = 3600.0
    crew_attention_shadow: bool = Field(
        default=False,
        description=(
            "AD-1393 S3a: evaluate the crew attention policy in shadow at the Ward Room router and the proactive loop, "
            "and record each decision in this journal's crew_attention_shadow table. Changes no dispatch."
        ),
    )
```

### Section 2: `tests/test_ad1270e2h_emergence_models.py`

SEARCH (matches once: `tests/test_ad1270e2h_emergence_models.py:201-204`):
```python
    'CognitiveJournalConfig': {   'enabled': True,
                                  'retention_days': 14,
                                  'max_rows': 500000,
                                  'prune_interval_seconds': 3600.0},
```
REPLACE:
```python
    'CognitiveJournalConfig': {   'enabled': True,
                                  'retention_days': 14,
                                  'max_rows': 500000,
                                  'prune_interval_seconds': 3600.0,
                                  # AD-1393 S3a (#1973): added after the move.
                                  'crew_attention_shadow': False},
```

### Section 2a: `tests/test_ad1152_agentic_correlation.py` (Revision 1)

The test's own rule for an added field (`_DEFAULT_CONFIG_RULE`, `tests/test_ad1152_agentic_correlation.py:54-62`): pop it in `_off_observation` with its default asserted; the golden file (`tests/fixtures/ad1152_agentic_off_golden.json`) stays unchanged. `_off_observation` calls neither `finalize_startup` nor `_wire_crew_attention_shadow` (Grep: no match in the file).

SEARCH (matches once: `tests/test_ad1152_agentic_correlation.py:394-396`):
```python
    # #2116 G1 (BF-1051) adds the dream engine's event flag after this capture. Off, startup hands the dream engine no
    # emitter; this observation builds no dream engine.
    assert config["dreaming"].pop("dream_events_enabled") is False
```
REPLACE:
```python
    # #2116 G1 (BF-1051) adds the dream engine's event flag after this capture. Off, startup hands the dream engine no
    # emitter; this observation builds no dream engine.
    assert config["dreaming"].pop("dream_events_enabled") is False
    # AD-1393 S3a (#1973) adds the shadow attention policy's switch to the cognitive journal section after this capture.
    # It is off by default, and this observation does not call the startup wiring that reads it.
    assert config["cognitive_journal"].pop("crew_attention_shadow") is False
```

### Section 2b: `tests/test_ad1270e1_config_facade.py` (Revision 1)

`test_committed_baseline_records_the_measured_surface` reads the committed baseline (`_BASELINE`, `tests/test_ad1270e1_config_facade.py:47`; `counts = baseline["surface_counts"]`, `:1519`); Section 3's regeneration moves `field_definitions` from 1916 to 1917.

SEARCH (matches once: `tests/test_ad1270e1_config_facade.py:1599-1600`):
```python
    # AD-1426 S1 (#2074) adds BeliefRevisionConfig's two fields and SystemConfig.belief_revision (1913 -> 1916).
    assert counts["field_definitions"] == 1916  # AD-1426 S1 (#2074): 1913 -> 1916; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1426 S1 (#2074) adds BeliefRevisionConfig's two fields and SystemConfig.belief_revision (1913 -> 1916).
    # AD-1393 S3a (#1973) adds CognitiveJournalConfig.crew_attention_shadow (1916 -> 1917).
    assert counts["field_definitions"] == 1917  # AD-1393 S3a (#1973): 1916 -> 1917; AD-1206 intentionally adds github_repository.
```

### Section 2c: `docs/development/config-profiles.yaml` (Revision 3)

The AD-1185 manifest classifies every default-False flag; `scripts/check_config_profiles.py --check` (the gate's `config-profiles` preflight) refuses a flag in neither `flags:` nor `unclassified_flags:`. Kind `research-treatment`: arming the setting starts a measurement (the shadow week of #1973) and changes no dispatch, as `belief_revision.enabled` starts AD-1426's shadow trial; no profile arms it. The census counts were measured on the built tree (Revision 3 note, item 1); `tests/test_ad1185_config_profiles.py::test_the_measured_census_matches_the_manifest_header` pins `default_false`. Edit by hand (there is no generator for these rows).

SEARCH (matches once: `config-profiles.yaml:15-17`):
```yaml
  measured_at_commit: AD-1426 S1 (issue 2074) adds belief_revision.enabled, default-False and not armed by
    config/system.yaml, to the counts of issue 2116 item G1; every other count is unchanged (the base measured 452,
    232, 220, 86 and 146)
```
REPLACE:
```yaml
  measured_at_commit: AD-1393 S3a (issue 1973) adds cognitive_journal.crew_attention_shadow, default-False and not
    armed by config/system.yaml, to the counts of AD-1426 S1 (issue 2074); every other count is unchanged (the base
    measured 453, 233, 220, 86 and 147)
```

SEARCH (matches once: `config-profiles.yaml:21-25`):
```yaml
  boolean_fields_reachable: 453
  default_false: 233
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 147
```
REPLACE:
```yaml
  boolean_fields_reachable: 454
  default_false: 234
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 148
```

SEARCH (matches once: `config-profiles.yaml:727-732`, the end of the `belief_revision.enabled` row and the start of `ci_divergences:`):
```yaml
    trial of issue 2074, so no profile arms it; supported cannot (research-treatment). The Captain decides when the
    trial starts.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```
REPLACE:
```yaml
    trial of issue 2074, so no profile arms it; supported cannot (research-treatment). The Captain decides when the
    trial starts.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: cognitive_journal.crew_attention_shadow
  kind: research-treatment
  profiles: []
  evidence_to_promote: tests/test_ad1393_s3a_shadow_attention_policy.py::test_a_captain_post_routed_by_the_router_lands_in_the_shadow_table
    -- armed, the wiring's own shadow observes the notices a real Ward Room router builds for a Captain post and one
    flush writes their decisions to the cognitive journal's crew_attention_shadow table;
    tests/test_ad1393_s3a_shadow_attention_policy.py::test_router_dispatch_is_identical_with_the_shadow_absent_on_dropping_or_raising
    and tests/test_ad1393_s3a_shadow_attention_policy.py::test_proactive_think_is_identical_with_the_shadow_absent_on_dropping_or_raising
    -- the router and the proactive loop dispatch the same notices and thinks with the shadow absent, on, dropping
    everything or raising. Arming it starts the shadow week of issue 1973, a measurement for the attention budget
    epic (issue 1972), so no profile arms it; supported cannot (research-treatment). The Captain decides when the
    week starts.
  external_dependency: null
  requires: []
  conflicts_with: []
ci_divergences:
```

Then `check_config_profiles.py --check` exits 0 (`classified=62, frozen=172, default-OFF flags=234`).

### Section 3: regenerated configuration documents

Run, and commit what they write (the diff is the reviewed artifact; neither file is edited by hand):
```
d:/ProbOS/.venv/Scripts/python.exe scripts/gen_config_reference.py
d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --update-baseline
```
Expected (Revision 1: measured on the built candidate against this base), and nothing else:
- `docs/development/config-reference.md`, +1/-0: one row under `## cognitive_journal`, after `config-reference.md:2353`: `| \`crew_attention_shadow\` | \`bool\` | \`False\` | ... |` with the field's description.
- `docs/development/config-facade-baseline.yaml`, +6/-5, all from the one field:
  - `:50` `surface_counts.canonical_dump_leaves` 1914 to 1915;
  - `:51` `surface_counts.field_definitions` 1916 to 1917;
  - `:56` `canonical_dump_sha256` changes;
  - `:1184` the `schema_sha256` of `CognitiveJournalConfig` changes;
  - after `:1189`, the new row `- {default: 'False', name: crew_attention_shadow}`;
  - `:3488` the `schema_sha256` of `SystemConfig` changes.

Then `gen_config_reference.py --check` and `check_config_facade.py --check` exit 0. Any other line those commands change is a hard stop (report it; another lane's config change is not this slice's to commit).

### Section 4: `src/probos/cognitive/journal.py`

SEARCH (matches once: `journal.py:225-228`):
```python
CREATE INDEX IF NOT EXISTS idx_cycle_posts_cycle ON cycle_posts(cycle_id);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_created_at ON cycle_posts(created_at);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_thread ON cycle_posts(thread_id);
"""
```
REPLACE:
```python
CREATE INDEX IF NOT EXISTS idx_cycle_posts_cycle ON cycle_posts(cycle_id);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_created_at ON cycle_posts(created_at);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_thread ON cycle_posts(thread_id);
"""


# AD-1393 S3a (#1973): the shadow attention policy's decision on each would-be cycle (net-new table). Ids, classes, a
# decision, a reason and an estimated token cost only; no text of a post, a prompt or a reply.
_SCHEMA_CREW_ATTENTION_SHADOW = """
CREATE TABLE IF NOT EXISTS crew_attention_shadow (
    at                 REAL NOT NULL,
    seam               TEXT NOT NULL,
    agent_id           TEXT NOT NULL,
    cause              TEXT NOT NULL,
    sub_kind           TEXT NOT NULL DEFAULT '',
    intent_id          TEXT NOT NULL DEFAULT '',
    thread_id          TEXT NOT NULL DEFAULT '',
    trigger_post_id    TEXT NOT NULL DEFAULT '',
    trigger_author_id  TEXT NOT NULL DEFAULT '',
    duty_id            TEXT NOT NULL DEFAULT '',
    decision           TEXT NOT NULL,
    reason             TEXT NOT NULL,
    cost_tokens        INTEGER NOT NULL DEFAULT 0,
    params             TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_at ON crew_attention_shadow(at);
CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_thread ON crew_attention_shadow(thread_id);
"""
```

SEARCH (matches once: `journal.py:299-301`):
```python
        # AD-1393 S1b: which cycle made each Ward Room post (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CYCLE_POSTS)
        await self._db.commit()
```
REPLACE:
```python
        # AD-1393 S1b: which cycle made each Ward Room post (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CYCLE_POSTS)
        # AD-1393 S3a: the shadow attention policy's decisions (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CREW_ATTENTION_SHADOW)
        await self._db.commit()
```

SEARCH (matches once: `journal.py:454-458`):
```python
                deleted += cursor.rowcount

        if deleted > 0:
            await self._db.commit()
            logger.info("CognitiveJournal pruned: %d entries removed", deleted)
```
REPLACE:
```python
                deleted += cursor.rowcount

        # AD-1393 S3a: the same retention and row cap for crew_attention_shadow, oldest first
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM crew_attention_shadow WHERE at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM crew_attention_shadow")
            row = await cursor.fetchone()
            total_shadow = row[0] if row else 0
            if total_shadow > max_rows:
                excess = total_shadow - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM crew_attention_shadow WHERE rowid IN "
                    "(SELECT rowid FROM crew_attention_shadow ORDER BY at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        if deleted > 0:
            await self._db.commit()
            logger.info("CognitiveJournal pruned: %d entries removed", deleted)
```

SEARCH (matches once: `journal.py:617-621`):
```python
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S1b: cycle post record failed", exc_info=True)

    async def get_recent_chain_traces(
```
REPLACE:
```python
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S1b: cycle post record failed", exc_info=True)

    async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int:
        """AD-1393 S3a (#1973): append the shadow attention policy's buffered rows; returns how many were written.

        Each row is a dict holding the table's 14 columns (``crew_attention_policy.shadow_row``). One ``executemany`` and
        one commit. Returns 0 without a started journal or without rows, and 0 (logged at DEBUG) when the write raises an
        Exception.
        """
        if not self._db or not rows:
            return 0
        try:
            await self._db.executemany(
                """INSERT INTO crew_attention_shadow
                   (at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id,
                    duty_id, decision, reason, cost_tokens, params)
                   VALUES (:at, :seam, :agent_id, :cause, :sub_kind, :intent_id, :thread_id, :trigger_post_id,
                           :trigger_author_id, :duty_id, :decision, :reason, :cost_tokens, :params)""",
                rows,
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S3a: crew attention shadow record failed", exc_info=True)
            return 0
        return len(rows)

    async def get_recent_chain_traces(
```

### Section 5: new `src/probos/cognitive/crew_attention_policy.py`

```python
"""AD-1393 S3a (#1973): the crew attention policy, evaluated in shadow: what the three-class budget (AD-1395) and the
reaction admission rules (AD-1396) would decide for one would-be cognitive cycle.

``AttentionPolicy.evaluate(ledger, would_be)`` reads an ``AttentionLedger`` and returns a ``Decision``;
``AttentionLedger.record(would_be, decision)`` then updates the ledger. Neither does I/O, reads a clock or awaits: the
time is the would-be cycle's ``at``. The online shadow (``crew_attention_shadow``) and the replay (AD-1393 S3b) make the
same two calls, so a replay of recorded inputs with the same parameters gives the same decisions.

The ledger is counterfactual: it charges a cycle's cost only when the decision is ``admit``, as an enforcing scheduler
would; the real cycle runs whatever the decision. The parameters are provisional (``PARAMS_VERSION``), starting points
for the shadow data to set. Not built here: digest delivery, lag repayment, extensions and ship conditions.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, fields, replace
from typing import Any, Final

from probos.cognitive.cycle_cause import CAUSE_CALL, CAUSE_DUTY, CAUSE_FREE, CAUSE_PRIORITY, CAUSE_REACTION

DECISION_ADMIT: Final = "admit"
DECISION_DEFER: Final = "defer"
DECISION_DIGEST: Final = "digest"
DECISION_DROP: Final = "drop"
DECISIONS: Final = (DECISION_ADMIT, DECISION_DEFER, DECISION_DIGEST, DECISION_DROP)

REASON_BYPASS: Final = "bypass"
REASON_DUTY: Final = "duty"
REASON_FREE_FLOOR: Final = "free_floor"
REASON_FREE_BORROW: Final = "free_borrow"
REASON_REACTION: Final = "reaction"
REASON_PRIORITY_LANE: Final = "priority_lane"
REASON_LOOP_SIGNATURE: Final = "loop_signature"
REASON_REACTION_TO_REACTION: Final = "reaction_to_reaction"
REASON_ONCE_PER_THREAD: Final = "once_per_thread"
REASON_REACTION_BUCKET: Final = "reaction_bucket"
REASON_PRIORITY_BUCKET: Final = "priority_bucket"
REASON_UNCLASSED: Final = "unclassed"

BUCKET_REACTION: Final = "reaction"
BUCKET_PRIORITY: Final = "priority"
#: The priority sub-kinds that draw on the small priority bucket; the others bypass.
PRIORITY_LANE_SUB_KINDS: Final = ("mention", "crew_dm")
#: The author id of the Captain's posts; a trigger by it, or by no one, is not an agent's.
CAPTAIN_AUTHOR: Final = "captain"
#: Stored on each shadow row: the parameter set the decision was made with.
PARAMS_VERSION: Final = "provisional-1"
#: A map keyed by thread holds at most this many keys; the key written longest ago is dropped first.
MAX_KEYS: Final = 10_000
#: The largest value any ``ShadowParams`` field takes: tokens, tokens an hour, seconds, a share or a count. The
#: defaults are at most 260,000; at this bound every product the ledger computes stays a finite float.
MAX_PARAMETER: Final = 10**12
#: The columns of a ``crew_attention_shadow`` row, in table order.
SHADOW_COLUMNS: Final = (
    "at", "seam", "agent_id", "cause", "sub_kind", "intent_id", "thread_id", "trigger_post_id", "trigger_author_id",
    "duty_id", "decision", "reason", "cost_tokens", "params",
)


@dataclass(frozen=True)
class ShadowParams:
    """The policy's parameters; provisional values (see the AD-1393 S3a contract, D3). Raises ValueError for a value
    that is not an int or a float (a bool is neither), a value outside 0 to ``MAX_PARAMETER`` (a NaN or an infinite
    float is outside), a ``free_floor`` above 1 or a ``loop_max_notices`` below 1."""

    reaction_cost_tokens: int = 52_000
    priority_cost_tokens: int = 52_000
    proactive_cost_tokens: int = 23_000
    reaction_tokens_per_hour: int = 174_000
    reaction_burst_tokens: int = 260_000
    priority_tokens_per_hour: int = 52_000
    priority_burst_tokens: int = 156_000
    free_floor: float = 0.2
    spend_window_seconds: float = 86_400.0
    thread_window_seconds: float = 600.0
    chain_window_seconds: float = 600.0
    loop_window_seconds: float = 300.0
    loop_max_notices: int = 20

    def __post_init__(self) -> None:
        for item in fields(self):
            value = getattr(self, item.name)
            if type(value) not in (int, float) or not 0 <= value <= MAX_PARAMETER:
                raise ValueError(f"{item.name} must be a number from 0 to {MAX_PARAMETER}, not {value!r}")
        if self.free_floor > 1.0:
            raise ValueError("free_floor must be at most 1")
        if self.loop_max_notices < 1:
            raise ValueError("loop_max_notices must be at least 1")

    def with_overrides(self, overrides: Mapping[str, object]) -> ShadowParams:
        """These parameters with ``overrides`` applied. Raises ValueError for a name that is not a parameter, a value
        for an int parameter that is not exactly an int, or a value the parameters refuse."""
        kinds = {item.name: item.type for item in fields(self)}
        for name, value in overrides.items():
            if name not in kinds:
                raise ValueError(f"unknown parameter {name!r}")
            if kinds[name] == "int" and type(value) is not int:
                raise ValueError(f"{name} must be an int, not {value!r}")
        return replace(self, **dict(overrides))


@dataclass(frozen=True)
class WouldBe:
    """One would-be cycle: who, when, its cause (``classify_cause``'s) and the ids of what set it off.

    ``cost_tokens`` None charges the parameters' estimate for the class; a replay may set a measured cost.
    """

    at: float
    agent_id: str
    cause: str
    sub_kind: str = ""
    intent_id: str = ""
    thread_id: str = ""
    trigger_post_id: str = ""
    trigger_author_id: str = ""
    duty_id: str = ""
    cost_tokens: int | None = None

    @property
    def by_agent(self) -> bool:
        """True when the trigger's author is an agent: neither the Captain nor no one."""
        return self.trigger_author_id not in ("", CAPTAIN_AUTHOR)


@dataclass(frozen=True)
class Decision:
    """The policy's word and reason; an ``admit`` charges ``cost_tokens`` to ``cls`` and draws them from ``bucket``."""

    decision: str
    reason: str
    cls: str = ""
    cost_tokens: int = 0
    bucket: str = ""


def _put(store: dict[Any, Any], key: Any, value: Any) -> None:
    store.pop(key, None)
    store[key] = value
    if len(store) > MAX_KEYS:
        del store[next(iter(store))]


class AttentionLedger:
    """What the policy reads. Per agent: admitted spend by class over ``spend_window_seconds`` and two token buckets.
    Per thread: reaction would-bes of any decision over ``loop_window_seconds``, and per (thread, agent) the time of the
    latest reaction would-be and of the latest admitted reaction. Reads expire old entries and change no answer."""

    def __init__(self, params: ShadowParams) -> None:
        self._params = params
        self._spend: dict[str, deque[tuple[float, str, int]]] = {}
        self._sums: dict[str, dict[str, int]] = {}
        self._buckets: dict[tuple[str, str], tuple[float, float]] = {}
        self._thread_notices: dict[str, deque[float]] = {}
        self._last_reaction: dict[tuple[str, str], float] = {}
        self._last_admitted: dict[tuple[str, str], float] = {}

    def _expire(self, agent_id: str, now: float) -> dict[str, int]:
        spend = self._spend.setdefault(agent_id, deque())
        sums = self._sums.setdefault(agent_id, {})
        horizon = now - self._params.spend_window_seconds
        while spend and spend[0][0] < horizon:
            _, cls, tokens = spend.popleft()
            sums[cls] -= tokens
        return sums

    def spent(self, agent_id: str, cls: str, now: float) -> int:
        """The agent's admitted tokens of ``cls`` in the window ending at ``now``."""
        return self._expire(agent_id, now).get(cls, 0)

    def total_spent(self, agent_id: str, now: float) -> int:
        """The agent's admitted tokens of every class in the window ending at ``now``."""
        return sum(self._expire(agent_id, now).values())

    def bucket_level(self, agent_id: str, bucket: str, now: float) -> float:
        """The tokens in the agent's ``bucket`` at ``now``: full at first, refilled at its hourly rate up to its burst."""
        p = self._params
        rate, burst = (
            (p.priority_tokens_per_hour, p.priority_burst_tokens) if bucket == BUCKET_PRIORITY
            else (p.reaction_tokens_per_hour, p.reaction_burst_tokens)
        )
        level, at = self._buckets.get((agent_id, bucket), (float(burst), now))
        return min(float(burst), level + rate * max(0.0, now - at) / 3600.0)

    def thread_notices(self, thread_id: str, now: float) -> int:
        """The thread's reaction would-bes, of any decision, in the loop window ending at ``now``."""
        notices = self._thread_notices.get(thread_id)
        if notices is None:
            return 0
        horizon = now - self._params.loop_window_seconds
        while notices and notices[0] < horizon:
            notices.popleft()
        return len(notices)

    def reacted_within(self, thread_id: str, agent_id: str, now: float, seconds: float) -> bool:
        """Whether the agent had a reaction would-be, of any decision, in the thread within ``seconds`` before ``now``."""
        at = self._last_reaction.get((thread_id, agent_id))
        return at is not None and now - at <= seconds

    def admitted_within(self, thread_id: str, agent_id: str, now: float, seconds: float) -> bool:
        """Whether the agent had an admitted reaction in the thread within ``seconds`` before ``now``."""
        at = self._last_admitted.get((thread_id, agent_id))
        return at is not None and now - at <= seconds

    def record(self, would_be: WouldBe, decision: Decision) -> None:
        """Charge an admitted decision and remember a reaction would-be."""
        now, agent_id = would_be.at, would_be.agent_id
        admitted = decision.decision == DECISION_ADMIT
        if admitted and decision.cls:
            sums = self._expire(agent_id, now)
            self._spend[agent_id].append((now, decision.cls, decision.cost_tokens))
            sums[decision.cls] = sums.get(decision.cls, 0) + decision.cost_tokens
            if decision.bucket:
                level = self.bucket_level(agent_id, decision.bucket, now)
                self._buckets[(agent_id, decision.bucket)] = (level - decision.cost_tokens, now)
        if would_be.cause == CAUSE_REACTION and would_be.thread_id:
            key = (would_be.thread_id, agent_id)
            notices = self._thread_notices.get(would_be.thread_id) or deque()
            notices.append(now)
            _put(self._thread_notices, would_be.thread_id, notices)
            _put(self._last_reaction, key, now)
            if admitted:
                _put(self._last_admitted, key, now)


class AttentionPolicy:
    """The rules of the AD-1393 S3a contract (D4), in order, at ``params``."""

    def __init__(self, params: ShadowParams) -> None:
        self.params = params

    def _cost(self, would_be: WouldBe, estimate: int) -> int:
        return estimate if would_be.cost_tokens is None else would_be.cost_tokens

    def evaluate(self, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
        """The decision on ``would_be`` given ``ledger``; reads the ledger and changes nothing."""
        p, cause, now, agent = self.params, would_be.cause, would_be.at, would_be.agent_id
        if cause == CAUSE_PRIORITY and would_be.sub_kind in PRIORITY_LANE_SUB_KINDS:
            cost = self._cost(would_be, p.priority_cost_tokens)
            if ledger.bucket_level(agent, BUCKET_PRIORITY, now) < cost:
                return Decision(DECISION_DEFER, REASON_PRIORITY_BUCKET, CAUSE_PRIORITY, cost)
            return Decision(DECISION_ADMIT, REASON_PRIORITY_LANE, CAUSE_PRIORITY, cost, BUCKET_PRIORITY)
        if cause in (CAUSE_PRIORITY, CAUSE_CALL):
            return Decision(DECISION_ADMIT, REASON_BYPASS, CAUSE_PRIORITY, self._cost(would_be, p.priority_cost_tokens))
        if cause == CAUSE_FREE:
            cost = self._cost(would_be, p.proactive_cost_tokens)
            if would_be.sub_kind == "game":
                return Decision(DECISION_ADMIT, REASON_BYPASS, CAUSE_FREE, cost)
            total = ledger.total_spent(agent, now)
            below = total == 0 or ledger.spent(agent, CAUSE_FREE, now) < p.free_floor * total
            return Decision(DECISION_ADMIT, REASON_FREE_FLOOR if below else REASON_FREE_BORROW, CAUSE_FREE, cost)
        if cause == CAUSE_DUTY:
            return Decision(DECISION_ADMIT, REASON_DUTY, CAUSE_DUTY, self._cost(would_be, p.proactive_cost_tokens))
        if cause == CAUSE_REACTION:
            cost = self._cost(would_be, p.reaction_cost_tokens)
            thread = would_be.thread_id
            if thread:
                if ledger.thread_notices(thread, now) >= p.loop_max_notices:
                    return Decision(DECISION_DROP, REASON_LOOP_SIGNATURE, CAUSE_REACTION, cost)
                if would_be.by_agent and ledger.reacted_within(
                    thread, would_be.trigger_author_id, now, p.chain_window_seconds,
                ):
                    return Decision(DECISION_DIGEST, REASON_REACTION_TO_REACTION, CAUSE_REACTION, cost)
                if ledger.admitted_within(thread, agent, now, p.thread_window_seconds):
                    return Decision(DECISION_DEFER, REASON_ONCE_PER_THREAD, CAUSE_REACTION, cost)
            if ledger.bucket_level(agent, BUCKET_REACTION, now) < cost:
                return Decision(DECISION_DEFER, REASON_REACTION_BUCKET, CAUSE_REACTION, cost)
            return Decision(DECISION_ADMIT, REASON_REACTION, CAUSE_REACTION, cost, BUCKET_REACTION)
        return Decision(DECISION_ADMIT, REASON_UNCLASSED)


def would_be_from_cause(cause: Any, *, agent_id: str, at: float) -> WouldBe:
    """The would-be cycle of ``agent_id`` at ``at`` whose cause is ``cause`` (a ``cycle_cause.CycleCause``)."""
    return WouldBe(
        at=at, agent_id=agent_id, cause=cause.cause, sub_kind=cause.sub_kind, intent_id=cause.intent_id,
        thread_id=cause.trigger_thread_id, trigger_post_id=cause.trigger_post_id,
        trigger_author_id=cause.trigger_author_id, duty_id=cause.duty_id,
    )


def shadow_row(would_be: WouldBe, decision: Decision, *, seam: str, params_version: str) -> dict[str, Any]:
    """The ``crew_attention_shadow`` row of one decision (``SHADOW_COLUMNS``)."""
    return {
        "at": would_be.at, "seam": seam, "agent_id": would_be.agent_id, "cause": would_be.cause,
        "sub_kind": would_be.sub_kind, "intent_id": would_be.intent_id, "thread_id": would_be.thread_id,
        "trigger_post_id": would_be.trigger_post_id, "trigger_author_id": would_be.trigger_author_id,
        "duty_id": would_be.duty_id, "decision": decision.decision, "reason": decision.reason,
        "cost_tokens": decision.cost_tokens, "params": params_version,
    }


def would_be_from_row(row: Mapping[str, Any]) -> WouldBe:
    """The would-be cycle a ``crew_attention_shadow`` row records (its estimate is charged again on replay)."""
    return WouldBe(
        at=row["at"], agent_id=row["agent_id"], cause=row["cause"], sub_kind=row["sub_kind"],
        intent_id=row["intent_id"], thread_id=row["thread_id"], trigger_post_id=row["trigger_post_id"],
        trigger_author_id=row["trigger_author_id"], duty_id=row["duty_id"],
    )
```

### Section 6: new `src/probos/cognitive/crew_attention_shadow.py`

```python
"""AD-1393 S3a (#1973): the crew attention policy online, in shadow: one decision per would-be cycle at two seams,
recorded in the cognitive journal and changing nothing.

``observe_attention(shadow, intent, seam=...)`` is the statement the Ward Room router and the proactive loop add: for an
exact ``CrewAttentionShadow`` it calls ``observe``; for None or any other object it does nothing. ``observe`` classifies
the intent with ``cycle_cause.classify_cause``, evaluates ``AttentionPolicy`` on the ledger, records the decision in the
ledger and appends one row to a bounded buffer. It awaits nothing, does no I/O and returns None, so the seam has no
result to act on. It contains every ``Exception``: each is counted in ``failures``, the first logged at WARNING and later
ones at DEBUG. ``run`` writes the buffer through the journal every ``FLUSH_INTERVAL_SECONDS``; a write the journal does
not complete is counted in ``lost``, and rows still buffered when the task is cancelled at shutdown are not written.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import deque
from collections.abc import Callable
from typing import Any, Final

from probos.cognitive.crew_attention_policy import (
    PARAMS_VERSION,
    AttentionLedger,
    AttentionPolicy,
    ShadowParams,
    shadow_row,
    would_be_from_cause,
)
from probos.cognitive.cycle_cause import classify_cause
from probos.cognitive.journal import CognitiveJournal

logger = logging.getLogger(__name__)

ATTENTION_SEAM_WARD_ROOM: Final = "ward_room"
ATTENTION_SEAM_PROACTIVE: Final = "proactive"
FLUSH_INTERVAL_SECONDS: Final = 30.0
#: Rows waiting for the next flush; past this the oldest is dropped (counted in ``dropped``).
MAX_BUFFERED_ROWS: Final = 10_000


class CrewAttentionShadow:
    """The shadow policy's state: its parameters, policy, ledger and the rows waiting to be written."""

    def __init__(
        self,
        *,
        journal: CognitiveJournal,
        params: ShadowParams | None = None,
        policy: AttentionPolicy | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._journal = journal
        self._params = params or ShadowParams()
        self._policy = policy or AttentionPolicy(self._params)
        self._ledger = AttentionLedger(self._params)
        self._clock = clock
        self._buffer: deque[dict[str, Any]] = deque()
        self._counts = {"observed": 0, "dropped": 0, "failures": 0, "written": 0, "lost": 0}

    def observe(self, intent: object, *, seam: str) -> None:
        """Evaluate and buffer the would-be cycle ``intent`` starts for its target agent; an intent without a str
        target agent is passed over. Returns None; contains every Exception."""
        try:
            agent_id = getattr(intent, "target_agent_id", None)
            if type(agent_id) is not str or not agent_id:
                return
            would_be = would_be_from_cause(classify_cause(intent), agent_id=agent_id, at=self._clock())
            decision = self._policy.evaluate(self._ledger, would_be)
            self._ledger.record(would_be, decision)
            if len(self._buffer) >= MAX_BUFFERED_ROWS:
                self._buffer.popleft()
                self._counts["dropped"] += 1
            self._buffer.append(shadow_row(would_be, decision, seam=seam, params_version=PARAMS_VERSION))
            self._counts["observed"] += 1
        except Exception:
            self._counts["failures"] += 1
            log = logger.warning if self._counts["failures"] == 1 else logger.debug
            log("AD-1393 S3a: the shadow attention policy failed on a would-be cycle; dispatch goes on", exc_info=True)

    async def flush(self) -> int:
        """Write the buffered rows through the journal; returns how many it wrote."""
        if not self._buffer:
            return 0
        rows = list(self._buffer)
        self._buffer.clear()
        written = await self._journal.record_crew_attention_shadow(rows)
        self._counts["written"] += written
        self._counts["lost"] += len(rows) - written
        return written

    async def run(self, interval: float = FLUSH_INTERVAL_SECONDS) -> None:
        """Flush every ``interval`` seconds until cancelled (AD-824: the shutdown sweep cancels it)."""
        try:
            while True:
                await asyncio.sleep(interval)
                try:
                    await self.flush()
                except Exception:
                    logger.debug("AD-1393 S3a: crew attention shadow flush failed", exc_info=True)
        except asyncio.CancelledError:
            logger.debug("AD-1393 S3a: crew attention shadow flush loop cancelled")
            raise

    def stats(self) -> dict[str, int]:
        """Counts since start: observed, dropped, failures, written, lost, and the rows buffered now."""
        return {**self._counts, "buffered": len(self._buffer)}


def observe_attention(shadow: object, intent: object, *, seam: str) -> None:
    """The statement a seam adds: ``shadow.observe`` for an exact ``CrewAttentionShadow``, else nothing. Returns None."""
    if type(shadow) is CrewAttentionShadow:
        shadow.observe(intent, seam=seam)
```

### Section 7: `src/probos/ward_room_router.py`

SEARCH (matches once: `ward_room_router.py:16-19`):
```python
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_WARD_ROOM, active_stop
from probos.crew_utils import is_crew_agent
from probos.mesh.intent import IntentAuthorizationDenied
```
REPLACE:
```python
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_WARD_ROOM, active_stop
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_WARD_ROOM, observe_attention  # AD-1393 S3a
from probos.crew_utils import is_crew_agent
from probos.mesh.intent import IntentAuthorizationDenied
```

SEARCH (matches once: `ward_room_router.py:21-23`):
```python
if TYPE_CHECKING:
    from probos.admission import AdmissionService
    from probos.agent_stop import AgentStopService, StopRecord
```
REPLACE:
```python
if TYPE_CHECKING:
    from probos.admission import AdmissionService
    from probos.agent_stop import AgentStopService, StopRecord
    from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
```

SEARCH (matches once: `ward_room_router.py:75-76`):
```python
    # AD-1346 M3c: the shadow admission service, handed in beside the stop; None (the class default) shadows nothing.
    _admission: "AdmissionService | None" = None
```
REPLACE:
```python
    # AD-1346 M3c: the shadow admission service, handed in beside the stop; None (the class default) shadows nothing.
    _admission: "AdmissionService | None" = None
    # AD-1393 S3a (#1973): the shadow attention policy; None (the class default) observes nothing.
    _attention_shadow: "CrewAttentionShadow | None" = None
```

SEARCH (matches once: `ward_room_router.py:93-95`):
```python
        agent_stops: "AgentStopService | None" = None,
        admission: "AdmissionService | None" = None,
    ) -> None:
```
REPLACE:
```python
        agent_stops: "AgentStopService | None" = None,
        admission: "AdmissionService | None" = None,
        attention_shadow: "CrewAttentionShadow | None" = None,
    ) -> None:
```

SEARCH (matches once: `ward_room_router.py:108-109`):
```python
        self._agent_stops = agent_stops
        self._admission = admission
```
REPLACE:
```python
        self._agent_stops = agent_stops
        self._admission = admission
        self._attention_shadow = attention_shadow
```

SEARCH (matches once: `ward_room_router.py:775-777`):
```python
                ttl_seconds=120.0 if is_captain else 30.0,
            )
            eligible.append((agent_id, intent))
```
REPLACE:
```python
                ttl_seconds=120.0 if is_captain else 30.0,
            )
            # AD-1393 S3a (#1973): the shadow attention policy's decision on this notice; it awaits nothing and its
            # result is not read, so the notice below is the same with the shadow on or off.
            observe_attention(self._attention_shadow, intent, seam=ATTENTION_SEAM_WARD_ROOM)
            eligible.append((agent_id, intent))
```

### Section 8: `src/probos/proactive.py`

SEARCH (matches once: `proactive.py:32-33`):
```python
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_PROACTIVE, active_stop
```
REPLACE:
```python
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_PROACTIVE, active_stop
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_PROACTIVE, observe_attention  # AD-1393 S3a
```

SEARCH (matches once: `proactive.py:1467-1472`):
```python
                    } if duty else None,
                },
                target_agent_id=agent.id,
            )

            # AD-576b: tight in-cycle retry on transient LLM errors before
```
REPLACE:
```python
                    } if duty else None,
                },
                target_agent_id=agent.id,
            )
            # AD-1393 S3a (#1973): the shadow attention policy's decision on this think (duty or free time); it awaits
            # nothing and its result is not read, so the think below is the same with the shadow on or off.
            observe_attention(getattr(rt, "crew_attention_shadow", None), intent, seam=ATTENTION_SEAM_PROACTIVE)

            # AD-576b: tight in-cycle retry on transient LLM errors before
```

`rt` is `self._runtime`, bound at `proactive.py:1415` and again at `:1441`; the `getattr` default reads None for a runtime built without the attribute (a `MagicMock(spec=ProbOSRuntime)` in tests raises AttributeError for it, which `getattr` turns into None).

### Section 9: `src/probos/startup/finalize.py`

SEARCH (matches once: `finalize.py:4483-4488`):
```python
    runtime.add_event_listener(cycle_post_listener(journal), event_types=CYCLE_POST_EVENT_TYPES)
    logger.info("AD-1393 S1b: Ward Room posts and threads are recorded with the cycle that made them")
    return True


async def finalize_startup(
```
REPLACE:
```python
    runtime.add_event_listener(cycle_post_listener(journal), event_types=CYCLE_POST_EVENT_TYPES)
    logger.info("AD-1393 S1b: Ward Room posts and threads are recorded with the cycle that made them")
    return True


def _wire_crew_attention_shadow(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1393 S3a (#1973): the shadow attention policy, when ``cognitive_journal.crew_attention_shadow`` is True.

    Builds a ``CrewAttentionShadow`` on the runtime's journal when ``type(journal)`` is ``CognitiveJournal`` or a
    subclass of it (a ``MagicMock``, even one built with ``spec=CognitiveJournal``, is not), sets
    ``runtime.crew_attention_shadow`` (None otherwise, which the proactive loop reads) and spawns its flush loop in the
    AD-824 background registry. Returns the shadow for the Ward Room router's constructor, or None.
    """
    from probos.cognitive.crew_attention_shadow import FLUSH_INTERVAL_SECONDS, CrewAttentionShadow
    from probos.cognitive.journal import CognitiveJournal

    runtime.crew_attention_shadow = None
    journal = getattr(runtime, "cognitive_journal", None)
    if config.cognitive_journal.crew_attention_shadow is not True or not issubclass(type(journal), CognitiveJournal):
        return None
    shadow = CrewAttentionShadow(journal=journal)
    runtime.crew_attention_shadow = shadow
    runtime._spawn_background(shadow.run(FLUSH_INTERVAL_SECONDS), name="crew-attention-shadow-flush")
    logger.info("AD-1393 S3a: the shadow attention policy is on; it records decisions and changes no dispatch")
    return shadow


async def finalize_startup(
```

Revision 3: the call goes before the proactive loop's block, not before the router (D9). SEARCH (matches once: `finalize.py:4665-4667` on the batch tip, before the block above is applied; `:4687-4689` after it):
```python
        logger.info("BF-246: LLM health probe started (interval=%.0fs)", probe_interval)

    # --- Proactive Cognitive Loop (Phase 28b) ---
```
REPLACE:
```python
        logger.info("BF-246: LLM health probe started (interval=%.0fs)", probe_interval)

    # --- AD-1393 S3a (#1973): the shadow attention policy, before the proactive loop's first cycle and the router ---
    # The loop's first cycle runs as soon as this function next awaits after its start(), so the proactive seam must
    # find runtime.crew_attention_shadow already set; the router below takes the same instance.
    _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)

    # --- Proactive Cognitive Loop (Phase 28b) ---
```

The line `# --- AD-515: Create extracted service instances ---` (`finalize.py:5913` on the batch tip) and the imports after it are unchanged (Revision 2's block before it is withdrawn).

SEARCH (matches once: `finalize.py:5933-5935`):
```python
            agent_stops=getattr(runtime, "agent_stops", None),
            admission=getattr(runtime, "admission_service", None),  # AD-1346 M3c: the Ward Room's shadow statement; None shadows nothing
        )
```
REPLACE:
```python
            agent_stops=getattr(runtime, "agent_stops", None),
            admission=getattr(runtime, "admission_service", None),  # AD-1346 M3c: the Ward Room's shadow statement; None shadows nothing
            attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing
        )
```

`_attention_shadow` is bound by a direct statement of `finalize_startup`, before the proactive block (`finalize.py:4667` on the batch tip) and so before the `if runtime.ward_room:` block (`:5919`), so it exists whether or not the proactive loop or the router is built. The flush task is spawned at that point into the AD-824 registry (`runtime._background_tasks`, created in `ProbOSRuntime.__init__`), which the shutdown sweep cancels as before.

### Section 10: new `tests/test_ad1393_s3a_shadow_attention_policy.py`

The file registers no shared pytest state; the journal ends with its own `stop()`, and second connections are `aiosqlite.connect` async context managers; spawned tasks are cancelled and gathered. The substrings the public-text scan rejects stay out of the file.

```python
"""AD-1393 S3a (#1973): the shadow attention policy, its table and its two hooks; dispatch is the same on or off.

P tests use the pure policy and ledger with explicit times. A real ``CognitiveJournal`` on ``tmp_path`` is read back
through a second connection. The router is built as ``tests/test_bf236_dispatch_dedup_gate.py`` builds it and the
proactive loop as ``tests/test_duty_schedule.py`` does. No LLM runs, nothing sleeps, no live data is read.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiosqlite
import pytest

from probos.cognitive import crew_attention_policy as policy_module
from probos.cognitive import crew_attention_shadow as shadow_module
from probos.cognitive.crew_attention_policy import (
    PARAMS_VERSION,
    AttentionLedger,
    AttentionPolicy,
    Decision,
    ShadowParams,
    WouldBe,
    shadow_row,
    would_be_from_cause,
    would_be_from_row,
)
from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
from probos.cognitive.cycle_cause import classify_cause
from probos.cognitive.journal import CognitiveJournal
from probos.config import SystemConfig
from probos.crew_profile import Rank
from probos.duty_schedule import DutyScheduleTracker
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_crew_attention_shadow, finalize_startup
from probos.substrate.agent import BaseAgent
from probos.types import IntentMessage
from probos.ward_room_router import WardRoomRouter

P = ShadowParams()


def _wb(at: float, cause: str, *, agent: str = "a1", sub_kind: str = "", thread: str = "", author: str = "") -> WouldBe:
    return WouldBe(at=at, agent_id=agent, cause=cause, sub_kind=sub_kind, thread_id=thread, trigger_author_id=author)


def _run(policy: AttentionPolicy, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
    decision = policy.evaluate(ledger, would_be)
    ledger.record(would_be, decision)
    return decision


def _fresh(params: ShadowParams = P) -> tuple[AttentionPolicy, AttentionLedger]:
    return AttentionPolicy(params), AttentionLedger(params)


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


async def _shadow_rows(tmp_path: Path) -> list[dict[str, Any]]:
    async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM crew_attention_shadow ORDER BY at, rowid")
        return [dict(row) for row in await cursor.fetchall()]


def _notice(agent: str, *, author: str = "a0", captain: bool = False, thread: str = "t1") -> IntentMessage:
    return IntentMessage(intent="ward_room_notification", target_agent_id=agent, params={
        "thread_id": thread, "author_id": author, "is_captain": captain, "was_mentioned": False,
        "is_dm_channel": False, "trigger_post_id": "p1",
    })


class _DropAll(AttentionPolicy):
    def evaluate(self, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
        return Decision("drop", "test_drop_all")


class _Raising(AttentionPolicy):
    def evaluate(self, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
        raise RuntimeError("policy raised")


class _StuckJournal(CognitiveJournal):
    """A journal whose write waits on an event nobody sets."""

    async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int:
        await asyncio.Event().wait()
        return 0


def _variants() -> dict[str, Any]:
    stuck = _StuckJournal(db_path=None)
    return {
        "absent": None,
        "on": CrewAttentionShadow(journal=stuck),
        "drop_all": CrewAttentionShadow(journal=stuck, policy=_DropAll(P)),
        "raising": CrewAttentionShadow(journal=stuck, policy=_Raising(P)),
    }


# -- P: the pure policy and ledger -------------------------------------------------------------------------------


@pytest.mark.parametrize(("cause", "sub_kind"), [("priority", "captain"), ("priority", "dm"), ("call", "")])
def test_the_captain_a_dm_and_a_call_bypass_and_are_charged_to_priority(cause: str, sub_kind: str) -> None:
    policy, ledger = _fresh()
    for n in range(10):
        decision = _run(policy, ledger, _wb(float(n), cause, sub_kind=sub_kind))
        assert (decision.decision, decision.reason, decision.cls, decision.bucket) == ("admit", "bypass", "priority", "")
    assert ledger.spent("a1", "priority", 10.0) == 10 * P.priority_cost_tokens


def test_mentions_and_crew_dms_draw_on_a_small_bucket_that_refills() -> None:
    policy, ledger = _fresh()
    # One instant: the third finds exactly its cost in the bucket (admitted), the fourth none; an hour refills one cost.
    words = [_run(policy, ledger, _wb(0.0, "priority", sub_kind=("mention", "crew_dm")[n % 2])).reason
             for n in range(4)]
    assert words == ["priority_lane"] * 3 + ["priority_bucket"]
    assert ledger.spent("a1", "priority", 0.0) == 3 * P.priority_cost_tokens  # the deferred fourth is not charged
    assert _run(policy, ledger, _wb(3600.0, "priority", sub_kind="mention")).decision == "admit"


def test_reactions_draw_on_a_bucket_with_a_burst_of_five_that_refills() -> None:
    policy, ledger = _fresh()
    words = [_run(policy, ledger, _wb(float(n), "reaction", thread=f"t{n}")).reason for n in range(6)]
    assert words == ["reaction"] * 5 + ["reaction_bucket"]
    assert _run(policy, ledger, _wb(5.0 + 1200.0, "reaction", thread="t9")).decision == "admit"


def test_a_second_admitted_reaction_in_a_thread_within_the_window_is_deferred() -> None:
    policy, ledger = _fresh()
    assert _run(policy, ledger, _wb(0.0, "reaction", thread="t")).decision == "admit"
    assert _run(policy, ledger, _wb(600.0, "reaction", thread="t")).reason == "once_per_thread"
    assert _run(policy, ledger, _wb(601.0, "reaction", thread="t")).decision == "admit"


def test_a_reaction_to_an_agents_reaction_goes_to_digest_and_to_the_captain_does_not() -> None:
    policy, ledger = _fresh()
    _run(policy, ledger, _wb(0.0, "reaction", agent="a2", thread="t"))
    assert _run(policy, ledger, _wb(10.0, "reaction", agent="a1", thread="t", author="a2")).reason == "reaction_to_reaction"
    _run(policy, ledger, _wb(15.0, "reaction", agent="captain", thread="t"))  # a would-be keyed by the Captain's id
    assert _run(policy, ledger, _wb(20.0, "reaction", agent="a3", thread="t", author="captain")).decision == "admit"
    assert _run(policy, ledger, _wb(700.0, "reaction", agent="a4", thread="t", author="a2")).decision == "admit"


def test_a_thread_past_the_loop_signature_drops_reactions() -> None:
    policy, ledger = _fresh()
    for n in range(P.loop_max_notices):
        _run(policy, ledger, _wb(float(n), "reaction", agent=f"x{n}", thread="loop"))
    assert _run(policy, ledger, _wb(30.0, "reaction", agent="late", thread="loop")).reason == "loop_signature"
    assert _run(policy, ledger, _wb(30.0 + P.loop_window_seconds, "reaction", agent="later", thread="loop")).decision != "drop"


def test_free_time_is_admitted_at_the_floor_or_borrowing_and_a_game_bypasses() -> None:
    policy, ledger = _fresh()
    assert _run(policy, ledger, _wb(0.0, "free")).reason == "free_floor"
    assert _run(policy, ledger, _wb(1.0, "free")).reason == "free_borrow"
    for n in range(9):
        _run(policy, ledger, _wb(2.0 + n, "duty"))
    assert _run(policy, ledger, _wb(20.0, "free")).reason == "free_floor"
    game = _run(policy, ledger, _wb(21.0, "free", sub_kind="game"))
    assert (game.decision, game.reason, game.cls) == ("admit", "bypass", "free")


def test_duty_is_admitted_and_an_other_cause_is_unclassed_and_uncharged() -> None:
    policy, ledger = _fresh()
    assert _run(policy, ledger, _wb(0.0, "duty")).reason == "duty"
    other = _run(policy, ledger, _wb(1.0, "other"))
    assert (other.decision, other.reason, other.cost_tokens) == ("admit", "unclassed", 0)
    assert ledger.total_spent("a1", 2.0) == P.proactive_cost_tokens


def test_spend_older_than_the_window_leaves_the_ledger() -> None:
    policy, ledger = _fresh()
    _run(policy, ledger, _wb(0.0, "duty"))
    assert ledger.spent("a1", "duty", P.spend_window_seconds) == P.proactive_cost_tokens
    assert ledger.spent("a1", "duty", P.spend_window_seconds + 1.0) == 0


@pytest.mark.parametrize("bad", [
    {"free_floor": 1.5}, {"reaction_cost_tokens": -1}, {"loop_max_notices": 0}, {"nope": 1},
    {"reaction_burst_tokens": 2.5},
    # Revision 3: a NaN, an infinite float and an int above the bound (each passes a plain `value < 0` test).
    {"free_floor": float("nan")}, {"spend_window_seconds": float("inf")},
    {"reaction_burst_tokens": policy_module.MAX_PARAMETER + 1},
])
def test_parameters_refuse_a_bad_value_or_override(bad: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        P.with_overrides(bad)
    assert P.with_overrides({"free_floor": 0.3}).free_floor == 0.3


def test_a_would_be_from_a_router_notice_round_trips_through_its_row() -> None:
    agent_post = would_be_from_cause(classify_cause(_notice("a1", author="a2")), agent_id="a1", at=5.0)
    captain_post = would_be_from_cause(classify_cause(_notice("a1", author="captain", captain=True)), agent_id="a1", at=6.0)
    assert (agent_post.cause, agent_post.thread_id, agent_post.trigger_post_id, agent_post.by_agent) == ("reaction", "t1", "p1", True)
    assert (captain_post.cause, captain_post.sub_kind, captain_post.by_agent) == ("priority", "captain", False)
    row = shadow_row(agent_post, Decision("admit", "reaction", "reaction", 7), seam="ward_room", params_version=PARAMS_VERSION)
    assert tuple(row) == policy_module.SHADOW_COLUMNS and row["params"] == "provisional-1"
    assert would_be_from_row(row) == agent_post


def test_a_thread_map_drops_its_oldest_key_past_the_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(policy_module, "MAX_KEYS", 2)
    policy, ledger = _fresh()
    for n, thread in enumerate(("t1", "t2", "t3")):
        _run(policy, ledger, _wb(float(n), "reaction", agent=f"a{n}", thread=thread))
    assert ledger.thread_notices("t1", 3.0) == 0 and ledger.thread_notices("t3", 3.0) == 1


# -- S: the online shadow ----------------------------------------------------------------------------------------


def test_observe_buffers_one_row_with_the_decision_and_the_seam() -> None:
    shadow = CrewAttentionShadow(journal=CognitiveJournal(db_path=None), clock=lambda: 42.0)
    shadow.observe(_notice("a1"), seam="ward_room")
    shadow.observe(IntentMessage(intent="proactive_think", params={}), seam="proactive")  # no target agent
    assert shadow.stats() == {"observed": 1, "dropped": 0, "failures": 0, "written": 0, "lost": 0, "buffered": 1}


def test_observe_contains_a_raising_policy_and_logs_the_first_failure_at_warning(caplog: Any) -> None:
    shadow = CrewAttentionShadow(journal=CognitiveJournal(db_path=None), policy=_Raising(P))
    with caplog.at_level(logging.DEBUG, logger=shadow_module.__name__):
        shadow.observe(_notice("a1"), seam="ward_room")
        shadow.observe(_notice("a2"), seam="ward_room")
    assert shadow.stats()["failures"] == 2 and shadow.stats()["buffered"] == 0
    assert [r.levelno for r in caplog.records if r.name == shadow_module.__name__] == [logging.WARNING, logging.DEBUG]


async def test_flush_writes_the_rows_and_a_full_buffer_drops_its_oldest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shadow_module, "MAX_BUFFERED_ROWS", 2)
    times = iter([1.0, 2.0, 3.0])
    async with _journal(tmp_path) as journal:
        shadow = CrewAttentionShadow(journal=journal, clock=lambda: next(times))
        for agent in ("a1", "a2", "a3"):
            shadow.observe(_notice(agent), seam="ward_room")
        assert await shadow.flush() == 2
        unstarted = CrewAttentionShadow(journal=CognitiveJournal(db_path=None))
        unstarted.observe(_notice("a1"), seam="ward_room")
        await unstarted.flush()
    rows = await _shadow_rows(tmp_path)
    assert [(r["agent_id"], r["at"], r["seam"], r["decision"]) for r in rows] == [
        ("a2", 2.0, "ward_room", "admit"), ("a3", 3.0, "ward_room", "admit"),
    ]
    assert shadow.stats()["dropped"] == 1 and shadow.stats()["written"] == 2
    assert unstarted.stats()["lost"] == 1


# -- J: the journal's table ----------------------------------------------------------------------------------------


async def test_a_journal_from_before_s3a_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await journal.record(entry_id="e1", timestamp=1.0, agent_id="a1", total_tokens=5, correlation_id="c1")
    async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
        await db.execute("DROP TABLE crew_attention_shadow")
        await db.commit()
    for _ in range(2):
        async with _journal(tmp_path) as journal:
            row = shadow_row(_wb(9.0, "duty"), Decision("admit", "duty", "duty", 1), seam="proactive", params_version="p")
            assert await journal.record_crew_attention_shadow([row]) == 1
            assert await journal.record_crew_attention_shadow([]) == 0
    async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
        journal_rows = await (await db.execute("SELECT COUNT(*) FROM journal")).fetchone()
        shadow_rows = await (await db.execute("SELECT COUNT(*) FROM crew_attention_shadow")).fetchone()
    assert (journal_rows[0], shadow_rows[0]) == (1, 2)
    assert await CognitiveJournal(db_path=None).record_crew_attention_shadow([row]) == 0


async def test_prune_applies_retention_and_the_row_cap_to_the_shadow_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 1_800_000_000.0
    monkeypatch.setattr(time, "time", lambda: now)  # prune's cutoff; the test reads no clock
    async with _journal(tmp_path) as journal:
        rows = [shadow_row(_wb(at, "duty"), Decision("admit", "duty"), seam="proactive", params_version="p")
                for at in (now - 20 * 86400.0, now - 3.0, now - 2.0, now - 1.0)]
        await journal.record_crew_attention_shadow(rows)
        await journal.prune(retention_days=14, max_rows=0)
        after_retention = [r["at"] for r in await _shadow_rows(tmp_path)]
        await journal.prune(retention_days=0, max_rows=2)
    assert after_retention == [now - 3.0, now - 2.0, now - 1.0]
    assert [r["at"] for r in await _shadow_rows(tmp_path)] == [now - 2.0, now - 1.0]


# -- D: dispatch is the same with the shadow absent, on, dropping or raising --------------------------------------


def _router(shadow: Any) -> WardRoomRouter:
    config = MagicMock()
    config.ward_room.event_coalesce_ms = 200
    config.ward_room.max_thread_posts = 50
    ontology = MagicMock()
    ontology.get_agent_department.return_value = None
    router = WardRoomRouter(
        ward_room=MagicMock(), registry=MagicMock(), intent_bus=MagicMock(), trust_network=MagicMock(),
        ontology=ontology, callsign_registry=MagicMock(), episodic_memory=None, event_emitter=MagicMock(),
        event_log=MagicMock(), config=config, proactive_loop=None, attention_shadow=shadow,
    )
    router._intent_bus.dispatch_async = AsyncMock(return_value=None)
    return router


async def _route(router: WardRoomRouter, *, captain: bool) -> list[tuple[Any, ...]]:
    """The notices this call dispatched: the mock's call list keeps the calls of earlier routings, so it is sliced."""
    already = len(router._intent_bus.dispatch_async.call_args_list)
    channel = SimpleNamespace(channel_type="ship", name="general")
    await asyncio.wait_for(router._route_to_agents(
        target_agent_ids=["a1", "a2", "a3"], is_captain=captain, is_agent_post=not captain, mentioned_agent_ids={"a3"},
        channel=channel, thread_id="t1", channel_id="c1", event_type="ward_room_post_created", title="T",
        author_id="captain" if captain else "a0", data={"post_id": "p1"}, thread_context="ctx", cooldown=0,
        current_round=0, round_participants=set(),
    ), timeout=5.0)
    return [(c.args[0].target_agent_id, c.args[0].intent, c.args[0].params, c.args[0].ttl_seconds, c.args[0].context)
            for c in router._intent_bus.dispatch_async.call_args_list[already:]]


async def test_router_dispatch_is_identical_with_the_shadow_absent_on_dropping_or_raising() -> None:
    seen: dict[str, list[tuple[Any, ...]]] = {}
    variants = _variants()
    for name, shadow in variants.items():
        router = _router(shadow)
        seen[name] = await _route(router, captain=True) + await _route(router, captain=False)
    assert len(seen["absent"]) == 6
    assert seen["on"] == seen["absent"] and seen["drop_all"] == seen["absent"] and seen["raising"] == seen["absent"]
    assert variants["on"].stats()["observed"] == 6 and variants["drop_all"].stats()["observed"] == 6
    assert variants["raising"].stats()["failures"] == 6


def _loop(shadow: Any) -> tuple[ProactiveCognitiveLoop, MagicMock]:
    loop = ProactiveCognitiveLoop(interval=120, cooldown=300)
    loop._duty_tracker = DutyScheduleTracker({})
    rt = MagicMock(spec=ProbOSRuntime)
    rt.episodic_memory = None
    rt.bridge_alerts = None
    rt.event_log = None
    rt.ward_room = AsyncMock()
    rt.ward_room.list_channels = AsyncMock(return_value=[])
    rt.ward_room.get_recent_activity = AsyncMock(return_value=[])
    if shadow is not None:
        rt.crew_attention_shadow = shadow
    loop._runtime = rt
    agent = MagicMock(spec=BaseAgent)
    agent.id = "scout-1"
    agent.agent_type = "scout"
    agent.confidence = 0.8
    agent.handle_intent = AsyncMock(return_value=MagicMock(success=True, result="[NO_RESPONSE]"))
    return loop, agent


async def test_proactive_think_is_identical_with_the_shadow_absent_on_dropping_or_raising() -> None:
    seen: dict[str, list[tuple[Any, ...]]] = {}
    variants = _variants()
    for name, shadow in variants.items():
        loop, agent = _loop(shadow)
        await asyncio.wait_for(loop._think_for_agent(agent, Rank.LIEUTENANT, 0.7), timeout=5.0)
        seen[name] = [(c.args[0].intent, c.args[0].target_agent_id, c.args[0].params["duty"], sorted(c.args[0].params))
                      for c in agent.handle_intent.call_args_list]
    assert len(seen["absent"]) == 1
    assert seen["on"] == seen["absent"] and seen["drop_all"] == seen["absent"] and seen["raising"] == seen["absent"]
    assert variants["on"].stats()["observed"] == 1 and variants["raising"].stats()["failures"] == 1


# -- W and E: the wiring, and across it --------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["off", "on_without_journal", "on"])
async def test_the_wiring_builds_the_shadow_only_when_the_setting_is_true_and_a_journal_exists(
    case: str, tmp_path: Path,
) -> None:
    config = SystemConfig()
    config.cognitive_journal.crew_attention_shadow = case != "off"
    spawned: list[tuple[asyncio.Task[Any], str]] = []
    async with _journal(tmp_path) as journal:
        runtime = SimpleNamespace(
            cognitive_journal=None if case == "on_without_journal" else journal,
            _spawn_background=lambda coro, name: spawned.append((asyncio.create_task(coro, name=name), name)),
        )
        shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
        for task, _ in spawned:
            task.cancel()
        await asyncio.gather(*(task for task, _ in spawned), return_exceptions=True)
    assert runtime.crew_attention_shadow is shadow
    assert (type(shadow) is CrewAttentionShadow) is (case == "on")
    assert [name for _, name in spawned] == (["crew-attention-shadow-flush"] if case == "on" else [])
    assert SystemConfig().cognitive_journal.crew_attention_shadow is False


async def test_a_captain_post_routed_by_the_router_lands_in_the_shadow_table(tmp_path: Path) -> None:
    config = SystemConfig()
    config.cognitive_journal.crew_attention_shadow = True
    spawned: list[asyncio.Task[Any]] = []
    async with _journal(tmp_path) as journal:
        runtime = SimpleNamespace(
            cognitive_journal=journal,
            _spawn_background=lambda coro, name: spawned.append(asyncio.create_task(coro, name=name)),
        )
        shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
        for task in spawned:
            task.cancel()
        await asyncio.gather(*spawned, return_exceptions=True)
        await _route(_router(shadow), captain=True)
        assert await shadow.flush() == 3
    rows = await _shadow_rows(tmp_path)
    assert [(r["agent_id"], r["cause"], r["sub_kind"], r["decision"], r["reason"]) for r in rows] == [
        ("a1", "priority", "captain", "admit", "bypass"),
        ("a2", "priority", "captain", "admit", "bypass"),
        ("a3", "priority", "captain", "admit", "bypass"),
    ]
    assert {r["seam"] for r in rows} == {"ward_room"} and {r["thread_id"] for r in rows} == {"t1"}


def _calls(tree: ast.AST, name: str) -> list[ast.Call]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == name]


def test_startup_wires_the_shadow_before_the_proactive_loop_starts_and_hands_it_to_the_router() -> None:
    # The proactive loop's first cycle runs before its first sleep, as soon as finalize_startup next awaits after
    # start(); a shadow wired later would miss those thinks. Read from the function's own syntax tree, not its text.
    tree = ast.parse(inspect.getsource(finalize_startup))
    wiring = _calls(tree, "_wire_crew_attention_shadow")
    starts = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Await) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
        and n.value.func.attr == "start" and getattr(n.value.func.value, "id", None) == "proactive_loop"
    ]
    top_level = [
        statement for statement in tree.body[0].body
        if isinstance(statement, ast.Assign) and statement.value in wiring
    ]
    handed = [kw.value for call in _calls(tree, "WardRoomRouter") for kw in call.keywords if kw.arg == "attention_shadow"]
    assert len(wiring) == 1 and len(starts) == 1
    assert [[target.id for target in statement.targets] for statement in top_level] == [["_attention_shadow"]]
    assert wiring[0].lineno < starts[0].lineno
    assert [getattr(value, "id", None) for value in handed] == ["_attention_shadow"]
```

Notes for the Builder on this file:
- `_route` mentions `a3`, so `a3` bypasses the cooldown; with `cooldown=0`, an empty `round_participants` and no post recorded for the BF-236 round check, every target is eligible in both calls (3 + 3 = 6). `_route` returns only the notices its own call dispatched: the mock's `call_args_list` keeps earlier calls, and reading it whole summed 3 + 6 = 9 (Revision 1, item 7). A different count is a premise to report, not a reason to edit the router.
- P3's sixth reaction is in a thread of its own, so only the bucket can defer it; the refill at 1,200 s adds 58,000 tokens (174,000 an hour), enough for one more 52,000-token reaction.
- P7: the first free think is at the floor (no spend yet) and charges 23,000; the second finds free at 100% of the spend (borrow) and charges another 23,000; nine duty cycles take the total to 253,000, where 46,000 is below 20% (50,600), so the third is at the floor again.

### Section 11: trackers

`PROGRESS.md`, after the AD-1393 S2b entry (written by S2b of this batch; if S2b is not built, after the S2a entry at `PROGRESS.md:431-433`):

```markdown
**AD-1393 S3a (2026-12-NN), #1973 -- a shadow attention policy can evaluate each would-be Ward Room notice and proactive think and record its decision; it changes no dispatch, and its setting is off.**
- **The change.** New `cognitive/crew_attention_policy.py`: a pure policy (the three classes of AD-1395 and the reaction rules of AD-1396 at provisional parameters, `provisional-1`) over a counterfactual ledger that charges an estimated cost when the decision is `admit`. New `cognitive/crew_attention_shadow.py`: `observe_attention` at two seams (the router just before a notice joins the dispatch list; the proactive loop just after the think's intent is built), a bounded buffer and a 30 s flush. New table `crew_attention_shadow` in the cognitive journal (ids, classes, decision, reason, estimated cost; pruned with the journal). Setting `cognitive_journal.crew_attention_shadow` (default false; classified `research-treatment` in the AD-1185 manifest), wired at startup before the proactive loop starts. Every parameter is an int or a float from 0 to 10^12 (no NaN, no infinity).
- **Not in this change.** Enforcement of any kind; digest delivery, lag repayment, extensions, ship conditions (AD-1395 to AD-1397); the replay and the would-block report (S3b). The router and the proactive loop dispatch the same notices and thinks with the setting on or off (tested with a policy that drops everything and one that raises). Guard `tests/test_ad1393_s3a_shadow_attention_policy.py` (22 tests, 33 cases). Contract `prompts/ad-1393-s3a-shadow-attention-policy.md`.
```

`DECISIONS.md`, after the AD-1393 S2b block (or the S2a block at `DECISIONS.md:399-405` if S2b is not built):

```markdown
### AD-1393 S3a -- the shadow attention policy, recorded and changing nothing (2026-12-NN, #1973)

- *Scope.* New `cognitive/crew_attention_policy.py` and `cognitive/crew_attention_shadow.py`; `cognitive/journal.py` (table `crew_attention_shadow`, its writer and prune); `ward_room_router.py` and `proactive.py` (one statement each); `startup/finalize.py` (`_wire_crew_attention_shadow`, called before the proactive loop starts); `config_models/emergence.py` (`cognitive_journal.crew_attention_shadow`, default false) and its `research-treatment` row in `docs/development/config-profiles.yaml`. Contract `prompts/ad-1393-s3a-shadow-attention-policy.md`.
- *Policy.* Captain and direct-message cycles bypass; mentions and crew DMs draw on a small bucket; free time is admitted (at or below its 20% floor, or borrowing) and game moves are charged to free time; duty is admitted; a reaction is dropped past a thread's loop signature, sent to digest when it answers an agent's recent reaction in the thread, deferred on a second admitted reply in the thread within 600 s, and deferred when its token bucket (174k an hour, burst 260k) is short. All values are provisional, for the shadow data to set; each is an int or a float from 0 to 10^12, so no NaN or infinity reaches the ledger.
- *Ledger.* Counterfactual: it charges an estimated cost only on `admit`. Measured cost is known only after a cycle runs; S3b's replay can charge it.
- *Hot path.* With the setting off, one attribute read and one type check per hook; with it on, dictionary arithmetic (expiry of old spend amortized: each charge is popped at most once) and a buffer append, no await. A raising policy is contained (counted, first logged at WARNING). Rejected: hosting it in `AdmissionService.decide` (no configuration there; AD-1346 M5 can host it later), an event per decision, per-agent settings.
- *Turning it on* is the Captain's decision after merge: `cognitive_journal: crew_attention_shadow: true` in `config/system.yaml`, then a restart.
```

The Builder writes the merge date for `NN`. No `roadmap.md` row.

## 8. Mutation table

The campaign of record runs on the frozen candidate. Each mutant is one edit; each is killed by the test named.

| Id | Mutant | Killed by |
|---|---|---|
| M1 | router: after the hook, `if self._attention_shadow is not None: continue` (the notice is skipped when a shadow is set) | D1 (`on`, `drop_all`) |
| M2 | router hook calls `self._attention_shadow.observe(...)` directly, without `observe_attention`'s type check | D1 (`absent`: AttributeError out of the routing) |
| M3 | router hook followed by `await self._attention_shadow.flush()` when the shadow is set | D1 (the stuck journal: `wait_for` times out) |
| M4 | proactive: after the hook, `return` when the runtime's shadow is not None | D2 (`on`, `drop_all`) |
| M5 | `observe`: no `except Exception` | S2, D1 (`raising`) |
| M6 | `observe`: every failure logged at WARNING | S2 |
| M7 | P rule 1: `<` to `<=` on the priority bucket | P2 (Revision 2: the four mentions at one instant; the third finds exactly its cost) |
| M8 | P rule 2: `captain` charged to the priority bucket | P1 |
| M9 | P rule 3: a game is evaluated as free time | P7 |
| M10 | P rule 4: `<` to `>` in `below` | P7 |
| M11 | P rule 6: loop signature `>=` to `>` | P6 |
| M12 | P rule 6: reaction-to-reaction without `by_agent` | P5 (Revision 2: a reaction would-be by the agent id `captain` precedes a3's reaction to the Captain's post) |
| M13 | P rule 6: once-per-thread reads `reacted_within` instead of `admitted_within` | P4 (the deferred would-be at 600 s makes the one at 601 s deferred too) |
| M14 | `bucket_level`: refill per second instead of per hour | P3 |
| M15 | `record`: charges a non-admitted decision | P2 (Revision 2: the priority spend after the deferred fourth mention; no non-admit decision carries a bucket, so the spend is the observable value) |
| M16 | `_expire`: `<` to `<=` on the horizon | P9 |
| M17 | `with_overrides`: no int check | P10[`reaction_burst_tokens`] |
| M18 | `__post_init__`: accepts `free_floor` above 1 | P10[`free_floor`] |
| M19 | `would_be_from_cause`: `thread_id` from `trigger_post_id` | P11 |
| M20 | `_put`: no bound | P12 |
| M21 | buffer: drops the newest instead of the oldest | S3 |
| M22 | `flush`: `lost` not counted | S3 |
| M23 | journal start: no `executescript(_SCHEMA_CREW_ATTENTION_SHADOW)` | J1 |
| M24 | prune: shadow retention block removed | J2 |
| M25 | prune: row cap orders by `at DESC` | J2 |
| M26 | wiring: no `_spawn_background` | W1[`on`] |
| M27 | wiring: the journal type check dropped | W1[`on_without_journal`] |
| M28 | finalize: `attention_shadow=None` passed to the router | W2 (Revision 3; was a source read) |
| M29 | `emergence.py`: `crew_attention_shadow` default `True` (Revision 1) | W1 (each case: its last line asserts the default is False); also Section 2's snapshot and Section 2a's pop |
| M30 | `__post_init__`: the upper bound removed (`not 0 <= value`) (Revision 3) | P10[`bad6`], P10[`bad7`] |
| M31 | `__post_init__`: `value < 0 or value > MAX_PARAMETER` (NaN passes both comparisons) (Revision 3) | P10[`bad5`] |
| M32 | `__post_init__`: the bound applied to ints only (`not 0 <= value or (type(value) is int and value > MAX_PARAMETER)`: infinity passes) (Revision 3) | P10[`bad6`] |
| M33 | finalize: the wiring call moved back to just before `# --- AD-515` (after `await proactive_loop.start()`) (Revision 3) | W2 |
| M34 | finalize: the wiring call moved inside `if config.proactive_cognitive.enabled and runtime.ward_room:` (Revision 3) | W2 |

34 mutants are counted (M1 to M34). Before Revision 3, 28 were counted (M1 to M27 and M29) and M28 was checked by review property 3. Revision 1 re-runs: M1 to M3 (D1's `_route` changed), M5 and M6 (S2's signature changed), M26 and M27 (W1's spawn changed), and the new M29; the other rows' killing tests are unchanged. Architect's pre-run (not the campaign of record): M1 to M3 against the revised D1 and M26, M27 against the revised W1, each with the camp's source changed in memory: all killed. Not listed: the setting read `is not True` against `not ...`, equivalent for every value a Pydantic `bool` field stores; and `isinstance(journal, CognitiveJournal)` in place of the type test, which survives every test here (it differs only for a mock journal built with `spec=`, and no test hands one to the wiring with the setting on): review property 9 checks it by reading.

Revision 2: the campaign on the Revision 1 candidate killed 25 of 28. The survivors M7, M12 and M15 are now killed by P2, P5 and P2, each run against a mutated copy of the camp's module (see the Revision 2 note): 28 of 28. Rows to re-run on the rebuilt candidate: M7, M12 and M15, the only rows whose named killer (P2 or P5) changed. No source file changed, and every other row's killing test is byte-for-byte unchanged, so their Revision 1 results stand.

Revision 3: the policy module, `finalize.py` and the test file all change, so the campaign of record reruns all 34 rows on the rebuilt candidate. Architect's pre-run on the oracle tree (not the campaign of record), each mutant made by editing the oracle's file and restoring it, the whole new file run each time: M24 and M25 (J2 changed) each fail J2 only; M28, M33 and M34 each fail W2 only; M30 fails P10[`bad6`] and P10[`bad7`]; M31 fails P10[`bad5`]; M32 fails P10[`bad6`]; with S3b's file run beside it, S3b's H1 cases `query7` and `query8` (M30), `query6` (M31) and `query7` (M32) fail too. Rows for the campaign's row file, in its format (a list locator mutates several lines of one file in one row): M30 `(PO, ("eq", "if type(value) not in (int, float) or not 0 <= value <= MAX_PARAMETER:"), "if type(value) not in (int, float) or not 0 <= value:")`; M31 the same locator to `"if type(value) not in (int, float) or value < 0 or value > MAX_PARAMETER:"`; M32 the same locator to `"if type(value) not in (int, float) or not 0 <= value or (type(value) is int and value > MAX_PARAMETER):"`; M28 `(FN, ("eq", "attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing"), "attention_shadow=None,  # AD-1393 S3a: None (the default setting) observes nothing")`; M33 `(FN, [(("eq", "_attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)"), "pass"), (("eq", "# --- AD-515: Create extracted service instances ---"), "_attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)")])`; M34 `(FN, [(("eq", "_attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)"), "pass"), (("eq", "from probos.conn import ConnManager"), "_attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config); from probos.conn import ConnManager")])`. No existing row's locator names the line `__post_init__` changes, and every other locator text is unchanged (the rows match lines by text, not number).

## 9. Phases, focused command and gate

1. **P0** HEAD descends from `d4fdc705` and holds S2b's commit (this batch); each SEARCH block matches exactly once.
2. **P1** Sections 1 to 3 (setting, snapshot, the two config pins, the manifest row, regenerated docs); run `tests/test_ad1270e2h_emergence_models.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1185_config_profiles.py`, `gen_config_reference.py --check`, `check_config_facade.py --check`, `check_config_profiles.py --check`.
3. **P2** Section 5; run P1 to P12.
4. **P3** Section 4; run J1, J2.
5. **P4** Section 6; run S1 to S3.
6. **P5** Sections 7 to 9; run D1, D2, W1, E1, W2.
7. **P6** Section 11 (trackers).
8. **P7** Focused command, then the mutation campaign on the frozen files (record the base tree and each file's sha256).

Focused command:
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1393_s3a_shadow_attention_policy.py tests/test_ad1185_config_profiles.py tests/test_ad1393_s1a_cycle_causes.py tests/test_ad1393_s1b_cycle_posts.py tests/test_cognitive_journal.py tests/test_database_retention.py tests/test_ad1270e2h_emergence_models.py tests/test_ad1152_agentic_correlation.py tests/test_ad1270e1_config_facade.py tests/test_bf236_dispatch_dedup_gate.py tests/test_bf201_thread_post_cap.py tests/test_bf193_parallel_captain_dispatch.py tests/test_bf771_intent_authorization.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad1343_agent_stop.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1346_admission_effect_census.py tests/test_duty_schedule.py tests/test_proactive.py tests/test_ad1270a_startup_receipts.py tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py -q -n 0
```

22 files (Revision 3 adds `tests/test_ad1185_config_profiles.py`); on the oracle tree, serial: 1083 passed.

Config pins and manifest readers (Revision 3): the files in `tests/` that read `config-profiles.yaml` or import its checker, which the setting's row and census reach. Run once after P1 and on the frozen candidate:
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1185_config_profiles.py tests/test_ad1198_admission_wiring.py tests/test_ad1270e1_config_facade.py tests/test_ad1270e2_config_models.py tests/test_ad1270e2b_cognition_models.py tests/test_ad1270e2c_experience_models.py tests/test_ad1270e2d_integrations_models.py tests/test_ad1270e2e_operations_models.py tests/test_ad1270e2f_knowledge_models.py tests/test_ad1270e2g_crew_models.py tests/test_ad1270e2h_emergence_models.py tests/test_ad1270e2i_agentic_models.py tests/test_ad1360_s1_cycle_trace.py tests/test_bf938_ad607_binding.py tests/test_run_test_gate.py -q -n 0
```
15 files (Grep `config-profiles\.yaml|check_config_profiles|config_profiles` in `tests/`: these 15 and the suite's timings file `file_durations.json`); on the oracle tree, serial: 2084 passed, 1 skipped, in about 6 minutes (most of it `test_run_test_gate.py`). Then the nine preflight checks of `scripts/run_test_gate.py` `_preflight_specs` exit 0 (Revision 3 note, item 1).

Broad gate, once for the batch, by the orchestrator (S2b's section 9).

Restart: needed (the Captain's). `ui/`: none. Schema: one additive table, created if missing.

**Files other lanes edit often.** `ward_room_router.py` and `proactive.py` (many lanes add guards and context in the same functions: a conflict is a neighbouring statement at the same anchor; keep both, with the hook staying the statement just before `eligible.append` and just after the think's intent); `startup/finalize.py` (wiring blocks are added often; a conflict at the proactive block's comment, `finalize.py:4667` on the batch tip, keeps both blocks, with the shadow's call still a direct statement before `# --- Proactive Cognitive Loop (Phase 28b) ---`: W2 fails when it moves into a block or after `await proactive_loop.start()`); `config_models/emergence.py` and the two regenerated documents (a conflict there is regenerated, not merged by hand); `PROGRESS.md` and `DECISIONS.md`.

## 10. Review properties (for the Diff Reviewer)

1. Each hook is one expression statement whose value is not read; nothing between the hook and the next statement depends on the shadow. `observe` awaits nothing and does no I/O.
2. `observe` contains every `Exception`; `observe_attention` passes over anything but an exact `CrewAttentionShadow`.
3. `finalize_startup` calls the wiring once, as a direct statement of its body, before the proactive loop's block (so before `await proactive_loop.start()` and the loop's first cycle), and passes the same shadow to `WardRoomRouter(attention_shadow=...)`; with the default setting both the router's and the runtime's shadow are None. W2 checks the order and the argument (Revision 3).
4. The policy module itself imports no clock and no I/O library; its one `probos` import is `cycle_cause`'s cause constants (that module imports `journal`, `cycle_cause.py:29`). The ledger charges only `admit` decisions.
5. The table holds no text column beyond ids, classes, words and the parameter version.
6. The new modules call no callee in the AD-1343 census's recorded set (D11), and contain no SQL write string outside `journal.py` (the AD-1346 store census reads SQL text in `src`; `journal.py` is classified as a Ship's Computer file, `tests/fixtures/ad1346_store_census.py:120`).
7. Each public sentence is no wider than the code it cites; "changes no dispatch" is the D1/D2 property, stated with its test.
8. No text the build writes contains the substrings the public-text scan rejects.
9. `_wire_crew_attention_shadow` tests `issubclass(type(journal), CognitiveJournal)` (not `isinstance`), as its docstring and D9 say: a subclass is taken, a `MagicMock` (with or without `spec=`) is not. The two config pins change only for the new field: Section 2a pops `cognitive_journal.crew_attention_shadow` with `is False` and the golden JSON is unchanged; Section 2b's count moves 1916 to 1917 with its comment line. The tests spawn tasks with `asyncio.create_task` and keep each reference until it is cancelled and gathered.
10. (Revision 3) Every `ShadowParams` value is finite and from 0 to `MAX_PARAMETER`: `__post_init__` (which `with_overrides` reaches through `replace`) compares an int as an int, so no value is converted to a float before the comparison, and NaN and infinity fail it.
11. (Revision 3) The setting's row in `docs/development/config-profiles.yaml` is `research-treatment` with `profiles: []`; the census counts are the measured ones (454, 234, 220, 86, 148); `check_config_profiles.py --check` exits 0.
12. (Revision 3) No test reads the clock: J2 pins `time.time` with `monkeypatch`.

## 11. PR body (this slice's part of the batch PR; see S2b's section 11)

```markdown
S3a -- the shadow attention policy (setting off)
- New `cognitive/crew_attention_policy.py` (pure) and `cognitive/crew_attention_shadow.py` (online): at the Ward Room router (just before a notice joins the dispatch list) and the proactive loop (just after a think's intent is built), the policy evaluates the would-be cycle and buffers one row; a 30 s flush writes `crew_attention_shadow` in the cognitive journal.
- Provisional parameters (`provisional-1`): reaction bucket 174k tokens an hour with a burst of 260k, a priority bucket for mentions and crew DMs, a 20% free-time floor, once per thread per 600 s, reaction-to-reaction to digest, a loop signature of 20 reactions in 300 s. Captain and direct-message cycles bypass.
- Setting `cognitive_journal.crew_attention_shadow`, default false, classified `research-treatment` in the AD-1185 config-profile manifest; when it is on, startup builds the shadow before the proactive loop starts, so the loop's first thinks are observed too. With it on or off, the router and the proactive loop dispatch the same notices and thinks (tested with a policy that drops everything and one that raises).
- Every parameter is an int or a float from 0 to 10^12; a NaN, an infinity or a larger value is refused.
- Turning it on is a separate decision after merge.
```

## 12. What This Does NOT Change

- Any dispatch, admission, cooldown, cap, round count or retry (review property 1, D1, D2).
- AD-1346's `shadow_at` statements and `AdmissionService`; the AD-1343 stop.
- The DM sweep's re-routed notices (`proactive.py:1348`), the drill-due notice and `move_required` (they do not pass the two hooks: B2).
- `ui/`, `config/system.yaml`, the event registry, the architecture baseline.
- The AD-1152 golden file `tests/fixtures/ad1152_agentic_off_golden.json` (Section 2a pops the new field instead, per the test's rule).
- The AD-1185 manifest beyond the setting's one `flags:` row and the census header (Section 2c); no profile under `config/profiles/` arms the setting.
- The proactive loop's start, the router's construction and the order of every other wiring call in `finalize_startup`: only the shadow's call moves (Revision 3).

## 13. Acceptance Criteria

- [ ] Sections 1, 2, 2a, 2b, 2c and 3 to 9 applied as written; each SEARCH matched once; the two documents regenerated with exactly Section 3's expected lines and their `--check` runs exit 0; `check_config_profiles.py --check` exits 0.
- [ ] 22 functions, 33 cases pass in the new file; `tests/test_ad1270e2h_emergence_models.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1270e1_config_facade.py` and `tests/test_ad1185_config_profiles.py` pass; the 22-file focused command and the 15 config-pin and manifest-reader files pass; the nine preflight checks of `run_test_gate.py` exit 0.
- [ ] 34 of 34 counted mutants killed (M1 to M34), all rerun on the Revision 3 candidate (section 8). Campaign recorded with the base tree and file hashes.
- [ ] Review properties 1 to 12 hold.
- [ ] Trackers updated (Section 11).
- [ ] Build-time checks: grep the built files, the PR text and the tracker text, case-insensitively, for the three substrings the public-text scan rejects; expected none.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. After the merge (the Captain's)

1. Deploy and restart: nothing changes (the setting is off); the boot log has no "shadow attention policy is on" line.
2. To start the week of shadow data: set `cognitive_journal: crew_attention_shadow: true` under `cognitive_journal` in `config/system.yaml` and restart. The boot log then says "AD-1393 S3a: the shadow attention policy is on".
3. After an hour, a read-only count on the journal (or S3b's report once it is deployed): `sqlite3 "%LOCALAPPDATA%\ProbOS\data\cognitive_journal.db" "SELECT decision, reason, COUNT(*) FROM crew_attention_shadow GROUP BY 1, 2"`. Rows appear about every 30 s.
4. Let it run a week (#1973's "Done when"), then read S3b's would-block report with the 2026-11-28 stasis investigation as the test case.

## 15. Verified Against Codebase (2026-12-17, `d4fdc705`)

```
grep -n "class CognitiveJournalConfig\|prune_interval_seconds: float = 3600.0\|^from pydantic import BaseModel, Field" src/probos/config_models/emergence.py
  378, 383, 12
grep -n "'CognitiveJournalConfig': {   'enabled': True,\|# BF-1017 S2 (#1909): added after the move." tests/test_ad1270e2h_emergence_models.py
  201, 189
grep -n "parser.add_argument(\|--update-baseline\|\"--check\"" scripts/check_config_facade.py scripts/gen_config_reference.py
  check_config_facade.py:1711, 1716; gen_config_reference.py:200
grep -n "CognitiveJournalConfig:\|schema_sha256: 013340e9\|name: prune_interval_seconds}" docs/development/config-facade-baseline.yaml
  1179, 1184, 1189
grep -n "^## \`cognitive_journal\`" docs/development/config-reference.md
  2344
grep -n "idx_cycle_posts_thread\|executescript(_SCHEMA_CYCLE_POSTS)\|if deleted > 0:\|AD-1393 S1b: cycle post record failed\|async def get_recent_chain_traces" src/probos/cognitive/journal.py
  227, 300, 456, 619, 621
grep -n "async def prune\|cutoff = _time.time() - (retention_days \* 86400)\|ORDER BY started_at ASC LIMIT ?" src/probos/cognitive/journal.py
  345, 358, 451
grep -n "CAUSE_REACTION: Final\|CAUSE_DUTY: Final\|CAUSE_FREE: Final\|CAUSE_PRIORITY: Final\|CAUSE_CALL: Final\|def classify_cause\|trigger_thread_id: str = \"\"\|duty_id: str = \"\"" src/probos/cognitive/cycle_cause.py
  33, 34, 35, 36, 37, 71, 60, 63
grep -n "if params.get(\"is_captain\") is True:\|elif name == \"move_required\":" src/probos/cognitive/cycle_cause.py
  116, 130
grep -n "from probos.admission.seam import shadow_at\|from probos.agent_stop import SEAM_WARD_ROOM, active_stop\|_admission: \"AdmissionService | None\" = None\|admission: \"AdmissionService | None\" = None,\|self._admission = admission" src/probos/ward_room_router.py
  16, 17, 76, 94, 109
grep -n "is_captain = (author_id == \"captain\")\|ttl_seconds=120.0 if is_captain else 30.0,\|eligible.append((agent_id, intent))\|responder_cap > 0 and len(eligible) >= responder_cap\|BF-198's" src/probos/ward_room_router.py
  457, 775, 777, 779, 746
grep -n "from probos.admission.seam import shadow_at\|from probos.agent_stop import SEAM_PROACTIVE, active_stop\|async def _think_for_agent\|rt = self._runtime\|target_agent_id=agent.id,\|AD-576b: tight in-cycle retry" src/probos/proactive.py
  32, 33, 1409, 1415, 1469, 1472
grep -n "def _wire_cycle_post_recorder\|AD-1393 S1b: Ward Room posts and threads are recorded\|async def finalize_startup\|# --- AD-515: Create extracted service instances ---\|if runtime.ward_room:\|admission=getattr(runtime, \"admission_service\", None)\|runtime.secret_masking_prime_task = runtime._spawn_background(" src/probos/startup/finalize.py
  4470, 4484, 4488, 5913, 5919, 5934, 1034
grep -n "def _spawn_background\|registry = self._background_tasks" src/probos/runtime.py
  4133, 4188
grep -n "\"id\": intent.id,\|id=data.get(\"id\", \"\")," src/probos/mesh/intent.py
  2067, 2087   (an intent's id survives the bus's serialization)
grep -n "target_agent_id: str | None = None" src/probos/types.py
  68
grep -n "\"shadow_at\",  # AD-1346 M3c\|^RECORDED = " tests/fixtures/ad1343_seam_census.py
  39, 35
grep -n "\"report\": \"within_turn\"\|\"stop\": \"lifecycle\"" tests/fixtures/ad1343_seam_registry.py
  76, 85
grep -n "\"src/probos/cognitive/journal.py\": System(SHIP" tests/fixtures/ad1346_store_census.py
  120
grep -n "def _make_router\|def _route_args\|cfg.ward_room.max_thread_posts = 50" tests/test_bf236_dispatch_dedup_gate.py
  20, 39, 16
grep -n "rt = MagicMock(spec=ProbOSRuntime)\|loop._duty_tracker = DutyScheduleTracker({})" tests/test_duty_schedule.py
  176, 174
grep -n "assert begin\[0\] < wirers\[0\]\|assert max(routers) < night\[0\] < finals\[0\]" tests/test_ad1270a_startup_receipts.py
  396, 399   (the new _wire_ call sits after begin and before the router assignment)
grep -n "14 agents\|117M tokens over 2,248 cycles" docs/research/crew-attention-budget-research.md
  7
```

Revision 1 additions (same base, `d4fdc705`; the camp `G:\tmp\b1973-camp3a` for the built files):
```
grep -n "_DEFAULT_CONFIG_RULE = (\|assert config\[\"dreaming\"\].pop(\"dream_events_enabled\") is False\|def _captured_path_representation" tests/test_ad1152_agentic_correlation.py
  54, 396, 74
grep -n "finalize_startup\|_wire_crew_attention\|cognitive_journal" tests/test_ad1152_agentic_correlation.py
  (none)
grep -n "_BASELINE = \|counts = baseline\[\"surface_counts\"\]\|assert counts\[\"field_definitions\"\] == 1916" tests/test_ad1270e1_config_facade.py
  47, 1519, 1600   (the comment for 1913 -> 1916 is :1599)
grep -n "default_config_sha256\|surface_counts\|field_definitions" tests/   (files)
  test_ad1270e1_config_facade.py, test_ad1152_agentic_correlation.py, fixtures/ad1152_agentic_off_golden.json
grep -n "canonical_dump_leaves: 1914\|field_definitions: 1916\|^canonical_dump_sha256: \|schema_sha256: 013340e9\|schema_sha256: dda6dfa2" docs/development/config-facade-baseline.yaml
  50, 51, 56, 1184, 3488
grep -n "field_definitions: 1917\|name: crew_attention_shadow" G:/tmp/b1973-camp3a/docs/development/config-facade-baseline.yaml
  51, 1190
grep -n "Never use .asyncio.ensure_future\|Always hold a reference to tasks" docs/development/engineering-principles.md
  88, 87
grep -n "^PRIORITY_LANE_SUB_KINDS\|^CAPTAIN_AUTHOR" G:/tmp/b1973-camp3a/src/probos/cognitive/crew_attention_policy.py
  45, 47
grep -n "issubclass(type(journal), CognitiveJournal)" G:/tmp/b1973-camp3a/src/probos/startup/finalize.py
  4500 (this wiring's guard; the function starts at :4488), 4481 (S1b's `_wire_cycle_post_recorder`, the same test)
grep -n "eligible.append((agent_id, intent))\|if not is_direct_target and self.has_posted_in_round" G:/tmp/b1973-camp3a/src/probos/ward_room_router.py
  786, 755
line counts (camp): crew_attention_policy.py 297, crew_attention_shadow.py 113, test file 416 (420 after Revision 1, 423 after Revision 2: Grep `^` on the probe's `rev2_tests.py`)
```

Revision 3 additions (the batch tip by `git show feat/ad-1393-s2b-s3a-s3b-attention-20261217:<path>`, and the oracle tree `G:\tmp\b1973-oracle3b2` with the Revision 3 blocks applied):
```
git show <batch tip>:src/probos/startup/finalize.py | grep -n "Proactive Cognitive Loop (Phase 28b)\|BF-246: LLM health probe started\|^async def finalize_startup\|AD-515: Create extracted service\|await proactive_loop.start()"
  4488, 4665, 4667, 4746, 5913
grep -n "_attention_shadow = _wire_crew_attention_shadow\|if config.proactive_cognitive.enabled and runtime.ward_room:\|from probos.conn import ConnManager\|# --- AD-515: Create extracted service instances ---" (oracle) src/probos/startup/finalize.py
  4692, 4695, 4696, 5940   (each once)
grep -n "crew_attention_shadow\|_wire_crew_attention_shadow" (oracle) src/   (consumers)
  proactive.py:1474 (the per-think getattr), finalize.py (the def, the one call, the router argument), the policy, shadow, journal, replay and route modules (the table and S3b's reads); no other reader of runtime.crew_attention_shadow
grep -n "def _spawn_background\|self._background_tasks: set" (oracle) src/probos/runtime.py
  4133, 1571
grep -n "ShadowParams" (oracle) src/
  crew_attention_policy.py (def, ledger, policy), crew_attention_shadow.py:26,49,54, crew_attention_replay.py:29,58,120, routers/journal.py:20,128 (the one with_overrides caller)
grep -n "census:\|boolean_fields_reachable: 453\|^flags:\|- path: belief_revision.enabled\|^ci_divergences:\|^unclassified_flags:" docs/development/config-profiles.yaml
  14, 21, 99, 719, 732, 802
grep -n "cognitive_journal:\|crew_attention_shadow" config/system.yaml
  1849 (the section; the setting is absent, so not armed)
grep -n "\"config-profiles\",\|scripts/check_config_profiles.py\|def _preflight_specs" scripts/run_test_gate.py
  1232, 1233, 1216
grep -n "def test_the_checker_passes_on_the_committed_tree\|def test_the_measured_census_matches_the_manifest_header" tests/test_ad1185_config_profiles.py
  835, 864
grep -n "VALID_KINDS\|\"research-treatment\"" scripts/check_config_profiles.py
  90, 95
grep -n "cutoff = _time.time()" (oracle) src/probos/cognitive/journal.py
  385
grep -n "while spend and spend\[0\]\[0\] < horizon:\|return min(float(burst), level + rate" (oracle) src/probos/cognitive/crew_attention_policy.py
  (_expire and bucket_level, unchanged by this revision)
line counts (oracle, Grep `^`): crew_attention_policy.py 300, the new test file 456
block comparison (G:\tmp\arch-probe-s3b2\test_probe_blocks.py, CRLF read as LF): section 5 and section 10 equal the oracle's files; Section 2c and section 9 turn the candidate's files into the oracle's: 5 passed
```

Revision 3 absence check:
```
AV5 CLAIM: no test other than test_ad1185_config_profiles pins a count of default-False flags, and the 15 manifest readers are all the files that read it
    RUN:   Grep "config-profiles\.yaml|check_config_profiles|config_profiles" tests/ ; then the 15 files run on the oracle tree
    FOUND: 15 test files and the timings file file_durations.json; 2084 passed, 1 skipped
    HOLDS: yes, by execution
```

## 16. Absence Verified (2026-12-17)

```
AV1 CLAIM: the names crew_attention_shadow, observe_attention, CrewAttentionShadow, crew_attention_policy are free
    RUN:   Grep "crew_attention_shadow|observe_attention|CrewAttentionShadow|crew_attention_policy|AttentionPolicy|AttentionLedger" src tests config
    FOUND: none
    HOLDS: yes
AV2 CLAIM: nothing outside the two hooks, the wiring and the shadow's own tests calls observe or the policy
    RUN:   (follows from AV1: new names) ; Grep "observe_attention" in the built tree after P5
    FOUND: expected: ward_room_router.py (1 import, 1 call), proactive.py (1 import, 1 call), crew_attention_shadow.py (def)
    HOLDS: to be confirmed by the Builder at P5 and pasted in the build report
AV3 CLAIM: move_required, the DM sweep's notices and the drill-due notice do not pass either hook
    RUN:   Grep "ward_room_notification" src/probos/proactive.py ; Grep "move_required" src/probos
    FOUND: proactive.py builds ward_room_notification in its DM sweep (proactive.py:1348 region), outside _think_for_agent;
           move_required is built in recreation/turns.py:238 and handled in cognitive_agent.py, neither in the router nor in _think_for_agent
    HOLDS: yes (B2)
AV4 CLAIM: no test pins the WardRoomRouter constructor's keyword set or the CognitiveJournalConfig field set other than test_ad1270e2h
    RUN:   Grep "CognitiveJournalConfig" tests ; Grep "attention_shadow|admission=getattr\(runtime" tests
    FOUND: test_ad1270e2h_emergence_models.py:62,94,128,201 (the snapshot this slice updates), test_database_retention.py:12,240 (defaults only); none
    HOLDS: no, as first drafted. Revision 1: the search was by class name and missed two tests that pin the field set
           through a digest or a count: test_ad1152_agentic_correlation.py (the default SystemConfig dump's digest) and
           test_ad1270e1_config_facade.py (the baseline's field_definitions). Re-run as
           Grep "default_config_sha256|surface_counts|field_definitions" tests/: those two files and the AD-1152 golden JSON,
           nothing else. Sections 2a and 2b update the two tests.
```

## 17. Prior Art and Blind Spots

Internal: `docs/research/crew-attention-budget-research.md` (the token buckets, RFC 3834's once-per-window, EEVDF lag, the 20% floor); the bodies of AD-1395 (#1975) and AD-1396 (#1976), whose rules D4 implements at provisional values and whose unbuilt parts (digests, lag repayment, extensions, the breaker's half-open, the speak gate) stay theirs; decision 6 of 2026-11-30 on #1973 (pure policy, two hooks, bypass list, provisional parameters, fail open); the design note on #1972 (comment 7444769828) and its pointer on #1976: a workspace with bidding slots and stimulus-specific habituation, to be measured against a flat cap in this shadow before either is enforced. Considered, deferred to S3b's replay: the replay takes any parameter set, and a habituation or slot policy is a second `AttentionPolicy` subclass the replay can run over the same rows; building it here would widen this slice.

External (searched 2026-12-17, two searches):
- **Shadow mode in rate limiters.** Fairvisor's shadow policies run the full enforcement logic, never block, mark `would_reject`, and keep counters separate from enforce mode ([docs](https://docs-fairvisor.pages.dev/llm/docs/policy/shadow-mode/index.md)). Adopted: the counterfactual ledger is separate state that only the shadow reads (D2). GitLab's Labkit migration compares a new limiter's decisions against the live one and counts agreement and divergence ([issue 602804](https://gitlab.com/gitlab-org/gitlab/-/issues/602804)). Adopted in S3b: the replay over this table reports its agreement with the recorded decisions.
- **Turn-taking budgets for multi-agent LLM conversation.** The search found urgency-based turn-taking under a shared token budget (Interruptible Multi-Agent Debate, IJACSA vol. 17 no. 4) and conversation-analysis turn rules ("Who Speaks Next?", [arXiv 2412.04937](https://www.arxiv.org/abs/2412.04937)); neither gives a per-agent budget for a persistent crew, which matches the research report's finding. Considered, nothing to adopt now.
- `docs/research/reference-projects.md`, judged on 2026-12-17: overdue rows (Hermes Agent and AgentSkills.io, 2026-06-06; MCP Apps, 2026-04-08) are not about attention scheduling: considered, deferred; no row updated.

Blind spots:
- **B1 Would-be is not delivered.** A notice the bus later refuses (BF-771) or drops (BF-815) still has a shadow row; S3b's replay over `cycle_causes` sees only cycles that ran.
- **B2 Seams not hooked.** The DM sweep's re-routed notices, the drill-due notice and `move_required` cycles reach the agent without passing either hook (AV3). Their cost is not in the online ledger; S3b's replay over `cycle_causes` includes them.
- **B3 Cold ledger.** The online ledger starts empty at each boot (full buckets, no spend), so the first hours after a restart admit more than a warm ledger would. S3b's replay warms up on the day before its window.
- **B4 Estimated cost.** Every admission charges the class mean; a long reaction costs the same as a short one online. S3b's measured replay shows the difference.
- **B5 The trigger of a reaction to a reaction** is inferred from the trigger author's recent reaction would-be in the thread, not from the trigger post's own cycle (that needs `cycle_posts`, an I/O read); S3b's replay over `cycle_causes` can test the exact definition.
- **B6 Free-time figures are crew-level signals.** The shadow rows carry agent ids for the replay; no trust or admission code reads them (AV2). A per-agent free-time report would need the Captain (the epic's principle: free time is never scored and never a trust input).
- **B7 Shutdown loses up to 30 s of rows** (D8).
