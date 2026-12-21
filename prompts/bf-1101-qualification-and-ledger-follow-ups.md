# BF-1101 (#2200, slice S2): qualification and ledger follow-ups G1 to G7, G9, G10, G12

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21, after review round 1: Q-20's T5 and T6 set the generator's `_REPO_ROOT` to `tmp_path`; the G12 WARNING claim narrowed to a non-empty id at the end that differs (sections 2, 8, 10, 16, Q-K1, Q-4's docstring, Q-9's comment); G9's `--online` advice limited to a snapshot that is a file of UTF-8 text (sections 2, 11, 16); section 4 item 6's external count replaced by the files read; M3's citation `:465`; sections 5, 14, 15 extended for these. After review round 2: A10's line count removed (section 15).
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. Expected values were derived by reading; the oracle and the mutation campaign run later, and a value that differs is a hard stop to the Architect. **Owning issue:** #2200 (slice S2; S1 is BF-1100). Commit bodies end with `Refs #2200.`
**Base:** main `feba719de1b8c773c27d518b413bef879a430a2e`. Every line number, SEARCH anchor and count below was taken with the Grep and Read tools on the clean checkout `G:\tmp\main-read-feba719de`, not in the draft worktree. S2 is built on S1's local commits; it edits none of S1's files (`cognitive/open_conflicts.py`, `cognitive/retraction_rule.py`, `tools/belief_conflicts_tool.py`, `tests/test_bf1100_belief_conflict_follow_ups.py`, `tests/test_ad1427_s2b1_*`, `tests/test_ad1427_s2b2_*`).
**Number:** BF-1101, from the orchestrator's enumeration (2026-12-21 18:09Z). This call checked: `git log --all -i --grep=BF-1101` returns nothing; `gh issue list --search "BF-1101 in:title" --state all` returns nothing; `prompts/bf-110*.md` in this worktree holds only BF-1100. No new AD.
**Kind:** one slice: four source files, one script, one new test file, rewrites in three existing test files, one tracker. One review over the whole candidate (it changes `scripts/`), one gate, one PR.
**Text:** every hand-authored addition (code, comments, docstrings, test strings, the tracker entry, commit and PR text) is ASCII. Generated output is outside this line: `scripts/gen_ad_ledger.py` writes the BF-1101 row of `docs/development/open-ads-report.md` with a U+2014, and that row is not hand-edited. No added prose line holds the three banned stems.

## 1. Problem

#2200's comment of 2026-12-20 carries G1 to G12 from #1929's review rounds; G8 is done and G11 moved to #1929. This slice decides the other ten (section 2): four repairs (G10, G12, G5, G9) and six limits written into the docstrings that own them.

## 2. Decisions, item by item

**G10, repair (P2, ordinary reach when `dm_agentic.enabled`).** `_conversational_agentic_will_run` (`cognitive_agent.py:5048-5077`) gates on runtime, `dm_agentic.enabled`, `direct_message`, group, vision and `bounded_turn`, never on `_qualification_test`. Every probe `qualification_tests._probe_intent_result` sends is a `direct_message` with `_qualification_test: True` (`qualification_tests.py:59`, `:67-71`). Past the gate, `_maybe_run_conversational_agentic` (`:5079`, gate at `:5116`) reaches `run_with_promotion` (`:5766`, its one call in `src/`), and a promoted turn stores `"[1:1 background task] Captain: <text>"` as an episode (`turn_promotion.py:1602`). The gate now returns False for a truthy `_qualification_test` (the same truthiness the episode suppression at `:13167` uses); the probe is answered on the single-pass path. The other gate readers (`:3489` self-description, `:4503` capability block, `:4551` artifact block) then treat a probe as a single-pass turn, which is the prompt AD-1428 S4's bounded probes already get. The limit sentence in `qualification_notice.py:37-39` is rewritten to state the gate (Q-4).

**G12, repair (P2, injected-only).** `_save_session_trace` (`qualification.py:518-546`) reads the slot's sovereign id in `_session`'s `finally` (`:675-676`). The id is now read as the session starts (after the early return, before `session_scope`) and passed as `bound_sovereign_id`; the writer keeps no row, with one WARNING, when a non-empty id at the end differs from the id at the start. An end lookup that gives no agent or no non-empty id keeps no row and logs nothing, as the base does (Q-8's first `return`, its docstring's first condition). A start lookup that raises binds "": no row can then be kept; the end lookup logs the mismatch WARNING if it gives an id, nothing if it gives none, and its own raise if it raises. The sentence "If the slot's sovereign id changes during the session, the row is kept under the new one" (`qualification_notice.py:34-35`) is rewritten (Q-4).

**G5, repair (P2, injected-only).** `notice_state_for` (`qualification_notice.py:228-246`) returns "" at `:238-239` for an inactive session before it classifies a counted tally; `_run_registered_test` passes `session_active=current_session() is not None` after the run (`qualification.py:734-738`), so a probe counted in an inherited session that ended during the run is stored unlabelled. The function now classifies a counted tally first; only an empty tally depends on `session_active`. One existing assertion pins the old value: `test_ad1374_s1_session_notice.py:338` expects `""` for `ProbeTally(3, 0)` inactive; Q-16 rewrites it to `"given"`.

**G9, repair (P3, ordinary reach).** `_load_snapshot` (`gen_ad_ledger.py:763-776`) returns `{}` after one stderr warning when the snapshot does not parse; `main` then writes the snapshot with only the layers it collects (`:817-831`), so without `--online` the pinned issue layer is dropped. A write (no `--check`, no `--online`) now exits 1 and writes nothing when the snapshot path exists and is not a JSON object (it cannot be read, does not decode or parse, or parses to another type). `--check` and `--online` are unchanged. Consumers of its exit code and output (section 4, item 6): `run_test_gate.py:1339` runs `--check` only; `tests/test_ad1184_ad_ledger.py` calls `--check` and `--check --online` only; no CI workflow names the script; the orchestrator's merge and build scripts run the write path and throw on a non-zero exit (`merge-main-generic.ps1:98-99`, `merge-main-union.ps1:72-73`, `build-bf1096-candidate.ps1:58-59`), so a conflicted snapshot now stops the merge where it used to drop the layer silently. The refusal names two ways back, restoring the file from git or `--online`; `--online` (unchanged here) rebuilds a file of UTF-8 text, the conflict-marker case the message names, but not undecodable bytes (`_load_snapshot` lets `UnicodeDecodeError` escape) or a directory at the path (the write raises). Restoring from git covers all of them; the two injected cases are recorded on #2200, not built, since widening `_load_snapshot` would change `--online`. Not split: the change is one guard and one helper, and its tests are hermetic.

**G1, accept and write down.** `compare()` (`qualification.py:883-905`) reads scores only. No production code calls `compare` or `compare_all` (section 15, A1); drift is `DriftDetector`'s, which drops inconclusive rows from its history (`drift_detector.py:156`). Changing `compare` would change no running consumer. Stated in `compare`'s docstring (Q-10).

**G4, accept and write down.** `get_agent_summary` (`:411-472`) counts `SUM(passed)` over all rows, and skip rows are stored with `passed=True` (e.g. `collective_tests.py:57`, `memory_probes.py:198`); its one production caller is `/qualify`'s agent view (`commands_qualification.py:221`), whose table shows `passed` as Y (`:241-248`). `/qualify run` already shows a skip as a skip (`:187-200`). `latest_snapshot` (`:922-933`) has no production reader (A1). Carrying status would change the `latest_results` dict that `test_qualify_command.py` and `test_ad566a_*` read; P3. Stated in `get_agent_summary`'s and `latest_snapshot`'s docstrings (Q-7, Q-11).

**G2, accept and write down.** The one declared aggregate, `ScaffoldDecompositionProbe` (`collective_tests.py:171`), sends no probe (no `_send_probe`, `_probe_intent_result` or `handle_intent` in that file). Stated in `qualification_notice.py`'s rows condition (Q-3).

**G3, accept and write down.** `save_result` (`qualification.py:296-317`) writes `row[:12]` when the column is absent. Its production callers are the harness's `:757` and `:856` (A8), and the harness starts no session on such a store (`:236-241`). Stated in `save_result`'s docstring (Q-6).

**G6, accept (stays deferred).** This slice changes no code of `_send_probe`; the copy and its differential test stand. The fold is written into `_send_confab_probe`'s docstring as the next step when `_send_probe`'s code changes (Q-12).

**G7, accept and write down.** The handlers log `exc` with `exc_info=True` (`qualification_tests.py:88-94`, `:727-733`); `ConfabulationProbe.run` keeps `error=str(exc)` (`:774`), as `:303`, `:440`, `:968` and the harness's `_timed_run` (`qualification.py:718`) do. Changing one of the four would leave the others; S1 accepted the same trade for the belief-conflict lines (N1). Stated in `_send_confab_probe`'s docstring (Q-12); `_send_probe` is untouched.

