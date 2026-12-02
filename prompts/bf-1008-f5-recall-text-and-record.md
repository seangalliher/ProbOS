# #1905 F5 (BF-1008 residual findings): the two episodic recall tests recall with the full text they stored, and the flake record moves both entries to class A

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30 (16:00Z: batched with BF-1030 S3; Part B takes five manifests and classifies two new entries; F-5 lands the whole watch block)

**File in the repository:** `prompts/bf-1008-f5-recall-text-and-record.md`
**Status:** ready to build (Part A). Part B (section 3) waits for the end of the rerun of tree `64dc9d6b` (r2), green or not, and is applied by the orchestrator.
**Batch:** F5 is the first item of the batch **F5 + BF-1030 S3** (`prompts/bf-1030-s3-shutdown-dump-crash.md`), one broad gate for both (section 8). Commits, in order: C1 Part A (Builder), C2 Part B (orchestrator), C3 S3 (Builder). The two items are coupled through `docs/development/gate-flake-record.json`: Part B creates the shutdown-dump test's entry and S3's R-4 flips it.
**Owning issue:** #1905 (BF-1008's residual findings; F5 is its finding about these two tests). Commit and PR text say `Refs #1905`, with no `Closes` or `Fixes`. #1967 (the flake watch) is named, not closed.
**Number:** none allocated. F5 is a slice of #1905 under BF-1008.
**Ruling this builds:** the Architect's `watch-r1` consult (2026-11-30, 15:10Z), recorded by the orchestrator on #1905 (comment 7282587813) and #1967 (comment 7282589455): the repair is the next item after the first AD-1391 batch merges and ahead of the next AD-1391 batch, test-only.
**Base:** `main` after the first AD-1391 batch (head `3cd50956`, tree `64dc9d6b49cac26dfa02661e919dfdd418a12936`) merges. Drafted against `3cd5095605afeaa9188f314a7d428f75b0b85784`. Blobs there (`git ls-files -s`):
- `tests/test_experience_nl_memory.py` `fdbefff01861e040ad8a2021a5dafbf9ef929722` (F-1, F-2)
- `docs/development/gate-flake-record.json` `c01597bdef448904c4fec931870016a59e951d03` (F-3, F-4, F-5; Part B's `--write`)
- `PROGRESS.md` `010daff1ba0cc4988491efa7c2086b03f2e5cddf` (P-1)
- `DECISIONS.md` `42e37378200af647a62396ad8f75aace8c3e6aa1` (P-2)
- `tests/test_bf1030_flake_record.py` `76b59d9f8db345a49b91e3679564f17b396b2402` (Part B only, B-2)
- `src/probos/cognitive/episodic_mock.py`, `scripts/gate_flake_record.py` (read, not edited)

If `main` moved between the batch merge and this build, check each SEARCH below still occurs exactly once (`git show HEAD:<path>` piped to `grep -c -F`); a miss is a hard stop for the Architect, a different blob with every SEARCH still unique is not.
**Estimated tests:** one new test in `tests/test_experience_nl_memory.py` (26 collected, 27 after). Two existing tests change one line each. `tests/test_bf1030_flake_record.py` changes one line (the entry and pair counts) in Part B only.
**Scope:** test code and the flake record only. Nothing under `src/` changes, so the vessel needs no restart.
**Line endings:** all five working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf`); the blocks below are LF, so match after normalising. All new text is ASCII.

## 1. Problem

`MockEpisodicMemory.recall` (`src/probos/cognitive/episodic_mock.py:198-214`) scores each episode as `overlap / max(len(query_tokens), len(ep_tokens))` and keeps it when the score is at or above `relevance_threshold`. `_tokenize` (`:29-34`) lowercases, keeps runs of `[a-z0-9_./\\]` and drops `_STOP_WORDS` (`:24-26`: `a an the in on at to of is ...`). `-`, `:` and spaces are separators, so each dash-separated part of a path is one more token.

Both tests use `MockEpisodicMemory(relevance_threshold=0.2)` (`tests/test_experience_nl_memory.py:220`, `:300`), store `f"read the file at {path}"` through `process_natural_language` (`:252`, `:328`), which stores the text verbatim (`src/probos/runtime.py:6207` -> `dream_adapter.build_episode(text, ...)`, `src/probos/dream_adapter.py:410` `user_input=text`), and recall with `"read the file"` (`:254` through `recall_similar`, `dream_adapter.py:122-126`; `:329` through `/recall`, `shell.py:260-262` -> `commands_memory.py:63` `mem.recall(args, k=3)`).

The query has two tokens, `read` and `file`. The stored text has those two plus P path tokens, so the base score is `2 / (2 + P)`, under 0.2 when P >= 9. With pytest's `<TEMP>\pytest-of-<user>\pytest-<N>[\popen-gw<K>]\<test>0\<file>`:

| Path shape | Path tokens P | Base score | After (full text) |
|---|---|---|---|
| (a) short, CI Linux serial: `/tmp/pytest-of-runner/pytest-0/<test>0/first.txt` -> `/tmp/pytest`, `runner/pytest`, `0/<test>0/first.txt` (`of` is a stop word) | 3 | 2/5 = 0.400, found | 1.0, found |
| (a') the same under xdist, `.../pytest-0/popen-gw1/...` | 4 | 2/6 = 0.333, found | 1.0, found |
| (b) the gate's earlier TEMPs, `G:\gate-tmp-<letters-and-digits>`, xdist -> `g`, `\gate`, `tmp`, `<x>\pytest`, `seang\pytest`, `<N>\popen`, `gw<K>\<test>0\first.txt` | 7 | 2/9 = 0.222, found | 1.0, found |
| (b') `ad-1391-s1` r1's TEMP `G:\gate-tmp-ad-1391-s1r115`, xdist: adds `ad` and `1391` | 9 | 2/11 = 0.182, **not found** | 1.0, found |
| (b'') the same TEMP, `-n 0` | 8 | 2/10 = 0.200, found (at the threshold) | 1.0, found |
| (c) the xdist segment `popen-gw<K>` | +1 against the same path serially (`<N>\popen` and `gw<K>\...` instead of `<N>\...`) | | |

This is the recorded mechanism of both flake-record entries ("0.222 to 0.182", `docs/development/gate-flake-record.json:572`, `:601`) and the orchestrator's probe on #1905: on head `3cd50956`, TEMP `G:\gate-tmp-ad-1391-s1probe3` failed both tests with one xdist worker, `G:\gate-tmp-ad1391s1probe4` passed both, and `-n 0` passed either way, exactly as rows (b'), (b) and (b'') predict. The failure is determined by the path's text, not by load. After the change the query is the stored string itself, so `_tokenize` returns the same set on both sides and the score is `|T| / |T| = 1.0` for every path (T always holds `read`).

## 2. Solution

Each test recalls with the full text it stored: `:254` becomes `recall_similar(f"read the file at {f1}")` and `:329` becomes `/recall read the file at {f}`. Both assertions stay. `/recall` passes the argument through unchanged apart from `strip()` (`shell.py:224`, `:260-262`), so a path with spaces still reaches `recall` as stored (spaces are separators on both sides anyway).

A boundary test, `test_full_text_recall_survives_a_dashed_path`, goes beside `test_second_request_can_recall_first` in `TestEpisodicMemoryIntegration` (it needs `mem_runtime`, so it belongs there; no new file). It stores and recalls through a directory of twelve dash-separated parts under `tmp_path`, which alone gives P >= 12 on any TEMP and any worker count (`<prefix>\w01`, `w02` ... `w11`, `w12\boundary.txt`): the base's query shape would score at most 2/14 = 0.143, so it fails against the base's text-for-recall shape (mutation row M3) and passes with the full text. It does not assert the base shape's failure: that would fail on a tokenizer that keeps dashes, which is not a broken tool.

The flake record moves both entries to class `A`, status `fixed`, `repaired_by` `["#1905 F5"]`, with the repair in the mechanism. The `watch` block takes its final text after #1967's reopen in one hunk (F-5): BF-1030 S3's reworded window rule with `after_commit: null`, plus the input-determined clause the `watch-r1` ruling decided. S3's R-3 only checks that text is present. Part B adds, by script, the `ad-1391-s1` r1/r2 pair (when r2 is green) and the two new HXI pairs of tree `88eed8f3`, whose two new entries the orchestrator then classifies by hand.

**Heavier designs rejected:**
- A tokenizer that keeps `-` in `MockEpisodicMemory`: a production-adjacent mock change that moves every test scoring through it (34 files construct it), to fix two tests' dependency.
- A `--basetemp` or TEMP rule in the gate wrapper: constrains every run for one mock's tokenizer; the ruling refused a wrapper refusal for this.
- Lowering the fixtures' threshold: still path-dependent, only at a longer path.

## 3. Operation order and commit

**Part A (builds now):**
1. Reproduce at the base, before any edit (the input-alone probe on demand): command 2 of section 6 with the two existing node ids. Expected: both FAIL (`assert 0 >= 1` and `'read the file' in '...No similar episodes found...'`). If either passes, stop: the probe does not discriminate and the Architect re-reads the arithmetic.
2. Apply F-1 and F-2 (section 5.1).
3. Apply F-3, F-4, F-5 (section 5.2).
4. Run commands 1 and 2 of section 6. Execute mutation rows M1-M3 (section 7), restoring after each.
5. Apply P-1 and P-2 (section 9), then regenerate the AD ledger pair.
6. Commit locally (C1): `#1905 F5: the recall tests recall with the full stored text; flake record class A` with body `Refs #1905`. Diff Reviewer before the commit. After C1 the record is valid with 21 entries and 25 pairs.

**Part B (the orchestrator, on C1, once r2 of tree `64dc9d6b` has ended; before S3's record edits and before the batch's broad gate):**
1. Gather **the five manifest paths the orchestrator names**, each with its sibling files beside it (the script reads only `<stem>.failures.jsonl` and `<stem>.passed.jsonl`, `gate_flake_record.py:299-300`, `path.with_suffix`):
   - `ad-1391-s1` r1, the failed run of tree `64dc9d6b49cac26dfa02661e919dfdd418a12936` (about 14:31Z), with its `.failures.jsonl`;
   - `ad-1391-s1` r2, the rerun of the same tree (from 15:43:47Z), with its `.passed.jsonl`. If r2 left no manifest at all, omit it and pass the other four;
   - HXI run 1 `20261130T130036.393239Z-ad-1378-s0-baecff47341c-p64080-dea2608c.json` and run 2 `20261130T134808.230530Z-ad-1378-s0-baecff47341c-p27068-fbe18c03.json` (both red, tree `88eed8f3a7a42a434dc54230c4074e2861cd98ea`), each with its `.failures.jsonl`;
   - HXI run 3 `20261130T150112.998984Z-ad-1378-s0-baecff47341c-p71496-ebada86e.json` (green, same tree), with its `.passed.jsonl`. The HXI files are banked under `files\gates-hxi-88eed8f3\`.

   Without a green run's passed file there is no pair for its tree (`find_pairs`, `:343-349`); without a failed run's failures file the pair's `message` is `""`.
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check <the five paths>` (positional manifests replace `--gates-dir`, `:427`, `:439`). Expected: exit 1, `0 skipped, 0 unreadable`, and exactly these pair lines, in any order:
   - **r2 green:** `4 new pair(s)`; `LISTED (fixed) tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_second_request_can_recall_first tree=64dc9d6b... failed=<r1>.json passed=<r2>.json`, the same `LISTED (fixed)` line for `TestShellEpisodicCommands::test_recall_shows_results`, `NEW tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown tree=88eed8f3... failed=...dea2608c.json passed=...ebada86e.json`, and `NEW tests/test_issue1419_failed_start_rollback.py::test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after] tree=88eed8f3... failed=...fbe18c03.json passed=...ebada86e.json`.
   - **r2 not green (red, or omitted):** `2 new pair(s)`; the two `NEW` lines only. No pair of tree `64dc9d6b` exists, and the r1 failure goes back to the Architect with r2's result.

   Any other line (a third `NEW`, a `LISTED (open)`, a pair of another tree, an `UNREADABLE` line) or another count is a hard stop for the Architect.
3. The same command with `--write` instead of `--check`. It appends the pairs (`add_pairs`, `:373-392`): one to each nl_memory entry when r2 is green, and one to each of two **new** entries it creates with `status open`, `class R`, `marked false`, `repaired_by []`, `issue null` and the placeholder mechanism (`NEW_ENTRY_MECHANISM`, `:44`). It sorts the entries, rewrites the file in the writer's format (`json.dumps(indent=2, ensure_ascii=False)` plus `\n`, LF, `:446-448`) and prints `wrote 4 pair(s)` (or `wrote 2 pair(s)`). Nothing is copied by hand from its output: every pair (tree, both sides' manifest, label, started_at, head, workers, and the failure message) is the script's.
4. Hand-written in Part B, all before C2 (`tests/test_bf1030_flake_record.py:345` fails while any open entry has `issue: null`): B-1 (`last_reviewed`, only if the date is no longer 2026-11-30), B-2 (the counts), B-3 and B-4 (the two new entries). Then command 1 of section 6, and `gate_flake_record.py --check --gates-dir <empty dir>` (exit 0).
5. Commit C2 with explicit paths (`docs/development/gate-flake-record.json`, `tests/test_bf1030_flake_record.py`): `Flake record: the ad-1391-s1 and ad-1378-s0 recurrence pairs (#1905 F5, #1967, #1820)` with body `Refs #1905` and `Refs #1967`. Diff Reviewer on C2's delta alone.

