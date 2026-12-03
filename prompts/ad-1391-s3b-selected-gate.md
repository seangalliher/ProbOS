# AD-1391 S3b (#1968): the selected gate, `run_test_gate.py --select`

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (**Amendment 1**: S3b-1, the shadow-era absence test `tests/test_ad1270f_impact_selector.py:3734-3737` replaced by P-31b with rows S3b-M37 and S3b-M38; S3b-2 and S3b-3, sections 11 and 17 corrected; Q2 answered; re-anchored at `54505c33`. Section 18 records it.)
**Revised by:** the orchestrator, applying the Architect's decision (**Amendment 2**, 2026-12-03): P-25's condition tests `os.environ.get(_CENSUS_ENV)` first, so a session that asked for no census reads no option; P-24's comment gains one sentence; row S3b-M39 is added; section 15 lists the callers of the hook. The decision is `claude-architect`'s (headless, read-only consult, session `1bf4f6a8`); section 18 records it.

**File in the repository:** `prompts/ad-1391-s3b-selected-gate.md`. The first slice of batch **B4b** of AD-1391 part 1 (S3b, then S5, under one gate: the Architect's ruling of 2026-12-03, consult session `eef90c25`). S5 is drafted after this contract, from the names in section 17.
**Status:** ready to build. **Owning issue:** #1968. Commit and PR text say `Refs #1968`, no `Closes` or `Fixes`. **Number:** none allocated (a slice of AD-1391; no new AD or BF number, so `scripts/ad_ceiling.py` was not run).
**Approval in force:** the AD-1270f promotion (the Captain, 2026-12-02, #1968 comment 7354070651): the selected gate takes effect only after #1967's 20-run watch ends (S5's activation clause); the week-one stop rules and the nightly merge freeze are its compensating controls. **S3b builds the mechanism and changes no gate behaviour by default** (property (0), section 10): no script, workflow or standing order passes `--select` until S5's activation.
**Design this builds:** the design answer's decision 3 (#1968 comment 7269153503: "`run_test_gate.py --select`. A fall-back writes today's normal schema-1 receipt. A selected run writes `X.selected.receipt.json` with no `schema_version` (`receipt_kind: "selected"`) ... `wave-orchestrator.ps1` gets an explicit refusal, and the outside receipt validators refuse it unless told `--selected`"; Amendment 1: those validators have no such mode and are made to refuse a selected receipt by name, Q2), decision 1's 60% rule, the closure list's row 2 (comment 7293813809: "S3b (`--select`, the selected receipt, the reserved `selection` key as a non-empty object with a planted case)") and the carried items S3b-R1 (comment 7299955572), S1a blind spot 2 (`prompts/ad-1391-s1-selector-v2-rules.md:1675`) and S1b blind spot 3 (`prompts/ad-1391-s1b-data-paths-and-probe.md:1675`).
**Base:** `origin/main` `f87a132bbfe59497c4650d73a7c2e75e8dde15f8` (the merge of B4a, PR #2035). **Amendment 1 base:** `54505c33355d9db1f8d1e3b436f3c5b17b94e777` (the merge of PR #2036, which changed `PROGRESS.md`, `DECISIONS.md`, the ledger pair and `ui/` only): every SEARCH applies once there; only the line hints of P-32 (`PROGRESS.md:66`) and P-33 (`DECISIONS.md:160`) moved. Files: `scripts/run_test_gate.py`, `scripts/_gate_pytest_plugin.py`, `scripts/gate_flake_record.py`, `scripts/select_tests.py` (one function), `scripts/gen_file_durations.py` (one function), `scripts/wave-orchestrator.ps1` (one check), `tests/test_ad1391_selected_gate.py` (new), `tests/test_run_test_gate.py` (one stub branch, one table row, one docstring), `tests/test_ad1270f_impact_selector.py` (one test replaced, P-31b), `PROGRESS.md`, `DECISIONS.md`, and the AD ledger pair (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`, regenerated).
**Estimated tests:** `tests/test_ad1391_selected_gate.py` **17 functions, 51 collected** (12 of them real runs of the wrapper over a planted repository); `tests/test_run_test_gate.py` **+1 collected** (the `selected` case of an existing parametrized test, PowerShell required); `tests/test_ad1270f_impact_selector.py` **+0 net** (P-31b replaces one function with one: `test_the_selector_is_absent_from_the_gate_wrapper` becomes `test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan`).
**Shape:** one slice, three bounded Builder milestones (section 3): M1 the code (about 60 tool calls), M2 the test file (about 80), M3 the mutation campaign, trackers and ledger (about 120).
**Line endings:** LF in the new file; ASCII only. Every existing file this contract edits is checked out with CRLF in this worktree (`\r$` counts: `run_test_gate.py` 2,854, `_gate_pytest_plugin.py` 434, `gate_flake_record.py` 454, `select_tests.py` 4,284, `gen_file_durations.py` 310, `wave-orchestrator.ps1` 1,337, `tests/test_run_test_gate.py` 3,873, `tests/test_ad1270f_impact_selector.py` 3,950, `PROGRESS.md` 2,022 and `DECISIONS.md` 14,099 at `f87a132b`, 2,030 and 14,111 at `54505c33`): every SEARCH matches after normalising line endings, and an edited file keeps the line endings it had.

---

## 1. Problem

Every per-change Windows gate runs the whole suite (`scripts/run_test_gate.py:1214`, `targets: Sequence[str] = ("tests/",)`), about 60,400 nodes in about 50 minutes at 8 workers (B4a's gate, PR #2035). The parts AD-1391 needs to run less are merged: the selector with its fall-back rules (`scripts/select_tests.py:1879-2218`), the map capture and the vouched host store (`select_tests.load_vouched_map`, `:3312-3348`; `scripts/testmap_store.py`), the nightly that rebuilds the map, and the serial pass. Nothing connects them to the gate:

- `run_test_gate.py` has no option that selects (`_parse_args`, `:2394-2412`), and its proof requires every tracked test file in the JUnit report and the collection (`:2626-2632`, `:2663-2665`).
- There is no selected receipt. Its readers exist and must refuse it: `scripts/wave-orchestrator.ps1:191` refuses it only because `schema_version` is missing, not by name; `select_tests.receipt_bytes_problems` refuses it by schema (`:3213-3214`, pinned by `tests/test_ad1391_map_capture.py:1305-1311, :1339`).
- The flake record's loader excludes a selected run only when its `selection` value is truthy (`scripts/gate_flake_record.py:272`, `payload.get("selection")`), so a selected manifest holding `{}`, `null` or `0` would count as a full run toward #1967's watch. The closure list carries it (comment 7273834726, "The reserved `selection` key").
- Two readers take a gate's collection artefact for the full suite: the selector CLI's default input (`select_tests.latest_artifact(..., ".collection.json")`, `:4029`, read by `load_collection`, `:1804-1813`) and `scripts/gen_file_durations.py` (`collected_node_ids`, `:104-120`). A selected run's artefact lists only its subset.
- S3b-R1: with marked-only targets and `--serial-process-timing`, the parallel run collects nothing, exits 5 and the wrapper exits 5 (`prompts/ad-1391-s3a-serial-process-timing-pass.md:2499`). Only a selected target list can reach it.

## 2. Solution and decisions

**The flow of a `--select` run** (new `_plan_selection`, between the preflight and the run, inside the materialized gate root):

1. **Map first.** Load `select_tests.py` (the wrapper's sibling, `_load_selector`) and read the store through its vouch (`load_vouched_map`; `--map-store PATH`, default `%LOCALAPPDATA%\ProbOS-gate\maps`). No usable map (no vouch, a vouch older than 28 h, any broken binding): the selector's own `map-missing`, a fall-back, **before any collection**.
2. **Census.** A `--collect-only -qq` pytest over `tests/` in the gate root, with the run's interpreter, bootstrap, plugin and collection settings (phase `pytest-collect`). xdist does not start under `--collect-only` (`xdist/plugin.py:268-270` in the venv: "Skip this plugin entirely when only doing collection"), so the controller alone collects; the gate plugin writes the collected node ids and files to `<stem>-census.collection.json` when `PROBOS_GATE_CENSUS_PATH` names it. A non-zero exit or anything but a clean schema-1 census is `collection-failed`, a fall-back.
3. **Select.** `selector.select(repo_root=<gate root>, full_nodes=<census>, base_ref=--base-ref or origin/main, ...)`, in the wrapper's process. Any `fail-broad` verdict is a fall-back with the selector's reasons; an exception is `selector-error`.
4. **Gate rules.** The targets are the files of the selected nodes, whole files. No target: `selection-empty`. More than 60% of the collected test files (`100 * selected > 60 * collected`, on the counts): `selection-too-wide` (design decision 1).
5. **Run.** Selected: pytest collects only the targets, read from one argument file `<stem>-targets.txt` (`@<path>`; pytest reads arguments from a file since 8.2, `_pytest/config/argparsing.py:463` in pytest 9.0.3, `fromfile_prefix_chars="@"`), so a long selection never meets the Windows limit of 32,767 characters on a command line. xdist workers re-read the same file: each worker parses the controller's raw arguments again (`xdist/workermanage.py:333`, `xdist/remote.py:420`). The exactly-once proof is unchanged and runs over the targets: the required files are the tracked test files among the targets. Fall-back: the command, the proof and the targets (`tests/`) are those of a run without `--select`.

**What each run writes.**

| | Run without `--select` | `--select`, fall-back | `--select`, selected |
|---|---|---|---|
| tests run | `tests/` | `tests/` | the targets |
| phases | `preflight...`, `pytest-full` | the same, plus `pytest-collect` once a map was read | `preflight...`, `pytest-collect`, `pytest-full` |
| manifest keys beyond `GateResult`'s fields | none | `selection_fallback` (never `selection`) | `selection` (never `selection_fallback`) |
| receipt (with `--receipt X.receipt.json`) | `X.receipt.json`, schema 1 | `X.receipt.json`, schema 1, byte-for-byte today's keys | `X.selected.receipt.json`, `receipt_kind: "selected"`, no `schema_version`, plus `selection`; `X.receipt.json` is never written |
| collection artefact | today's | today's | today's keys plus `selection` |
| counts toward #1967's watch and the flake record | yes | yes | never |

**Decisions.**

- **D1. A selected run is never full-suite evidence; a fall-back always is.** The selected receipt has no `schema_version`, so every reader of schema-1 receipts refuses it (`select_tests.receipt_bytes_problems:3213-3214`, and through it `testmap_store.publish:170` and the vouch re-check `:3298-3302`); `wave-orchestrator.ps1` refuses it by name first (P-28b). A fall-back is a full canonical run: its receipt and its proof are today's, and its manifest never carries `selection`.
- **D2. The flake record excludes on the key's presence** (`"selection" in payload`, P-26), whatever the value; the writer always writes a non-empty object (it always holds `base_ref`, `kind`, the targets and the counts). A fall-back records its reasons under `selection_fallback`, which the loader does not read, so it counts.
- **D3. The selection keys are written beside `GateResult`'s fields, not as fields** (`_write_manifest(path, result, extra)`, P-11). A dataclass field with a `None` default would write `"selection": null` into every manifest, which D2 would exclude; and `GateResult`'s field list is pinned (`tests/test_run_test_gate.py:3636-3656`) and read by the nightly's fake runners (`tests/test_ad1391_nightly_gate.py:131`, `tests/test_ad1391_nightly_launcher.py:135`) and by `test_the_fields_the_nightly_reads_are_gate_manifest_fields` (`tests/test_ad1391_nightly_status.py:266-273`). `extra` that would replace a field is refused (`ValueError`).
- **D4. The census is the tested tree's.** The selector relates map contexts to the collected nodes of the tree under test: the drift set and the importer hop read them (`select_tests.py:2028-2051`, `:2127-2143`). The newest artefact in `logs/gates` (another tree, or a selected subset) or the map's nodes (its base, not the branch) would leave a test added on the branch unknown. One single-process collection per selectable run is the cost; it is recorded per run (`collect_seconds`) and measured live before S5's activation (section 8, A2).
- **D5. The wrapper uses its own selector**, loaded by path beside it (`_load_selector`, as `_load_gate_timing` at `:2112-2130`). With the default `--repo-root`, the wrapper's own checkout, that is the tested commit's: a full gate refuses unstaged changes (`git diff --quiet`, `:739-743`) and an index that differs from `HEAD` (`_committed_tree_error`, `:532-540`) at admission, and a change during the run invalidates it (exit 3).
- **D6. No fetch in the wrapper** (S1a blind spot 2). `--base-ref REF` passes through (default `origin/main`, the selector's `DEFAULT_BASE_REF`, `select_tests.py:362`). A stale `origin/main` gives an older merge base, so a larger change set (more tests, or `map-not-ancestor`), never fewer tests. The orchestrator merges the base, which fetches it, before every gate (`CLAUDE.md` step 5).
- **D7. S3b-R1 is closed by refusal.** `--select` refuses `--serial-process-timing` (P-16): S3a's decision A measured the serial pass at about 9 minutes a gate (`DECISIONS.md:125`), which a selected gate exists to avoid, and without the flag a marked-only target list runs in the parallel run like any other node, so pytest's exit 5 cannot arise from it (the targets are the files of selected nodes, each collected by the census). #1968's requirement applies "only if S3b passes the flag" (comment 7299955572); S3b never passes it. Marked nodes among the targets keep the per-change exposure S3a's blind spot 5 names (`prompts/ad-1391-s3a-serial-process-timing-pass.md:2496`); the nightly runs them serially.
- **D8. `--serial-process-timing` stays off for selected runs** by D7; `--select` also refuses `--preflight-only` (a selection needs a run), and `--map-store` or `--base-ref` without `--select` (so neither can be passed believing it does something).
- **D9. The index cost** (S1b blind spot 3) is recorded, not cached: every `--select` manifest records `map_seconds`, `collect_seconds` and `select_seconds`. S1b1's review measured the name index at 14.255 s on the live tree (`prompts/ad-1391-s1b-data-paths-and-probe.md:1687`). Pre-registered: if week one's median `select_seconds` exceeds 60 s, or 10% of the median selected-gate time, the blob-sha cache of S1b2's probe becomes a follow-up slice; otherwise nothing is built.
- **D10. The census's name ends in `.collection.json`** (`<stem>-census.collection.json`), so `gate_flake_record.manifest_paths` (`:48`, `:304-308`) and the real-run tests' manifest filters (`tests/test_ad1391_serial_pass.py:165-170`) skip it, and it is a genuine full collection of the tested tree for any reader that takes it. The targets file is `<stem>-targets.txt` (no reader globs `.txt` in `logs/gates`).
- **D11. Fault direction.** A fault of the selector, the map or the census is a fall-back (the full suite); a `KeyboardInterrupt` propagates; a fault of the phase machinery itself (`_execute_phase` raising) fails the gate closed as any phase's does (exit 5, no receipt). A `--select` run interrupted or failed before its plan is made has neither key: pytest never ran its tests, so it contributes no failure (`gate_flake_record.load_run` reads `failed_nodeids` null as no record).

**The selected receipt and the manifest block.** `selection` (identical in the manifest and the receipt): `kind` `"selected"`, `base_ref`, `map_store`, `map` (the stored map's path; stored names are written once, S2b D21), `map_seconds`, `collect_seconds`, `select_seconds`, `selector_version`, `map_version`, `full_node_count`, `full_nodes_sha256`, `collected_file_count`, `diff_base`, `map_base_commit`, `changed_paths`, `targets`, `selected_node_count`, `selected_nodes_sha256`, `details`. `selection_fallback`: the keys reached before the fall-back, plus `reasons` (sorted; the selector's rule ids or the gate's four, which never overlap: test T14) and `details`. The artefact's `selection`: `kind`, `target_count`, `full_node_count`, `full_nodes_sha256`.

**Readers of a receipt, a manifest or a collection artefact** (section 15 shows the searches):

| Reader | What it reads | S3b's change | Refuses selected evidence by |
|---|---|---|---|
| `scripts/wave-orchestrator.ps1` `Read-GateSuccessReceipt` (`:176-277`) | the receipt | P-28b | `receipt_kind` present: "selected-subset receipt", before the schema check |
| `select_tests.receipt_bytes_problems` (`:3206-3228`); `testmap_store.publish` (`:170`); the vouch re-check (`:3298-3302`) | a receipt that vouches for a map | none | `schema_version != 1` (pinned, `test_ad1391_map_capture.py:1339`; T3 adds the real run's receipt) |
| `gate_flake_record.load_run` (`:263-301`) | the manifest | P-26 | `"selection" in payload` |
| `gate_flake_record.manifest_paths` (`:304-308`) | file names | none | `X.selected.receipt.json` ends in `.receipt.json`; the census in `.collection.json` (`_NOT_MANIFESTS`, `:48`) |
| `select_tests.load_collection` (`:1804-1813`, caller `:4218`) | a collection artefact as the full set | P-27 | `"selection" in payload` |
| `gen_file_durations.collected_node_ids` (`:104-120`) | a collection artefact as the full run | P-28 | `"selection" in payload` |
| `nightly_gate._finish` (`:726-792`) | its own run's manifest and receipt | none | never meets one: `wrapper_command` (`:333-354`) passes no `--select`, pinned as an exact list (`tests/test_ad1391_nightly_gate.py:291-306`) |
| `nightly_status` (`:296-339`) | a receipt's path and sha256 only | none | never parses a receipt |
| the orchestrator's own receipt validators | the receipt | outside the repository | today by a crash, not by name (the orchestrator, 2026-12-03: `check_bf1006_receipt.py` reads `receipt["schema_version"]` and raises `KeyError`); the orchestrator makes each refuse a selected receipt by name, outside this contract (section 8, Q2; S5's activation precondition 3) |

**Rejected heavier designs.**
- *A per-tree census cache.* Saves the census on a rerun of one tree; gates rerun rarely, and the cost is first measured (D4, A2).
- *A blob-sha cache for the selector's index* (S1b blind spot 3): D9 pre-registers when it is built.
- *Routing an empty parallel partition into the serial pass* (S3b-R1's routing): D7 makes it unreachable instead.
- *An in-repository receipt validator CLI with `--selected`:* the outside validators are the orchestrator's; S5 states the rule they follow. No in-repo caller needs one.
- *A pre-pass of the selector without the census, to skip the census on certain fall-backs:* it saves about 2 minutes on runs that take about 50, and couples the wrapper to which selector rules read the node set. Only the map-missing case, which reads no node, skips the census.
- *A fetch inside the wrapper:* D6.

**Carried items and recorded findings (the B4a merge record, #1968 comment 7375526063, and #1968's lists).**

| Item | Whose | Why |
|---|---|---|
| S3b-R1 (marked-only selection, exit 5) | **S3b, closed** | D7, T9 `serial`, row M25 |
| The reserved `selection` key | **S3b, closed** | D2, T4, T7, row M19 |
| S1a blind spot 2 (`origin/main` current) | **S3b** | D6 |
| S1b blind spot 3 (index cost) | **S3b, measured** | D9 |
| The nightly page's lines 118 and 120, the `_Prober` docstring (`scripts/nightly_gate.py:1016-1017`) | **S5**, not S3b | S3b edits neither file. S5 rewrites the red procedure from that page into the standing orders, so it holds the facts the two sentences and the docstring need; repairing them here would add two files and a reviewer consumer (the bisect) to a slice about the gate |
| A late red night records `out-of-budget` without a run | **waits** (P2a's budget) | the page's table already routes `out-of-budget` to the manual bisect (`docs/development/nightly-gate.md:130`); a budget change is P2a's design, not S3b's |
| `data_readers_cover_children` false on run 3b | **S2c** | per-test-file attribution of unhooked children; with it false, rule 3 keeps `data-read-by-code` full, which only lowers the selection rate |
| `map=refused` likely at the 58% bound | **recorded risk** | a refused night leaves the last vouch, which ages out after 28 h; `--select` then falls back. Week one's fall-back rate measures it (S5's stop rules); the Captain's optional page-file change (#1968 comment 7354606904, item 1) is the lever |
| S2b-R1 (`not-built` detail), S4b-R5 | the next slice that edits `scripts/nightly_status.py` | S3b does not edit it |
| S2b-R2, S2b-R4 (capture path spellings, checkout make-and-undo) | the capture's next slice | not the gate's |
| S2b-R3 (one writer at a time) | none | its worst case is a vouch the selector refuses: `map-missing`, a fall-back |
| S1c1-R1, S1c1-R2, S1c1-D1, S2a-R1-F1, BF1035-F1, W-C | their carry targets | S3b edits none of `SMOKE_TEST_FILES`, the import graph, the capture, the probe's tests, `host_client.py` or the manifest's charge fields |

## 3. Operation order, milestones and commits

1. **M1, the code** (about 60 tool calls). Apply P-1 to P-28b in order, each SEARCH exactly once at its turn. Run the focused command's first group (section 6, group A, without the new file). Commit `#1968 S3b: --select in the gate, the selected receipt and the readers' refusals (Refs #1968)` with explicit paths: the five scripts and `scripts/wave-orchestrator.ps1`.
2. **M2, the tests** (about 80 tool calls). Write T-1 (`tests/test_ad1391_selected_gate.py`, one Write), apply P-29 to P-31 (`tests/test_run_test_gate.py`) and P-31b (`tests/test_ad1270f_impact_selector.py`). Run group A with the new file, then group B (which holds P-31b's test). Commit `#1968 S3b: the selected gate's tests (Refs #1968)` with the three test files. Record the M2 commit and the sha256 of each file the campaign pins (section 7).
3. **M3, the campaign, the trackers and the ledger** (about 120 tool calls). Run the mutation campaign of record (section 7) on M2's files; then apply P-32 and P-33, regenerate the ledger pair (`d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `... gen_ad_ledger.py --check`, exit 0), run group C, and commit `#1968 S3b: trackers and the ledger pair (Refs #1968)` with `PROGRESS.md`, `DECISIONS.md`, the ledger pair and this prompt. Expected to move in the ledger pair: the `PROGRESS.md:<line>` references after line 66 (58 at `f87a132b`) and the snapshot's `captured_at`, `head` and `subject_count`; anything else is a hard stop.
4. **Review** (the orchestrator): the Diff Reviewer on M1 to M3 together (section 10). Repairs follow the review rules; a repair to code or tests reruns the rows section 7 names.
5. **S5** (its own prompt, its own commits), then **one broad gate for B4b** (section 8).

Stage by explicit path only, never `git add -A`. Before each commit, `git diff --cached --stat`; stop on any unexpected file or any file with more than 200 deletions.

## 4. Builder: may and may not

May: apply the blocks below; write the new test file; run the focused commands and the campaign; regenerate the ledger pair.

May not:
- change `select_tests.select` or any selector rule, `SELECTOR_VERSION`, `MAP_VERSION`, `FAIL_BROAD_RULES`, `SMOKE_TEST_FILES`, the capture, `testmap_store.py`, `nightly_gate.py`, `nightly_status.py`, `nightly_bisect.py` or `docs/development/nightly-gate.md`;
- pass `--select` in any script, workflow, test of another slice or standing order (S5's);
- run the live acceptance or the broad gate (the orchestrator's, section 8), or `nightly_gate.py`;
- read or write `%LOCALAPPDATA%\ProbOS-gate` from a test: every store in a test is under `tmp_path`;
- change a planted case, an expected string or a row to make a test pass;
- commit a census, a targets file, a mutant or a `.mutbak`; stage with `git add -A`.

**Hard stops** (report to the Architect with the actual output):
1. A SEARCH that does not match exactly once at its turn.
2. The planted selected run (T1's fixture) not selecting: report the manifest's `selection_fallback.reasons` and `details`. The planted repository is amended by the Architect, never the selector.
3. Any existing test in the focused command failing, other than the edits this contract names.
4. A run without `--select` whose manifest keys differ from `GateResult`'s fields, or whose command differs from `_build_full_command`'s default (the literal pin at `tests/test_ad1391_serial_pass.py:850`).
5. A surviving mutant.

## 5. Implementation

### Section 1: constants, the plan type and the environment (`scripts/run_test_gate.py`)

**P-1** (`scripts/run_test_gate.py`, `_PYTEST_CONTROL_ENV`, `:70-73`)

SEARCH:
```
_PYTEST_CONTROL_ENV = frozenset(
    {
        "PROBOS_GATE_COLLECTION_DIR",
```
REPLACE:
```
_PYTEST_CONTROL_ENV = frozenset(
    {
        "PROBOS_GATE_CENSUS_PATH",
        "PROBOS_GATE_COLLECTION_DIR",
```

**P-2** (`scripts/run_test_gate.py`, after `_SERIAL_INCOMPLETE`, `:130-131`)

SEARCH:
```
# Set by main before the serial pass runs; kept in the manifest when the pass raises (an interruption or a fault).
_SERIAL_INCOMPLETE = "the serial pass did not complete"
```
REPLACE:
```
# Set by main before the serial pass runs; kept in the manifest when the pass raises (an interruption or a fault).
_SERIAL_INCOMPLETE = "the serial pass did not complete"
# AD-1391 S3b (#1968): --select. The run reads the vouched test map, takes a --collect-only census of the tested tree
# and runs only the test files scripts/select_tests.py relates to the change, or falls back to the full suite. A
# selected run writes <name>.selected.receipt.json (receipt_kind "selected", no schema_version) and its manifest carries
# "selection"; a fall-back writes today's schema-1 receipt and its manifest carries "selection_fallback", never
# "selection". Without --select neither key is written and none of this runs.
_SELECTION_KEY = "selection"
_FALLBACK_KEY = "selection_fallback"
_RECEIPT_SUFFIX = ".receipt.json"
_SELECTED_RECEIPT_SUFFIX = ".selected.receipt.json"
_SELECTED_RECEIPT_KIND = "selected"
_DEFAULT_BASE_REF = "origin/main"
_COLLECT_PHASE = "pytest-collect"
_CENSUS_ENV = "PROBOS_GATE_CENSUS_PATH"
# A selection naming more than this percentage of the collected test files runs the full suite (design decision 1).
_SELECTED_FILE_SHARE_PERCENT = 60
# The wrapper's own fall-back reasons, beside the selector's rule ids (select_tests.FAIL_BROAD_RULES); never shared.
_GATE_FALLBACK_REASONS: tuple[str, ...] = (
    "collection-failed",
    "selector-error",
    "selection-empty",
    "selection-too-wide",
)
```

**P-3** (`scripts/run_test_gate.py`, after `SerialEvidence`, `:185-190`)

SEARCH:
```
class SerialEvidence:
    """AD-1391 S3a (#1968): what the serial process_timing pass left for the partition proof."""

    collection_dir: Path
    worker_exit_log: Path
    junit_totals: JUnitTotals
```
REPLACE:
```
class SerialEvidence:
    """AD-1391 S3a (#1968): what the serial process_timing pass left for the partition proof."""

    collection_dir: Path
    worker_exit_log: Path
    junit_totals: JUnitTotals


@dataclass(frozen=True)
class SelectionPlan:
    """AD-1391 S3b (#1968): what a ``--select`` run runs, and the block its manifest keeps.

    A selected plan runs only ``targets`` (test files) and writes a selected receipt. Any other plan is a fall-back:
    the full suite (``targets`` is ``("tests/",)``) and today's schema-1 receipt. ``record`` is the manifest's
    ``selection`` block when selected and its ``selection_fallback`` block otherwise; a fall-back never carries
    ``selection``, so the flake record and #1967's watch count it as the full run it is.
    """

    selected: bool
    targets: tuple[str, ...]
    reasons: tuple[str, ...]
    record: dict[str, object]

    def manifest_keys(self) -> dict[str, object]:
        return {(_SELECTION_KEY if self.selected else _FALLBACK_KEY): self.record}
```

**P-4** (`scripts/run_test_gate.py`, `_pytest_subprocess_env`, `:877-886`)

SEARCH:
```
    env = _subprocess_env(repo_root)
    site_packages = str(Path(sysconfig.get_paths()["purelib"]).resolve())
    source_root = str((repo_root / "src").resolve())
    env["PYTHONPATH"] = os.pathsep.join(
        (site_packages, str(repo_root.resolve()), source_root)
    )
    env["PROBOS_GATE_COLLECTION_DIR"] = str(collection_dir.resolve())
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    env["PROBOS_GATE_WORKER_EXIT_LOG"] = str(worker_exit_log.resolve())
    return env
```
REPLACE:
```
    env = _subprocess_env(repo_root)
    env["PYTHONPATH"] = _pytest_pythonpath(repo_root)
    env["PROBOS_GATE_COLLECTION_DIR"] = str(collection_dir.resolve())
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    env["PROBOS_GATE_WORKER_EXIT_LOG"] = str(worker_exit_log.resolve())
    return env


def _pytest_pythonpath(repo_root: Path) -> str:
    """The pytest child's ``PYTHONPATH``: the interpreter's site-packages, then ``repo_root`` and its ``src``."""
    site_packages = str(Path(sysconfig.get_paths()["purelib"]).resolve())
    source_root = str((repo_root / "src").resolve())
    return os.pathsep.join((site_packages, str(repo_root.resolve()), source_root))


def _census_subprocess_env(repo_root: Path, census_path: Path) -> dict[str, str]:
    """AD-1391 S3b (#1968): the census's environment: the run's interpreter settings and ``PYTHONPATH`` and the census
    file named, with no evidence directory or worker-exit log (no xdist worker starts under ``--collect-only``)."""
    env = _subprocess_env(repo_root)
    env["PYTHONPATH"] = _pytest_pythonpath(repo_root)
    env[_CENSUS_ENV] = str(census_path.resolve())
    return env
```

### Section 2: the commands and the required files (`scripts/run_test_gate.py`)

**P-5** (`scripts/run_test_gate.py`, the body of `_build_full_command`, `:1221-1247`; the bootstrap moves to P-6 unchanged)

SEARCH:
```
    for its serial pass; without it (the default) it passes neither, and the marked nodes run in the parallel run.
    """
    gate_root = json.dumps(str(repo_root.resolve()))
    source_root = json.dumps(str((repo_root / "src").resolve()))
    bootstrap = (
        "import sys, sysconfig\n"
        "from pathlib import Path\n"
        "trusted_roots = (Path(sys.base_prefix).resolve(), Path(sys.prefix).resolve())\n"
        "sys.path[:] = [entry for entry in sys.path if entry and any("
        "Path(entry).resolve().is_relative_to(root) for root in trusted_roots)]\n"
        "import pytest\n"
        "origin = Path(pytest.__file__).resolve()\n"
        "site_packages = Path(sysconfig.get_paths()['purelib']).resolve()\n"
        "print(f'pytest import: {origin}')\n"
        "if not origin.is_relative_to(site_packages):\n"
        "    print('pytest did not resolve from the selected interpreter site-packages', "
        "file=sys.stderr)\n"
        "    raise SystemExit(5)\n"
        f"sys.path[:0] = [{gate_root}, {source_root}]\n"
        "raise SystemExit(pytest.console_main())\n"
    )
    command = [
        sys.executable,
        "-I",
        "-c",
        bootstrap,
        *targets,
```
REPLACE:
```
    for its serial pass; without it (the default) it passes neither, and the marked nodes run in the parallel run.
    AD-1391 S3b (#1968): a selected run passes one ``@`` argument file as ``targets`` (``_run_targets``).
    """
    command = [
        *_pytest_bootstrap(repo_root),
        *targets,
```

**P-6** (`scripts/run_test_gate.py`, before `_build_full_command`, `:1207-1210`)

SEARCH:
```
def _build_full_command(
    *,
    repo_root: Path,
    junit_path: Path,
```
REPLACE:
```
def _pytest_bootstrap(repo_root: Path) -> list[str]:
    """The interpreter and the bootstrap every gate pytest starts with.

    AD-1391 S3b (#1968) moved them here from ``_build_full_command`` unchanged, so the census of a ``--select`` run
    starts exactly as the run does.
    """
    gate_root = json.dumps(str(repo_root.resolve()))
    source_root = json.dumps(str((repo_root / "src").resolve()))
    bootstrap = (
        "import sys, sysconfig\n"
        "from pathlib import Path\n"
        "trusted_roots = (Path(sys.base_prefix).resolve(), Path(sys.prefix).resolve())\n"
        "sys.path[:] = [entry for entry in sys.path if entry and any("
        "Path(entry).resolve().is_relative_to(root) for root in trusted_roots)]\n"
        "import pytest\n"
        "origin = Path(pytest.__file__).resolve()\n"
        "site_packages = Path(sysconfig.get_paths()['purelib']).resolve()\n"
        "print(f'pytest import: {origin}')\n"
        "if not origin.is_relative_to(site_packages):\n"
        "    print('pytest did not resolve from the selected interpreter site-packages', "
        "file=sys.stderr)\n"
        "    raise SystemExit(5)\n"
        f"sys.path[:0] = [{gate_root}, {source_root}]\n"
        "raise SystemExit(pytest.console_main())\n"
    )
    return [sys.executable, "-I", "-c", bootstrap]


def _build_full_command(
    *,
    repo_root: Path,
    junit_path: Path,
```

**P-7** (`scripts/run_test_gate.py`, after `_build_full_command`, `:1259-1264`)

SEARCH:
```
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command


def _tracked_test_census(repo_root: Path) -> set[str]:
```
REPLACE:
```
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command


def _build_census_command(*, repo_root: Path) -> list[str]:
    """AD-1391 S3b (#1968): the census of a ``--select`` run.

    The run's interpreter, bootstrap, plugin and collection settings over ``tests/``, with ``--collect-only`` (xdist
    does not start under it, so the controller alone collects and the plugin writes the census) and ``-qq`` (a count
    per file in the log, not one line per node). No ``-n`` and no JUnit report.
    """
    command = [
        *_pytest_bootstrap(repo_root),
        "tests/",
        "-qq",
        "--collect-only",
        "-p",
        "scripts._gate_pytest_plugin",
    ]
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command


def _tracked_test_census(repo_root: Path) -> set[str]:
```

**P-8** (`scripts/run_test_gate.py`, after `_tracked_test_census`, `:1288-1293`)

SEARCH:
```
        if declares_test:
            census.add(relative)
    return census


def _node_digest(values: Sequence[str]) -> str:
```
REPLACE:
```
        if declares_test:
            census.add(relative)
    return census


def _required_test_files(repo_root: Path, plan: SelectionPlan | None) -> set[str]:
    """The test files a run's JUnit report and collection must hold: every tracked test file
    (``_tracked_test_census``), or, for a selected run (AD-1391 S3b), those among its targets."""
    census = _tracked_test_census(repo_root)
    if plan is None or not plan.selected:
        return census
    return census & set(plan.targets)


def _node_digest(values: Sequence[str]) -> str:
```

### Section 3: the proof's artefact, the manifest and the receipt (`scripts/run_test_gate.py`)

**P-9** (`scripts/run_test_gate.py`, `_validate_collection_manifests`, `:1450-1460`)

SEARCH:
```
    serial: SerialEvidence | None = None,
    serial_process_timing: bool = False,
) -> CollectionTotals:
    """Prove that every collected node ran exactly once, then write the collection artefact.

    AD-1391 S3a (#1968): without ``serial_process_timing`` (the wrapper's flag, off by default) the rule is
    the one before S3a: no worker removed or added an item, the workers' ``marked_nodeids`` are not read, and
    any ``serial`` evidence is refused. With it, the parallel run may deselect exactly the process_timing
    nodes its workers name; ``serial`` is then the evidence of the pass that ran them, and ``junit_totals``
    counts the whole run (the merged report). Any other removal or addition is refused, as before.
    """
```
REPLACE:
```
    serial: SerialEvidence | None = None,
    serial_process_timing: bool = False,
    selection: dict[str, object] | None = None,
) -> CollectionTotals:
    """Prove that every collected node ran exactly once, then write the collection artefact.

    AD-1391 S3a (#1968): without ``serial_process_timing`` (the wrapper's flag, off by default) the rule is
    the one before S3a: no worker removed or added an item, the workers' ``marked_nodeids`` are not read, and
    any ``serial`` evidence is refused. With it, the parallel run may deselect exactly the process_timing
    nodes its workers name; ``serial`` is then the evidence of the pass that ran them, and ``junit_totals``
    counts the whole run (the merged report). Any other removal or addition is refused, as before.

    AD-1391 S3b (#1968): ``selection``, given only for a selected run, becomes the artefact's ``selection`` key, so a
    reader that needs the full suite's collection refuses the artefact. The proof itself is unchanged.
    """
```

**P-10** (`scripts/run_test_gate.py`, the artefact, `:1641-1643`)

SEARCH:
```
        "executed_nodeids": sorted(executed.union(serial_executed)),
        "worker_execution_counts": worker_counts,
    }
```
REPLACE:
```
        "executed_nodeids": sorted(executed.union(serial_executed)),
        "worker_execution_counts": worker_counts,
    }
    if selection is not None:
        artifact[_SELECTION_KEY] = dict(selection)
```

**P-11** (`scripts/run_test_gate.py`, `_write_manifest`, `:1783-1787`)

SEARCH:
```
def _write_manifest(path: Path, result: GateResult) -> None:
    path.write_text(
        json.dumps(asdict(result), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
```
REPLACE:
```
def _write_manifest(
    path: Path, result: GateResult, extra: dict[str, object] | None = None
) -> None:
    """Write ``result`` as the manifest, with ``extra`` beside its fields.

    AD-1391 S3b (#1968): ``extra`` is a ``--select`` run's ``selection`` or ``selection_fallback`` block. It is not a
    ``GateResult`` field, so a run without --select writes neither key, never a null one: a reader takes the key's
    presence for a selected run. A key that would replace a field is refused and nothing is written.
    """
    payload = asdict(result)
    clash = sorted(payload.keys() & (extra or {}).keys())
    if clash:
        raise ValueError(f"manifest extra keys would replace GateResult fields: {clash}")
    payload.update(extra or {})
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
```

**P-12** (`scripts/run_test_gate.py`, `_write_success_receipt`'s signature, `:2254-2258`)

SEARCH:
```
    manifest_path: Path,
    junit_path: Path,
    collection_path: Path,
) -> None:
    if result.wrapper_exit_code != 0:
```
REPLACE:
```
    manifest_path: Path,
    junit_path: Path,
    collection_path: Path,
    selection: dict[str, object] | None = None,
) -> None:
    if result.wrapper_exit_code != 0:
```

**P-13** (`scripts/run_test_gate.py`, the receipt's payload, `:2305-2307`)

SEARCH:
```
        "run": {"temp_volume": result.temp_volume},
    }
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
```
REPLACE:
```
        "run": {"temp_volume": result.temp_volume},
    }
    if selection is not None:
        # AD-1391 S3b (#1968): a selected run's receipt names its kind and has no schema_version, so every reader of
        # schema-1 receipts refuses it (wave-orchestrator.ps1 by name, select_tests.receipt_bytes_problems by schema).
        # It records what was selected and is never full-suite evidence.
        del payload["schema_version"]
        payload["receipt_kind"] = _SELECTED_RECEIPT_KIND
        payload[_SELECTION_KEY] = dict(selection)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
```

### Section 4: the plan (`scripts/run_test_gate.py`, before `_execute_phase`)

**P-14** (`scripts/run_test_gate.py`, `:2319-2320`)

SEARCH:
```
def _execute_phase(
    spec: PhaseSpec,
```
REPLACE:
```
def _selected_receipt_path(receipt_path: Path) -> Path:
    """AD-1391 S3b (#1968): ``<name>.receipt.json`` becomes ``<name>.selected.receipt.json``, beside it."""
    return receipt_path.with_name(
        receipt_path.name[: -len(_RECEIPT_SUFFIX)] + _SELECTED_RECEIPT_SUFFIX
    )


def _load_selector() -> ModuleType:
    """AD-1391 S3b (#1968): ``select_tests.py`` beside this file, loaded by path once per process.

    It is the selector that ships with this wrapper, as ``_load_gate_timing`` loads its helper. With the default
    ``--repo-root`` (this wrapper's checkout, which a full gate admits only with no staged or unstaged change to a
    tracked file) it is the tested commit's selector.
    """
    name = "_run_test_gate_select_tests"
    path = Path(__file__).resolve().with_name("select_tests.py")
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"The selector cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def _read_census(path: Path) -> tuple[tuple[str, ...], tuple[str, ...], str]:
    """AD-1391 S3b (#1968): the census's collected node ids and test files, or ``((), (), why)``.

    The gate plugin writes it from the controller of the ``--collect-only`` run. Anything but a schema-1 record of a
    clean collection, with a non-empty sorted list of unique node ids and at least one file, is no census.
    """
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        return (), (), f"the collection left no readable census: {_safe_exception_text(exc)}"
    if not isinstance(payload, dict):
        return (), (), "the census is not a JSON object"
    version, status = payload.get("schema_version"), payload.get("exitstatus")
    if type(version) is not int or version != 1 or type(status) is not int or status != 0:
        return (), (), (
            "the census is not a schema-1 record of a clean collection: "
            f"schema_version={version!r} exitstatus={status!r}"
        )
    nodes, files = payload.get("collected_nodeids"), payload.get("collected_files")
    if (
        not isinstance(nodes, list)
        or not nodes
        or not all(isinstance(node, str) for node in nodes)
        or nodes != sorted(set(nodes))
    ):
        return (), (), "the census's node ids are not a non-empty sorted list of unique strings"
    if not isinstance(files, list) or not files or not all(isinstance(name, str) for name in files):
        return (), (), "the census lists no collected test file"
    collected = sorted({name.replace("\\", "/").removeprefix("./") for name in files})
    return tuple(nodes), tuple(collected), ""


def _too_wide(selected_files: int, collected_files: int) -> bool:
    """More than ``_SELECTED_FILE_SHARE_PERCENT`` percent of the collected test files, on the counts (no rounding)."""
    return 100 * selected_files > _SELECTED_FILE_SHARE_PERCENT * collected_files


def _fallback(
    record: dict[str, object], reasons: Sequence[str], details: Sequence[str]
) -> SelectionPlan:
    """A fall-back plan: the full suite, with its reasons and details recorded."""
    ordered = tuple(sorted(set(reasons)))
    record.update(reasons=list(ordered), details=list(details))
    return SelectionPlan(selected=False, targets=("tests/",), reasons=ordered, record=record)


def _plan_selection(
    *,
    gate_root: Path,
    census_path: Path,
    targets_path: Path,
    log: TextIO,
    phases: list[PhaseResult],
    base_ref: str,
    map_store: Path | None,
) -> SelectionPlan:
    """AD-1391 S3b (#1968): what a ``--select`` run runs.

    The map is read through its vouch first; without a usable one the run falls back at once, with the selector's
    ``map-missing`` and before any collection. Otherwise a ``--collect-only`` run in the materialized root takes the
    census of the tested tree (phase ``pytest-collect``), the selector relates the change to it, and the run is
    selected only when the selector says ``selected`` with at least one node and the selected files are at most
    ``_SELECTED_FILE_SHARE_PERCENT`` percent of the collected ones. Every other outcome, a fault of the selector, the
    map or the census included, is a fall-back to the full suite. A ``KeyboardInterrupt`` propagates, and a fault of
    the phase machinery itself propagates as any phase's does.
    """
    record: dict[str, object] = {
        "base_ref": base_ref,
        "map_store": None if map_store is None else str(map_store),
        "map": None,
        "map_seconds": None,
        "collect_seconds": None,
        "select_seconds": None,
    }
    seams_dir = gate_root / "docs" / "development" / "seams"
    try:
        selector = _load_selector()
        record.update(
            selector_version=selector.SELECTOR_VERSION, map_version=selector.MAP_VERSION
        )
        store = map_store if map_store is not None else selector.default_map_store(os.environ)
        record["map_store"] = None if store is None else str(store)
        started = time.monotonic()
        if store is None:
            test_map, map_errors, map_path = (
                None,
                ["no test map: LOCALAPPDATA is not set; pass --map-store"],
                None,
            )
        else:
            test_map, map_errors, map_path = selector.load_vouched_map(
                store, now=datetime.now(timezone.utc)
            )
        record["map_seconds"] = round(time.monotonic() - started, 3)
        record["map"] = None if map_path is None else str(map_path)
        if test_map is None:
            result = selector.select(
                repo_root=gate_root,
                test_map=None,
                map_errors=map_errors,
                full_nodes=(),
                seams_dir=seams_dir,
                base_ref=base_ref,
            )
            return _fallback(record, result.reasons, result.details)
    except Exception as exc:
        return _fallback(record, ("selector-error",), (_safe_exception_text(exc),))
    started = time.monotonic()
    exit_code = _execute_phase(
        PhaseSpec(_COLLECT_PHASE, _build_census_command(repo_root=gate_root)),
        cwd=gate_root,
        log=log,
        env=_census_subprocess_env(gate_root, census_path),
        results=phases,
    )
    record["collect_seconds"] = round(time.monotonic() - started, 3)
    if exit_code != 0:
        return _fallback(
            record, ("collection-failed",), (f"the census collection exited {exit_code}",)
        )
    full_nodes, collected_files, census_error = _read_census(census_path)
    if census_error:
        return _fallback(record, ("collection-failed",), (census_error,))
    record.update(
        full_node_count=len(full_nodes),
        full_nodes_sha256=_node_digest(full_nodes),
        collected_file_count=len(collected_files),
    )
    started = time.monotonic()
    try:
        result = selector.select(
            repo_root=gate_root,
            test_map=test_map,
            map_errors=map_errors,
            full_nodes=full_nodes,
            seams_dir=seams_dir,
            base_ref=base_ref,
        )
    except Exception as exc:
        record["select_seconds"] = round(time.monotonic() - started, 3)
        return _fallback(record, ("selector-error",), (_safe_exception_text(exc),))
    record["select_seconds"] = round(time.monotonic() - started, 3)
    record.update(
        diff_base=result.diff_base,
        map_base_commit=result.base_commit,
        changed_paths=list(result.changed_paths),
    )
    if result.verdict != "selected":
        return _fallback(record, result.reasons, result.details)
    targets = tuple(sorted({node.split("::", 1)[0] for node in result.nodes}))
    if not targets:
        return _fallback(record, ("selection-empty",), ("the selector selected no node",))
    if _too_wide(len(targets), len(collected_files)):
        return _fallback(
            record,
            ("selection-too-wide",),
            (
                f"{len(targets)} of {len(collected_files)} collected test files are selected, "
                f"more than {_SELECTED_FILE_SHARE_PERCENT}%",
            ),
        )
    targets_path.write_text("".join(f"{target}\n" for target in targets), encoding="utf-8")
    record.update(
        kind=_SELECTED_RECEIPT_KIND,
        targets=list(targets),
        selected_node_count=len(result.nodes),
        selected_nodes_sha256=_node_digest(result.nodes),
        details=list(result.details),
    )
    return SelectionPlan(selected=True, targets=targets, reasons=(), record=record)


def _run_targets(plan: SelectionPlan | None, targets_path: Path) -> tuple[str, ...]:
    """The run's pytest targets: ``tests/`` (``_build_full_command``'s default) without a plan, a fall-back plan's
    own (``tests/``), or for a selected run one ``@`` argument file listing its targets (pytest reads one argument per
    line), so a long selection never meets the Windows command-line limit."""
    if plan is None:
        return ("tests/",)
    if not plan.selected:
        return plan.targets
    return (f"@{targets_path.resolve()}",)


def _selection_line(plan: SelectionPlan) -> str:
    """The console line a ``--select`` run prints before its run starts."""
    if plan.selected:
        return (
            f"SELECTION (AD-1391 S3b): {len(plan.targets)} test file(s) selected; a passing run writes a "
            "selected receipt, never full-suite evidence\n"
        )
    reasons = ", ".join(plan.reasons) or "no reason recorded"
    return f"SELECTION (AD-1391 S3b): the full suite (fall-back: {reasons})\n"


def _collection_selection(plan: SelectionPlan | None) -> dict[str, object] | None:
    """The selected run's mark on its collection artefact; ``None`` for a full run."""
    if plan is None or not plan.selected:
        return None
    return {
        "kind": _SELECTED_RECEIPT_KIND,
        "target_count": len(plan.targets),
        "full_node_count": plan.record["full_node_count"],
        "full_nodes_sha256": plan.record["full_nodes_sha256"],
    }


def _execute_phase(
    spec: PhaseSpec,
```

### Section 5: the arguments and `main` (`scripts/run_test_gate.py`)

**P-15** (`scripts/run_test_gate.py`, `_parse_args`, `:2409-2412`)

SEARCH:
```
            "afterwards on one worker (off by default; the AD-1391 nightly is to pass it)"
        ),
    )
    return parser.parse_args(arguments)
```
REPLACE:
```
            "afterwards on one worker (off by default; the AD-1391 nightly is to pass it)"
        ),
    )
    parser.add_argument(
        "--select",
        action="store_true",
        help=(
            "AD-1391 S3b: run only the test files scripts/select_tests.py relates to the change, or the full "
            "suite when it cannot (off by default); a selected run writes <name>.selected.receipt.json, which is "
            "never full-suite evidence"
        ),
    )
    parser.add_argument(
        "--map-store",
        type=Path,
        help="with --select: the vouched test-map store (default %%LOCALAPPDATA%%/ProbOS-gate/maps)",
    )
    parser.add_argument(
        "--base-ref",
        help=(
            "with --select: the change starts at git merge-base HEAD REF "
            f"(default {_DEFAULT_BASE_REF}); the gate does not fetch"
        ),
    )
    return parser.parse_args(arguments)
```

**P-16** (`scripts/run_test_gate.py`, `main`'s argument checks, `:2422-2423`)

SEARCH:
```
    if args.receipt and args.preflight_only:
        raise SystemExit("--receipt requires a full gate, not --preflight-only")
```
REPLACE:
```
    if args.receipt and args.preflight_only:
        raise SystemExit("--receipt requires a full gate, not --preflight-only")
    if args.select and args.preflight_only:
        raise SystemExit("--select requires a full gate, not --preflight-only")
    if args.select and args.serial_process_timing:
        # AD-1391 S3b-R1 (#1968): marked-only targets would leave the parallel run nothing to collect (pytest exit 5).
        # The combination is refused, so that path cannot be reached.
        raise SystemExit("--select cannot be combined with --serial-process-timing")
    if not args.select and (args.map_store is not None or args.base_ref is not None):
        raise SystemExit("--map-store and --base-ref require --select")
```

**P-17** (`scripts/run_test_gate.py`, the run's artefact paths, `:2432-2433`)

SEARCH:
```
    worker_exit_log_path = junit_path.with_suffix(".workers.jsonl")
    failures_path = collection_dir.with_suffix(_FAILURES_SUFFIX)
```
REPLACE:
```
    worker_exit_log_path = junit_path.with_suffix(".workers.jsonl")
    failures_path = collection_dir.with_suffix(_FAILURES_SUFFIX)
    # AD-1391 S3b (#1968): a --select run's census and targets. The stem holds a dot, so the names are built with
    # with_name. The census ends in .collection.json, which every manifest reader skips.
    census_path = junit_path.with_name(f"{junit_path.stem}-census.collection.json")
    targets_path = junit_path.with_name(f"{junit_path.stem}-targets.txt")
```

**P-18** (`scripts/run_test_gate.py`, the receipt's checks, `:2447-2448`)

SEARCH:
```
        if receipt_path.exists():
            raise SystemExit(f"Success receipt already exists: {receipt_path}")
```
REPLACE:
```
        if receipt_path.exists():
            raise SystemExit(f"Success receipt already exists: {receipt_path}")
        if args.select:
            if not receipt_path.name.endswith(_RECEIPT_SUFFIX) or receipt_path.name.endswith(
                _SELECTED_RECEIPT_SUFFIX
            ):
                raise SystemExit(
                    f"--select requires a --receipt named <name>{_RECEIPT_SUFFIX}, "
                    f"not <name>{_SELECTED_RECEIPT_SUFFIX}"
                )
            if _selected_receipt_path(receipt_path).exists():
                raise SystemExit(
                    f"Selected receipt already exists: {_selected_receipt_path(receipt_path)}"
                )
```

**P-19** (`scripts/run_test_gate.py`, `main`'s state, `:2473-2476`)

SEARCH:
```
    serial_evidence: SerialEvidence | None = None
    serial_error = ""

    try:
```
REPLACE:
```
    serial_evidence: SerialEvidence | None = None
    serial_error = ""
    selection_plan: SelectionPlan | None = None

    try:
```

**P-20** (`scripts/run_test_gate.py`, the plan and the run's command, `:2540-2552`)

SEARCH:
```
                        elif preflight_exit_code == 0 and not args.preflight_only:
                            collection_dir.mkdir(parents=True, exist_ok=False)
                            full_command = _build_full_command(
                                repo_root=gate_root,
                                junit_path=junit_path,
                                workers=args.workers,
                                distribution=args.dist,
                                marker_expression=(
                                    f"not {_SERIAL_MARKER}"
                                    if args.serial_process_timing
                                    else None
                                ),
                            )
```
REPLACE:
```
                        elif preflight_exit_code == 0 and not args.preflight_only:
                            if args.select:
                                # AD-1391 S3b (#1968): decided before the run. A run that cannot be selected runs
                                # the full suite, exactly as a run without --select does.
                                selection_plan = _plan_selection(
                                    gate_root=gate_root,
                                    census_path=census_path,
                                    targets_path=targets_path,
                                    log=log,
                                    phases=phases,
                                    base_ref=args.base_ref or _DEFAULT_BASE_REF,
                                    map_store=args.map_store,
                                )
                                _write_console(_selection_line(selection_plan))
                            collection_dir.mkdir(parents=True, exist_ok=False)
                            full_command = _build_full_command(
                                repo_root=gate_root,
                                junit_path=junit_path,
                                workers=args.workers,
                                distribution=args.dist,
                                marker_expression=(
                                    f"not {_SERIAL_MARKER}"
                                    if args.serial_process_timing
                                    else None
                                ),
                                targets=_run_targets(selection_plan, targets_path),
                            )
```

**P-21** (`scripts/run_test_gate.py`, the JUnit census, `:2626-2632`)

SEARCH:
```
                                    junit_totals = _parse_junit(
                                        junit_path,
                                        required_test_files=_tracked_test_census(
                                            gate_root
                                        )
                                        - unrun_marked_files,
                                    )
```
REPLACE:
```
                                    junit_totals = _parse_junit(
                                        junit_path,
                                        required_test_files=_required_test_files(
                                            gate_root, selection_plan
                                        )
                                        - unrun_marked_files,
                                    )
```

**P-22** (`scripts/run_test_gate.py`, the collection proof, `:2663-2671`)

SEARCH:
```
                                            required_test_files=(
                                                _tracked_test_census(gate_root)
                                            ),
                                            junit_totals=junit_totals,
                                            worker_exit_log=worker_exit_log_path,
                                            serial=serial_evidence,
                                            serial_process_timing=args.serial_process_timing,
                                        )
```
REPLACE:
```
                                            required_test_files=(
                                                _required_test_files(gate_root, selection_plan)
                                            ),
                                            junit_totals=junit_totals,
                                            worker_exit_log=worker_exit_log_path,
                                            serial=serial_evidence,
                                            serial_process_timing=args.serial_process_timing,
                                            selection=_collection_selection(selection_plan),
                                        )
```

**P-23** (`scripts/run_test_gate.py`, the manifest and the receipt, `:2808-2833`)

SEARCH:
```
        _write_manifest(manifest_path, result)
        if receipt_path is not None and wrapper_exit_code == 0:
            try:
                if source_snapshot_before is None:
                    raise RuntimeError("Successful gate has no admitted source snapshot")
                _write_success_receipt(
                    receipt_path,
                    repo_root=repo_root,
                    result=result,
                    source_snapshot=source_snapshot_before,
                    manifest_path=manifest_path,
                    junit_path=junit_path,
                    collection_path=collection_path,
                )
            except Exception as exc:
                receipt_path.unlink(missing_ok=True)
                wrapper_exit_code = 5
                receipt_error = f"Unable to write success receipt: {_exception_text(exc)}"
                error = f"{error} | {receipt_error}" if error else receipt_error
                result = replace(
                    result,
                    wrapper_exit_code=wrapper_exit_code,
                    error=error,
                )
                _write_manifest(manifest_path, result)
                _write_console(f"GATE ERROR: {receipt_error}\n")
```
REPLACE:
```
        manifest_extra = (
            selection_plan.manifest_keys() if selection_plan is not None else None
        )
        _write_manifest(manifest_path, result, manifest_extra)
        if receipt_path is not None and wrapper_exit_code == 0:
            # AD-1391 S3b (#1968): a selected run's receipt has its own name and kind; a fall-back's is today's.
            selected_record = (
                selection_plan.record
                if selection_plan is not None and selection_plan.selected
                else None
            )
            written_path = (
                receipt_path
                if selected_record is None
                else _selected_receipt_path(receipt_path)
            )
            try:
                if source_snapshot_before is None:
                    raise RuntimeError("Successful gate has no admitted source snapshot")
                _write_success_receipt(
                    written_path,
                    repo_root=repo_root,
                    result=result,
                    source_snapshot=source_snapshot_before,
                    manifest_path=manifest_path,
                    junit_path=junit_path,
                    collection_path=collection_path,
                    selection=selected_record,
                )
            except Exception as exc:
                written_path.unlink(missing_ok=True)
                wrapper_exit_code = 5
                receipt_error = f"Unable to write success receipt: {_exception_text(exc)}"
                error = f"{error} | {receipt_error}" if error else receipt_error
                result = replace(
                    result,
                    wrapper_exit_code=wrapper_exit_code,
                    error=error,
                )
                _write_manifest(manifest_path, result, manifest_extra)
                _write_console(f"GATE ERROR: {receipt_error}\n")
            if selected_record is not None and wrapper_exit_code == 0:
                _write_console(
                    "SELECTED RECEIPT (AD-1391 S3b; never full-suite evidence): "
                    f"{written_path.relative_to(repo_root)}\n"
                )
```

### Section 6: the census writer (`scripts/_gate_pytest_plugin.py`)

**P-24** (`scripts/_gate_pytest_plugin.py`, after `_write_beside`, `:299-303`)

SEARCH:
```
    except Exception:
        return


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
```
REPLACE:
```
    except Exception:
        return


# AD-1391 S3b (#1968): the census of a --select gate. Under --collect-only xdist does not start (its plugin returns
# early when collectonly is set), so this process alone collects. When PROBOS_GATE_CENSUS_PATH names a file, the
# session's end writes the collected node ids and files there, atomically. The hook tests the variable first, so a
# session that asked for no census reads no option. A fault (an Exception) leaves no file, which the wrapper reads
# as no census and answers with the full suite; a KeyboardInterrupt propagates.
_CENSUS_ENV = "PROBOS_GATE_CENSUS_PATH"


def _write_census(exitstatus: int) -> None:
    """Write the census the wrapper asked for, or nothing."""
    target = os.environ.get(_CENSUS_ENV)
    if not target:
        return
    try:
        body = json.dumps(
            {
                "schema_version": 1,
                "exitstatus": int(exitstatus),
                "collected_nodeids": list(_COLLECTION_NODES),
                "collected_files": list(_COLLECTION_FILES),
            },
            indent=2,
            sort_keys=True,
        ) + "\n"
        path = Path(target)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(body, encoding="utf-8")
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    except Exception:
        return


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
```

**P-25** (`scripts/_gate_pytest_plugin.py`, `pytest_sessionfinish`, `:314-316`)

SEARCH:
```
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    _guarded(_note_event, "session_finish")
    worker_input = getattr(session.config, "workerinput", None)
```
REPLACE:
```
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    _guarded(_note_event, "session_finish")
    worker_input = getattr(session.config, "workerinput", None)
    if os.environ.get(_CENSUS_ENV) and not isinstance(worker_input, dict) and session.config.getoption("collectonly"):
        _write_census(exitstatus)
```

### Section 7: the readers

**P-26** (`scripts/gate_flake_record.py`, `load_run`, `:272-273`)

SEARCH:
```
    if tree is None or payload.get("preflight_only") is not False or payload.get("selection"):
        return None
```
REPLACE:
```
    # AD-1391 S3b (#1968): a selected run's manifest carries "selection" and never counts, whatever the key holds
    # (fail-closed). A --select run that fell back to the full suite carries "selection_fallback" instead and counts.
    if tree is None or payload.get("preflight_only") is not False or "selection" in payload:
        return None
```

**P-27** (`scripts/select_tests.py`, `load_collection`, `:1810-1812`)

SEARCH:
```
    nodes = payload.get("collected_nodeids") if isinstance(payload, dict) else None
    if not isinstance(nodes, list) or not all(isinstance(node, str) for node in nodes):
        return (), [f"{path.as_posix()}: collection artifact has no collected_nodeids"]
```
REPLACE:
```
    if isinstance(payload, dict) and "selection" in payload:
        # AD-1391 S3b (#1968): a selected gate's artefact lists only its selection, never the full node set.
        return (), [f"{path.as_posix()}: a selected gate's collection artifact is not the full node set"]
    nodes = payload.get("collected_nodeids") if isinstance(payload, dict) else None
    if not isinstance(nodes, list) or not all(isinstance(node, str) for node in nodes):
        return (), [f"{path.as_posix()}: collection artifact has no collected_nodeids"]
```

**P-28** (`scripts/gen_file_durations.py`, `collected_node_ids`, `:112-114`)

SEARCH:
```
    version = payload.get("schema_version") if isinstance(payload, dict) else None
    if isinstance(version, bool) or version != 1:
        raise DurationRefusal(f"collection artifact is not schema_version 1: {collection}")
```
REPLACE:
```
    version = payload.get("schema_version") if isinstance(payload, dict) else None
    if isinstance(version, bool) or version != 1:
        raise DurationRefusal(f"collection artifact is not schema_version 1: {collection}")
    if "selection" in payload:
        # AD-1391 S3b (#1968): a selected gate's artefact names a subset; the durations need the full suite's.
        raise DurationRefusal(f"collection artifact is a selected gate's, not the full suite's: {collection}")
```

**P-28b** (`scripts/wave-orchestrator.ps1`, `Read-GateSuccessReceipt`, `:191-193`)

SEARCH:
```
    if ($receipt.schema_version -ne 1 -or $receipt.label -ne $ExpectedLabel) {
      throw "Canonical gate success receipt schema or label is invalid"
    }
```
REPLACE:
```
    # AD-1391 S3b (#1968): a selected-subset receipt (receipt_kind, no schema_version) is never full-suite
    # evidence; it is refused by name before the schema check.
    if ($receipt.ContainsKey('receipt_kind')) {
      throw "Canonical gate receipt is a selected-subset receipt (receipt_kind '$($receipt.receipt_kind)'); only a full-gate receipt advances a wave"
    }
    if ($receipt.schema_version -ne 1 -or $receipt.label -ne $ExpectedLabel) {
      throw "Canonical gate success receipt schema or label is invalid"
    }
```

(M1 applies P-1 to P-28b: 29 blocks.)

### Section 8: the existing PowerShell test (`tests/test_run_test_gate.py`, M2)

**P-29** (`tests/test_run_test_gate.py`, the stub's defects, `:200-203`)

SEARCH:
```
if DEFECT == "no-run":
    del receipt["run"]
elif DEFECT == "other-volume":
    receipt["run"]["temp_volume"] = "Z:"
```
REPLACE:
```
if DEFECT == "no-run":
    del receipt["run"]
elif DEFECT == "other-volume":
    receipt["run"]["temp_volume"] = "Z:"
elif DEFECT == "selected":
    del receipt["schema_version"]
    receipt["receipt_kind"] = "selected"
```

**P-30** (`tests/test_run_test_gate.py`, the refusal table, `:2323-2327`)

SEARCH:
```
_BF1006_REFUSALS = {
    "lost-worker": "lost a worker",
    "no-run": "TEMP volume",
    "other-volume": "TEMP volume",
}
```
REPLACE:
```
_BF1006_REFUSALS = {
    "lost-worker": "lost a worker",
    "no-run": "TEMP volume",
    "other-volume": "TEMP volume",
    # AD-1391 S3b (#1968): a selected receipt is refused by name, before its missing schema_version is read.
    "selected": "selected-subset receipt",
}
```

**P-31** (`tests/test_run_test_gate.py`, the test's docstring, `:2335`)

SEARCH:
```
    """BF-1006 (#1870): the receipt validator checks the new fields; seeing them written is not enough."""
```
REPLACE:
```
    """BF-1006 (#1870): the receipt validator checks the new fields; seeing them written is not enough. AD-1391 S3b
    (#1968) adds the selected receipt, which the validator refuses by name."""
```

### Section 8b: the shadow-era absence test (`tests/test_ad1270f_impact_selector.py`, M2; Amendment 1, S3b-1)

`test_the_selector_is_absent_from_the_gate_wrapper` (`:3734-3737`) asserts `"select_tests" not in` the text of `scripts/run_test_gate.py`. P-2's comment, P-15's `--select` help and `_load_selector` put the name there, so the test fails once M1 lands, and group B runs its file (hard stop 3). Its docstring states the property: "No path by which selection authorizes release, and no preflight phase." What still holds after S3b, and where it is pinned:

| Half of the property | Pinned by |
|---|---|
| a selected run never writes the full receipt | T2 (rows S3b-M5, S3b-M29); the PowerShell `[selected]` case (S3b-M22) |
| a selected run never counts | T5, T7 (S3b-M19) |
| a run without `--select` never loads the selector | T6 (a real run with `_load_selector` replaced by a refusal) |
| the preflight list is today's | `tests/test_run_test_gate.py::test_preflight_contains_import_origin_generated_and_compile_checks` (`:277-295`, the exact name list) |
| the only way in is `_load_selector`, called only by `_plan_selection`, called only by `main` inside `if args.select:`; no import names the selector; no preflight phase names it | P-31b, on the wrapper's syntax tree (rows S3b-M37, S3b-M38) |

The test is updated, not deleted, and keeps its docstring's first line; the new name says what it now pins. Nothing else in the file asserts the absence: its other `run_test_gate.py` mention is a blast-radius parameter (`:3631`), and `:3740-3747` scans `src/probos/*.py`, which S3b does not edit (section 15).

**P-31b** (`tests/test_ad1270f_impact_selector.py`, `test_the_selector_is_absent_from_the_gate_wrapper`, `:3734-3737`)

SEARCH:
```
def test_the_selector_is_absent_from_the_gate_wrapper() -> None:
    """No path by which selection authorizes release, and no preflight phase."""
    gate = (REPO_ROOT / "scripts" / "run_test_gate.py").read_text(encoding="utf-8")
    assert "select_tests" not in gate
```
REPLACE:
```
def test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan() -> None:
    """No path by which selection authorizes release, and no preflight phase.

    Until AD-1391 S3b (#1968) this test asserted that ``select_tests`` was absent from the wrapper's text. S3b's
    ``--select`` loads the selector by path, so the absence ended. What still holds is pinned here on the wrapper's
    syntax tree (comments are not in it; docstrings are skipped): no import names the selector; only
    ``_load_selector`` (the file it loads) and ``_parse_args`` (the ``--select`` help) hold its name in a string;
    only ``_plan_selection`` calls ``_load_selector``; and ``main`` calls ``_plan_selection`` once, inside
    ``if args.select:``, so neither a preflight phase nor a run without ``--select`` reaches it. The release half is
    behaviour, pinned in tests/test_ad1391_selected_gate.py: a selected run never writes the full receipt (T2) and a
    run without ``--select`` never loads the selector (T6). The preflight list is pinned exactly by
    tests/test_run_test_gate.py::test_preflight_contains_import_origin_generated_and_compile_checks.
    """
    import ast
    from collections.abc import Callable

    tree = ast.parse((REPO_ROOT / "scripts" / "run_test_gate.py").read_text(encoding="utf-8"))
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
        and isinstance(node.body[0].value.value, str)
    }

    def owners(matches: Callable[[ast.AST], bool]) -> set[str]:
        """The top-level statements holding a matching node: a def's or class's name, else ``<module>``."""
        return {
            getattr(top, "name", "<module>")
            for top in tree.body
            for node in ast.walk(top)
            if matches(node)
        }

    def calls(name: str) -> Callable[[ast.AST], bool]:
        return lambda node: (
            isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name
        )

    imported = [
        alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
    ] + [node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    assert [name for name in imported if "select_tests" in name] == []
    named = owners(
        lambda node: isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "select_tests" in node.value
        and id(node) not in docstrings
    )
    assert named == {"_load_selector", "_parse_args"}
    assert owners(calls("_load_selector")) == {"_plan_selection"}
    assert owners(calls("_plan_selection")) == {"main"}

    main = next(top for top in tree.body if isinstance(top, ast.FunctionDef) and top.name == "main")
    under_select = {
        id(node)
        for branch in ast.walk(main)
        if isinstance(branch, ast.If)
        and isinstance(branch.test, ast.Attribute)
        and branch.test.attr == "select"
        and isinstance(branch.test.value, ast.Name)
        and branch.test.value.id == "args"
        for statement in branch.body
        for node in ast.walk(statement)
    }
    plans = [node for node in ast.walk(main) if calls("_plan_selection")(node)]
    assert len(plans) == 1 and id(plans[0]) in under_select
```

Premises the Builder checks before running it (each from this contract's blocks; a mismatch is hard stop 3, reported with the assertion's message, never repaired by widening a set): the strings holding `select_tests` outside comments and docstrings are `_load_selector`'s `"_run_test_gate_select_tests"` and `"select_tests.py"` and P-15's `--select` help; `_load_selector()` is called only at `_plan_selection` (section 4); `_plan_selection(` is called only in P-20's `if args.select:` branch. The base wrapper holds no `select_tests` text at all (the old test passes at the base).

### Section 9: the new test file (M2)

**T-1** (new file `tests/test_ad1391_selected_gate.py`)

```python
"""AD-1391 S3b (#1968): the selected gate, ``run_test_gate.py --select``, and every reader's refusal of its evidence.

A --select run reads the vouched test map, takes a --collect-only census of the tested tree and runs only the test
files scripts/select_tests.py relates to the change, or the full suite when it cannot. A selected run writes
``<name>.selected.receipt.json`` and marks its manifest and collection artefact with ``selection``; a fall-back
writes today's schema-1 receipt and a ``selection_fallback`` block, and counts toward #1967's watch. The real-run
tests drive the wrapper over a planted repository with a planted, vouched map in a temporary store, as
tests/test_ad1391_serial_pass.py does; nothing here reads or writes %LOCALAPPDATA%\\ProbOS-gate.
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import inspect
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
COPIED = ("scripts/_gate_pytest_plugin.py", "scripts/_gate_process_supervisor.py")
BASE_REF = "main-base"
TESTS: dict[str, str] = {
    "tests/test_alpha.py": "from probos.s3b_alpha import double\n\n\ndef test_double():\n    assert double(2) == 4\n",
    "tests/test_beta.py": "from probos.s3b_beta import triple\n\n\ndef test_triple():\n    assert triple(2) == 6\n",
    "tests/test_config.py": "def test_config_smoke():\n    assert True\n",
    "tests/test_events.py": "def test_events_smoke():\n    assert True\n",
    "tests/test_gamma.py": "def test_gamma():\n    assert True\n",
    "tests/test_delta.py": "def test_delta():\n    assert True\n",
    "tests/test_epsilon.py": "def test_epsilon():\n    assert True\n",
    "tests/test_zeta.py": "def test_zeta():\n    assert True\n",
}
BASE: dict[str, str] = {
    ".gitignore": "/logs/\n__pycache__/\n*.py[cod]\n",
    "pyproject.toml": '[tool.pytest.ini_options]\nminversion = "8.0"\n',
    "docs/development/seams/p0.yaml": "seams: []\n",
    "src/probos/__init__.py": "ORIGIN = 'ad1391-s3b'\n",
    "src/probos/s3b_alpha.py": "def double(value):\n    return value * 2\n",
    "src/probos/s3b_beta.py": "def triple(value):\n    return value * 3\n",
    **TESTS,
}
# The measured file each test ran at the capture; every other test ran only the package's __init__.
COVERED = {"tests/test_alpha.py": "src/probos/s3b_alpha.py", "tests/test_beta.py": "src/probos/s3b_beta.py"}
MEASURED = ["src/probos/__init__.py", "src/probos/s3b_alpha.py", "src/probos/s3b_beta.py"]
ALPHA_COMMENT = {"src/probos/s3b_alpha.py": "def double(value):\n    # an S3b planted change\n    return value * 2\n"}
ALPHA_RED = {"src/probos/s3b_alpha.py": "def double(value):\n    return value * 3\n"}
PYPROJECT_CHANGE = {"pyproject.toml": '[tool.pytest.ini_options]\nminversion = "8.0"\n# an S3b planted change\n'}
# The change to s3b_alpha.py selects its map test (and its one importer, the same file) and the smoke set.
SELECTED = ["tests/test_alpha.py", "tests/test_config.py", "tests/test_events.py"]
CENSUS_THEN_EXIT_4 = (
    "import json, os\n"
    "with open(os.environ['PROBOS_GATE_CENSUS_PATH'], 'w', encoding='utf-8') as handle:\n"
    "    json.dump({'schema_version': 1, 'exitstatus': 0, 'collected_nodeids': ['tests/test_alpha.py::test_double'],"
    " 'collected_files': ['tests/test_alpha.py']}, handle)\n"
    "raise SystemExit(4)\n"
)


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module", autouse=True)
def hermetic_git(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Every git these tests and the wrapper start reads empty global and system configuration."""
    folder = tmp_path_factory.mktemp("gitconfig")
    for name in ("global", "system"):
        (folder / name).write_bytes(b"")
    with pytest.MonkeyPatch.context() as patch:
        for key in [key for key in os.environ if key.startswith("GIT_")]:
            patch.delenv(key)
        patch.setenv("GIT_CONFIG_GLOBAL", str(folder / "global"))
        patch.setenv("GIT_CONFIG_SYSTEM", str(folder / "system"))
        yield


@pytest.fixture(scope="module")
def gate() -> ModuleType:
    return _load("ad1391_s3b_run_test_gate", SCRIPTS / "run_test_gate.py")


@pytest.fixture(scope="module")
def selector(gate: ModuleType) -> ModuleType:
    """The selector module the wrapper itself loads, so a test that patches it patches the wrapper's."""
    return gate._load_selector()


@pytest.fixture(scope="module")
def flake() -> ModuleType:
    return _load("ad1391_s3b_gate_flake_record", SCRIPTS / "gate_flake_record.py")


@pytest.fixture(scope="module")
def testmap_store() -> ModuleType:
    return _load("ad1391_s3b_testmap_store", SCRIPTS / "testmap_store.py")


@pytest.fixture()
def plugin() -> ModuleType:
    return _load("ad1391_s3b_gate_plugin", SCRIPTS / "_gate_pytest_plugin.py")


def _git(repo: Path, *arguments: str) -> str:
    completed = subprocess.run(
        [
            "git", "-c", "user.name=ProbOS Tests", "-c", "user.email=tests@probos.invalid",
            "-c", "commit.gpgsign=false", *arguments,
        ],
        cwd=repo, check=True, capture_output=True, text=True,
    )
    return completed.stdout.strip()


def _write(repo: Path, files: dict[str, str]) -> None:
    for relative, text in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _commit(repo: Path, files: dict[str, str], message: str) -> str:
    _write(repo, files)
    _git(repo, "add", "--", *files)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _context(test_file: str) -> str:
    function = TESTS[test_file].split("def ", 1)[1].split("(", 1)[0]
    return f"{test_file[: -len('.py')].replace('/', '.')}.{function}"


def _map(selector: ModuleType, commit: str, tree: str) -> dict[str, Any]:
    return {
        "schema_version": selector.SCHEMA_VERSION,
        "selector_version": selector.SELECTOR_VERSION,
        "map_version": selector.MAP_VERSION,
        "base_commit": commit,
        "base_tree": tree,
        "contexts": {_context(name): [COVERED.get(name, "src/probos/__init__.py")] for name in TESTS},
        "measured_files": MEASURED,
        "uncontexted_tests": [],
        "data_readers": {},
        "data_readers_cover_children": True,
        "data_doubt": [],
    }


@dataclasses.dataclass(frozen=True)
class Planted:
    repo: Path
    store: Path
    base: str
    diff_base: str
    head: str


def _planted(
    root: Path,
    selector: ModuleType,
    testmap_store: ModuleType,
    *,
    work: dict[str, str],
    on_base_ref: dict[str, str] | None = None,
    vouch_age: timedelta | None = timedelta(0),
) -> Planted:
    """A repository whose map is captured on its first commit; ``on_base_ref`` lands on the base ref after the
    capture, and ``work`` is the change under test. ``vouch_age`` None leaves the store empty."""
    repo = root / "repo"
    (repo / "scripts").mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, BASE)
    for relative in COPIED:
        shutil.copy2(REPO_ROOT / relative, repo / relative)
    _git(repo, "add", "--", *BASE, *COPIED)
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    diff_base = _commit(repo, on_base_ref, "merged after the capture") if on_base_ref else base
    _git(repo, "branch", BASE_REF)
    head = _commit(repo, work, "the change")
    store = root / "store"
    if vouch_age is not None:
        tree = _git(repo, "rev-parse", f"{base}^{{tree}}")
        source = root / "map.json"
        source.write_text(json.dumps(_map(selector, base, tree)), encoding="utf-8")
        receipt = root / "vouched.receipt.json"
        receipt.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "status": {"wrapper_exit_code": 0, "pytest_exit_code": 0, "preflight_only": False},
                    "tree": {"head": base, "head_tree": tree},
                }
            ),
            encoding="utf-8",
        )
        testmap_store.publish(
            store, map_source=source, commit=base, tree=tree, receipt=receipt,
            now=datetime.now(timezone.utc) - vouch_age,
        )
    return Planted(repo=repo, store=store, base=base, diff_base=diff_base, head=head)


@dataclasses.dataclass(frozen=True)
class GateRun:
    code: int
    manifest: dict[str, Any]
    manifest_path: Path
    receipt: Path
    selected_receipt: Path
    gates: Path
    planted: Planted


def _run(
    gate: ModuleType, planted: Planted, patch: pytest.MonkeyPatch, label: str, *, select: bool = True
) -> GateRun:
    """Run the full gate at two workers over the planted repository, with or without --select."""
    patch.setattr(gate, "_running_pytest_processes", lambda: [])
    patch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )
    gates = planted.repo / "logs" / "gates"
    receipt = gates / f"{label}.receipt.json"
    flags = ["--select", "--map-store", str(planted.store), "--base-ref", BASE_REF] if select else []
    code = gate.main(
        ["--repo-root", str(planted.repo), "--workers", "2", "--label", label, "--receipt", str(receipt), *flags]
    )
    manifests = [
        path for path in gates.glob("*.json") if not path.name.endswith((".receipt.json", ".collection.json"))
    ]
    assert len(manifests) == 1, [path.name for path in manifests]
    return GateRun(
        code=code,
        manifest=json.loads(manifests[0].read_text(encoding="utf-8")),
        manifest_path=manifests[0],
        receipt=receipt,
        selected_receipt=gates / f"{label}.selected.receipt.json",
        gates=gates,
        planted=planted,
    )


def _junit_files(run: GateRun) -> set[str]:
    root = ET.parse(run.planted.repo / run.manifest["junit_path"]).getroot()
    return {case.attrib["file"].replace("\\", "/") for case in root.iter("testcase")}


def _phases(run: GateRun) -> list[str]:
    return [phase["name"] for phase in run.manifest["phases"]]


# ---------------------------------------------------------------------------
# A selected run, end to end (one real run, read by three tests)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def selected_run(
    hermetic_git: None,
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path_factory: pytest.TempPathFactory,
) -> GateRun:
    planted = _planted(tmp_path_factory.mktemp("selected"), selector, testmap_store, work=ALPHA_COMMENT)
    with pytest.MonkeyPatch.context() as patch:
        return _run(gate, planted, patch, "s3b-selected")


def test_a_one_module_change_selects_its_map_tests_and_the_smoke_set(selected_run: GateRun) -> None:
    run = selected_run
    assert run.code == 0, run.manifest["error"]
    assert "selection_fallback" not in run.manifest
    selection = run.manifest["selection"]
    assert selection["kind"] == "selected" and selection["targets"] == SELECTED
    assert selection["changed_paths"] == ["src/probos/s3b_alpha.py"]
    assert (selection["base_ref"], selection["diff_base"], selection["map_base_commit"]) == (
        BASE_REF, run.planted.diff_base, run.planted.base
    )
    assert (selection["full_node_count"], selection["collected_file_count"]) == (len(TESTS), len(TESTS))
    assert _junit_files(run) == set(SELECTED), "only the selected files ran"
    assert _phases(run) == ["preflight", "pytest-collect", "pytest-full"]
    argument_files = [token for token in run.manifest["command"] if token.startswith("@")]
    assert len(argument_files) == 1 and "tests/" not in run.manifest["command"]
    assert Path(argument_files[0][1:]).read_text(encoding="utf-8").splitlines() == SELECTED


def test_a_selected_run_writes_a_selected_receipt_and_marks_its_evidence(selected_run: GateRun) -> None:
    run = selected_run
    assert not run.receipt.exists(), "a selected run never writes the full receipt's name"
    receipt = json.loads(run.selected_receipt.read_text(encoding="utf-8"))
    assert "schema_version" not in receipt and receipt["receipt_kind"] == "selected"
    assert receipt["selection"] == run.manifest["selection"]
    assert receipt["tree"]["head"] == run.planted.head
    assert receipt["manifest"]["sha256"] == hashlib.sha256(run.manifest_path.read_bytes()).hexdigest()
    assert receipt["collection"]["totals"]["nodes"] == len(SELECTED)
    artefact = json.loads((run.planted.repo / run.manifest["collection_path"]).read_text(encoding="utf-8"))
    assert artefact["schema_version"] == 1 and artefact["collection_count"] == len(SELECTED)
    assert artefact["selection"]["kind"] == "selected" and artefact["selection"]["full_node_count"] == len(TESTS)


def test_every_full_reader_refuses_the_selected_runs_evidence(
    selected_run: GateRun,
    selector: ModuleType,
    flake: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
) -> None:
    run = selected_run
    durations = _load("ad1391_s3b_gen_file_durations", SCRIPTS / "gen_file_durations.py")
    collection = run.planted.repo / run.manifest["collection_path"]
    assert flake.load_run(run.manifest_path) is None, "a selected run never counts toward the record or the watch"
    assert flake.manifest_paths(run.gates) == [run.manifest_path], "the receipt and both artefacts are not manifests"
    nodes, errors = selector.load_collection(collection)
    assert nodes == () and "selected gate" in errors[0]
    with pytest.raises(durations.DurationRefusal, match="selected gate"):
        durations.collected_node_ids(collection)
    head_tree = _git(run.planted.repo, "rev-parse", "HEAD^{tree}")
    assert selector.receipt_problems(run.selected_receipt, commit=run.planted.head, tree=head_tree) == [
        f"{run.selected_receipt}: not a schema-1 full-gate receipt"
    ]
    base_tree = _git(run.planted.repo, "rev-parse", f"{run.planted.base}^{{tree}}")
    source = tmp_path / "map.json"
    source.write_text(json.dumps(_map(selector, run.planted.base, base_tree)), encoding="utf-8")
    with pytest.raises(ValueError, match="not a schema-1 full-gate receipt"):
        testmap_store.publish(
            tmp_path / "store", map_source=source, commit=run.planted.base, tree=base_tree,
            receipt=run.selected_receipt, now=datetime.now(timezone.utc),
        )


# ---------------------------------------------------------------------------
# Every fall-back is the full suite with today's receipt, and counts
# ---------------------------------------------------------------------------

# case: (the reason the manifest records, whether the census ran)
FALLBACKS: dict[str, tuple[str, bool]] = {
    "map-missing": ("map-missing", False),
    "vouch-too-old": ("map-missing", False),
    "map-stale": ("map-stale", True),
    "blast-radius": ("blast-radius", True),
    "collection-failed": ("collection-failed", True),
    "collection-exit": ("collection-failed", True),
    "selector-error": ("selector-error", True),
    "selection-empty": ("selection-empty", True),
    "selection-too-wide": ("selection-too-wide", True),
}


def _arrange(
    case: str,
    root: Path,
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> Planted:
    if case == "map-missing":
        return _planted(root, selector, testmap_store, work=ALPHA_COMMENT, vouch_age=None)
    if case == "vouch-too-old":
        return _planted(root, selector, testmap_store, work=ALPHA_COMMENT, vouch_age=timedelta(hours=29))
    if case == "map-stale":
        return _planted(root, selector, testmap_store, work=ALPHA_COMMENT, on_base_ref=PYPROJECT_CHANGE)
    if case == "blast-radius":
        return _planted(root, selector, testmap_store, work=PYPROJECT_CHANGE)
    planted = _planted(root, selector, testmap_store, work=ALPHA_COMMENT)
    if case == "collection-failed":
        census_env = gate._census_subprocess_env
        monkeypatch.setattr(
            gate,
            "_census_subprocess_env",
            lambda repo_root, path: census_env(repo_root, path.with_name("elsewhere.collection.json")),
        )
    elif case == "collection-exit":
        monkeypatch.setattr(
            gate, "_build_census_command", lambda *, repo_root: [sys.executable, "-c", CENSUS_THEN_EXIT_4]
        )
    elif case == "selector-error":
        def broken(**_kwargs: Any) -> Any:
            raise RuntimeError("a planted selector fault")

        monkeypatch.setattr(selector, "select", broken)
    elif case == "selection-empty":
        def empty(**kwargs: Any) -> Any:
            return selector.SelectionResult(
                verdict="selected", reasons=(), details=(), nodes=(), full_nodes=tuple(kwargs["full_nodes"])
            )

        monkeypatch.setattr(selector, "select", empty)
    elif case == "selection-too-wide":
        monkeypatch.setattr(gate, "_SELECTED_FILE_SHARE_PERCENT", 10)
    return planted


@pytest.mark.parametrize("case", sorted(FALLBACKS))
def test_each_fall_back_runs_the_full_suite_and_writes_a_counted_schema_1_receipt(
    case: str,
    gate: ModuleType,
    selector: ModuleType,
    flake: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reason, census = FALLBACKS[case]
    planted = _arrange(case, tmp_path, gate, selector, testmap_store, monkeypatch)
    run = _run(gate, planted, monkeypatch, f"s3b-{case}")
    assert run.code == 0, run.manifest["error"]
    assert "selection" not in run.manifest, "a fall-back never carries the key the flake record excludes on"
    fallback = run.manifest["selection_fallback"]
    assert reason in fallback["reasons"] and fallback["details"], fallback
    receipt = json.loads(run.receipt.read_text(encoding="utf-8"))
    assert receipt["schema_version"] == 1 and "receipt_kind" not in receipt and "selection" not in receipt
    assert not run.selected_receipt.exists()
    assert run.manifest["command"][4] == "tests/"
    assert not any(token.startswith("@") for token in run.manifest["command"])
    assert _junit_files(run) == set(TESTS), "the full suite ran"
    assert ("pytest-collect" in _phases(run)) is census
    counted = flake.load_run(run.manifest_path)
    assert counted is not None and counted.green, "a fall-back is a full run: it counts"
    assert "SELECTION (AD-1391 S3b): the full suite (fall-back: " in capsys.readouterr().out


def test_a_red_selected_run_writes_no_receipt_and_never_counts(
    gate: ModuleType,
    selector: ModuleType,
    flake: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_RED)
    run = _run(gate, planted, monkeypatch, "s3b-red")
    assert run.code == 1
    assert run.manifest["selection"]["targets"] == SELECTED
    assert run.manifest["failed_nodeids"] == ["tests/test_alpha.py::test_double"]
    assert not run.receipt.exists() and not run.selected_receipt.exists()
    assert flake.load_run(run.manifest_path) is None, "a red selected run never pairs in the record"


def test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector(
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_COMMENT)

    def refuse() -> ModuleType:
        raise AssertionError("a run without --select loaded the selector")

    monkeypatch.setattr(gate, "_load_selector", refuse)
    run = _run(gate, planted, monkeypatch, "s3b-off", select=False)
    assert run.code == 0, run.manifest["error"]
    assert set(run.manifest) == {field.name for field in dataclasses.fields(gate.GateResult)}
    assert _phases(run) == ["preflight", "pytest-full"]
    assert run.manifest["command"][4] == "tests/"
    assert json.loads(run.receipt.read_text(encoding="utf-8"))["schema_version"] == 1
    assert _junit_files(run) == set(TESTS)
    assert not list(run.gates.glob("*-census*")) and not list(run.gates.glob("*-targets*"))


# ---------------------------------------------------------------------------
# The flake record reads the key's presence
# ---------------------------------------------------------------------------


def _flake_manifest(gates: Path, name: str, **extra: Any) -> Path:
    payload = {
        "label": "s3b", "started_at": "2026-12-03T00:00:00+00:00", "wrapper_exit_code": 0, "preflight_only": False,
        "snapshot_before": {"head": "c" * 40}, "command": ["python", "-n", "2"], "failed_nodeids": [],
        "tested_tree": "a" * 40, **extra,
    }
    gates.mkdir(parents=True, exist_ok=True)
    path = gates / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "value",
    [{}, {"kind": "selected"}, None, 0, "", False, []],
    ids=["empty-object", "object", "null", "zero", "empty-string", "false", "empty-list"],
)
def test_the_flake_record_excludes_a_selected_manifest_whatever_the_key_holds(
    flake: ModuleType, tmp_path: Path, value: Any
) -> None:
    assert flake.load_run(_flake_manifest(tmp_path, "selected", selection=value)) is None


def test_a_fall_back_manifest_counts_toward_the_flake_record(flake: ModuleType, tmp_path: Path) -> None:
    run = flake.load_run(_flake_manifest(tmp_path, "fallback", selection_fallback={"reasons": ["map-missing"]}))
    assert run is not None and run.tested_tree == "a" * 40 and run.green


# ---------------------------------------------------------------------------
# The wrapper's arguments
# ---------------------------------------------------------------------------

REFUSALS: dict[str, tuple[list[str], str]] = {
    "serial": (["--select", "--serial-process-timing"], "--serial-process-timing"),
    "preflight-only": (["--select", "--preflight-only"], "--preflight-only"),
    "map-store-alone": (["--map-store", "store"], "require --select"),
    "base-ref-alone": (["--base-ref", "main"], "require --select"),
    "receipt-name": (["--select", "--receipt", "logs/gates/x.json"], "--receipt named"),
    "selected-receipt-name": (["--select", "--receipt", "logs/gates/x.selected.receipt.json"], "--receipt named"),
    "selected-receipt-exists": (["--select", "--receipt", "logs/gates/x.receipt.json"], "Selected receipt already"),
}


@pytest.mark.parametrize("case", sorted(REFUSALS))
def test_the_wrapper_refuses_select_with_an_incompatible_option(case: str, gate: ModuleType, tmp_path: Path) -> None:
    arguments, message = REFUSALS[case]
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "empty")
    gates = repo / "logs" / "gates"
    planted = ["x.selected.receipt.json"] if case == "selected-receipt-exists" else []
    for name in planted:
        gates.mkdir(parents=True, exist_ok=True)
        (gates / name).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as refused:
        gate.main(["--repo-root", str(repo), *arguments])
    assert message in str(refused.value)
    left = sorted(path.name for path in gates.glob("*")) if gates.is_dir() else []
    assert left == planted, "a refusal writes no artefact"


# ---------------------------------------------------------------------------
# The census: the plugin's writer and the wrapper's reader
# ---------------------------------------------------------------------------

# case: (collect-only, the census path set, a worker, written)
CENSUS_CASES: dict[str, tuple[bool, bool, bool, bool]] = {
    "controller": (True, True, False, True),
    "worker": (True, True, True, False),
    "not-collect-only": (False, True, False, False),
    "no-path": (True, False, False, False),
}


@pytest.mark.parametrize("case", sorted(CENSUS_CASES))
def test_the_census_is_written_only_by_a_collect_only_controller_asked_for_it(
    case: str, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect_only, asked, worker, written = CENSUS_CASES[case]
    target = tmp_path / "census.collection.json"
    monkeypatch.delenv("PROBOS_GATE_COLLECTION_DIR", raising=False)
    if asked:
        monkeypatch.setenv(plugin._CENSUS_ENV, str(target))
    else:
        monkeypatch.delenv(plugin._CENSUS_ENV, raising=False)
    nodes = ("tests/test_a.py::test_a", "tests/test_b.py::test_b")
    monkeypatch.setattr(plugin, "_COLLECTION_NODES", nodes)
    monkeypatch.setattr(plugin, "_COLLECTION_FILES", ("tests/test_a.py", "tests/test_b.py"))
    config = SimpleNamespace(getoption=lambda name: collect_only if name == "collectonly" else None)
    if worker:
        config.workerinput = {"workerid": "gw0"}
    plugin.pytest_sessionfinish(SimpleNamespace(config=config), 0)
    if not written:
        assert not target.exists()
        return
    assert json.loads(target.read_text(encoding="utf-8")) == {
        "schema_version": 1,
        "exitstatus": 0,
        "collected_nodeids": list(nodes),
        "collected_files": ["tests/test_a.py", "tests/test_b.py"],
    }


def test_a_census_fault_leaves_no_file(plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "missing-directory" / "census.collection.json"
    monkeypatch.setenv(plugin._CENSUS_ENV, str(target))
    monkeypatch.delenv("PROBOS_GATE_COLLECTION_DIR", raising=False)
    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace(getoption=lambda name: True)), 0)
    assert not target.parent.exists()


VALID_CENSUS: dict[str, Any] = {
    "schema_version": 1,
    "exitstatus": 0,
    "collected_nodeids": ["tests/test_a.py::test_a", "tests/test_b.py::test_b"],
    "collected_files": ["tests/test_b.py", "tests\\test_a.py"],
}
CENSUS_FAULTS: dict[str, Any] = {
    "missing": None,
    "not-json": "{",
    "not-an-object": [],
    "schema-2": {**VALID_CENSUS, "schema_version": 2},
    "schema-true": {**VALID_CENSUS, "schema_version": True},
    "exit-2": {**VALID_CENSUS, "exitstatus": 2},
    "unsorted": {**VALID_CENSUS, "collected_nodeids": ["tests/test_b.py::test_b", "tests/test_a.py::test_a"]},
    "duplicate": {**VALID_CENSUS, "collected_nodeids": ["tests/test_a.py::test_a", "tests/test_a.py::test_a"]},
    "no-nodes": {**VALID_CENSUS, "collected_nodeids": []},
    "non-string-node": {**VALID_CENSUS, "collected_nodeids": [1]},
    "no-files": {**VALID_CENSUS, "collected_files": []},
}


@pytest.mark.parametrize("case", ["valid", *sorted(CENSUS_FAULTS)])
def test_read_census_accepts_only_a_clean_schema_1_census(case: str, gate: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "census.collection.json"
    body = VALID_CENSUS if case == "valid" else CENSUS_FAULTS[case]
    if body is not None:
        path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    nodes, files, problem = gate._read_census(path)
    if case == "valid":
        assert (nodes, files, problem) == (
            ("tests/test_a.py::test_a", "tests/test_b.py::test_b"), ("tests/test_a.py", "tests/test_b.py"), ""
        )
    else:
        assert (nodes, files) == ((), ()) and problem


# ---------------------------------------------------------------------------
# Small rules, pinned
# ---------------------------------------------------------------------------


def test_the_selection_share_rule_counts_files_without_rounding(gate: ModuleType) -> None:
    assert gate._SELECTED_FILE_SHARE_PERCENT == 60
    cases = [(0, 8), (3, 5), (60, 100), (61, 100), (1, 1)]
    assert [gate._too_wide(selected, collected) for selected, collected in cases] == [False, False, False, True, True]


def test_the_s3b_names_agree_with_the_selector_and_the_plugin(
    gate: ModuleType, selector: ModuleType, plugin: ModuleType
) -> None:
    assert set(gate._GATE_FALLBACK_REASONS).isdisjoint(selector.FAIL_BROAD_RULES)
    assert gate._DEFAULT_BASE_REF == selector.DEFAULT_BASE_REF
    assert gate._CENSUS_ENV == plugin._CENSUS_ENV
    assert gate._CENSUS_ENV in gate._PYTEST_CONTROL_ENV, "an inherited census path is removed from every child"
    args = gate._parse_args([])
    assert (args.select, args.map_store, args.base_ref) == (False, None, None)


def test_the_census_command_collects_only_with_the_runs_settings(gate: ModuleType, tmp_path: Path) -> None:
    census = gate._build_census_command(repo_root=tmp_path)
    full = gate._build_full_command(repo_root=tmp_path, junit_path=tmp_path / "x.xml", workers=12, distribution="loadfile")
    assert census[:4] == full[:4], "the same interpreter and bootstrap"
    assert census[4:9] == ["tests/", "-qq", "--collect-only", "-p", "scripts._gate_pytest_plugin"]
    assert census[9:] == [token for override in gate._PYTEST_CONFIG_OVERRIDES for token in ("-o", override)]
    assert "-n" not in census and not any(token.startswith("--junitxml") for token in census)


def test_the_run_targets_are_tests_or_one_argument_file(gate: ModuleType, tmp_path: Path) -> None:
    targets = tmp_path / "x-targets.txt"
    default = inspect.signature(gate._build_full_command).parameters["targets"].default
    fallback = gate.SelectionPlan(selected=False, targets=("tests/",), reasons=("map-missing",), record={"a": 1})
    selected = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={"b": 2})
    assert gate._run_targets(None, targets) == default == ("tests/",)
    assert gate._run_targets(fallback, targets) == default
    assert gate._run_targets(selected, targets) == (f"@{targets.resolve()}",)
    assert fallback.manifest_keys() == {"selection_fallback": {"a": 1}}
    assert selected.manifest_keys() == {"selection": {"b": 2}}


def test_the_manifest_extra_never_replaces_a_gate_result_field(gate: ModuleType, tmp_path: Path) -> None:
    result = gate.GateResult(**{field.name: None for field in dataclasses.fields(gate.GateResult)})
    path = tmp_path / "manifest.json"
    with pytest.raises(ValueError, match="replace GateResult fields"):
        gate._write_manifest(path, result, {"label": "planted"})
    assert not path.exists()
    gate._write_manifest(path, result, {"selection": {"kind": "selected"}})
    assert json.loads(path.read_text(encoding="utf-8"))["selection"] == {"kind": "selected"}
```

## 6. Tests (named) and the focused commands

**New, `tests/test_ad1391_selected_gate.py`** (17 functions, 51 collected; 12 real runs: the module fixture's one, nine fall-backs, the red run, the run without `--select`):

| Id | Test | Collected | Proves |
|---|---|---|---|
| T1 | `test_a_one_module_change_selects_its_map_tests_and_the_smoke_set` | 1 | the planted one-module change selects its map test and the smoke set, runs only them through one `@` file, census first |
| T2 | `test_a_selected_run_writes_a_selected_receipt_and_marks_its_evidence` | 1 | the selected receipt's name, kind, missing schema, its `selection`; no full receipt; the artefact's mark |
| T3 | `test_every_full_reader_refuses_the_selected_runs_evidence` | 1 | the flake loader, its manifest list, `load_collection`, `gen_file_durations`, `receipt_problems`, `publish`, on the real run's files |
| T4 | `test_each_fall_back_runs_the_full_suite_and_writes_a_counted_schema_1_receipt` | 9 | each fall-back reason (missing map, stale vouch, `map-stale`, `blast-radius`, the census missing or exiting non-zero, a selector fault, an empty and a too-wide selection): the full suite, a schema-1 receipt, no `selection`, counted by the loader |
| T5 | `test_a_red_selected_run_writes_no_receipt_and_never_counts` | 1 | a failing selected run: exit 1, its failure recorded, no receipt, excluded |
| T6 | `test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector` | 1 | property (0) on a real run |
| T7 | `test_the_flake_record_excludes_a_selected_manifest_whatever_the_key_holds` | 7 | the presence rule: `{}`, an object, `null`, `0`, `""`, `false`, `[]` |
| T8 | `test_a_fall_back_manifest_counts_toward_the_flake_record` | 1 | `selection_fallback` is not read |
| T9 | `test_the_wrapper_refuses_select_with_an_incompatible_option` | 7 | D7, D8 and the receipt-name rules; nothing written |
| T10 | `test_the_census_is_written_only_by_a_collect_only_controller_asked_for_it` | 4 | the plugin's three conditions |
| T11 | `test_a_census_fault_leaves_no_file` | 1 | a fault leaves no file, raises nothing |
| T12 | `test_read_census_accepts_only_a_clean_schema_1_census` | 12 | the reader's rules, each refused alone |
| T13 | `test_the_selection_share_rule_counts_files_without_rounding` | 1 | 60%, inclusive, on the counts |
| T14 | `test_the_s3b_names_agree_with_the_selector_and_the_plugin` | 1 | reasons disjoint, base ref, census variable shared and sanitised, defaults off |
| T15 | `test_the_census_command_collects_only_with_the_runs_settings` | 1 | the census command |
| T16 | `test_the_run_targets_are_tests_or_one_argument_file` | 1 | targets and the manifest key per plan |
| T17 | `test_the_manifest_extra_never_replaces_a_gate_result_field` | 1 | D3's refusal |

**Edited, `tests/test_run_test_gate.py`:** `test_wave_orchestrator_verify_refuses_a_receipt_with_a_lost_worker_or_no_temp_volume[selected]` (P-29 to P-31; skipped without `pwsh`, which this host has).

**Edited, `tests/test_ad1270f_impact_selector.py` (Amendment 1):** `test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan` replaces `test_the_selector_is_absent_from_the_gate_wrapper` (P-31b; 1 collected for 1, net 0). Group B runs it.

**Focused commands** (the Builder runs them; `-n 0`):

- **Group A** (the changed scripts and their direct consumers):
  `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_selected_gate.py tests/test_run_test_gate.py tests/test_ad1391_serial_pass.py tests/test_bf1006_gate_worker_exit_log.py tests/test_bf1030_flake_record.py tests/test_ad1270f_gen_file_durations.py tests/test_ad1270f_duration_scheduler.py tests/test_ad1299_s1a_repair_candidate.py tests/test_gate_timing.py tests/test_ci_shards.py tests/test_ad1256_store_registry.py::test_preflight_wires_the_store_registry_phase tests/test_ad1270b_architecture_fitness.py::test_update_baseline_is_unreachable_from_preflight tests/test_ad1270e1_config_facade.py::test_blast_radius_patterns_parses_the_literal_tuple tests/test_ad1270e1_config_facade.py::test_config_facade_runs_between_the_other_two_config_phases -q -n 0`
  (M1 runs it without the new file, which does not exist yet. The four node ids, added by Amendment 1, are the other tests that read the source text of `run_test_gate.py` or `select_tests.py`: section 15's sibling census. `tests/test_gate_timing.py:482-508` and `tests/test_ad1270f_gen_file_durations.py:765-776` read the plugin's and the generator's source and are already in the group; `tests/test_ad1391_nightly_status.py:289-292` and `tests/test_ad1270f_impact_selector.py:3556-3570` are in group B.)
- **Group B** (the selector, the store and the nightly that read the changed functions):
  `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py tests/test_ad1391_map_capture.py tests/test_ad1391_gate_balance_serial.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_status.py tests/test_ad1391_nightly_launcher.py tests/test_ad1391_selection_probe.py -q -n 0`
  (It runs `tests/test_ad1270f_impact_selector.py` whole, so P-31b's test and the two other source scans of that file, `:3556-3570` and `:3740-3747`, run here. Amendment 1 leaves group C unchanged: P-31b adds no tracker hunk.)
- **Group C** (after P-32 and P-33, the files that read `PROGRESS.md` or `DECISIONS.md`):
  `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py tests/test_codebase_index.py tests/test_bf1008_c2_ci_workflows.py tests/test_architect_agent.py tests/test_ad1346_identity_service_boot.py tests/test_ad1270f_codebase_index_memo.py tests/test_ad1250_detail_first_render_policy.py -q -n 0`

## 7. Mutation rows (the campaign of record, M3)

One campaign on M2's files. Record the base tree (`git rev-parse <M2>^{tree}`) and the sha256 of `scripts/run_test_gate.py`, `scripts/_gate_pytest_plugin.py`, `scripts/gate_flake_record.py`, `scripts/select_tests.py`, `scripts/gen_file_durations.py`, `scripts/wave-orchestrator.ps1`, `tests/test_ad1391_selected_gate.py`, `tests/test_run_test_gate.py` and `tests/test_ad1270f_impact_selector.py`; a later candidate whose files match does not repeat the campaign, and a repair reruns only the rows whose file it changes. Each row: apply the one mutant, run its killer(s) with `-q -n 0 -k`, require at least one failure, restore the file and confirm its sha256. A killed-by cell names at least one measured killer; record every test that failed.

| Row | File, function | Mutant | Killed by (at least) |
|---|---|---|---|
| S3b-M0 | none | none | all pass |
| S3b-M1 | `run_test_gate._write_manifest` | delete `payload.update(extra or {})` | T1 |
| S3b-M2 | `run_test_gate._write_manifest` | `if clash:` becomes `if False:` | T17 |
| S3b-M3 | `run_test_gate._write_success_receipt` | delete `del payload["schema_version"]` | T2 |
| S3b-M4 | `run_test_gate._write_success_receipt` | delete `payload["receipt_kind"] = _SELECTED_RECEIPT_KIND` | T2 |
| S3b-M5 | `run_test_gate.main` | `written_path = (receipt_path if selected_record is None else ...)` becomes `written_path = receipt_path` | T2 |
| S3b-M6 | `run_test_gate._plan_selection` | `if result.verdict != "selected":` becomes `if False:` | T4 `blast-radius`, `map-stale` |
| S3b-M7 | `run_test_gate._too_wide` | `>` becomes `>=` | T13 |
| S3b-M8 | `run_test_gate` constants | `_SELECTED_FILE_SHARE_PERCENT = 60` becomes `100` | T13 |
| S3b-M9 | `run_test_gate._plan_selection` | `if not targets:` becomes `if False:` | T4 `selection-empty` |
| S3b-M10 | `run_test_gate._fallback` | `targets=("tests/",)` becomes `targets=()` | T4 (`command[4]` is no longer `tests/`) |
| S3b-M11 | `run_test_gate._plan_selection` | `if test_map is None:` becomes `if False:` | T4 `map-missing`, `vouch-too-old` |
| S3b-M12 | `run_test_gate._plan_selection` | the second `except Exception as exc:` becomes `except KeyError as exc:` | T4 `selector-error` |
| S3b-M13 | `run_test_gate._plan_selection` | `if exit_code != 0:` becomes `if False:` | T4 `collection-exit` |
| S3b-M14 | `run_test_gate._read_census` | `or status != 0` deleted | T12 `exit-2` |
| S3b-M15 | `run_test_gate._read_census` | `or nodes != sorted(set(nodes))` deleted | T12 `unsorted`, `duplicate` |
| S3b-M16 | `run_test_gate._required_test_files` | `return census & set(plan.targets)` becomes `return census` | T1 |
| S3b-M17 | `run_test_gate._collection_selection` | its first line becomes `return None` | T2, T3 |
| S3b-M18 | `run_test_gate._validate_collection_manifests` | delete `artifact[_SELECTION_KEY] = dict(selection)` | T2, T3 |
| S3b-M19 | `gate_flake_record.load_run` | `"selection" in payload` becomes `payload.get("selection")` | T7 `empty-object`, `null`, `zero` |
| S3b-M20 | `select_tests.load_collection` | its new `if` becomes `if False:` | T3 |
| S3b-M21 | `gen_file_durations.collected_node_ids` | `if "selection" in payload:` becomes `if False:` | T3 |
| S3b-M22 | `wave-orchestrator.ps1` | `if ($receipt.ContainsKey('receipt_kind'))` becomes `if ($false)` | `test_wave_orchestrator_verify_refuses_...[selected]` |
| S3b-M23 | `_gate_pytest_plugin.pytest_sessionfinish` | `not isinstance(worker_input, dict) and ` deleted | T10 `worker` |
| S3b-M24 | `_gate_pytest_plugin.pytest_sessionfinish` | ` and session.config.getoption("collectonly")` deleted | T10 `not-collect-only` |
| S3b-M25 | `run_test_gate.main` | the `--serial-process-timing` refusal's `if` becomes `if False:` | T9 `serial` |
| S3b-M26 | `run_test_gate.main` | `if not args.select and (...)` becomes `if False:` | T9 `map-store-alone`, `base-ref-alone` |
| S3b-M27 | `run_test_gate._run_targets` | its last line becomes `return ("tests/",)` | T1, T16 |
| S3b-M28 | `run_test_gate` constants | delete `"PROBOS_GATE_CENSUS_PATH",` from `_PYTEST_CONTROL_ENV` | T14 |
| S3b-M29 | `run_test_gate._selected_receipt_path` | `_SELECTED_RECEIPT_SUFFIX` becomes `_RECEIPT_SUFFIX` | T2 |
| S3b-M30 | `run_test_gate.main` | `if _selected_receipt_path(receipt_path).exists():` becomes `if False:` | T9 `selected-receipt-exists` |
| S3b-M31 | `run_test_gate.SelectionPlan.manifest_keys` | the two keys swapped | T4, T16 |
| S3b-M32 | `run_test_gate._census_subprocess_env` | delete `env[_CENSUS_ENV] = ...` | T1 |
| S3b-M33 | `run_test_gate._build_census_command` | delete `"--collect-only",` | T15, T1 |
| S3b-M34 | `run_test_gate.main` | `if args.select:` (before the plan) becomes `if False:` | T1 |
| S3b-M35 | `run_test_gate.main` | `selection=selected_record` becomes `selection=selection_plan.record if selection_plan else None` | T4 (a fall-back's receipt gains `receipt_kind`) |
| S3b-M36 | `run_test_gate.main` | the `--select` receipt-name `if` becomes `if False:` | T9 `receipt-name`, `selected-receipt-name` |
| S3b-M37 (Amendment 1) | `run_test_gate.main` | P-20's `if args.select:` (the one before `_plan_selection`) becomes `if args.select or not args.select:` | `test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan` (P-31b), T6 |
| S3b-M38 (Amendment 1) | `run_test_gate._preflight_specs` | insert `PhaseSpec("selector", [python, "-P", "scripts/select_tests.py", "--help"]),` before `PhaseSpec("compile", ...)` | `test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan` (P-31b), `tests/test_run_test_gate.py::test_preflight_contains_import_origin_generated_and_compile_checks` |
| S3b-M39 (Amendment 2) | `_gate_pytest_plugin.pytest_sessionfinish` | `os.environ.get(_CENSUS_ENV) and ` deleted | `tests/test_bf1030_flake_record.py`: the seven tests that call the hook with `SimpleNamespace(config=SimpleNamespace())`, each failing with `AttributeError` (measured at M1, 2026-12-03): `test_the_controller_writes_each_failed_node_once_with_its_crash_text`, `test_a_controller_with_no_failure_writes_an_empty_file`, `test_the_controller_writes_the_nodes_it_saw_pass`, `test_a_fault_while_recording_outcomes_withholds_the_passed_file`, `test_a_failure_whose_text_cannot_be_rendered_keeps_its_node_and_phase`, `test_a_report_whose_outcome_cannot_be_read_withholds_the_failures_file`, `test_an_unwritable_destination_never_fails_the_session` |

S3b-M37 is the mutant of the old test's property that a text scan could not tell from S3b's legitimate use: the plan runs on every gate. S3b-M38 is its preflight half. Both are killed by P-31b's test alone as well as by the second killer named; record every failing test. M34's run also fails P-31b's test (the call is then under `if False:`); record it in M34's cell.

Not rows (argued, not measured): `_load_selector`'s cache branch (a second load returns the same module; nothing observable differs); `_selection_line`'s selected text (console only; T4 pins the fall-back text); the `record` timing values (measurement only). `_pytest_bootstrap`'s extraction is pinned by `tests/test_ad1391_serial_pass.py:850` (the base command's literal) and T15, not by a row.

## 8. Gate, live acceptance and completion

**The batch gate (B4b, after S3b and S5 are reviewed, committed and the base is merged): it is acceptance A1, the forced fall-back.** The orchestrator runs it once, with the worker count of the Gate workers standing order and its recorded reason:

`d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --select --map-store logs/gates/ad-1391-b4b-no-map --label ad-1391-b4b --receipt logs/gates/ad-1391-b4b.receipt.json`

(`logs/gates/ad-1391-b4b-no-map` must not exist; check it first.) With no vouch the plan returns `map-missing` before any census, and the run's command is the one without `--select` (`_run_targets`, T6, T16), so this is a full canonical run and counts toward #1967's watch. **Checks** (the orchestrator, from the files): exit 0; `logs/gates/ad-1391-b4b.receipt.json` has `schema_version` 1 and passes the usual validation; `ad-1391-b4b.selected.receipt.json` does not exist; the manifest has `selection_fallback.reasons == ["map-missing"]` and no `selection`; no phase is named `pytest-collect`; `command[4] == "tests/"` and no token starts with `@`; the console printed `SELECTION (AD-1391 S3b): the full suite (fall-back: map-missing)`. If any check fails, the gate is not evidence: a hard stop to the Architect.

**A0, a map, only if no vouch younger than 28 h exists when S3b merges** (the orchestrator): one manual run of the nightly's run stage with a scratch `--state-root`, as B2b's live run did (the orchestrator's record of that run; this contract did not read it). It holds the gate lock for a full gate (about 50 minutes at 8 workers) and then the capture (up to 75 minutes), so the other lane cannot gate meanwhile: schedule it under the open lane host-use decision (#1968 comment 7351053762, item 4). The map is published to the real store (`default_map_hook`, `scripts/nightly_gate.py:204-216`), and its vouch names the receipt archived in the scratch state root: keep that root at least 28 hours (removing it makes the vouch unreadable: `map-missing`, a fall-back, never a wrong selection). **It counts toward #1967's watch:** a full canonical wrapper run whose manifest (in the nightly worktree's `logs/gates`) has no `selection`, so `gate_flake_record.load_run` counts it and the watch rule includes nightlies (`docs/development/gate-flake-record.json:16`). **`map=refused`** is likely while the commit charge is above 58% when the gate ends: record the charge and `map.status`; if refused, A2 waits for the first night that records `map=captured` (a scheduled night once the Captain registers the task, or another A0 when the charge reads at or below 58%). A0 is unnecessary once a scheduled night has captured a map.

**A2, the live selected run: before S5's activation, not before S3b's merge** (S3b changes no behaviour by default; S5's activation clause requires A2). The orchestrator, in its own scratch worktree detached at main's tip, with a vouch younger than 28 hours:
1. Pick a small measured module and a one-line change inside a function body; confirm with the read-only selector that it selects: `d:/ProbOS/.venv/Scripts/python.exe scripts/select_tests.py --select --collection <a recent full gate's .collection.json> --json <out>` prints `verdict=selected`. Commit locally; never push.
2. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --select --label ad-1391-s3b-live --receipt logs/gates/ad-1391-s3b-live.receipt.json` (worker count by the standing order).
3. Check: exit 0; `ad-1391-s3b-live.selected.receipt.json` exists and `ad-1391-s3b-live.receipt.json` does not; the manifest's `selection.targets` holds the dry run's files and the smoke set; phases include `pytest-collect`. Report `map_seconds`, `collect_seconds`, `select_seconds`, the `pytest-full` phase seconds and the total; `gate_flake_record.py --check --gates-dir <scratch>/logs/gates` reports it skipped.
4. The index cost (D9): time the read-only selector (`Measure-Command`) on the same branch with one more line changed in a tracked `.md` file, and report it beside `select_seconds`.
5. Remove the scratch worktree. A2 does not count toward #1967's watch.

**Who does what.** Builder: M1 to M3 only; no gate, no live run. Orchestrator: review rounds, the B4b gate (A1), A0 if needed, A2 before activation, the tracker ticks on #1968. Captain: no new decision. Open actions that help: registering the nightly task (makes A0 unnecessary and gives A2 its map) and, optionally, the page-file change (fewer `map=refused` nights).

**Open questions the orchestrator answers (none blocks the build).**
- **Q1.** B2b's exact command for a manual run stage into a scratch state root (for A0).
- **Q2 (answered by the orchestrator, 2026-12-03; Amendment 1).** The validators are session scripts outside the repository with no selected mode; `check_bf1006_receipt.py` reads `receipt["schema_version"]` and raises `KeyError` on a selected receipt, so it refuses by crashing, not by name. The orchestrator makes each refuse a selected receipt by name and checks them on T2's planted selected receipt (recorded in the B4b pull request) and on A2's real one (recorded on #1968, the comment S5's status line cites as `validators:`). No repository text names a flag of those scripts. Until then a selected receipt advances nothing, because no standing order passes `--select`.
- **Q3.** Whether the nightly worktree exists (`docs/development/nightly-gate.md` step 1); A0 needs it.

**Completion:** M1 to M3 committed; the focused groups green; the campaign of record complete (all 39 rows killed); review passed; the B4b gate green with A1's checks; #1968 ticked (row 2's S3b, the reserved key, S3b-R1); A2 recorded before S5's activation.

## 9. Tracking

**P-32** (`PROGRESS.md`, after the P2a entry, `:66` at `54505c33`; `:58` at `f87a132b`)

SEARCH:
```
A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
```
REPLACE:
```
A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
- **S3b, the selected gate behind `--select` (off by default; it takes effect only through S5).** `scripts/run_test_gate.py --select` reads the vouched test map (`--map-store`, default `%LOCALAPPDATA%\ProbOS-gate\maps`), takes a `--collect-only` census of the tested tree in the gate's isolated worktree, and asks `scripts/select_tests.py` which test files the change needs, measured from `git merge-base HEAD origin/main` (`--base-ref` overrides; the gate does not fetch). A selected run runs only those whole files, read by pytest from one argument file, proves every collected node ran once, and writes `<name>.selected.receipt.json` (`receipt_kind: "selected"`, no `schema_version`); its manifest and collection artefact carry `selection`. Anything else falls back to the full suite with today's schema-1 receipt and a `selection_fallback` block: no usable map (checked before the census), a selector rule, a failed census, a selector fault, an empty selection, or more than 60% of the test files. Readers refuse selected evidence: `wave-orchestrator.ps1` by name, every schema-1 receipt reader by the missing `schema_version`, the flake record by the presence of `selection` whatever it holds, `select_tests.load_collection` and `gen_file_durations.py` by the artefact's `selection`. `--select` refuses `--serial-process-timing` (S3b-R1) and `--preflight-only`. Without `--select` the gate's command, proof, manifest and receipt are unchanged. Contract `prompts/ad-1391-s3b-selected-gate.md`.
```

**P-33** (`DECISIONS.md`, the AD-1391 section's last bullet, `:160` at `54505c33`; `:148` at `f87a132b`)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S3b: a selected run is never full-suite evidence; a fall-back always is.* A selected run's receipt is `<name>.selected.receipt.json` with `receipt_kind: "selected"` and no `schema_version`, so every reader of schema-1 receipts refuses it, and `wave-orchestrator.ps1` refuses it by name first; its manifest and collection artefact carry `selection`. A fall-back runs the full suite under today's command and proof and writes today's schema-1 receipt; its manifest carries `selection_fallback` and never `selection`, so #1967's watch and the flake record count it.
- *S3b: the flake record excludes on the key's presence.* `gate_flake_record.load_run` skips a manifest that holds `selection`, whatever it holds (`{}`, `null` and `0` included), and the writer always writes a non-empty block. The selection keys are written beside `GateResult`'s fields, not as fields: a field's `null` default would put the key into every manifest.
- *S3b: the census is the tested tree's.* A `--collect-only` run in the gate's worktree lists the nodes the selector chooses from. The newest artefact in `logs/gates` or the map's own nodes describe another tree, so a test added on the branch would be unknown. Without a usable map the run falls back before the census. Each `--select` manifest records `map_seconds`, `collect_seconds` and `select_seconds`; a cache for the selector's index is built only if week one's median `select_seconds` exceeds 60 s or 10% of the median selected gate.
- *S3b: whole files through one argument file.* The selected run collects only its target files, so no worker collects the whole suite; pytest reads them from one `@` file (pytest 8.2 and later), so a long selection never meets Windows' 32,767-character command line.
- *S3b: a selected run has no serial pass.* `--select` refuses `--serial-process-timing`, so a marked-only selection, whose parallel run would end with pytest's exit 5 (S3b-R1), cannot arise; marked tests among the targets run in the parallel run, as in every per-change gate since S3a's decision A, and the nightly runs them serially.
- *S3b: the gate does not fetch.* The change starts at `git merge-base HEAD origin/main` (`--base-ref` overrides). A stale `origin/main` gives an older merge base and a larger change set, which only selects more or falls back.
- *S3b: a selection of more than 60% of the test files runs full* (design decision 1), on the counts: `100 * selected > 60 * collected`.
- *Opt-in until S5.* The gate reads the selector only under `--select`, which no script, workflow or standing order passes. S5's activation clause sets when one does: after #1967's watch ends, under the Captain's approval of the AD-1270f promotion (2026-12-02, #1968 comment 7354070651), with the week-one stop rules and the nightly merge freeze as its compensating controls.
```

Then regenerate the ledger pair (section 3, step 3). `docs/development/roadmap.md`: none (no BF). **#1968**, when B4b merges (the orchestrator): tick row 2's S3b, "The reserved `selection` key" and S3b-R1, each with this contract's section; record A1's checks; leave A2 as a pre-activation item for S5.

## 10. Diff Reviewer: properties to verify

The consumers that must accept this change: the orchestrator's broad-gate procedure and receipt validators (they read the receipt and the manifest), `scripts/wave-orchestrator.ps1`, `scripts/gate_flake_record.py` and #1967's hand count (they read manifests), the nightly run stage (`nightly_gate._finish` reads its run's manifest; `wrapper_command` builds its command), `select_tests.py`'s CLI and `gen_file_durations.py` (they read collection artefacts), the tests that read the edited scripts' source text (section 15's sibling census; P-31b replaces the one that breaks), and S5, which will cite the names in section 17.

- **(0) Default off.** Without `--select`, the run's command, phases, proof, manifest key set and receipt bytes' keys are the base's: `_run_targets(None, ...)` is `("tests/",)`, `_required_test_files(..., None)` is `_tracked_test_census`, `_write_manifest(..., None)` writes `asdict(result)` alone, `_write_success_receipt(..., selection=None)` writes today's payload, and the selector is never loaded (T6). Every gate stays full until S5's activation: no script, workflow or standing order passes `--select` (section 15).
- **(a) A selected run never counts.** Its manifest always carries a non-empty `selection`; `load_run` excludes on presence (T1, T5, T7).
- **(b) A fall-back is full and counts.** No `selection`; targets `tests/`; schema-1 receipt; the census, if it ran, changes nothing the proof reads (T4).
- **(c) Every reader of selected evidence refuses it** (section 2's table; T2, T3, the PowerShell case). A selected run and its fall-back never write both receipts.
- **(d) The exactly-once proof holds over the targets** (T1): required files are the tracked test files among the targets.
- **(e) Fault direction (D11).** A fault in the selector, the map or the census is a fall-back; the phase machinery's own fault fails closed (exit 5, no receipt); a `KeyboardInterrupt` propagates.
- **(f) No artefact of S3b is read as a manifest.** The census ends in `.collection.json`; the targets file in `.txt` (D10).
- **(g) S3b-R1 is unreachable** (D7, T9).
- **(h) The census is the tested tree's**, taken in the materialized root with the run's bootstrap and settings (T15), and the run collects only its targets (T1).
- **(i) No new dependency; no test touches `%LOCALAPPDATA%\ProbOS-gate`; no live data is read.**
- **(j) The replaced absence test keeps its property** (Amendment 1): P-31b's test fails if the wrapper imports the selector, names it in a string outside `_load_selector` and `_parse_args`, calls `_load_selector` outside `_plan_selection`, or calls `_plan_selection` other than once inside `if args.select:` (rows S3b-M37, S3b-M38); its docstring keeps the old first line and says what changed.

## 11. What this does NOT change

The selector's rules, `SELECTOR_VERSION`, `MAP_VERSION`, `FAIL_BROAD_RULES`, `SMOKE_TEST_FILES`, the import graph; the capture, `testmap_store.py` and the 28-hour freshness; `nightly_gate.py`, `nightly_status.py`, `nightly_bisect.py`, the nightly page and the launcher; the serial pass and its proof; the standing orders and `docs/development/engineering-principles.md` (S5's); the CI workflows (no slice of B4b edits them); S2c, S1c2, P2b; the receipt's schema-1 keys; any caller's command.

## 12. Acceptance criteria

1. P-1 to P-33 with P-28b (34 blocks) and P-31b: 35 blocks applied, each SEARCH exactly once at its turn; T-1 written.
2. `tests/test_ad1391_selected_gate.py`: 17 functions, 51 collected, all pass; `tests/test_run_test_gate.py` gains one collected case; `tests/test_ad1270f_impact_selector.py` keeps its count (P-31b's test passes, the old name is gone); groups A, B and C green.
3. The campaign of record: S3b-M0 to S3b-M39, every mutant killed, with the pins of section 7.
4. `gen_ad_ledger.py --check` exits 0.
5. Review passed; the B4b gate green with A1's checks (section 8).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. License posture

No new dependency and no new third-party code. The `@` argument file is pytest's own feature (MIT; pytest 9.0.3 is the locked version in the venv), and the wrapper's in-process selector already imports PyYAML, an existing dependency. `THIRD_PARTY_LICENSES.md` is unchanged.

## 14. Verified Against Codebase (2026-12-03, at `f87a132b`)

```
grep -n "_PYTEST_CONTROL_ENV = frozenset" scripts/run_test_gate.py
  70: _PYTEST_CONTROL_ENV = frozenset(   (72-73: PROBOS_GATE_COLLECTION_DIR, PROBOS_GATE_WORKER_EXIT_LOG)
grep -n "_SERIAL_INCOMPLETE\|_PYTEST_PHASES" scripts/run_test_gate.py
  122: _PYTEST_PHASES = ("pytest-full", _SERIAL_PHASE)    131: _SERIAL_INCOMPLETE = "the serial pass did not complete"
grep -n "class SerialEvidence\|class GateResult" scripts/run_test_gate.py
  185: class SerialEvidence:    194: class GateResult:   (220-236: eight trailing optional fields)
read scripts/run_test_gate.py:500-512   _artifact_paths mkdirs logs/gates; stem "<timestamp>.<us>Z-<label>-<head>-p<pid>-<nonce>"
read scripts/run_test_gate.py:532-540, :739-743   _committed_tree_error; git diff --quiet (unstaged)
read scripts/run_test_gate.py:861-886   _subprocess_env; _pytest_subprocess_env (PYTHONPATH site-packages, root, src)
read scripts/run_test_gate.py:1207-1261   _build_full_command(..., marker_expression=None, targets=("tests/",)); bootstrap 1223-1241
read scripts/run_test_gate.py:1264-1290   _tracked_test_census (ls-files tests, test_*.py with a test_ function)
read scripts/run_test_gate.py:1442-1660   _validate_collection_manifests: required files 1558-1566; partition 1615-1621; artefact 1635-1643
read scripts/run_test_gate.py:1672-1780   _parse_junit(required_test_files=...) 1773-1779
read scripts/run_test_gate.py:1783-1787   _write_manifest = json.dumps(asdict(result))
read scripts/run_test_gate.py:991-994, :2133-2152   _exception_text; _safe_exception_text
read scripts/run_test_gate.py:2112-2130   _load_gate_timing (by path, cached in sys.modules)
read scripts/run_test_gate.py:2248-2316   _write_success_receipt: "schema_version": 1 at 2273
read scripts/run_test_gate.py:2319-2364   _execute_phase
read scripts/run_test_gate.py:2394-2412   _parse_args (--serial-process-timing last)
read scripts/run_test_gate.py:2415-2851   main: receipt checks 2438-2448; state 2453-2474; plan point 2540-2552; junit 2624-2632; proof 2656-2671; manifest and receipt 2808-2833
read scripts/_gate_pytest_plugin.py:150-171   modifyitems hookwrapper sets _COLLECTION_NODES (sorted), _COLLECTION_FILES
read scripts/_gate_pytest_plugin.py:283-300, :314-323   _write_beside; pytest_sessionfinish (controller writes failures/passed only)
read scripts/gate_flake_record.py:48, :263-308   _NOT_MANIFESTS; load_run (272: payload.get("selection")); manifest_paths
read scripts/select_tests.py:362, :384-387   DEFAULT_BASE_REF = "origin/main"; SMOKE_TEST_FILES = (tests/test_config.py, tests/test_events.py)
read scripts/select_tests.py:260-309, :313-328   BLAST_RADIUS_PATTERNS (pyproject.toml first); SELECTOR_SELF_PATTERNS
read scripts/select_tests.py:1572-1603, :1615-1688   TestMap; parse_map
read scripts/select_tests.py:1764-1813   SelectionResult(verdict, reasons, details, nodes, full_nodes, changed, base_commit, diff_base); load_collection
read scripts/select_tests.py:1879-2218   select(*, repo_root, test_map, map_errors, full_nodes, seams_dir, base=None, base_ref=...): map None 1898-1908; fail-broad nodes=full 2145-2155; selected 2209-2218
read scripts/select_tests.py:2815-2849   contexts are dotted test names (context_for_node)
read scripts/select_tests.py:3186-3228, :3312-3348   default_map_store; receipt_bytes_problems (schema check 3213); load_vouched_map
read scripts/select_tests.py:4210-4273   the CLI's collection and map inputs
read scripts/testmap_store.py:65, :146-193   selector loaded by path; publish (receipt check 170)
read scripts/gen_file_durations.py:104-120   collected_node_ids
read scripts/wave-orchestrator.ps1:176-193   Read-GateSuccessReceipt; ConvertFrom-Json -AsHashtable; schema check 191
read scripts/nightly_gate.py:204-216, :333-354, :663-792   default_map_hook; wrapper_command; _run_gate/_finish
read tests/test_ad1391_nightly_gate.py:291-314   wrapper_command pinned as an exact list; _parse_args of it
read tests/test_ad1391_map_capture.py:1305-1311, :1337-1341   _selected_receipt; "not a schema-1"
read tests/test_bf1030_flake_record.py:40-62, :154-164   _manifest; the selected case (selection={"nodes": 3})
read tests/test_run_test_gate.py:115-205, :2323-2413, :3636-3656   gate stub; _BF1006_REFUSALS; the PowerShell test; GateResult pin
read tests/test_ad1391_serial_pass.py:118-171, :850   planted repo and real-run helper; the base command's literal pin
read docs/development/gate-flake-record.json:12-17   watch rule: "nightlies included, selected-subset runs excluded"
read PROGRESS.md:58; DECISIONS.md:148   the anchors of P-32 and P-33 (each matches once: Grep count 1)
venv: xdist/plugin.py:268-270 (collectonly: return); xdist/workermanage.py:333 (invocation_params.args); xdist/remote.py:420 (_prepareconfig(args)); _pytest/config/argparsing.py:463 (fromfile_prefix_chars="@"); pytest-9.0.3.dist-info
```

Amendment 1, re-verified at `54505c33` (2026-12-03):

```
read tests/test_ad1270f_impact_selector.py:3734-3737   the old test: "select_tests" not in run_test_gate.py's text (P-31b's SEARCH)
grep -n "^import \|^from " tests/test_ad1270f_impact_selector.py   16-25: no ast, no collections.abc (P-31b imports both locally)
grep -n "REPO_ROOT" tests/test_ad1270f_impact_selector.py   29: SCRIPT = REPO_ROOT / "scripts" / "select_tests.py" (REPO_ROOT defined above)
Grep '\r$' (count) tests/test_ad1270f_impact_selector.py   3,950 = wc -l 3,950 (CRLF)
read scripts/run_test_gate.py:1138-1204   _preflight_specs: nine PhaseSpec names, then phantom-api only with staged prompts (S3b-M38's anchor)
read tests/test_run_test_gate.py:277-295   the exact preflight name list
Grep 'select_tests|_load_selector\(|_plan_selection\(' this contract's code blocks   P-15's --select help; _load_selector's two strings; _plan_selection's one _load_selector() call; P-20's one _plan_selection( call; the rest are comments, docstrings or the test file
grep -n "A scratch-repository test finds a planted failing merge" PROGRESS.md   66 (one line)
grep -n "^- \*Shadow-only\.\*" DECISIONS.md   160 (one line)
Grep '\r$' (count) PROGRESS.md, DECISIONS.md   2,030; 14,111
```

## 15. Absence Verified (2026-12-03)

```
CLAIM: in scripts/, only gate_flake_record.py reads a manifest's selection key; nothing writes it or names receipt_kind
RUN:   Grep '"selection"|'selection'|selection_fallback|receipt_kind|selected\.receipt' scripts/
FOUND: scripts/gate_flake_record.py:272
HOLDS: yes

CLAIM: no document, workflow or config names selection_fallback, receipt_kind or a selected receipt
RUN:   Grep 'selection_fallback|receipt_kind|selected\.receipt|selected receipt' {docs,.github,config}/**
FOUND: none
HOLDS: yes

CLAIM: the gate tests that name the keys are the two planted cases
RUN:   Grep '"selection"|'selection'|selection_fallback|receipt_kind|selected\.receipt|selection=' tests/test_{bf1030,ad1391,run_test_gate,ad1270f,bf1006,gate}*.py
FOUND: tests/test_ad1391_map_capture.py:1307; tests/test_bf1030_flake_record.py:160
HOLDS: yes (a repository-wide search timed out; its partial result held only unrelated UI and memory-graph "selection" names)

CLAIM: the in-repository readers of a gate receipt are those of section 2's table
RUN:   Grep -c receipt scripts/ (10 files); Grep receipt in each of wave-orchestrator.ps1, nightly_status.py, testmap_store.py, _gate_timing.py, ci_shards.py, gate_flake_record.py, replay_approval_tiers.py; Grep 'receipt\.json|schema_version.*receipt' {tools,.github,scripts}/**
FOUND: wave-orchestrator.ps1:176-277 (the validator); select_tests.py:3196-3228 (+ testmap_store.py:170, :254); nightly_gate.py:350, :675, :775-776 (its own receipt, archived and hashed); nightly_status.py:140-141, :296-339 (path and sha only); _gate_timing.py:4 and ci_shards.py:5 (docstrings); gate_flake_record.py:48 (excludes the name); replay_approval_tiers.py (its own unrelated receipt); .github/agents/orchestrator.agent.md (prose)
HOLDS: yes

CLAIM: no tools/ Python exists to read a receipt
RUN:   Glob tools/**/*.py
FOUND: none
HOLDS: yes

CLAIM: load_collection has one caller in scripts and one in tests
RUN:   Grep 'load_collection|latest_artifact' {scripts,tests}/**/*.py
FOUND: select_tests.py:1804, :1816, :4029, :4218; tests/test_ad1270f_impact_selector.py:2611
HOLDS: yes

CLAIM: tests call _write_success_receipt, _validate_collection_manifests, _build_full_command and _parse_args by keyword or with today's arguments only (new optional parameters break none)
RUN:   Grep '_parse_args\(|_write_manifest\(|_write_success_receipt\(|_validate_collection_manifests\(|_build_full_command\(' tests/
FOUND: test_ad1270f_duration_scheduler.py:1275; test_ad1299_s1a_repair_candidate.py:167; test_ad1391_nightly_gate.py:303, :314; test_ad1391_serial_pass.py:551, :728, :850, :880; test_bf1006_gate_worker_exit_log.py:177, :183, :240, :243; test_run_test_gate.py:230, :260-265 (test_ad1270b_seam_contracts.py's _write_manifest is its own helper)
HOLDS: yes

CLAIM: the phase name pytest-full is read only by the wrapper and the serial-pass tests (S3b keeps it)
RUN:   Grep 'pytest-full' {scripts,tests,docs,.github}/**
FOUND: run_test_gate.py:122, :2554; test_ad1391_serial_pass.py:237, :278, :297, :317, :339, :389
HOLDS: yes

CLAIM: the readers that glob logs/gates for collection artefacts are the selector CLI, gen_file_durations (sibling default) and _gate_timing (given a path)
RUN:   Grep 'collection\.json|\.xml"|glob\(|latest_artifact\(' scripts/
FOUND: gate_flake_record.py:48, :308; gen_file_durations.py:5, :52, :287; run_test_gate.py:510, :2431; select_tests.py:1816-1821, :4029; _gate_timing.py:315-316
HOLDS: yes

CLAIM (Amendment 1): of the tests that read the source text of a file S3b edits, only tests/test_ad1270f_impact_selector.py:3734-3737 breaks under S3b's blocks
RUN:   Grep 'run_test_gate\.py|select_tests\.py' tests/; Grep '(SCRIPT|GATE_SCRIPT|SELECTOR|_GATE|GATE)\.read_(text|bytes)' tests/; Grep 'PLUGIN\.read_(text|bytes)|getsource\((gate|plugin|selector|select_tests|run_test_gate)' tests/ (-i);
       Grep 'wave-orchestrator\.ps1|_gate_pytest_plugin\.py|gate_flake_record\.py|gen_file_durations\.py' tests/*.py; Grep '__file__\)\.read_|open\((SCRIPT|GATE_SCRIPT|SELECTOR)' tests/; Grep 'select_tests"? not in' tests/
FOUND: test_ad1256_store_registry.py:903-909 ('"store-registry"' etc. present and ordered); test_ad1270b_architecture_fitness.py:1210-1217 ('--update-baseline' absent);
       test_ad1270e1_config_facade.py:940-946 (BLAST_RADIUS_PATTERNS literal), :1844-1854 (config phase order); test_ad1391_nightly_status.py:289-292 (the running-pytest prefix, run_test_gate.py:2487);
       test_ad1270f_impact_selector.py:3556-3570 ("single large file" absent from select_tests.py), :3734-3737 (S3b-1); test_ad1270f_gen_file_durations.py:765-776 (standard-library imports only);
       test_gate_timing.py:482-508 (plugin: no pytest_addoption; only pytest_collection_modifyitems raises); test_ci_shard_pytest_plugin.py:795 and test_ad1198_admission_wiring.py:320 read other files;
       wave-orchestrator.ps1 and gate_flake_record.py are copied or loaded and run, never scanned
HOLDS: yes. Grep of this contract: none of "store-registry", "architecture-fitness", "compile", "config-profiles", "config-facade", "ad-ledger" (quoted), update-baseline,
       single large file, Another pytest process; P-28 adds no import; P-24's _write_census holds no raise, P-25 adds no hook. Only :3734-3737 breaks; P-31b replaces it.

CLAIM (Amendment 2): the tests that call a gate plugin's pytest_sessionfinish with a stub config are listed here, and under P-25 as amended none of them reaches getoption
RUN:   Grep 'pytest_sessionfinish\(' tests/; Grep 'PROBOS_GATE_CENSUS_PATH|_CENSUS_ENV' tests/
FOUND: test_bf1030_flake_record.py:391, :407, :444, :459, :483, :502, :514 (config SimpleNamespace(), no workerinput), :418 (workerinput);
       test_gate_timing.py:547, :570 (workerinput stubs); test_ci_shard_pytest_plugin.py:910-1066 call the CI shard recorder, not this plugin;
       conftest.py:346 and test_ad1270f_duration_scheduler.py:1376 define the hook and do not call this one. Second Grep: none.
HOLDS: yes. No existing test sets the census variable, so the amended condition stops at its first term for all of them; T10 and T11 (new) set it and their stubs carry getoption.
       As first drafted, the seven calls without workerinput failed with AttributeError at M1: the Amendment 1 census listed tests that read the source text, not tests that call the hook.

CLAIM: docs/research/reference-projects.md has no test-selection row (no overdue row applies)
RUN:   Grep 'pytest|xdist|testmon|Bazel|selection|Last reviewed' docs/research/reference-projects.md
FOUND: only unrelated rows (memory-selection and skill-selection research)
HOLDS: yes
```

## 16. Prior Art and Blind Spots

Date used: 2026-12-03. The AD-1391 design consult did the broad review (pytest-cov contexts, Ekstazi, arXiv 2509.10279), and S1a and S1b added merge-base change sets and data-file selection (`prompts/ad-1391-s1-selector-v2-rules.md:1665-1671`, `prompts/ad-1391-s1b-data-paths-and-probe.md:1665-1670`). `docs/research/reference-projects.md` has no test-selection row, so no row is overdue for this problem and none needs updating. Three targeted searches for S3b:

- **Safe fall-back and periodic full runs.** Azure Pipelines' Test Impact Analysis runs all tests for commits it cannot analyse, can be set to run all tests at a configured periodicity, and has a per-build override that forces all tests ([TIA documentation](https://learn.microsoft.com/en-us/vsts/build-release/test/test-impact-analysis); [Accelerated Continuous Testing, part 3](https://devblogs.microsoft.com/devops/accelerated-continuous-testing-with-test-impact-analysis-part-3/)). **Adopted as already designed:** the fall-back is the full suite, the nightly is the periodic full run, and omitting `--select` is the override. **Not adopted:** TIA records a subset run in the same result stream as a full one; here a subset never counts and never writes the full receipt's name.
- **Long target lists on Windows.** `CreateProcessW`'s command line is at most 32,767 characters, including the terminating null ([CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw)); `cmd.exe` allows 8,191 ([command-line string limitation](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/command-line-string-limitation)). A 60% selection is about 1,200 files of about 40 characters. **Adopted:** pytest's argument file ([pytest 8.2.0](https://github.com/pytest-dev/pytest/releases/8.2.0), "reading command line arguments from a file using the prefix character @"; [How to invoke pytest](https://docs.pytest.org/how-to/usage.html)), verified in the locked 9.0.3 (`argparsing.py:463`) and through xdist's workers (`workermanage.py:333`, `remote.py:420`).
- **Collection without workers.** pytest-xdist skips itself under `--collect-only` (`xdist/plugin.py:268-270`), so the census needs a controller-side writer, which the gate plugin gains. **Adopted.**

**Blind spots (named, not fixed here):**
1. **The census's cost is unmeasured on the real suite.** Every selectable run pays one single-process collection; A2 measures it before S5's activation, and D9's rule decides whether the selector's index is cached. A per-tree census cache is considered, deferred.
2. **`--repo-root` another checkout.** The wrapper uses its own selector (D5); run against another checkout's tree, the rules are the wrapper's, as every other part of the wrapper already is.
3. **The selector CLI's default collection** (`latest_artifact`) takes the newest `*.collection.json` by name. After a selected run that is the run's own artefact, which `load_collection` now refuses (exit 1); pass `--collection`. The census of the same run is a valid full collection and can be passed.
4. **`map=refused` nights** (the B4a record) leave the last vouch, which expires after 28 h: selection then falls back until a night captures. Week one's fall-back rate shows it.
5. **A `--select` run that fails before its plan** has neither key; like any run in which pytest never ran its tests, it contributes no failure to the record. Whether such a run counts as one of the watch's 20 is the orchestrator's hand-count rule, unchanged by S3b.
6. **The orchestrator's own receipt validators** are outside the repository and were not read; the orchestrator's answer (Q2) is that they refuse a selected receipt only by a `KeyError` today, until it makes each refuse by name.
7. **Marked tests in a selected run** keep the per-change host-load exposure S3a decision A accepted (5 of 183 recorded gates were decided by a marked node alone, `DECISIONS.md:125`).
8. **The selector and the wrapper judge their own changes.** A change to either is `selector-self-change` or `blast-radius` (always full), but that rule is evaluated by the changed code itself, as the wrapper has always run its own changed code; PR CI's full Linux suite and the nightly remain independent backstops.

## 17. Names S5 cites (fixed by this contract)

| What | Name |
|---|---|
| The flag | `--select` (with `--map-store PATH`, `--base-ref REF`; refuses `--serial-process-timing`, `--preflight-only`) |
| The selected receipt | `<name>.selected.receipt.json`, beside the `--receipt <name>.receipt.json` the caller passes; `receipt_kind: "selected"`; no `schema_version`; carries `selection` |
| The fall-back receipt | `<name>.receipt.json`, schema 1, today's keys |
| The manifest blocks | `selection` (selected only; excluded by presence) and `selection_fallback` (fall-back only; counted) |
| Fall-back reasons | the selector's `FAIL_BROAD_RULES`, plus the gate's `collection-failed`, `selector-error`, `selection-empty`, `selection-too-wide` |
| Phases | `pytest-collect` (the census), `pytest-full` (the run, selected or full) |
| Artefacts | `<stem>-census.collection.json`, `<stem>-targets.txt`; the run's `<stem>.collection.json` carries `selection` when selected |
| Console | `SELECTION (AD-1391 S3b): ...` before the run; `SELECTED RECEIPT (AD-1391 S3b; never full-suite evidence): <path>` after a passing selected run |
| Exit codes | unchanged: 0 for a passing run of either kind; the receipt that exists tells which |
| Timings | `map_seconds`, `collect_seconds`, `select_seconds` in either block |
| Constants | `_SELECTED_FILE_SHARE_PERCENT = 60`; `_DEFAULT_BASE_REF = "origin/main"`; `PROBOS_GATE_CENSUS_PATH` |
| S5's activation needs | #1967's watch ended; A2 recorded; each receipt validator the orchestrator keeps outside the repository refuses a selected receipt (Q2; no repository text names a flag of those scripts) |
| Tracker anchors for S5 (Amendment 1, S3b-3) | none of S3b's text: S5 anchors on the P2a texts both trees hold, `PROGRESS.md`'s P2a sentence (P-32's SEARCH, kept once by its REPLACE) and `DECISIONS.md`'s P2a bullet ending "and the night is recorded first." (`:159`, outside P-33); S5's bullets land above S3b's, and S3b's `*Opt-in until S5.*` bullet stays |

## 18. Review history (append-only)

- **Draft (2026-12-03).** Drafted by `claude-architect` (headless) at `f87a132b`. Not run: pytest, any script, the oracle, the mutation rows, the live acceptance. Not read: the orchestrator's receipt validators (Q2), B2b's manual-night command (Q1), the Captain's checkout's `%LOCALAPPDATA%\ProbOS-gate` (whether a vouch exists).
- **Amendment 1 (2026-12-03).** `claude-architect` (headless, writable call) at `54505c33`. Decisions: (1) **S3b-1**, found by S5's drafting review and confirmed by the orchestrator: `tests/test_ad1270f_impact_selector.py:3734-3737` asserted `"select_tests" not in` the wrapper's text, which P-2, P-15 and `_load_selector` end. Replaced, not deleted, by P-31b (section 8b), which pins on the syntax tree the part of its property that still holds; the release half stays with T2, T6 and the PowerShell case, and the preflight list with `tests/test_run_test_gate.py:277-295`. Rows S3b-M37 and S3b-M38 added; the campaign pins the edited file. A sibling census of every test that reads an edited script's source (section 15) found no other break; its four node ids join group A. Group B already runs the file (the orchestrator's request named group C; group C reads the trackers and is unchanged). (2) **S3b-2**: section 11 no longer credits the CI workflows to S5. (3) **S3b-3**: section 17's tracker-anchor row states S5's real anchors. (4) **Q2** answered from the orchestrator's report; section 2's table, Q2, blind spot 6 and section 17 no longer name a flag of an outside script. P-1 to P-33 unchanged; only P-32's and P-33's line hints moved. Not run: pytest, the oracle (the orchestrator's cumulative run, S3b then S5), the mutation rows.
- **Amendment 2 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. A Builder hard stop at M1, confirmed by the orchestrator: P-25 called `session.config.getoption("collectonly")` in every controller session. Seven tests of `tests/test_bf1030_flake_record.py` (`:391`, `:407`, `:444`, `:459`, `:483`, `:502`, `:514`) call the hook with `SimpleNamespace(config=SimpleNamespace())`, and each failed with `AttributeError` (group A: 864 passed, 1 skipped, 7 failed). **Decision A:** P-25's condition tests `os.environ.get(_CENSUS_ENV)` first, so a session that asked for no census reads no option; `_write_census` keeps its own check. **Rejected:** B, a `getattr` guard, which puts stub tolerance into production code; C, editing BF-1030's stubs, which changes another contract's tests and leaves the next stub caller to break the same way. P-24's comment gains one sentence. Row S3b-M39 is added. Rows S3b-M23 and S3b-M24 keep their anchors, each still once in the file. Section 15 gains the census of hook callers that Amendment 1 missed. Sections 8 and 12 now count 39 rows. Section 6 is unchanged. Not run: the amended block. The orchestrator's oracle and the Builder's group A rerun follow. The orchestrator's additions: row S3b-M39 names the seven tests of the Builder's group A junit as its killers; before the repair round it ran `tests/test_bf1030_flake_record.py` and the emitted T-1 file against M1 with the amended condition in a scratch worktree (84 passed).