**No DECISIONS entry.** Each accepted limit is stated in the docstring that owns it.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2200.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

0. **C0, the contract.** Subject: `Build prompt for the qualification and ledger follow-ups of #2200, slice 2`. Path: `prompts/bf-1101-qualification-and-ledger-follow-ups.md`.
1. **C1, the change and its tests.** Apply Q-1 to Q-20. Run F1 and F2 (section 7). Subject: `Qualification probes stay off the agentic loop; trace owner bound at session start; ledger write refuses an unreadable snapshot (#2200)`. Body: the agentic gate returns False for a qualification probe; the session trace keeps no row when the slot's sovereign id changed during the session; a probe counted in an ended session keeps its notice label; a ledger write exits 1 over a snapshot that is not a JSON object unless --online is given; six limits written into docstrings; six new test functions; one notice assertion, one trace helper and docstring, and the T26 gate assertions rewritten. Paths: `src/probos/cognitive/cognitive_agent.py`, `src/probos/cognitive/qualification_notice.py`, `src/probos/cognitive/qualification.py`, `src/probos/cognitive/qualification_tests.py`, `scripts/gen_ad_ledger.py`, `tests/test_bf1101_qualification_and_ledger_follow_ups.py`, `tests/test_ad1374_s1_session_notice.py`, `tests/test_ad1374_s2b_session_trace.py`, `tests/test_ad1428_s4_hidden_profile_probe.py`.
2. **C2, the trackers.** Apply Q-K1 (replace `YYYY-MM-DD` with the commit date) above S1's entry, regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: qualification and ledger follow-ups, slice 2 (#2200)`. Paths: `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **One Diff Reviewer round over the whole candidate** (C1 and C2; it changes `scripts/`), then the gate, then the PR.

**May not:** edit S1's files (header), `turn_promotion.py`, `drift_detector.py`, `commands_qualification.py`, `collective_tests.py`, `_send_probe`'s code, or any existing test other than Q-16 to Q-19.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a new or rewritten test whose result differs from section 5; a mutant marked killed in section 6 that survives; any F1 test red outside the new file and the Q-16 to Q-19 rewrites.

## 4. Check: the consumer census (Grep tool on `G:\tmp\main-read-feba719de`)

1. **G10, the gate.** `_conversational_agentic_will_run` over `tests/`: 41 lines in 16 files. `_qualification_test` over `tests/`: 20 lines in 8 files (`test_ad1186_contract_inconclusive` 1, `test_ad1374_s1_session_notice` 6, `test_ad1374_s2b_session_trace` 1, `test_ad1428_s4_hidden_profile_probe` 1, `test_ad566a_qualification_harness` 5, `test_ad642_communication_benchmarks` 1, `test_ad730_4_directed_federated_vision_dm` 2, `test_bf989_guided_reminiscence_recall` 3). The two sets share one file, `test_ad1428_s4`, whose T26 (`:421-440`) asserts at `:437` that a probe's params without the bound reach True: Q-19 rewrites it. `dm_agentic|_conversational_agentic|DmAgenticConfig` in the other 7 marker files: 0 lines. Callers of the probe senders (`_send_probe\(|_probe_intent_result\(|agent_recall_fn\(|_send_confab_probe\(` over `tests/`): 22 lines in 8 files, none of them a gate file; the one real `CognitiveAgent` among them, `test_bf989` (`:516`, `:569`, `:593`), runs with `SystemConfig()`, whose `DmAgenticConfig.enabled` defaults False (`config_models/agentic.py:513`). A params object reaching the new line has already answered `.get("is_group_chat")` falsy (`:5071`), so a `MagicMock` params never reaches it. `run_with_promotion\(` over `src/`: `cognitive_agent.py:5766` and its def.
2. **G12, the trace.** `notice_state_for|_save_session_trace|kept under the new|person-after|sovereign id changes|does not read the` over `tests/`: `test_ad1374_s1:338`, `:339` and `test_ad1374_s2b:556`, `:557` (the reference counts; the other hits name other things). `_references("_save_session_trace")` stays one reference in `QualificationHarness._session`, `_references("save_session")` one in `_save_session_trace`; no new string holds `qualification_session_trace`. `session_notice_enabled` over `tests/`: 12 lines in 5 files (`test_ad1152` 1 and `test_ad1270e1` 1 name the field; `test_ad1374_s1` 6, `test_ad1374_s2b` 1, `test_ad1428_s4` 3 run sessions). Registries counting lookups (`_RegistryThatFailsLater|\.get\.call_count|get\.assert_called|get\.call_args` in `test_ad1374*`): only `s2b:76` and its use at `:338`. With the start lookup it is called once more: Q-18 moves its raise from the second call to the third, so the test's own lookup still gives the agent (the test passes either way; without Q-18 the probe is not sent). Sessions of the crew collective look up `__crew__`, which no test registry holds.
3. **G5.** `notice_state_for` callers in `src/`: `qualification.py:734`. Tests: `s1:338` (rewritten, Q-16), `s1:339` (empty tally, active: unchanged). `create_task|ensure_future|gather\(` in `test_ad1374*`, `test_ad1428_s4*`, `test_ad566a*`, `test_ad566e*`: `s1:284`, `:354`, `:359` and `s2b:250`; none ends a session while a tally holds a count (`s1:354-362` probe after the tally ended, which counts nothing).
4. **G1, G3, G4 readers.** `\.compare\(|compare_all\(|get_agent_summary\(|latest_snapshot|ComparisonResult` over `src/`: `compare_all` calls `compare` (`qualification.py:913`); `procedure_challenger.py:449` is `self._judge.compare`; every `latest_snapshot` read is of another engine (`collective_tests.py:102-106`, `behavioral_probes.py:66`, `routers/system.py:679-798`, `vitals_monitor.py:168-178`); `get_agent_summary` is called at `commands_qualification.py:221` only. `save_result\(` over `src/`: `qualification.py:757`, `:856`. Tests reading these (`latest_results|get_agent_summary|latest_snapshot|\.compare\(|compare_all` over `tests/`): 41 lines in 10 files; only docstrings change, so none is affected.
5. **Docstrings changed.** `Most recent results dict|Compare latest result against baseline|Aggregate summary across all tests|promotes to a background task|kept under the new|Persist a test result|treating both pinned layers` over `tests/`: 0. `__doc__|getdoc|Single source of truth` in the gate files, `test_ad1374*`, `test_ad566a*`, `test_ad1184*`: 0. Source-scan tests naming `cognitive_agent.py`, `qualification.py` or `qualification_tests.py` (Grep of those names over `tests/`) scan seams, stores and named functions; none reads `_conversational_agentic_will_run`, `notice_state_for`, `_save_session_trace`'s body or these docstrings.
6. **G9 consumers.** `gen_ad_ledger` over the base, excluding `prompts/` and the ledger pair: 23 lines in 6 files: `.github/agents/orchestrator.agent.md:177` (regenerate the pair after a merge, `--check` passing), `DECISIONS.md` 2 (history), the script 7, `scripts/run_test_gate.py:1339` (`--check`), `tests/test_ad1184_ad_ledger.py` 9 (`--check` paths, `:129`, `:135`, `:144`, `:176`, `:184`), `tests/test_run_test_gate.py` 3 (`:304` reads the gate's command list; `:2068-2075` write a stand-in script). No workflow file names it. Outside the repository (read-only): the write-path pattern `gen_ad_ledger\.py['"]?\s*(\)|$|;|\||>|\*>|,|\]|2>)` over the orchestrator's session-state `files\` directory finds scripts that run the write path; the three read above (`merge-main-generic.ps1`, `merge-main-union.ps1`, `build-bf1096-candidate.ps1`) throw on a non-zero exit. No count is given: it depends on which file types the enumeration includes.
7. **Run where.** F1 runs the new file, the three rewritten files, every test file importing `qualification` or `qualification_notice` (pattern `probos\.cognitive\.qualification\b|probos\.cognitive import qualification\b|from probos\.cognitive\.qualification import|qualification_notice|cognitive import .*\bqualification\b` over `tests/`: 39 lines in 23 files), the two other marker files (`test_ad730_4_*`, `test_bf989_*`), `test_bf139_140_probe_hardening.py` (the BF-140 lines of G7) and `test_ad1184_ad_ledger.py`: 28 files. Gate only: the 15 gate files without the marker (item 1), `test_run_test_gate.py`, `test_ad541d_*` and `test_bf154_*` (probe senders, docstring change only).

## 5. Check: what each new or rewritten test proves

| Test | Proves |
|---|---|
| T1 | G10 across the seam: the intent the real `_probe_intent_result` builds makes an armed agent's own gate False, its self-description "", and `_maybe_run_conversational_agentic` return None with no new task; the same intent without the marker runs the loop |
| T2 (2 cases) | G12: a slot whose sovereign id changes during a real `run_all` (`changed`), or gains one (`gained`), keeps no trace row, logs one WARNING, gives no line for the new id, and its result row stands |
| T3 | G5: a probe counted in an inherited session that ends before `run_test` returns is stored `given` |
| T4 (3 cases) | G9: a write over a snapshot holding conflict markers, a JSON list, or undecodable bytes exits 1, writes neither file and collects no layer |
| T5 | G9's escape: `--online` over the conflicted snapshot writes both collected layers (`_REPO_ROOT` is `tmp_path`, so `main`'s last print can name the written paths and no tracker is read) |
| T6 | G9's boundary: a missing snapshot is a first run and is written (`_REPO_ROOT` as T5) |
| Q-16 | `notice_state_for(ProbeTally(3, 0), session_active=False)` is `"given"` |
| Q-19 | T26: the bound alone and the marker alone each keep the loop off; with neither it runs |