Part B runs in both variants, because S3's R-4 needs the shutdown-dump test's entry. It is never applied after the batch's broad gate (a change after the gate invalidates it).

**B-1** (`docs/development/gate-flake-record.json`, only when Part B runs after 2026-11-30)

SEARCH:
```
  "last_reviewed": "2026-11-30",
```
REPLACE:
```
  "last_reviewed": "<the date Part B runs, YYYY-MM-DD>",
```

**B-2** (`tests/test_bf1030_flake_record.py:343`). After `--write` the record holds **23 entries** in both variants, and **29 pairs** when r2 is green (25 + 2 nl_memory + 2 HXI) or **27 pairs** when it is not (25 + 2 HXI).

SEARCH:
```
    assert len(entries) == 21 and sum(len(entry["evidence"]) for entry in entries) == 25
```
REPLACE (r2 green):
```
    assert len(entries) == 23 and sum(len(entry["evidence"]) for entry in entries) == 29
```
REPLACE (r2 not green):
```
    assert len(entries) == 23 and sum(len(entry["evidence"]) for entry in entries) == 27
```

**B-3** (`docs/development/gate-flake-record.json`, the shutdown-dump test's new entry, after `--write`). This is the text S3's R-4 searches for; keep it byte for byte.

SEARCH:
```
      "nodeid": "tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": null,
      "mechanism": "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it",
```
REPLACE:
```
      "nodeid": "tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1967,
      "mechanism": "The nested pytest ended 0xC0000005 (assert 3221225477 == 0) after \"1 passed\" with empty stderr: bf-1008-b (2026-11-29, before BF-1030 S1) and ad-1378-s0 run 1 (2026-11-30, 12 workers, on S1's shape, unchanged since 53fb5cfd), which reopened #1967. Suspected, not reproduced: faulthandler's dump_traceback_later watchdog reads every thread's frames without the GIL, so a 1 s dump that meets a thread running Python can follow a stale frame pointer. BF-1030 S3 owns the repair.",
```

**B-4** (`docs/development/gate-flake-record.json`, the rollback test's new entry, after `--write`)

SEARCH:
```
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": null,
      "mechanism": "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it",
```
REPLACE:
```
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_real_boot_is_rolled_back_when_every_component_that_can_stop_raises[after]",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1820,
      "mechanism": "A leftover KnowledgeStore._flush_pending task at the rollback's leftovers check (tasks: ['Task-17105 <KnowledgeStore._flush_pending>'], 12 workers, ad-1378-s0 run 2, 2026-11-30): the mechanism of the [finalize_started_event] entry. A startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. Item bf-985 F3 of #1820 owns it; this recurrence is recorded on #1820 (comment 7283119698).",
```

## 4. Builder: may and may not

**May:** apply F-1 to F-5, P-1, P-2; run the commands of section 6 and the mutation rows; regenerate the AD ledger pair with `scripts/gen_ad_ledger.py`.

**May not:** edit `src/`, `scripts/`, any other test, the record's other entries, `schema_notes` or `watch` fields other than `after_commit` and `rule` (F-5); apply Part B (the orchestrator's); add a TEMP, `--basetemp` or tokenizer rule anywhere; weaken either existing assertion; add a premise assertion on the base query's failure. Any SEARCH that does not occur exactly once is a hard stop.

## 5. Implementation

### Section 1: the tests (`tests/test_experience_nl_memory.py`)

**F-1** (`tests/test_experience_nl_memory.py:252-256`; the recall and the new boundary test)

SEARCH:
```
        await rt.process_natural_language(f"read the file at {f1}")

        results = await rt.dream_adapter.recall_similar("read the file")
        assert len(results) >= 1
        assert "first.txt" in results[0].user_input
```
REPLACE:
```
        await rt.process_natural_language(f"read the file at {f1}")

        # #1905 F5: recall with the text stored, so the score does not depend on the temp path's dashes.
        results = await rt.dream_adapter.recall_similar(f"read the file at {f1}")
        assert len(results) >= 1
        assert "first.txt" in results[0].user_input

    @pytest.mark.asyncio
    async def test_full_text_recall_survives_a_dashed_path(self, mem_runtime, tmp_path):
        """#1905 F5: a recall with the text it stored is found, whatever dashes the path holds.

        MockEpisodicMemory splits tokens on "-", so each dash-separated part of the path is one more token
        of the stored text. Twelve parts give it at least 14 tokens, so "read the file" (2 tokens) would
        score at most 2/14, under the fixture's 0.2 threshold, on any TEMP. The stored text scores 1.0.
        """
        rt, mem = mem_runtime
        target = tmp_path / "-".join(f"w{i:02d}" for i in range(1, 13)) / "boundary.txt"
        target.parent.mkdir()
        target.write_text("boundary")
        await rt.process_natural_language(f"read the file at {target}")

        results = await rt.dream_adapter.recall_similar(f"read the file at {target}")
        assert len(results) >= 1
        assert "boundary.txt" in results[0].user_input
```

**F-2** (`tests/test_experience_nl_memory.py:328-329`)

SEARCH:
```
        await rt.process_natural_language(f"read the file at {f}")
        await shell.execute_command("/recall read the file")
```
REPLACE:
```
        await rt.process_natural_language(f"read the file at {f}")
        # #1905 F5: recall with the text stored, so the score does not depend on the temp path's dashes.
        await shell.execute_command(f"/recall read the file at {f}")
```

Why `results[0]` holds the target: the stored episode's token set equals the query's, so it scores 1.0; any other episode scores below 1.0 unless its token set is identical, which requires the same path token ending in the target's file name. `recall` sorts descending (`episodic_mock.py:213`).

### Section 2: the flake record (`docs/development/gate-flake-record.json`)

Keep the writer's format (`tests/test_bf1030_flake_record.py:342` compares the file with `json.dumps(record, indent=2, ensure_ascii=False) + "\n"`): two-space indent, one list item per line, no trailing commas. Class `A` with `marked: false` implies `fixed` and needs a non-empty `repaired_by` (`gate_flake_record.py:87-91`, `:146-159`).

**F-3** (`docs/development/gate-flake-record.json:566-572`)

SEARCH:
```
      "nodeid": "tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_second_request_can_recall_first",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1905,
      "mechanism": "MockEpisodicMemory scores recall by token overlap and the pytest temp path is part of the stored text: a TEMP path with two more dash-separated parts drops the score from 0.222 to 0.182, under the 0.2 threshold (#1905 F5). Deterministic on the path, not on load; it recurred in bf-1008-b (2026-11-29).",
```
REPLACE:
```
      "nodeid": "tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_second_request_can_recall_first",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "#1905 F5"
      ],
      "issue": 1905,
      "mechanism": "MockEpisodicMemory scores recall by token overlap and the pytest temp path is part of the stored text: a TEMP path with two more dash-separated parts drops the score from 0.222 to 0.182, under the 0.2 threshold (#1905 F5). Deterministic on the path, not on load; it recurred in bf-1008-b (2026-11-29) and in ad-1391-s1 r1 (2026-11-30), where a probe on the TEMP name alone failed and passed on one tree. #1905 F5 recalls with the full text the test stored, which scores 1.0 on any path; test_full_text_recall_survives_a_dashed_path holds that on a directory of twelve dash-separated parts.",
```

**F-4** (`docs/development/gate-flake-record.json:595-601`)

SEARCH:
```
      "nodeid": "tests/test_experience_nl_memory.py::TestShellEpisodicCommands::test_recall_shows_results",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1905,
      "mechanism": "MockEpisodicMemory scores recall by token overlap and the pytest temp path is part of the stored text: a TEMP path with two more dash-separated parts drops the score from 0.222 to 0.182, under the 0.2 threshold (#1905 F5). Deterministic on the path, not on load; it recurred in bf-1008-b (2026-11-29).",
```
REPLACE:
```
      "nodeid": "tests/test_experience_nl_memory.py::TestShellEpisodicCommands::test_recall_shows_results",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "#1905 F5"
      ],
      "issue": 1905,
      "mechanism": "MockEpisodicMemory scores recall by token overlap and the pytest temp path is part of the stored text: a TEMP path with two more dash-separated parts drops the score from 0.222 to 0.182, under the 0.2 threshold (#1905 F5). Deterministic on the path, not on load; it recurred in bf-1008-b (2026-11-29) and in ad-1391-s1 r1 (2026-11-30), where a probe on the TEMP name alone failed and passed on one tree. #1905 F5 runs /recall with the full text the test stored, which scores 1.0 on any path; test_full_text_recall_survives_a_dashed_path holds that on a directory of twelve dash-separated parts.",
```

**F-5** (`docs/development/gate-flake-record.json:12-17`, the watch block). **The single final text of the watch block after #1967's reopen** (decision B, 2026-11-30): BF-1030 S3's reworded window rule and `after_commit: null`, plus the `watch-r1` input-determined clause. S3's R-3 is a precondition check on exactly this text.

SEARCH:
```
  "watch": {
    "issue": 1967,
    "after_commit": "53fb5cfd68514e87c90a8b603abb086890e17078",
    "required_consecutive_runs": 20,
    "rule": "Count the 20 consecutive canonical full-suite wrapper runs after after_commit (the BF-1030 merge commit): any lane, receipted or failed, nightlies included, selected-subset runs excluded. A listed test, or one of the 14 tests #1967 names, that fails and then passes on one tested_tree inside that window reopens #1967; it gets no new BF."
  },
```
REPLACE:
```
  "watch": {
    "issue": 1967,
    "after_commit": null,
    "required_consecutive_runs": 20,
    "rule": "Count the 20 consecutive canonical full-suite wrapper runs whose tested head descends from after_commit, the merge commit of the last #1967 repair: any lane, receipted or failed, nightlies included, selected-subset runs excluded. A listed test, or one of the 14 tests #1967 names, that fails in one run and passes in another of one tested_tree inside that window reopens #1967 and closes the window; it gets no new BF. For this rule a run passes a node when its controller's <stem>.passed.jsonl lists it, whether the run is green or red; an evidence pair in entries still needs a green run (schema_notes). A pair whose failing run changed an input the entry's mechanism names, proven by a probe that fails and passes on that input alone on the same tree, is recurrence evidence for the entry's issue and does not reopen #1967; the run still counts toward the 20. after_commit is null from a reopen until the repair merges; the orchestrator counts the new window from that merge commit, and the next pull request that lands this record writes it here. Windows so far: 53fb5cfd (BF-1030), closed 2026-11-30 by the CI-shard shutdown-dump test (#1967 comment 7283117746)."
  },
```

`watch.rule` is read as plain text only: `_watch_problems` checks it is a non-empty string (`gate_flake_record.py:186-187`), and no test, hash or parser reads its content (section 14). `after_commit: null` is admitted by the validator (`:183-185`) and no code reads its value (section 14). Under the batch, the repair that opens the new window is BF-1030 S3, so the window starts at the batch PR's merge commit M.

## 6. Tests (named) and the focused command

New: `TestEpisodicMemoryIntegration::test_full_text_recall_survives_a_dashed_path`. Changed: `TestEpisodicMemoryIntegration::test_second_request_can_recall_first`, `TestShellEpisodicCommands::test_recall_shows_results`. Record consumer: `tests/test_bf1030_flake_record.py::test_the_committed_record_is_valid_canonical_and_holds_the_seed` (counts unchanged by Part A: 21 entries, 25 pairs; Part B makes 23 entries and 29 pairs when r2 is green, 23 and 27 when it is not; S3 changes no count).

**Command 1 (focused, any TEMP):**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_experience_nl_memory.py tests/test_bf1030_flake_record.py -q -n 0
```
Expected: all pass; `tests/test_experience_nl_memory.py` collects 27.

**Command 2 (the dashed input, on demand):** a dedicated `--basetemp` of eleven dash-separated parts under the ignored `logs/` (`.gitignore:121`; pytest empties it first, so use only this name):
```
d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_second_request_can_recall_first" "tests/test_experience_nl_memory.py::TestShellEpisodicCommands::test_recall_shows_results" "tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_full_text_recall_survives_a_dashed_path" -q -n 0 --basetemp=logs/f5-w01-w02-w03-w04-w05-w06-w07-w08-w09-w10
```
`tmp_path` is then `<abs>\logs\f5-w01-...-w10\<test>0` (no `pytest-of`/`popen` segments under `--basetemp`), at least 11 path tokens (`...\logs\f5`, `w01`-`w09`, `w10\...`; 12 with a drive letter): base score at most 2/13 = 0.154. Expected at the base (step A1, the new test omitted): both FAIL. After F-1/F-2: all three pass. `tests/conftest.py:172` admits `getbasetemp()` as a temporary root, so the archive isolation accepts this basetemp.

No other test is touched by this change or depends on the gate's TEMP shape (section 14).

## 7. Mutation rows

Executed by the Builder against the built files, one at a time, restoring after each.

| Row | Mutant | Killed by | Command |
|---|---|---|---|
| M1 | F-1's recall at `test_second_request_can_recall_first` back to `recall_similar("read the file")` | `test_second_request_can_recall_first` (`assert 0 >= 1`) | 2 |
| M2 | F-2's command back to `"/recall read the file"` | `test_recall_shows_results` (`'read the file' in '...No similar episodes found...'`) | 2 |
| M3 | the boundary test's recall becomes `recall_similar("read the file")` (the base's text-for-recall shape) | `test_full_text_recall_survives_a_dashed_path` (score <= 2/14) | 1 and 2 |
| M4 | the boundary test's directory joined with `""` instead of `"-"`, together with M3 | none under command 1 on a short TEMP: **expected survivor**, recorded to show the dashes carry the test; killed under command 2 by the basetemp's own dashes | 2 |

M1 and M2 survive command 1 on a short TEMP by design (that is the defect: the old shape passes there); command 2 is their kill. A row with a different outcome is a hard stop for the Architect.

## 8. Gate and completion

One broad gate for the batch, after C1, C2 and C3 (S3) are committed and main is merged in, run by the main session: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-f5-bf-1030-s3 --receipt logs/gates/bf-1008-f5-bf-1030-s3.receipt.json`, under a letters-and-digits TEMP as the #1905 convention requires until this lands. Push one PR for the batch, `Refs #1905` and `Refs #1967`. Closure: none (F5 stays a checklist item under #1905 for the orchestrator to tick; #1905, #1820 and #1967 stay open). If S3 cannot be committed (a hard stop in its build or its `held` arm), the orchestrator gates C1 and C2 alone under `--label bf-1008-f5`; Part B's shutdown entry then stays class R open with `issue` 1967, which is valid.

## 9. Tracking

**Order of the pending prompts' tracker edits: F5, then BF-1030 S3 (same batch), then S4a, then S3a1.** S3's P-1 anchors on a bullet in the BF-1030 block (`PROGRESS.md:14` at the base) and F5's on the S1b2 bullet (`:6`); neither REPLACE contains the other's SEARCH text, so F5's insertion moves S3's line number, not its match. Each regenerates the AD ledger pair in its own commit. P-1 keeps the S1b2 bullet byte-identical and puts F5's own block after the blank line that ends the AD-1391 block, so S4a's and S3a1's SEARCH on the S1b2 bullet still occurs once and their bullets land inside AD-1391's block, above F5. Before applying S4a or S3a1 after F5, the orchestrator confirms each of their SEARCH blocks is the S1b2 bullet alone (not the bullet plus the following lines) and occurs once. P-2 does not touch the AD-1391 entry of `DECISIONS.md` (deviation from the S1b2 anchor, stated: the decision is the flake record's, so it belongs in BF-1030's entry, and anchoring there leaves S4a and S3a1 no ordering conflict in that file).

**P-1** (`PROGRESS.md:6`, after the S1b2 bullet, as its own block)

SEARCH:
```
- **S1b2, the selection probe (read-only).** `scripts/selection_probe.py` replays each first-parent `Merge pull request #` merge of a pinned tip since a date, from git objects alone, through the selector's own rule functions, in three columns: AD-1270f's path rules (frozen, and checked against the orchestrator's `fallback_rate.py` figure), S1 conservative (every map-dependent unknown full, hubs included) and S1 optimistic (map-independent rules only). Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.
```
REPLACE:
```
- **S1b2, the selection probe (read-only).** `scripts/selection_probe.py` replays each first-parent `Merge pull request #` merge of a pinned tip since a date, from git objects alone, through the selector's own rule functions, in three columns: AD-1270f's path rules (frozen, and checked against the orchestrator's `fallback_rate.py` figure), S1 conservative (every map-dependent unknown full, hubs included) and S1 optimistic (map-independent rules only). Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
- **Change.** `tests/test_experience_nl_memory.py`: `test_second_request_can_recall_first` and `test_recall_shows_results` recall with the full text they stored, which scores 1.0 under `MockEpisodicMemory`'s token overlap on any path; "read the file" fell under the 0.2 threshold when the gate's TEMP had more dash-separated parts (the `ad-1391-s1` r1 failure). New `test_full_text_recall_survives_a_dashed_path` stores and recalls through a directory of twelve dash-separated parts. `docs/development/gate-flake-record.json`: both entries class A, fixed, repaired by `#1905 F5`; the watch block takes its text after #1967's reopen (`after_commit` null until the repair merges, a red run's passed file counts as a pass) and gains the input-determined clause. Tests and record only. Contract `prompts/bf-1008-f5-recall-text-and-record.md`.
```

**P-2** (`DECISIONS.md:43`, after BF-1030's last bullet)

SEARCH:
```
- *S1c, the review's repairs.* The shared liveness probe gets a 30 s timeout, and a timeout raises: returning False would let `assert not _process_exists(pid)` pass on a probe that never answered. The resistant-orphan cleanup drops its probe and always kills, because a raise in its `finally` would skip the kill and killing a pid that is gone is harmless. In the gate plugin, a failure whose text cannot be rendered keeps its node and phase; a report whose outcome cannot be read withholds the failures file, the passed file's rule, because a shorter list would be read as fact. Stated limit, not repaired: building one of S1b's cleanup notes can itself raise. F7 stays on #1968.
```
REPLACE:
```
- *S1c, the review's repairs.* The shared liveness probe gets a 30 s timeout, and a timeout raises: returning False would let `assert not _process_exists(pid)` pass on a probe that never answered. The resistant-orphan cleanup drops its probe and always kills, because a raise in its `finally` would skip the kill and killing a pid that is gone is harmless. In the gate plugin, a failure whose text cannot be rendered keeps its node and phase; a report whose outcome cannot be read withholds the failures file, the passed file's rule, because a shorter list would be read as fact. Stated limit, not repaired: building one of S1b's cleanup notes can itself raise. F7 stays on #1968.
- *#1905 F5: an input-determined pair is recurrence, not a flake.* The two recall tests stored the pytest temp path in the text they recalled, and `MockEpisodicMemory` splits tokens on "-", so the gate's TEMP name decided the score. `ad-1391-s1` r1's TEMP had two more dash-separated parts, and a probe on that name alone, same tree, failed and passed. The watch rule gains a clause: a pair whose failing run changed an input the entry's mechanism names, proven by such a probe, is recurrence evidence for the entry's issue and does not reopen #1967; the run still counts toward the 20. The same hunk lands BF-1030 S3's wording of the reopened window (a red run's passed file counts as a pass for the watch; `after_commit` is null until the repair merges), because F5 is the first commit to land the record after the reopen. The repair is in the tests (each recalls with the full text it stored; a boundary test holds a twelve-part dashed path), not a TEMP rule in the wrapper, which would constrain every run for one mock's tokenizer.
```

**AD ledger pair** (P-1 shifts `PROGRESS.md` lines): `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `... gen_ad_ledger.py --check` (exit 0), then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: `PROGRESS.md:<line>` references and the snapshot's `captured_at`, `head`, `subject_count`. Anything else is a hard stop.

`docs/development/roadmap.md`: none.

**The TEMP convention** (letters and digits after `G:\gate-tmp-`) is the orchestrator's loop script and the #1905 comment; no line of this prompt's edits mentions it. Once F5 merges it is moot for these tests; whether the loop script keeps it is the orchestrator's choice (harmless either way).

## 10. Diff Reviewer: properties to verify

Scope: the two test hunks, the three record hunks, P-1, P-2, the ledger pair (and Part B's delta separately). Consumers that must accept it: pytest collection of `tests/test_experience_nl_memory.py`; `scripts/gate_flake_record.py --check` (`validate_record`); `tests/test_bf1030_flake_record.py::test_the_committed_record_is_valid_canonical_and_holds_the_seed`; `scripts/run_test_gate.py::_flake_listed` (reads `entries[].nodeid` only).
1. In each of the three tests the recall string is character-for-character the string passed to `process_natural_language`, and both original assertions are unchanged.
2. The boundary test's directory has at least ten dashes, none of its parts is a stop word (`episodic_mock.py:24-26`), and it creates the directory before writing.
3. The record is valid (`validate_record` returns no problem) and still in the writer's format; only the two entries' `status`, `class`, `repaired_by`, `mechanism` and the `watch` block's `after_commit` and `rule` changed; nodeids, evidence and counts (21, 25) are unchanged in Part A.
4. The `watch` block is byte-identical to F-5's REPLACE (`issue` 1967 and `required_consecutive_runs` 20 unchanged).
5. No file under `src/` or `scripts/` changes; no TEMP, `--basetemp` or tokenizer rule is added.
6. Part B (C2, reviewed alone): every new pair is the script's (writer's format, LF); the pairs are the two of tree `88eed8f3a7a42a434dc54230c4074e2861cd98ea` (failed `...dea2608c` and `...fbe18c03`, passed `...ebada86e`) plus, when r2 is green, the two of tree `64dc9d6b49cac26dfa02661e919dfdd418a12936`; the two new entries read exactly as B-3's and B-4's REPLACE; no open entry has `issue: null`; B-2's counts match the variant (23 and 29, or 23 and 27).

## 11. What this does NOT change

`MockEpisodicMemory` and its tokenizer; the real `EpisodicMemory`; `scripts/gate_flake_record.py`, `scripts/run_test_gate.py` and the wrapper's TEMP; the record's schema, `schema_notes`, `required_consecutive_runs` and the entries other than the two nl_memory entries (Part A) and the two new ones (Part B); the 20-run watch count (the r1 run still counts); the other tests that store temp paths (section 14, not exposed); #1967's and #1820's state. (`after_commit` does change, to null: F-5.)

## 12. Acceptance criteria

- Command 1 passes; `tests/test_experience_nl_memory.py` collects 27.
- Command 2 fails both old tests at the base and passes all three after F-1/F-2.
- M1-M3 killed as stated; M4 behaves as stated.
- `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check --gates-dir <empty dir>` exits 0 (record valid; no manifests).
- The AD ledger `--check` exits 0.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, at `3cd50956`)

```
src/probos/cognitive/episodic_mock.py
  24-26: _STOP_WORDS = frozenset("a an the in on at to of is are was were for and or but with from by".split())
  29-34: def _tokenize(text) -> {w for w in re.findall(r"[a-z0-9_./\\]+", text.lower()) if w not in _STOP_WORDS}
  198-214: recall: score = overlap / max(len(query_tokens), len(ep_tokens)); kept if >= relevance_threshold; sorted desc
tests/test_experience_nl_memory.py
  220: mem = MockEpisodicMemory(relevance_threshold=0.2)     (mem_runtime)
  252: await rt.process_natural_language(f"read the file at {f1}")
  254: results = await rt.dream_adapter.recall_similar("read the file")
  300: mem = MockEpisodicMemory(relevance_threshold=0.2)     (ep_shell)
  328: await rt.process_natural_language(f"read the file at {f}")
  329: await shell.execute_command("/recall read the file")
  def test_ count: 26 (all inside classes, no parametrize)
src/probos/dream_adapter.py:122-126  recall_similar -> self._episodic_memory.recall(query, k=k)
src/probos/dream_adapter.py:410      user_input=text,
src/probos/runtime.py:6207           episode = self.dream_adapter.build_episode(text, execution_result, t_start, t_end)
src/probos/runtime.py:6220           await self.episodic_memory.store(episode)
src/probos/experience/shell.py:224   line = line.strip()
src/probos/experience/shell.py:260-262  parts = line.split(maxsplit=1); arg = parts[1].strip()
src/probos/experience/commands/commands_memory.py:63-65  episodes = await mem.recall(args, k=3); "No similar episodes found."
src/probos/cognitive/llm_client.py:2896  r"read.*file.*((?:/|[A-Za-z]:\\)[\w./\\]+)"  (the stored request still decomposes to read_file)
scripts/gate_flake_record.py
  87-91: expected_status: R open; watch when marked, else fixed
  146-159: status must equal implied; class A/C needs non-empty repaired_by
  186-187: watch.rule must be a non-empty string (only check)
  299-300: messages from <stem>.failures.jsonl; passed_file <stem>.passed.jsonl
  343-349: pair needs a green run of the same tree whose passed file lists the node
  373-392: add_pairs appends evidence, sorts entries
  427, 439: positional manifests replace --gates-dir
  446-448: json.dumps(record, indent=2, ensure_ascii=False) + "\n", newline="\n"
tests/test_bf1030_flake_record.py
  342: text == json.dumps(record, indent=2, ensure_ascii=False) + "\n"
  343: assert len(entries) == 21 and sum(len(entry["evidence"]) for entry in entries) == 25
  346: record["watch"]["issue"] == 1967 and ...required_consecutive_runs == 20
docs/development/gate-flake-record.json: 21 lines '^      "nodeid": ', 25 lines '^          "tree": '
scripts/run_test_gate.py:1637-1650  _flake_listed reads {entry["nodeid"] for entry in record["entries"]} only
tests/conftest.py:172  allowed_roots = [tmp_path_factory.getbasetemp(), Path(tempfile.gettempdir())]
.gitignore:121  /logs/*
git rev-parse 3cd50956^{tree} = 64dc9d6b49cac26dfa02661e919dfdd418a12936 (the tree of ad-1391-s1 r1)
git diff --stat 83d6261d 3cd50956 -- <the five edited files>: only PROGRESS.md (+5) and DECISIONS.md (+13)
```

**Each SEARCH occurs exactly once at the base** (Grep, count mode):
- F-1: `recall_similar("read the file")` -> 1 (`tests/test_experience_nl_memory.py:254`).
- F-2: `"/recall read the file"` -> 1 (`:329`; `:350` is `"/recall test"`).
- F-3: `"nodeid": "tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_second_request_can_recall_first"` -> 1 (`:566`).
- F-4: `"nodeid": "tests/test_experience_nl_memory.py::TestShellEpisodicCommands::test_recall_shows_results"` -> 1 (`:595`).
- F-5: `Count the 20 consecutive canonical full-suite wrapper runs` -> 1 (`:16`).
- P-1: `- **S1b2, the selection probe (read-only).**` -> 1 (`PROGRESS.md:6`).
- P-2: `- *S1c, the review's repairs.*` -> 1 (`DECISIONS.md:43`).
- B-1: `"last_reviewed": "2026-11-30"` -> 1 (`:3`). B-2: `== 21 and sum(len(entry["evidence"]) for entry in entries) == 25` -> 1 (`tests/test_bf1030_flake_record.py:343`).

**Re-verified 2026-11-30 ~16:00Z, against `3cd50956` with `git show 3cd50956:<path> | grep -c -F` (or `-n -F`):**
```
git rev-parse 3cd50956:<file>  -> test_experience_nl_memory fdbefff0, record c01597bd, PROGRESS 010daff1,
                                  DECISIONS 42e37378, test_bf1030_flake_record 76b59d9f (all as listed in the header)
F-1  'results = await rt.dream_adapter.recall_similar("read the file")'                       -> 1
F-2  'await shell.execute_command("/recall read the file")'                                   -> 1
F-3  '"nodeid": "...TestEpisodicMemoryIntegration::test_second_request_can_recall_first"'     -> 1
F-4  '"nodeid": "...TestShellEpisodicCommands::test_recall_shows_results"'                    -> 1
     (their shared mechanism line occurs 2 times; each block is unique by its nodeid line)
F-5  '"after_commit": "53fb5cfd68514e87c90a8b603abb086890e17078",'                            -> 1
     'Count the 20 consecutive canonical full-suite wrapper runs after after_commit (the BF-1030 merge commit)' -> 1
P-1  '- **S1b2, the selection probe (read-only).** `scripts/selection_probe.py` replays ...'    -> 1 (PROGRESS.md:6)
P-2  "- *S1c, the review's repairs.* The shared liveness probe gets a 30 s timeout"           -> DECISIONS.md:43
B-1  '"last_reviewed": "2026-11-30",'                                                         -> 1
B-2  'assert len(entries) == 21 and sum(len(entry["evidence"]) for entry in entries) == 25'  -> tests/test_bf1030_flake_record.py:343
```
B-3 and B-4 search text written by `--write`, read from the code: `scripts/gate_flake_record.py:44` `NEW_ENTRY_MECHANISM = "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it"`; `:379-388` the new entry's keys in the order `nodeid, status, class, marked, repaired_by, issue, mechanism, evidence`; `:413` `LISTED (<status>)` or `NEW`; `:406-409` the summary line; `:442-449` `--check` exits 1 when pairs exist, `--write` prints `wrote N pair(s)`.
`tests/test_bf1030_flake_record.py:344-345`: entries sorted by nodeid; every open entry has an issue.
B-3/B-4 facts from `logs/architect/inputs/`: `check-hxi-pairs.txt` (the two `NEW` lines, tree `88eed8f3...`, failed `...dea2608c` / `...fbe18c03`, passed `...ebada86e`); `gates-hxi/*fbe18c03.failures.jsonl` (`Task-17105 <KnowledgeStore._flush_pending>`, `when: call`); all three HXI manifests `"-n", "12"` and `tested_tree 88eed8f3a7a42a434dc54230c4074e2861cd98ea`; run 3 `wrapper_exit_code: 0`; `tests/test_issue1419_failed_start_rollback.py:2526-2527` (`[after]` asserts `_assert_fully_rolled_back`, whose `:949` compares `baseline.leftovers()` with `NOTHING_LEFT`); the record's existing `[finalize_started_event]` entry (`gate-flake-record.json:624-630`, issue 1820, the same `_flush_pending` mechanism).
`open-ads-report.md` cites `PROGRESS.md:1912` and `:1918` (`git show 3cd50956:docs/development/open-ads-report.md | grep -n -o -E "PROGRESS\.md:[0-9]+"`), so any PROGRESS insertion above them needs the ledger regenerated (section 9).

## 14. Absence Verified (2026-11-30)

```
CLAIM: no other test recalls or scores path-bearing text through a threshold scorer
RUN:   Grep tests/ 'MockEpisodicMemory' (count)            -> 34 files
       Grep tests/ 'f["'][^"']*\{(tmp_path|tmp_dir|tmpdir|test_file|f1|f2|f|path|p|str\(tmp_path[^}]*)\}' -> 45 files
       Grep tests/ 'recall_for_agent\(|\.recall\('          -> 33 files
       Grep tests/ 'recall_similar\(|execute_command\(f?"/recall|\.recall\(f"' -> test_experience_nl_memory.py:254, :329, :350 only
       Grep tests/ 'user_input=.*(tmp_path|tmpdir|tempfile|str\(\w*(path|dir|file)|\{\w*(path|dir|file)\w*\})' -> none
       Grep tests/ 'similar_episodes|Past experience|past_episodes' -> none
FOUND: path-bearing NL requests with a MockEpisodicMemory runtime, none recalled or scored by assertion:
       test_dreaming.py:678, :704 (assert the /dream report), :1033 (counts recent(), force_dream)
       test_workflow_cache.py:280 (cache size), :292 (status key)
       test_runtime_discovery.py:104 (node_count)
       test_cognitive_integration.py:117-118 (completed_count, working memory length; no episodic recall asserted)
       test_experience_nl_memory.py:41, :235, :263, :317 (output, recent(), outcomes; no recall)
       The 33 '.recall(' files and the 45 path-in-text files do not intersect.
HOLDS: yes -- only the two named tests are exposed; the runtime's own recall(text) (runtime.py:5898, :6288;
       renderer.py:99) feeds context no test asserts on.

CLAIM: no test depends on the gate's TEMP shape
RUN:   Grep tests/ 'pytest-of|popen-gw|basetemp'
FOUND: conftest.py:172, :255 (allowed roots, a docstring); test_bf919_archive_isolation.py:44, :69, :215 (its own fake factory)
HOLDS: yes -- none reads TEMP's text; the boundary test builds its own dashed directory under tmp_path.

CLAIM: watch.rule is read as plain text only (no parser, no pinned hash)
RUN:   Grep repo 'reopens #1967|reopen #1967|watch\.rule|gate-flake-record' in .github, engineering-principles, tests, scripts
FOUND: gate_flake_record.py:187 (non-empty check); test_bf1030_flake_record.py:346 reads watch.issue and
       required_consecutive_runs only; run_test_gate.py:1646-1647 reads entries' nodeids; orchestrator.agent.md:164 and
       engineering-principles.md:53 name the file without quoting the rule; test_run_test_gate.py:3679, :3744 build their own records
HOLDS: yes

CLAIM: nothing reads watch.after_commit's value, so null breaks no consumer
RUN:   Grep 'after_commit' in scripts/, tests/, src/ (*.py)
FOUND: scripts/gate_flake_record.py:183-185 (validation: null or a commit id); the 14 test files are unrelated
       ad11xx/ad12xx/ad13xx "after_commit" names; test_bf1030_flake_record.py has none
HOLDS: yes
```

## 15. Prior Art and Blind Spots

A test repair, not a design AD, so the external prior-art review does not apply (ProbOS-specific: one mock's tokenizer). Blind spots considered:
- *Tie at 1.0:* only an episode with the identical token set ties, which needs the target's path token; `results[0]` is the target.
- *Paths with spaces or `@`:* `/recall` keeps the argument after one split; spaces are separators on both sides; a leading `@callsign` is not possible in a temp path's position.
- *The real embedding-based `EpisodicMemory`:* not used by these tests; out of scope.
- *Part B never applying:* it runs in both r2 variants because S3 needs its shutdown entry; if the batch is gated before it, the weekly `--check` PR is the backstop for the pairs.
- *A listed class R entry owned by another issue:* B-4 makes issue1419 `[after]` a listed test, so under the watch rule its next same-tree recurrence reopens #1967 while #1820 F3 is open, exactly as the existing `[finalize_started_event]` entry already does. Considered, deferred: the rule's scope is BF-1030's, unchanged here; the Architect classifies each recurrence.
- *Considered, deferred:* making `MockEpisodicMemory` dash-aware (moves 34 files' behaviour; no defect outside these two tests).

## 16. Review history (append-only)

- 2026-11-30: drafted from the `watch-r1` ruling (session d7c2db55).
- 2026-11-30 ~16:00Z (revision, orchestrator's request after HXI run 3 went green): batched with BF-1030 S3 (decision A: one gate, commits C1 Part A, C2 Part B, C3 S3). Part B now takes five manifests, expects `LISTED (fixed)` x2 (r2 green only) and `NEW` x2, gives both count variants for B-2 (23/29, 23/27), and classifies the two new entries by hand (B-3 shutdown-dump test, issue 1967; B-4 issue1419 `[after]`, issue 1820). F-5 now lands the whole watch block (decision B: S3's reworded rule, `after_commit: null`, plus the `watch-r1` clause); S3's R-3 checks it. "Exactly two pair lines", "27" and "F5 ships Part A alone" removed. Every SEARCH re-verified at `3cd50956` (section 13).