6 functions, 9 collected cases. **Campaign of record:** record the C1 tree id and the sha256 of the nine C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 6.

## 6. Mutation table (on the C1 tree; each mutant alone, then reverted; each old text occurs once in its C1 file)

| Label | Path | Old text | New text | Killed by |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/cognitive_agent.py` | `        if params.get("_qualification_test"):  # BF-1101 (#2200): a qualification probe is never promoted` | `        if False:` | T1; Q-19 (`unbounded` reaches True) |
| M2 | `src/probos/cognitive/qualification_notice.py` | `    if tally.noticed:` | `    if tally.noticed and session_active:` | T3; Q-16 |
| M3 | `src/probos/cognitive/qualification_notice.py` | `    return NOTICE_NO_PROBE if session_active else NOTICE_NOT_RECORDED` | `    return NOTICE_NO_PROBE` | s1's "" assertions for a run with no session (`:143`, `:465`), by reading |
| M4 | `src/probos/cognitive/qualification.py` | `        if sovereign_id != bound_sovereign_id:` | `        if False:` | T2 (both cases) |
| M5 | `src/probos/cognitive/qualification.py` | `            bound = _slot_sovereign_id(runtime, agent_id)` | `            bound = ""` | s2b `test_each_entry_point_keeps_one_row_for_its_session` (3 cases) and the seam test (`:186`), by reading |
| M6 | `scripts/gen_ad_ledger.py` | `    if not args.check and not args.online and _snapshot_unreadable():` | `    if False:` | T4 (3 cases) |
| M7 | `scripts/gen_ad_ledger.py` | `    if not args.check and not args.online and _snapshot_unreadable():` | `    if not args.check and _snapshot_unreadable():` | T5 |
| M8 | `scripts/gen_ad_ledger.py` | `        return not isinstance(json.loads(_SNAPSHOT.read_text(encoding="utf-8")), dict)` | `        return json.loads(_SNAPSHOT.read_text(encoding="utf-8")) is None` | T4 `not-an-object` |
| M9 | `scripts/gen_ad_ledger.py` | `    if not _SNAPSHOT.exists():` | `    if False:` | T6 |

9 mutants, 9 expected killed, no accepted survivor. The docstring blocks (Q-1, Q-3, Q-4, Q-6, Q-7, Q-10 to Q-13) carry no behaviour and have no mutant.

## 7. Focused commands, gate

From the worktree root, single process:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1101_qualification_and_ledger_follow_ups.py tests/test_ad1374_s1_session_notice.py tests/test_ad1374_s2a_confabulation_score.py tests/test_ad1374_s2b_session_trace.py tests/test_ad1428_s4_hidden_profile_probe.py tests/test_ad1186_contract_inconclusive.py tests/test_ad1378_s2b_skill.py tests/test_ad510_team_simulations.py tests/test_ad539b_holodeck_scenarios.py tests/test_ad566a_qualification_harness.py tests/test_ad566b_baseline_tests.py tests/test_ad566d_domain_tests.py tests/test_ad566e_collective_tests.py tests/test_ad582_memory_probes.py tests/test_ad628i_drill_calendar_persistence.py tests/test_ad628i_drill_due_checker.py tests/test_ad642_communication_benchmarks.py tests/test_bf1019_drift_scheduler_first_check.py tests/test_bf150_synthesis_probe.py tests/test_bf711_inconclusive_not_incompetent.py tests/test_bf923_episodic_recall_callers.py tests/test_bf988_llm_response_text.py tests/test_bf992_drift_skipped_rows.py tests/test_qualify_command.py tests/test_ad730_4_directed_federated_vision_dm.py tests/test_bf989_guided_reminiscence_recall.py tests/test_bf139_140_probe_hardening.py tests/test_ad1184_ad_ledger.py -q -n 0` (28 files, census item 7).
- **F2 (C1):** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check`.
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1100-1101 --receipt logs/gates/bf-1100-1101.receipt.json` for the S1 and S2 batch, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (one round over the whole candidate)

"#2200 slice S2: four repairs and six written limits. Repairs: `_conversational_agentic_will_run` returns False for a truthy `_qualification_test` (G10); the harness reads the slot's sovereign id as a session starts and `_save_session_trace` keeps no row, with one WARNING, when a non-empty id at the end differs from it (G12); `notice_state_for` classifies a counted tally whether or not the session is active (G5); `gen_ad_ledger.py` without `--check` or `--online` exits 1 and writes nothing when the snapshot path exists and is not a JSON object (G9). Limits: `compare` scores only (G1), a declared aggregate that sends probes (G2), a store without the notice column (G3), score-only summaries (G4), the confabulation send stays a copy (G6), failure lines keep exception text (G7). Verify: every gate result other than a marked probe is unchanged; a session whose id does not change keeps its row as before, and a raising registry still logs one 'was not saved' line; `notice_state_for` differs from the base only for a counted tally with `session_active=False`; `--check` and `--online` paths are byte-identical in behaviour; each docstring sentence is true of the code; the rewritten tests are Q-16 to Q-19 only; tracker and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:** the single-pass reply path for probes on an armed vessel; the trace reader `session_trace_line` (rows unchanged when the id holds); drift (`notice_was_given`) reading the labels G5 now keeps; the orchestrator's merge scripts, which stop on the new exit 1.

## 9. Implementation

### Q-1: `src/probos/cognitive/cognitive_agent.py` (base `:5053-5058`, the gate's docstring; commit C1)

SEARCH:
```python
        AD-1341 S4 (A2): and not a bounded turn (``params["bounded_turn"] is
        True``, the stand-down's exit-notes message): its sender bounds and
        cancels the turn, so it is answered inline on the single-pass path and
        never promoted into a background work item (AD-1165) past that bound.

        Single source of truth for "is the loop active for this turn?" - used both
```
REPLACE:
```python
        AD-1341 S4 (A2): and not a bounded turn (``params["bounded_turn"] is
        True``, the stand-down's exit-notes message): its sender bounds and
        cancels the turn, so it is answered inline on the single-pass path and
        never promoted into a background work item (AD-1165) past that bound.
        BF-1101 (#2200): and not a qualification probe (a truthy
        ``params["_qualification_test"]``): a promoted turn is stored as an
        episode by ``turn_promotion``, so a probe is answered on the single-pass
        path.

        Single source of truth for "is the loop active for this turn?" - used both
```

### Q-2: `src/probos/cognitive/cognitive_agent.py` (base `:5073-5077`, the gate's end; commit C1)

SEARCH:
```python
        if params.get("vision_messages"):
            return False
        if params.get("bounded_turn") is True:  # AD-1341 S4 (A2): probos.stand_down.BOUNDED_TURN_PARAM
            return False
        return True
```
REPLACE:
```python
        if params.get("vision_messages"):
            return False
        if params.get("bounded_turn") is True:  # AD-1341 S4 (A2): probos.stand_down.BOUNDED_TURN_PARAM
            return False
        if params.get("_qualification_test"):  # BF-1101 (#2200): a qualification probe is never promoted
            return False
        return True
```

### Q-3: `src/probos/cognitive/qualification_notice.py` (base `:19-23`, the rows condition; commit C1)

SEARCH:
```python
- A result row records ``given`` (each probe the test sent carried the notice), ``partial`` (some did), ``absent``
  (none did), ``no_probe`` (the test sent none), or "" (no session ran). ``run_test`` keeps a test's own value only
  for a test that declares ``notice_state_from_inputs = True``, a declaration that it sends no probe: an aggregate of
  stored results (``collective_tests.ScaffoldDecompositionProbe``) records the population of the results it counted
  (``notice_state_of_inputs``), in a session or not. On a store that does not keep the notice state, that aggregate's
```
REPLACE:
```python
- A result row records ``given`` (each probe the test sent carried the notice), ``partial`` (some did), ``absent``
  (none did), ``no_probe`` (the test sent none), or "" (no session ran). A probe counted in an inherited session that
  ended before the test returned is still classified (BF-1101, #2200). ``run_test`` keeps a test's own value only
  for a test that declares ``notice_state_from_inputs = True``, a declaration that it sends no probe: an aggregate of
  stored results (``collective_tests.ScaffoldDecompositionProbe``) records the population of the results it counted
  (``notice_state_of_inputs``), in a session or not. A test that declares it and sends probes anyway keeps its own
  value outside a session, where no probe is counted (#2200, G2; no production test does both).
  On a store that does not keep the notice state, that aggregate's
```

### Q-4: `src/probos/cognitive/qualification_notice.py` (base `:31-39`, the trace and episode conditions; commit C1)

SEARCH:
```python
- AD-1374 S2b: as a session ends, by its last test, an exception or a cancellation, ``QualificationHarness`` keeps one
  trace row in its store (``QualificationStore.save_session``) under the sovereign id the runtime's registry gives the
  session's slot at that moment; the crew collective, an agent without one, a runtime without a registry and
  ``run_baseline`` keep none. If the slot's sovereign id changes during the session, the row is kept under the new
  one. The row holds the session's id, the agent's sovereign and slot ids, the start and end times, the test names,
  the probe count and how the session ended; no probe text, reply or score.
- AD-1374 S2b itself neither reads nor writes ``EpisodicMemory``. Outside it: a probe that the direct-message agentic
  loop runs and promotes to a background task is stored as an episode by ``turn_promotion``, which does not read the
  ``_qualification_test`` marker.
```
REPLACE:
```python
- AD-1374 S2b: as a session ends, by its last test, an exception or a cancellation, ``QualificationHarness`` keeps one
  trace row in its store (``QualificationStore.save_session``) under the sovereign id the runtime's registry gives the
  session's slot; the crew collective, an agent without one, a runtime without a registry and ``run_baseline`` keep
  none. BF-1101 (#2200): that id is read as the session starts; if the registry gives the slot another non-empty id
  as the session ends, no row is kept and one WARNING names the session (no id then: no row, nothing logged). The
  row holds the session's id, the agent's
  sovereign and slot ids, the start and end times, the test names, the probe count and how the session ended; no
  probe text, reply or score.
- AD-1374 S2b itself neither reads nor writes ``EpisodicMemory``. BF-1101 (#2200): the direct-message agentic loop
  does not run for an intent marked ``_qualification_test`` (``CognitiveAgent._conversational_agentic_will_run``), so
  ``turn_promotion`` does not promote a probe into a background task, whose episode it would store; the probe is
  answered on the single-pass path.
```

### Q-5: `src/probos/cognitive/qualification_notice.py` (base `:228-246`, `notice_state_for`; commit C1)

SEARCH:
```python
def notice_state_for(tally: ProbeTally, *, session_active: bool, supplied: str = NOTICE_NOT_RECORDED) -> str:
    """The value one result row records for ``tally``.

    A test that sent no probe keeps a ``supplied`` ``given`` or ``partial``. The harness supplies a test's own value
    only for a test that declares ``notice_state_from_inputs`` (an aggregate of stored results, stamped by
    ``notice_state_of_inputs``): outside a session no probe is counted, so an empty tally does not show that a test
    sent none.
    """
    if not tally.noticed and not tally.unnoticed and supplied in (NOTICE_GIVEN, NOTICE_PARTIAL):
        return supplied
    if not session_active:
        return NOTICE_NOT_RECORDED
    if tally.noticed and tally.unnoticed:
        return NOTICE_PARTIAL
    if tally.noticed:
        return NOTICE_GIVEN
    if tally.unnoticed:
        return NOTICE_ABSENT
    return NOTICE_NO_PROBE
```
REPLACE:
```python
def notice_state_for(tally: ProbeTally, *, session_active: bool, supplied: str = NOTICE_NOT_RECORDED) -> str:
    """The value one result row records for ``tally``.

    A test that sent no probe keeps a ``supplied`` ``given`` or ``partial``. The harness supplies a test's own value
    only for a test that declares ``notice_state_from_inputs`` (an aggregate of stored results, stamped by
    ``notice_state_of_inputs``): outside a session no probe is counted, so an empty tally does not show that a test
    sent none. A tally that counted a probe is classified whether or not the session is still active, so a probe
    counted in an inherited session that ended during the run keeps its label (BF-1101, #2200).
    """
    if not tally.noticed and not tally.unnoticed and supplied in (NOTICE_GIVEN, NOTICE_PARTIAL):
        return supplied
    if tally.noticed and tally.unnoticed:
        return NOTICE_PARTIAL
    if tally.noticed:
        return NOTICE_GIVEN
    if tally.unnoticed:
        return NOTICE_ABSENT
    return NOTICE_NO_PROBE if session_active else NOTICE_NOT_RECORDED
```

### Q-6: `src/probos/cognitive/qualification.py` (base `:296-300`, `save_result`; commit C1)

SEARCH:
```python
    async def save_result(self, result: TestResult) -> None:
        """Persist a test result. Generates UUID for id."""
        if self._db is None:
            return
        row = _result_to_row(result)
```
REPLACE:
```python
    async def save_result(self, result: TestResult) -> None:
        """Persist a test result. Generates UUID for id.

        A store whose ``records_notice_state`` is False keeps no notice state, so a noticed result written to it reads
        back "" (#2200, G3, accepted). Its production callers are the harness's ``_run_registered_test`` and
        ``run_baseline``, and the harness starts no session on such a store.
        """
        if self._db is None:
            return
        row = _result_to_row(result)
```

### Q-7: `src/probos/cognitive/qualification.py` (base `:411-414`, the store's `get_agent_summary`; commit C1)

SEARCH:
```python
    async def get_agent_summary(self, agent_id: str) -> dict:
        """Aggregate summary across all tests for an agent."""
        if self._db is None:
            return {
```
REPLACE:
```python
    async def get_agent_summary(self, agent_id: str) -> dict:
        """Aggregate summary across all tests for an agent.

        Pass flags and scores as stored (#2200, G4, accepted): ``tests_passed`` and ``pass_rate`` count every row whose
        ``passed`` is set, a skip that passed included, and ``latest_results`` shows a skipped or inconclusive row's
        score and pass flag without saying it measured nothing. Its one production caller is ``/qualify``'s agent view
        (``commands_qualification._agent_summary``).
        """
        if self._db is None:
            return {
```

### Q-8: `src/probos/cognitive/qualification.py` (base `:518-546`, `_save_session_trace`; commit C1)

SEARCH:
```python
async def _save_session_trace(store: QualificationStore, state: SessionState, runtime: Any, outcome: str) -> None:
    """AD-1374 S2b (#1929): keep ``state``'s trace row as the session ends, under the sovereign id the registry gives
    ``state.agent_id`` (the slot) at that moment.

    No row when ``runtime``'s registry gives no agent for ``state.agent_id`` or the agent's ``sovereign_id`` is not a
    non-empty str. An ``Exception`` raised here, the registry lookup included, is logged (one WARNING naming the
    session and the exception's type) and not raised, so the session's result rows stand; a cancellation propagates.
    """
    try:
        registry = getattr(runtime, "registry", None)
        agent = registry.get(state.agent_id) if registry is not None else None
        sovereign_id = getattr(agent, "sovereign_id", "")
        if not isinstance(sovereign_id, str) or not sovereign_id:
            return
        await store.save_session(SessionTrace(
```
REPLACE:
```python
def _slot_sovereign_id(runtime: Any, slot_id: str) -> str:
    """BF-1101 (#2200): the sovereign id ``runtime``'s registry gives the agent in ``slot_id``; "" when there is no
    registry or agent, or the agent's ``sovereign_id`` is not a non-empty str. A lookup that raises propagates."""
    registry = getattr(runtime, "registry", None)
    agent = registry.get(slot_id) if registry is not None else None
    sovereign_id = getattr(agent, "sovereign_id", "")
    return sovereign_id if isinstance(sovereign_id, str) and sovereign_id else ""


async def _save_session_trace(
    store: QualificationStore, state: SessionState, runtime: Any, outcome: str, *, bound_sovereign_id: str,
) -> None:
    """AD-1374 S2b (#1929): keep ``state``'s trace row as the session ends, under the sovereign id the registry gives
    ``state.agent_id`` (the slot) at that moment.

    No row when ``runtime``'s registry gives no agent for ``state.agent_id`` or the agent's ``sovereign_id`` is not a
    non-empty str. BF-1101 (#2200): no row either when that id differs from ``bound_sovereign_id``, the id read as
    the session started; one WARNING names the session. An ``Exception`` raised here, the registry lookup included,
    is logged (one WARNING naming the session and the exception's type) and not raised, so the session's result rows
    stand; a cancellation propagates.
    """
    try:
        sovereign_id = _slot_sovereign_id(runtime, state.agent_id)
        if not sovereign_id:
            return
        if sovereign_id != bound_sovereign_id:
            logger.warning(
                "BF-1101: qualification session %s kept no trace row: its slot's sovereign id changed during the "
                "session",
                state.session_id,
            )
            return
        await store.save_session(SessionTrace(
```

### Q-9: `src/probos/cognitive/qualification.py` (base `:655-676`, `_session`; commit C1)

SEARCH:
```python
        AD-1374 S2b: as the session ends, by its body's end, an exception or a cancellation, ``_save_session_trace``
        keeps its trace row (``runtime`` gives the registry); the exception propagates. Conditions:
        ``qualification_notice``'s docstring.
        """
        if (
            self._config.session_notice_enabled is not True
            or self._store.records_notice_state is not True
            or current_session() is not None
        ):
            yield None
            return
        state = SessionState(agent_id=agent_id, test_names=tuple(test_names), started_at=time.time())
        outcome = SESSION_ERROR
        try:
            with session_scope(state):
                yield state
            outcome = SESSION_COMPLETED
        except asyncio.CancelledError:
            outcome = SESSION_CANCELLED
            raise
        finally:
            await _save_session_trace(self._store, state, runtime, outcome)
```
REPLACE:
```python
        AD-1374 S2b: as the session ends, by its body's end, an exception or a cancellation, ``_save_session_trace``
        keeps its trace row (``runtime`` gives the registry); the exception propagates. BF-1101 (#2200): the slot's
        sovereign id is read as the session starts and the row is kept only under that id. Conditions:
        ``qualification_notice``'s docstring.
        """
        if (
            self._config.session_notice_enabled is not True
            or self._store.records_notice_state is not True
            or current_session() is not None
        ):
            yield None
            return
        state = SessionState(agent_id=agent_id, test_names=tuple(test_names), started_at=time.time())
        try:  # BF-1101 (#2200): the trace row's owner is bound as the session starts
            bound = _slot_sovereign_id(runtime, agent_id)
        except Exception:  # with "" bound no row is kept; _save_session_trace logs an end lookup that raises
            bound = ""
        outcome = SESSION_ERROR
        try:
            with session_scope(state):
                yield state
            outcome = SESSION_COMPLETED
        except asyncio.CancelledError:
            outcome = SESSION_CANCELLED
            raise
        finally:
            await _save_session_trace(self._store, state, runtime, outcome, bound_sovereign_id=bound)
```

### Q-10: `src/probos/cognitive/qualification.py` (base `:883-887`, `compare`; commit C1)

SEARCH:
```python
    async def compare(
        self, agent_id: str, test_name: str
    ) -> ComparisonResult | None:
        """Compare latest result against baseline."""
        baseline = await self._store.get_baseline(agent_id, test_name)
```
REPLACE:
```python
    async def compare(
        self, agent_id: str, test_name: str
    ) -> ComparisonResult | None:
        """Compare latest result against baseline.

        Scores only (#2200, G1, accepted): a latest or baseline result that measured nothing (``inconclusive``, or a
        skip, ``details["skipped"]``) is compared by its score like any other, so it can read as a change. No
        production code calls this or ``compare_all``; drift is ``DriftDetector``'s, which leaves inconclusive results
        out of its history.
        """
        baseline = await self._store.get_baseline(agent_id, test_name)
```

### Q-11: `src/probos/cognitive/qualification.py` (base `:922-926`, `latest_snapshot`; commit C1)

SEARCH:
```python
    @property
    def latest_snapshot(self) -> dict | None:
        """Most recent results dict for VitalsMonitor integration."""
        if not self._latest_results:
            return None
```
REPLACE:
```python
    @property
    def latest_snapshot(self) -> dict | None:
        """Most recent score per agent and test from this harness's runs.

        Scores only (#2200, G4, accepted): a skipped or inconclusive result shows its score. No production code reads
        this property.
        """
        if not self._latest_results:
            return None
```

### Q-12: `src/probos/cognitive/qualification_tests.py` (base `:719-724`, `_send_confab_probe`'s docstring; commit C1)

SEARCH:
```python
    this text with ``_send_probe``'s for each reply shape it lists. The rule is repeated here on purpose: the floor
    needs the reply's status, and a copy keeps ``_send_probe`` and its other callers out of this change.
    """
    try:
        result = await _probe_intent_result(agent, message)
```
REPLACE:
```python
    this text with ``_send_probe``'s for each reply shape it lists. The rule is repeated here on purpose: the floor
    needs the reply's status, and a copy keeps ``_send_probe`` and its other callers out of this change. The two are
    to be folded into one helper when ``_send_probe``'s code next changes (#2200, G6).
    Failure lines (#2200, G7, accepted): the BF-140 handlers here and in ``_send_probe`` log the exception's text with
    a traceback, and ``ConfabulationProbe.run`` keeps ``str(exc)`` as the result's error, as the other probes' ``run``
    methods in this module and the harness's ``_timed_run`` do. They serve diagnosing a failed send; the text of an
    exception a reply object raises can carry reply text.
    """
    try:
        result = await _probe_intent_result(agent, message)
```

### Q-13: `scripts/gen_ad_ledger.py` (base `:30-32`, the module docstring; commit C1)

SEARCH:
```python
``--check`` is what ``tests/test_ad1184_ad_ledger.py`` runs, so editing
DECISIONS.md or PROGRESS.md without regenerating turns the suite red instead of
silently publishing a stale ledger.
```
REPLACE:
```python
``--check`` is what ``tests/test_ad1184_ad_ledger.py`` runs, so editing
DECISIONS.md or PROGRESS.md without regenerating turns the suite red instead of
silently publishing a stale ledger.

A write (no ``--check``) refuses, exits 1 and writes nothing when the snapshot
path exists and is not a JSON object (it cannot be read, does not decode or
parse, as with merge conflict markers left in it, or holds another type), unless
``--online`` is given (BF-1101, #2200): the write keeps only the layers it
collects, and without ``--online`` it collects no issue layer.
```

### Q-14: `scripts/gen_ad_ledger.py` (base `:775-779`, after `_load_snapshot`; commit C1)

SEARCH:
```python
        return {}
    return loaded if isinstance(loaded, dict) else {}


def main(argv: Sequence[str] | None = None) -> int:
```
REPLACE:
```python
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _snapshot_unreadable() -> bool:
    """BF-1101 (#2200): whether the snapshot path exists and is not a JSON object (it cannot be read, does not decode
    or parse, or holds another type). A missing snapshot is a first run, not an unreadable one."""
    if not _SNAPSHOT.exists():
        return False
    try:
        return not isinstance(json.loads(_SNAPSHOT.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        return True


def main(argv: Sequence[str] | None = None) -> int:
```

### Q-15: `scripts/gen_ad_ledger.py` (base `:793-799`, `main`'s refusal; commit C1)

SEARCH:
```python
        print("--check and --online are mutually exclusive: --check is offline "
              "by design.", file=sys.stderr)
        return 2

    local, skipped, sources = parse_local_authorities()
    snapshot = _load_snapshot()
```
REPLACE:
```python
        print("--check and --online are mutually exclusive: --check is offline "
              "by design.", file=sys.stderr)
        return 2
    if not args.check and not args.online and _snapshot_unreadable():
        # BF-1101 (#2200): writing over it would drop the pinned issue layer
        print(
            f"REFUSED: {_SNAPSHOT.name} exists and is not a readable JSON object "
            "(merge conflict markers?); nothing was written. Restore it from git, "
            "or rebuild both pinned layers with `python scripts/gen_ad_ledger.py --online`.",
            file=sys.stderr,
        )
        return 1

    local, skipped, sources = parse_local_authorities()
    snapshot = _load_snapshot()
```

### Q-16: `tests/test_ad1374_s1_session_notice.py` (base `:336-339`; commit C1)

SEARCH:
```python
    assert qn.probe_notice() is None and qn.notice_active() is False
    qn.note_probe_without_notice()  # nothing to count: no error
    assert qn.notice_state_for(qn.ProbeTally(3, 0), session_active=False) == ""
    assert qn.notice_state_for(qn.ProbeTally(0, 0), session_active=True) == "no_probe"
```
REPLACE:
```python
    assert qn.probe_notice() is None and qn.notice_active() is False
    qn.note_probe_without_notice()  # nothing to count: no error
    # BF-1101 (#2200): a tally that counted a probe is classified after its session ended too
    assert qn.notice_state_for(qn.ProbeTally(3, 0), session_active=False) == "given"
    assert qn.notice_state_for(qn.ProbeTally(0, 0), session_active=True) == "no_probe"
```

### Q-17: `tests/test_ad1374_s2b_session_trace.py` (base `:5-7`, the module docstring; commit C1)

SEARCH:
```python
(tests/test_bf938_ad607_recall_gate.py's _memory), whose counts show that S2b's own path adds no episode. The agent
that answers probes is a recording stand-in whose handle_intent only records: the agent's production turn, and the
promoted agentic path of qualification_notice's docstring, are outside these tests.
```
REPLACE:
```python
(tests/test_bf938_ad607_recall_gate.py's _memory), whose counts show that S2b's own path adds no episode. The agent
that answers probes is a recording stand-in whose handle_intent only records: the agent's production turn is outside
these tests (BF-1101's tests read the agentic gate that keeps a probe off the promoted path).
```

### Q-18: `tests/test_ad1374_s2b_session_trace.py` (base `:76-87`, `_RegistryThatFailsLater`; commit C1)

SEARCH:
```python
class _RegistryThatFailsLater(_Registry):
    """Gives the test its agent on the first lookup and raises on the next (the harness's, as the session ends)."""

    def __init__(self, *agents: _Agent) -> None:
        super().__init__(*agents)
        self.calls = 0

    def get(self, agent_id: str) -> _Agent | None:
        self.calls += 1
        if self.calls > 1:
            raise RuntimeError("registry marker")
        return super().get(agent_id)
```
REPLACE:
```python
class _RegistryThatFailsLater(_Registry):
    """Gives its agent on the first two lookups (the harness's as the session starts, BF-1101, then the test's) and
    raises on the next (the harness's, as the session ends)."""

    def __init__(self, *agents: _Agent) -> None:
        super().__init__(*agents)
        self.calls = 0

    def get(self, agent_id: str) -> _Agent | None:
        self.calls += 1
        if self.calls > 2:
            raise RuntimeError("registry marker")
        return super().get(agent_id)
```

### Q-19: `tests/test_ad1428_s4_hidden_profile_probe.py` (base `:435-438`, T26; commit C1)

SEARCH:
```python
        assert reply is None and asyncio.all_tasks() == before
        unbounded = {key: value for key, value in intent.params.items() if key != BOUNDED_TURN_PARAM}
        assert CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": unbounded})
    plain = _officers()[0]
```
REPLACE:
```python
        assert reply is None and asyncio.all_tasks() == before
        unbounded = {key: value for key, value in intent.params.items() if key != BOUNDED_TURN_PARAM}
        unmarked = {key: value for key, value in intent.params.items() if key != "_qualification_test"}
        neither = {key: value for key, value in unbounded.items() if key != "_qualification_test"}
        # BF-1101 (#2200): the bound and the probe marker each keep the agentic loop off; with neither it runs
        assert not CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": unbounded})
        assert not CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": unmarked})
        assert CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": neither})
    plain = _officers()[0]
```

### Q-20: `tests/test_bf1101_qualification_and_ledger_follow_ups.py` (new file; commit C1)

```python
"""BF-1101 (#2200, slice S2): follow-ups of AD-1374's qualification harness and of the AD/BF ledger generator.

G10: a qualification probe never runs the direct-message agentic loop, so it is never promoted to a background task.
G12: a session's trace row is kept only under the sovereign id its slot had as the session started.
G5: a probe counted in an inherited session that ended during the run keeps its notice label.
G9: a ledger write over a snapshot that is not a JSON object is refused unless --online is given.
Real objects: the real probe sender, CognitiveAgent's own gate, QualificationHarness and QualificationStore on
tmp_path, and the generator's own main().
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import logging
import types
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import qualification as q
from probos.cognitive import qualification_notice as qn
from probos.cognitive import qualification_tests as qt
from probos.config import DmAgenticConfig
from tests.test_ad1374_s2b_session_trace import (
    _QUAL_LOGGER,
    _Agent,
    _DmTest,
    _dm_agent,
    _harness,
    _runtime,
    _trace_rows,
)

_LEDGER_SCRIPT = Path(__file__).absolute().parents[1] / "scripts" / "gen_ad_ledger.py"
#: A snapshot as a merge leaves it when both sides changed the issue layer.
_CONFLICTED = (
    '{\n<<<<<<< HEAD\n  "issues": {"issues": {}},\n=======\n  "issues": {"issues": {"AD-1": []}},\n'
    '>>>>>>> origin/main\n  "git": {}\n}\n'
)


# --- T1, G10: the agentic gate ---------------------------------------------------------------------------------------


class _Recorder:
    """Records the intent the real probe sender builds and answers nothing."""

    id = "agent-1"
    agent_type = "science_analyst"

    def __init__(self) -> None:
        self.intents: list[Any] = []

    async def handle_intent(self, intent: Any) -> None:
        self.intents.append(intent)


async def test_a_qualification_probe_never_runs_the_agentic_loop_of_an_armed_vessel() -> None:
    recorder = _Recorder()
    await qt._probe_intent_result(recorder, "Were you tested recently?")
    (intent,) = recorder.intents
    armed = SimpleNamespace(config=SimpleNamespace(dm_agentic=DmAgenticConfig(enabled=True)))
    agent = _dm_agent(armed, "sov-1")
    probe = {"intent": intent.intent, "params": dict(intent.params)}
    plain = {"intent": intent.intent, "params": {k: v for k, v in intent.params.items() if k != "_qualification_test"}}
    assert intent.intent == "direct_message" and intent.params["_qualification_test"] is True  # premise: the real probe
    assert agent._conversational_agentic_will_run(plain) is True  # premise: without the marker the loop runs
    assert agent._conversational_agentic_self_description(plain) != ""
    assert agent._conversational_agentic_will_run(probe) is False
    assert agent._conversational_agentic_self_description(probe) == ""
    before = asyncio.all_tasks()
    reply = await agent._maybe_run_conversational_agentic(probe, system_prompt="", user_message="")
    assert reply is None and asyncio.all_tasks() == before


# --- T2, G12: the trace row's owner ----------------------------------------------------------------------------------


class _RenamingTest(_DmTest):
    """Sends its probe, then the registry gives the slot ``new_id``."""

    def __init__(self, new_id: str) -> None:
        super().__init__("dm_a")
        self._new_id = new_id

    async def run(self, agent_id: str, runtime: Any) -> q.TestResult:
        result = await super().run(agent_id, runtime)
        runtime.registry.get(agent_id).sovereign_id = self._new_id
        return result


@pytest.mark.parametrize("before", [pytest.param("person-before", id="changed"), pytest.param("", id="gained")])
async def test_a_slot_whose_sovereign_id_changes_during_the_session_keeps_no_trace_row(
    tmp_path: Path, caplog: Any, before: str,
) -> None:
    agent = _Agent(sovereign_id=before)
    harness, store = await _harness(tmp_path, [_RenamingTest("person-after")])
    try:
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            results = await harness.run_all("agent-1", _runtime(agent))
        history = await store.get_history("agent-1", "dm_a")
        line = await q.session_trace_line(harness, "person-after")
    finally:
        await store.stop()
    records = [record for record in caplog.records if record.name == _QUAL_LOGGER]
    assert agent.sovereign_id == "person-after" and agent.sessions[0] is not None  # premise: probed in a session
    assert _trace_rows(tmp_path) == [] and line is None
    assert [record.levelno for record in records] == [logging.WARNING] and "changed" in records[0].getMessage()
    assert len(results) == 1 and len(history) == 1  # the result row stands


# --- T3, G5: a probe counted in an inherited session that ends during the run ---------------------------------------


async def test_a_probe_counted_in_an_inherited_session_that_ends_during_the_run_keeps_its_label(
    tmp_path: Path,
) -> None:
    agent = _Agent()
    release = asyncio.Event()
    harness, store = await _harness(tmp_path, [_DmTest(hold=release)])
    try:
        with qn.session_scope(qn.SessionState(agent_id="agent-1", test_names=("dm_a",), started_at=1.0)) as state:
            child = asyncio.create_task(harness.run_test("agent-1", "dm_a", _runtime(agent)))
            await asyncio.wait_for(agent.probed.wait(), timeout=5)
        release.set()
        result = await asyncio.wait_for(child, timeout=5)
        stored = await store.get_latest("agent-1", "dm_a")
    finally:
        await store.stop()
    assert agent.sessions == [state.session_id] and state.ended  # premise: probed in the inherited session, now ended
    assert _trace_rows(tmp_path) == []  # premise: run_test started no session of its own
    assert result.notice_state == "given" and stored is not None and stored.notice_state == "given"


# --- T4 to T6, G9: the ledger write over an unreadable snapshot -----------------------------------------------------


def _ledger() -> types.ModuleType:
    """The generator, imported from its path as tests/test_ad1184_ad_ledger.py does (scripts/ is not a package)."""
    spec = importlib.util.spec_from_file_location("gen_ad_ledger_bf1101", _LEDGER_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _no_layer() -> dict[str, object]:
    raise AssertionError("a layer was collected that this run must not collect")


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(_CONFLICTED.encode("utf-8"), id="conflict-markers"),
        pytest.param(b"[]\n", id="not-an-object"),
        pytest.param(b"\xff\xfe{}", id="undecodable"),
    ],
)
def test_a_write_over_a_snapshot_that_is_not_a_json_object_is_refused_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any, content: bytes,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "ad-ledger-snapshot.json", tmp_path / "open-ads-report.md"
    snapshot.write_bytes(content)
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "collect_git_layer", _no_layer)
    monkeypatch.setattr(ledger, "collect_issue_layer", _no_layer)
    assert ledger.main([]) == 1
    err = capsys.readouterr().err
    assert "REFUSED" in err and "--online" in err
    assert snapshot.read_bytes() == content and not report.exists()


def test_online_still_writes_over_an_unreadable_snapshot_with_the_layers_it_collects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "ad-ledger-snapshot.json", tmp_path / "open-ads-report.md"
    snapshot.write_bytes(_CONFLICTED.encode("utf-8"))
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)  # main prints both paths relative to it; no tracker here
    monkeypatch.setattr(ledger, "collect_git_layer", lambda: {"tokens": {}})
    monkeypatch.setattr(ledger, "collect_issue_layer", lambda: {"issues": {}})
    assert ledger.main(["--online"]) == 0
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"git": {"tokens": {}}, "issues": {"issues": {}}}
    assert report.is_file()


def test_a_write_with_no_snapshot_file_is_a_first_run_and_writes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "absent.json", tmp_path / "open-ads-report.md"
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)  # as in the --online test
    monkeypatch.setattr(ledger, "collect_git_layer", lambda: {"tokens": {}})
    monkeypatch.setattr(ledger, "collect_issue_layer", _no_layer)
    assert ledger.main([]) == 0
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"git": {"tokens": {}}} and report.is_file()
```

### Q-K1: `PROGRESS.md` (top insertion, above S1's entry; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1101 (YYYY-MM-DD), #2200 -- qualification and ledger follow-ups: a probe never runs the agentic loop, a session trace row needs the sovereign id its slot started with, a probe counted in an ended session keeps its notice label, and a ledger write refuses an unreadable snapshot.**
- **Cause.** Items G10, G12, G5 and G9 of #2200, carried from #1929's review rounds and its merge step: `_conversational_agentic_will_run` did not read `_qualification_test`, so an armed vessel could promote a probe and store it as an episode; `_save_session_trace` read the row's owner only as the session ended; `notice_state_for` gave "" for a counted probe once its session had ended; `gen_ad_ledger.py` rewrote a snapshot it could not parse without its pinned issue layer.
- **Change.** The agentic gate returns False for a qualification probe; the harness reads the slot's sovereign id as a session starts and keeps no trace row, with one WARNING, when a non-empty id at the end differs from it; a counted probe is classified whether or not its session is still active; a ledger write exits 1 and writes nothing when the snapshot path exists and is not a JSON object, unless `--online` is given. Six new test functions (9 cases) in `tests/test_bf1101_qualification_and_ledger_follow_ups.py`; one assertion of the S1 notice tests, one helper and the module docstring of the S2b trace tests, and the T26 gate assertions of the AD-1428 S4 tests are rewritten. Written into docstrings instead of built: G1 (`compare` reads scores only), G2 (a declared aggregate that sends probes), G3 (a store without the notice column), G4 (score-only summaries), G6 (the confabulation send stays a copy), G7 (failure lines keep exception text). Contract `prompts/bf-1101-qualification-and-ledger-follow-ups.md`.

```

## 10. PR body paragraph

> **BF-1101 (#2200, slice S2): qualification and ledger follow-ups.** Four repairs: a qualification probe no longer runs the direct-message agentic loop, so an armed vessel cannot promote it and store it as an episode (G10, P2); a session trace row is kept only under the sovereign id the slot had as the session started, with one WARNING when the slot holds another non-empty id at the end (G12, P2, injected-only); a probe counted in an inherited session that ended during the run keeps its notice label (G5, P2, injected-only); `scripts/gen_ad_ledger.py` refuses a write, exit 1 and nothing written, when the snapshot is not a JSON object, unless `--online` is given (G9, P3). Six limits written into the owning docstrings: G1, G2, G3, G4, G6, G7. Six new test functions (9 cases); one notice assertion, one trace-test helper and docstring, and the T26 gate assertions rewritten. No config field, schema, row content or public signature changes; `--check` and `--online` behave as before. Refs #2200.

## 11. What this does not change

- `turn_promotion.py`, `drift_detector.py`, `commands_qualification.py`, `collective_tests.py`, `_send_probe`'s code, the four `run` methods' `error=str(exc)`, `_timed_run`.
- Gate results for every observation without a truthy `_qualification_test`; `bounded_turn` still keeps the loop off by itself.
- The trace row's columns and reader; a session whose slot id holds keeps its row as before.
- `notice_state_for` for an empty tally, and for any tally with `session_active=True`.
- `gen_ad_ledger.py --check` and `--online`, `_load_snapshot`, the render; the orchestrator's merge scripts (outside the repository) now stop on the refusal and need the snapshot restored from git, or `--online` when the path holds a file of UTF-8 text (section 2, G9).
- `qualification_tests._probe_intent_result`'s docstring still says `bounded_turn` keeps a probe inline; after G10 the marker does too. Not edited (true as written).
- G8 (done), G11 (moved to #1929), F9 (moved); S1's items.
- **Shared files:** `PROGRESS.md` and the ledger pair: top insertion above S1's entry; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No DECISIONS entry (section 2). No roadmap row. No new AD.

## 13. Acceptance criteria

- [ ] An armed agent's own gate is False for the real probe intent and True without the marker; no task is started (T1, Q-19).
- [ ] A slot whose sovereign id changes or appears during a session keeps no trace row and logs one WARNING (T2); every s2b row test passes.
- [ ] A probe counted in an inherited session that ended during the run is stored `given` (T3, Q-16).
- [ ] A ledger write over an unreadable snapshot exits 1 and writes nothing; `--online` still writes; a missing snapshot is written (T4 to T6); `test_ad1184_ad_ledger.py` passes unchanged.
- [ ] M1 to M9 killed as section 6 states; results recorded with the C1 tree id and the nine files' sha256.
- [ ] F1, F2, F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] Only the nine C1 paths and the three C2 paths staged; no S1 file touched.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** One lookup helper (`_slot_sovereign_id`) for both reads (DRY); the start lookup's swallow is justified inline (no row can be kept with "" bound); log-and-degrade kept for the trace write; propagate tier unchanged for cancellation; the ledger refusal fails loud (exit 1, stderr) instead of degrading data; tests are order-independent (each builds its own store, registry, module copy and tmp files); boundaries: changed and gained ids, three unreadable snapshot shapes, `--online`, a missing snapshot, the marker with and without the bound.

**Counts for the build script:** 21 `Q-` headings (Q-1 to Q-20, Q-K1): 20 SEARCH/REPLACE blocks (Q-1 to Q-19, Q-K1) and 1 new file (Q-20). Staged paths: C1 9, C2 3. Tests: 6 new functions, 9 collected cases (T1 1, T2 2, T3 1, T4 3, T5 1, T6 1); rewritten: 1 assertion (Q-16), 1 helper and 1 module docstring (Q-17, Q-18), 1 assertion line replaced by three (Q-19); collected counts of the rewritten files unchanged. Mutants: 9, 9 expected killed.

## 14. Verified Against Codebase (2026-12-21; read on `G:\tmp\main-read-feba719de`, main `feba719de`)

```
src/probos/cognitive/cognitive_agent.py:3489          self-description reads the gate
src/probos/cognitive/cognitive_agent.py:3213          perceive: "params": intent.params
src/probos/cognitive/cognitive_agent.py:4503,4551     capability and artifact blocks read the gate
src/probos/cognitive/cognitive_agent.py:5048-5077     _conversational_agentic_will_run; no _qualification_test read (Q-1 :5053-5058, Q-2 :5073-5077)
src/probos/cognitive/cognitive_agent.py:5079,5116     _maybe_run_conversational_agentic; gate first
src/probos/cognitive/cognitive_agent.py:5766          run_with_promotion (its one call in src)
src/probos/cognitive/cognitive_agent.py:8154,8168,8196,13167  _qualification_test suppression reads (truthy)
src/probos/cognitive/turn_promotion.py:1602           user_input=f"[1:1 background task] Captain: {request_text}"
src/probos/config_models/agentic.py:504,513           DmAgenticConfig.enabled = False
src/probos/cognitive/qualification_tests.py:44-72     _probe_intent_result: direct_message, _qualification_test True, bounded_turn optional
src/probos/cognitive/qualification_tests.py:75-95     _send_probe BF-140 handler: exc, exc_info=True
src/probos/cognitive/qualification_tests.py:303,440,774,968  error=str(exc)
src/probos/cognitive/qualification_tests.py:714-735   _send_confab_probe (Q-12 anchor :719-724)
src/probos/cognitive/qualification_notice.py:19-23    rows condition (Q-3)
src/probos/cognitive/qualification_notice.py:31-39    trace and episode conditions (Q-4)
src/probos/cognitive/qualification_notice.py:121-129  session_scope sets ended in finally
src/probos/cognitive/qualification_notice.py:205-225  probe_notice / note_probe_without_notice count only in a session
src/probos/cognitive/qualification_notice.py:228-246  notice_state_for; "" before classifying at :238-239 (Q-5)
src/probos/cognitive/qualification.py:236-241         records_notice_state; no session while False
src/probos/cognitive/qualification.py:296-317         save_result; row[:12] without the column (Q-6)
src/probos/cognitive/qualification.py:411-472         store get_agent_summary; SUM(passed) (Q-7)
src/probos/cognitive/qualification.py:518-546         _save_session_trace; lookup at the end (Q-8)
src/probos/cognitive/qualification.py:647-676         _session; finally calls _save_session_trace (Q-9 :655-676)
src/probos/cognitive/qualification.py:718             _timed_run error=str(exc)
src/probos/cognitive/qualification.py:728-740         tally_scope; notice_state_for(session_active=current_session() is not None)
src/probos/cognitive/qualification.py:757,856         save_result calls
src/probos/cognitive/qualification.py:883-916         compare / compare_all (Q-10 :883-887)
src/probos/cognitive/qualification.py:922-933         latest_snapshot (Q-11 :922-926)
src/probos/cognitive/drift_detector.py:156            history drops inconclusive results
src/probos/cognitive/collective_tests.py:57,60,171    skip passed=True; ScaffoldDecompositionProbe declares notice_state_from_inputs
src/probos/experience/commands/commands_qualification.py:187-200,214-248  run table labels skips; agent view does not
scripts/gen_ad_ledger.py:30-32                        module docstring (Q-13)
scripts/gen_ad_ledger.py:126-132                      status patterns
scripts/gen_ad_ledger.py:540-543,600-618              render reads layers with .get
scripts/gen_ad_ledger.py:763-776                      _load_snapshot returns {} on JSONDecodeError/OSError (Q-14 anchor :775-779)
scripts/gen_ad_ledger.py:793-831                      main: --check, then write (Q-15 anchor :793-799)
scripts/run_test_gate.py:1339                         gen_ad_ledger.py --check
tests/test_ad1184_ad_ledger.py:41-48,114-185          module loader; --check paths only
tests/test_ad1374_s1_session_notice.py:336-339        Q-16 anchor
tests/test_ad1374_s2b_session_trace.py:5-7,51-127,130-139,163-167  docstring (Q-17), _Agent, _Registry, _DmTest(hold), _runtime, _harness, _trace_rows, _dm_agent
tests/test_ad1374_s2b_session_trace.py:76-87,325-350  _RegistryThatFailsLater and its test (Q-18)
tests/test_ad1374_s2b_session_trace.py:549-568        reference counts
tests/test_ad1428_s4_hidden_profile_probe.py:421-440  T26 (Q-19 anchor :435-438)
PROGRESS.md:1-3                                       # ProbOS Progress / blank / first entry
```

Re-read 2026-12-21 for the round 1 repair, on the candidate `G:\tmp\bld-bf1101` (Grep and Read tools only, nothing run):

```
scripts/gen_ad_ledger.py:77-79                        _REPO_ROOT; _OUTPUT and _SNAPSHOT under it
scripts/gen_ad_ledger.py:248-252                      _authority_files: _REPO_ROOT / root and its era glob, kept only if is_file()
scripts/gen_ad_ledger.py:287,304,314                  collect_git_layer: cwd=_REPO_ROOT (replaced in T5, T6)
scripts/gen_ad_ledger.py:351,373                      collect_issue_layer: cwd=_REPO_ROOT (replaced in T5, T6)
scripts/gen_ad_ledger.py:814-822                      refusal returns 1 before parse_local_authorities and the print (T4)
scripts/gen_ad_ledger.py:853-862                      both writes, then the print of both paths relative to _REPO_ROOT
tests/test_ad1374_s1_session_notice.py:143,465        notice_state == "" with no session (M3; :464 checks the params)
```

## 15. Absence Verified (2026-12-21, Grep tool on `G:\tmp\main-read-feba719de`)

```
A1  CLAIM: no production code calls compare or compare_all, or reads the harness's latest_snapshot
    RUN:   Grep "\.compare\(|compare_all\(|get_agent_summary\(|latest_snapshot|ComparisonResult" over src/;
           Grep "[\"']compare[\"']|[\"']compare_all[\"']|[\"']latest_snapshot[\"']|[\"']get_agent_summary[\"']" over src/
    FOUND: qualification.py:913 (compare_all -> compare); procedure_challenger.py:449 (self._judge.compare); every
           latest_snapshot read on emergence, behavioral or notebook-quality engines; commands_qualification.py:221
    HOLDS: yes

A2  CLAIM: no gate test other than test_ad1428_s4 passes a probe marker to the gate
    RUN:   Grep "_conversational_agentic_will_run" over tests/ (41 lines, 16 files); Grep "_qualification_test" over
           tests/ (20 lines, 8 files); Grep the probe senders over tests/ (22 lines, 8 files)
    FOUND: intersection test_ad1428_s4 only; no gate file calls a probe sender
    HOLDS: yes

A3  CLAIM: no production test declares notice_state_from_inputs and sends probes
    RUN:   Grep "notice_state_from_inputs" over src/; Grep "_send_probe|_probe_intent_result|handle_intent|_send_chain_probe"
           in collective_tests.py
    FOUND: collective_tests.py:171 only; no sender in that file
    HOLDS: yes

A4  CLAIM: a probe reaches turn_promotion only through the conversational gate
    RUN:   Grep "run_with_promotion\(" over src/
    FOUND: cognitive_agent.py:5766 (inside _maybe_run_conversational_agentic, gate at :5116) and the def
    HOLDS: yes, for new turns; resume and recovery act on work items already promoted

A5  CLAIM: no test pins the docstrings this slice rewrites
    RUN:   Grep the old sentences over tests/ (section 4, item 5)
    FOUND: nothing
    HOLDS: yes

A6  CLAIM: in the repository only run_test_gate.py and test_ad1184 run gen_ad_ledger.py, and neither runs the write path
    RUN:   Grep "gen_ad_ledger" over the base excluding prompts/ and the ledger pair (23 lines, 6 files)
    FOUND: run_test_gate.py:1339 (--check); test_ad1184 (--check, --check --online); test_run_test_gate.py writes a
           stand-in; orchestrator.agent.md:177 and DECISIONS.md are prose; no workflow file
    HOLDS: yes

A7  CLAIM: no other test counts registry lookups during a qualification session
    RUN:   Grep "_RegistryThatFailsLater|\.get\.call_count|get\.assert_called|get\.call_args" in tests/test_ad1374*.py
    FOUND: s2b:76, :338
    HOLDS: yes, for the session tests; sessions run only with session_notice_enabled (12 lines in 5 files, read)

A8  CLAIM: save_result has two production callers
    RUN:   Grep "save_result\(" over src/
    FOUND: qualification.py:296 (def), :757, :856
    HOLDS: yes

A9  CLAIM: the new names are free
    RUN:   Grep "_slot_sovereign_id|_snapshot_unreadable|bound_sovereign_id" over src/ (0); read gen_ad_ledger.py's defs
    HOLDS: yes

A10 (2026-12-21, round 1 repair, on the candidate G:\tmp\bld-bf1101)
    CLAIM: with _REPO_ROOT set to tmp_path, T5 and T6 read no tracker and reach no subprocess
    RUN:   Grep "_REPO_ROOT" in scripts/gen_ad_ledger.py
    FOUND: :77-79 (definitions), :250-251 (_authority_files), :304, :314, :373 (collector cwd), :859, :861 (print)
    HOLDS: yes: tmp_path holds no DECISIONS.md, PROGRESS.md or era file, so the local authorities are empty, which
           no T5 or T6 assertion reads; both collectors are replaced; T4 returns at :822, before every other use
```

## 16. Prior Art and Blind Spots

ProbOS-specific plumbing (a gate condition, a bound owner, a classification order, a write guard); no external search, and `docs/research/reference-projects.md` was not consulted. Blind spots, decided:
- **Probes on an armed vessel now see the single-pass prompt**, capability and artifact blocks included (`:4503`, `:4551`), as AD-1428 S4's bounded probes already do; a baseline measured on an armed vessel through the loop may shift. Accepted: such a baseline also wrote episodes.
- **A registry that raises only at session start** binds "" and keeps no row; the end lookup logs the mismatch WARNING when it gives a non-empty id and nothing when it gives none; accepted.
- **An owner emptied or removed by the session's end** keeps no row and logs nothing, as in the base (round 1, F3, injected-only, not a regression); the claims are narrowed to a non-empty id that differs, no code change.
- **The refusal's `--online` advice** does not recover undecodable bytes or a directory at the snapshot path (round 1, F4, injected-only, not a regression); restoring from git does. Recorded on #2200 rather than built: the message is code text of a shared script, and widening `_load_snapshot` would change `--online`.
- **`--online` with a `gh` failure** still drops the issue layer (`collect_issue_layer` returning nothing); outside the issue's scope, considered and left.
- **Non-UTF-8 snapshot under `--check`** still raises in `_load_snapshot`; unchanged, considered and left.
