# BF-1127 (#2251), slice 2: the read policy's refusal of codebase_read_source carries the policy mark

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Status:** v1, ready for the build and review round 1. Its author executed nothing of the product (section 14, last paragraph). **Owning issue:** #2251. Slice 2 widens it by one tool, so slice 1's sentence "which this item finishes" no longer holds. The orchestrator closes #2251 by hand after both slices merge, because the text rule below leaves no closing keyword. The authored part of each commit body ends with `Refs #2251.`; only the repository's standing attribution trailer follows it.
**Base:** `0559a3130`, the tip of the BF-1127 branch (slice 1's C0 to C2 on main `8ec495e93`). Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** none new. No AD, no BF, no issue (section 2, D0).
**Kind:** one slice, three commits (contract, change, trackers) on top of slice 1: its own focused check and review pass, slice 1's gate and PR.
**Size:** product: one `except` branch of `cognitive/swe_harness/tools.py` (one line removed, three added). Tests: two existing files; no new test file. Counts are at the end of section 13.
**Text:** all new text is ASCII. No added line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

When an agent asks `codebase_read_source` for a file the read policy does not allow, the tool refuses. That is correct. The answer reads as a failure, and if the agent asks twice in one run, ProbOS files a fault against the tool.

- **The mark.** A tool begins its policy's refusal with its own id and ` refused: ` (`POLICY_REFUSAL_MARK`, `src/probos/tools/protocol.py:99-103`). `is_caller_input_error` recognises it (`:106-115`), and both fault detectors skip a marked result: `detect_tool_defect` (`src/probos/fault_report.py:401`) and `collect_tool_fault_batch` (`src/probos/fault_detection.py:296`).
- **The gap.** `ReadFileTool` and `CodebaseReadSourceTool` ask the same policy through the same call (`resolve_for_runtime`, `tools.py:520` and `:905`). They answer its `FileAccessDenied` differently:

| Tool | Handler of the path check | Answer to a refusal |
|---|---|---|
| `read_file` | `:535-540`: recovery branch; re-raise unless `FileAccessDenied`; else the marked return | `read_file refused: <reason>. <next action>` |
| `codebase_read_source` | `:920-923`: recovery branch; re-raise everything | `codebase_read_source failed: <reason>` (`:951`) |

- **Three effects.** The refusal is counted as a defect. The text calls a correct refusal a failure. It names no next action, which AD-1361 requires of a refusal.
- **Reach is ordinary.** The floor applies with no setting: credential files, the runtime's data directory, the config files (`src/probos/security/file_access.py:369`, `:385`). With `security_infra.read_roots` set, every path outside the roots is refused too (`:390`).
- **Why it was left.** BF-948 marked `read_file` and `list_files` and recorded this tool as deferred (`prompts/bf-948-list-files-read-policy.md:1759` and L13 at `:1828-1829`).

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D0 | A new issue, or slice 2 of #2251 | **Slice 2 of #2251.** Same defect class, same contract (a tool's own refusal begins with its id and the mark), same production file, one shared test file; the discovery budget consolidates it. BF-1128 stays free. |
| D1 | How to mark | **Copy `read_file`'s handler.** A `FileAccessDenied` from the path check returns the marked text and `_READ_REFUSAL_NEXT`. |
| D2 | A `FileAccessDenied` from anywhere else | **Stays a failure**, as in `read_file`. See below. |
| D3 | A policy that cannot decide ("path could not be resolved", the unverifiable floor) | **Marked**, as in `read_file`: `resolve_read_path` raises the same `FileAccessDenied` for it (`file_access.py:354`, `:365`, `:379`). Same rule as slice 1's "cannot verify". |
| D4 | Extend R14 of `tests/test_search_threads_and_running_code.py`? | **No.** See below. |
| D5 | A new test file | **None.** The scenario, both detectors and the control are in `tests/test_bf948_list_files_read_policy.py`. |

**The options for D1, ranked.** None changes what is refused.

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | The same three steps as `read_file` | the two readers then answer one policy in one way |
| 2 | One helper that both readers call | it removes a small repetition, but it moves `read_file`'s return out of its class, so the census (`test_ad1361_refusal_next_actions.py:52-61`) changes for a tool this item does not touch |
| 3 | Mark in the outer handler (`:950`) | it would also mark a `FileAccessDenied` from the verified reader, which reports a host-side problem such as a file that changed during the read (D2) |

**D2, checked by reading.** `read.scope.validate` raises only `WorkspaceResultError` (`src/probos/execution/workspace_results.py:270-286`), so it never gives a `FileAccessDenied`. The verified reader can: `_verified_source_result` turns it into `source_changed` for a promised read and re-raises it for a fresh one (`tools.py:385-398`), and the outer handler then answers `codebase_read_source failed: `. `read_file` does the same (`:582`). No test covers that one case for either reader; mutant M6 guards the outer handler's text for any other failure.

**D4, why the two edited files are enough.** R14 exists for the write rules: its scenario is a checkout tree, its control is a failing write, its parameters are write arguments. The edited test already has what R14 would add for a reader: the real tool under the real policy, the loop's adapter, both detectors, and two genuine failures as the control. It gains two lines that state the claim directly: two refusals alone give neither detector anything. The route from a run's outcome to the fault store is the same for every tool and is run end to end by `test_repeated_refusals_in_an_agent_work_run_file_no_fault` with `list_files` and `read_file`.

**Not in this slice; recorded, not built:**
- `standing_orders_lookup` (`:1071-1072`): one handler answers the policy's refusal and the host-side identity failures of `read_verified_file`. Only the first may carry the mark, so it needs a split first.
- `run_command` (`:1603-1607`): the command policy's refusal, but the escalation service supplies several other messages through the same return.

Text for #1820, after a duplicate search: "By reading: `standing_orders_lookup` (`tools.py:1072`) and `run_command` (`:1604-1607`) return a policy's refusal without the tool's mark, so two identical ones in one run count as a tool defect. The first needs its handler split, because it also answers host-side identity failures; the second needs a decision for each message of the escalation service. Neighbours of BF-1127."

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

1. **C3, the contract.** Subject: `Build prompt for the policy mark on a refused source read (#2251)`. Path: this file.
2. **C4, the change.** Apply Q-2 to Q-7 (the tests) first and run the red-before command (section 6) on the unchanged product: 2 nodes fail and 33 pass. Then apply Q-1, stage, and run F1 (section 7). Subject: `A refused source read carries the tool's policy mark (#2251)`. Paths: `src/probos/cognitive/swe_harness/tools.py`, `tests/test_ad1361_refusal_next_actions.py`, `tests/test_bf948_list_files_read_policy.py`.
3. **Mutants (section 6)** in a detached scratch worktree of C4 at `G:\probos-scratch\bf-1127\mut2`, removed afterwards.
4. **C5, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: a refused source read carries the policy mark (#2251)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` if the generator changes them.
5. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**Commit bodies:**
- C3: `The contract of slice 2: one more tool whose correct refusal is filed as a defect.`
- C4: ``When the read policy refuses a path that an agent gives to `codebase_read_source`, the answer now begins with the tool's own id and ` refused: ` and ends with the next action, as `read_file`'s answer to the same policy does. That mark is how the two fault detectors skip a policy's answer, so two identical, correct refusals in one run are no longer filed as a defect of the tool. What is refused is the same, and every other error is still a failure. The test that runs `read_file` through both detectors, with two genuine failures as the control, now runs both readers.``
- C5: `The progress and decision entries of slice 2, and the regenerated ledger pair.`

**May not:** edit `file_access.py`, `protocol.py`, `fault_report.py`, `fault_detection.py`, `workspace_results.py`, any configuration file, any other test, slice 1's lines in the trackers, slice 1's contract, or any file under `ui/`; add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run gives anything but 2 failed and 33 passed.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test other than the ones named here needs a change.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Captain boundary.** Inside the Delegated AD Execution envelope. The wording and the mark of a refusal change. What is refused, every authority, default, flag, setting, schema and tool description stay as they are.
- **It would need the Captain** only if someone wants to loosen the read policy or to delete faults already recorded.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests

Two existing test functions change what they check; one table entry beside them changes too. No new function.

| Id | Test function | Nodes | Claim | On the base with Q-2 to Q-7 |
|---|---|---|---|---|
| P | `test_read_file_answers_refused_only_for_the_policys_refusal` (`test_bf948_list_files_read_policy.py`) | 2: `[read_file]`, `[codebase_read_source]` (it had 1) | the whole refusal text for each reader; two refusals alone give neither detector anything; a missing file and a broken policy layer stay unmarked; two genuine failures beside two refusals are the defect | `[codebase_read_source]` fails at the first text check; `[read_file]` passes |
| C | `test_every_error_return_in_the_native_tools_is_counted` (`test_ad1361_refusal_next_actions.py`) | 1 | `CodebaseReadSourceTool` has five error returns, the new one classified as a refusal with a next action | fails (four counted, five expected) |
| S | `test_each_next_action_reads_as_no_gap_and_names_only_tools_the_refused_agent_has` (same file; only its table `_REFUSED_BY` changes) | 1 | the shared sentence names no tool, so it fits an agent that has only `codebase_read_source` | passes on both trees |

P keeps its name, because the contracts of BF-948 and AD-1361 refer to it; its docstring says that it runs both readers.

Run unchanged, as the control for the branch this slice must not touch, both in `tests/test_ad1240_tool_result_delivery.py`:

| Id | Test function | Nodes | What it holds |
|---|---|---|---|
| V1 | `test_promised_read_errors_stay_delivery_refusals_without_fallback` | 12: `[<failure>-<reader>]`, six failures and two readers | a refusal of a promised read is `source_changed`, never a policy refusal |
| V2 | `test_r1_promised_native_read_errors_remain_delivery_refusals_without_fallback` | 20: `[<failure>-<reader>-<structured>]`, five failures, two readers, two message forms | the same through the loop |

The red-before set is P, C, V1 and V2: 2 + 1 + 12 + 20 = 35 nodes; 2 fail and 33 pass.

## 6. Mutation table (scratch worktree of C4; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once (the script asserts the count before writing). All are in `src/probos/cognitive/swe_harness/tools.py`. Read and write the file with universal newlines, because a Windows checkout holds CRLF and M3's Old spans three lines. One command for every row and for the red-before run, with the scratch tree's own `PYTHONPATH`:

`PY -m pytest tests/test_ad1361_refusal_next_actions.py::test_every_error_return_in_the_native_tools_is_counted tests/test_bf948_list_files_read_policy.py::test_read_file_answers_refused_only_for_the_policys_refusal tests/test_ad1240_tool_result_delivery.py::test_promised_read_errors_stay_delivery_refusals_without_fallback tests/test_ad1240_tool_result_delivery.py::test_r1_promised_native_read_errors_remain_delivery_refusals_without_fallback -q -n 0`

It collects 35 nodes. The count is pytest's number of failed nodes.

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 no mark | `f"codebase_read_source refused: {exc}. {_READ_REFUSAL_NEXT}"` | `f"{exc}. {_READ_REFUSAL_NEXT}"` | P `codebase_read_source`: 1 |
| M2 every error of the path check is marked | `raise  # BF-1127 (#2251): as in read_file` | `pass  # BF-1127 (#2251): as in read_file` | P `codebase_read_source` (the missing file is answered as refused): 1 |
| M3 the recovery branch is dropped | the three-line text below | the three-line text below | V1 `refused-codebase_read_source`; V2 `refused-codebase_read_source-False` and `-True`: 3 |
| M4 the other tool's id | `f"codebase_read_source refused: {exc}. {_READ_REFUSAL_NEXT}"` | `f"read_file refused: {exc}. {_READ_REFUSAL_NEXT}"` | P `codebase_read_source`: 1 |
| M5 the next action is lost | `f"codebase_read_source refused: {exc}. {_READ_REFUSAL_NEXT}"` | `f"codebase_read_source refused: {exc}"` | P `codebase_read_source`: 1 |
| M6 the outer handler marks a failure | `f"codebase_read_source failed: {exc}"` | `f"codebase_read_source refused: {exc}"` | P `codebase_read_source` (the broken policy layer): 1 |
| N1 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 no-op control | `_READ_REFUSAL_NEXT = (` | `_READ_REFUSAL_NEXT = (  # control` | 0 |

M3, Old (the last line's comment makes it occur once; `read_file` has the same first two lines):
```python
                    raise WorkspaceResultError("source_changed") from exc
                if not isinstance(exc, FileAccessDenied):
                    raise  # BF-1127 (#2251): as in read_file
```
M3, New:
```python
                    pass
                if not isinstance(exc, FileAccessDenied):
                    raise  # BF-1127 (#2251): as in read_file
```

**Why the counts are what they are.** C counts returns, not texts, so no mutant changes it. In V1 and V2 only the failure `refused` raises in the path check, and only for the reader named in the node; the other failures come from the verified reader and never reach the changed branch. M2 leaves V1 and V2 alone, because the recovery branch raises first. M6 leaves them alone, because a promised read's error is a `WorkspaceResultError`, which an earlier handler answers.

**Campaign of record:** one run of the whole table on C4. Record the C4 tree id, the sha256 of `tools.py` and of the three test files in the command, and the results. A Builder whose files match does not repeat it; if one of them differs later, rerun all rows.

## 7. Focused commands, gate

One process at a time. The groups are separate commands, so each stays short beside another lane's gate.

**F1 (C4, staged):**
- **F1a:** `PY -m pytest tests/test_ad1361_refusal_next_actions.py tests/test_bf948_list_files_read_policy.py tests/test_bf953_read_floor_spellings.py -q -n 0`
- **F1b:** `PY -m pytest tests/test_ad1240_tool_result_delivery.py -k "test_fresh_read_errors_keep_producer_semantics or test_promised_read_errors_stay_delivery_refusals_without_fallback or test_fresh_read_error_loop_contract_is_unchanged_by_arming or test_r1_fresh_native_error_preserves_observer_and_consumes_correction_once or test_r1_worked_source_call_keeps_lexical_promise_before_target_access or test_r1_promised_native_read_errors_remain_delivery_refusals_without_fallback" -q -n 0`
- **F1c:** `PY -m pytest tests/test_ad544_native_tools.py tests/test_ad1361_slice_notes.py tests/test_ad1200_repository_instruction_wire.py tests/test_bf908_floor_and_children.py tests/test_search_threads_and_running_code.py -q -n 0`
- **F1d:** `PY -m pytest tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1179_tool_schema_golden.py tests/test_ad1346_admission_file_write_census.py tests/test_bf925_guard_names.py tests/test_ad1324_srp_layout.py -q -n 0`

**F2 (C5):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**Why these files.** 14 files:

| Group | Files | Size (functions counted by `def test_` lines; nodes by reading the parameters) |
|---|---|---|
| F1a | the two edited files; `test_bf953`, which imports from `test_bf948` and pins the read sentence for `read_file` | 6 functions, 12 nodes; 15 functions, 35 nodes (34 on the base); 39 functions |
| F1b | the cases that expect a reader's `failed:` text or its recovery answer | 6 functions, 100 nodes (16 + 12 + 4 + 32 + 16 + 20) |
| F1c | the other tests that run `codebase_read_source`, or slice 1's detectors test | 17 + 5 + 18 + 28 + 22 = 90 functions |
| F1d | the tier of the tool, the golden of the definitions, and censuses that read the source of `tools.py` | 5 + 6 + 9 + 6 + 3 = 29 functions |

185 test functions. The whole node count was not derived. The files with a pin on the source of `tools.py` that slice 1's F1 ran and this list leaves out (`test_bf890_command_env`, `test_bf892_spawn_env_guard`, `test_ad1270b_architecture_fitness`) look at child processes and imports; this slice adds neither, and the gate runs them.

**After the merge and a restart:** nothing to stage on purpose. A fault filed earlier with the old text stays until someone dismisses it (section 11).

**Gate (main session):** one full canonical broad gate over the six commits of both slices, `PY scripts/run_test_gate.py --label bf-1127 --receipt logs/gates/bf-1127.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`), so a gate of slice 1 alone would not cover this slice.

## 8. Review brief (GPT Diff Reviewer, round 1 of slice 2)

"Item #2251 (BF-1127), slice 2: three commits on top of slice 1, which has its own review. `codebase_read_source` and `read_file` ask the same read policy. `read_file` answers its refusal with the tool's policy mark and a next action; `codebase_read_source` answered it as `codebase_read_source failed: `, so two identical correct refusals in one run were filed as a tool defect. It now answers as `read_file` does. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) A `FileAccessDenied` from the path check of `codebase_read_source` is answered with that tool's own id, the mark, the policy's reason and the read sentence, and `is_caller_input_error` accepts it. (b) A promised read whose path is refused is still answered `source_changed`, for both readers. (c) Every other error is as before: a missing file, a failure of the policy layer that is not its refusal, a permission or I/O error of the read, and a `FileAccessDenied` that the verified reader raises for a fresh read; none of them gained the mark. (d) What is refused is as before, and the path in the call and its contents appear in no new place. (e) Two identical refusals in one run give nothing in `detect_tool_defect` or `collect_tool_fault_batch`, and two identical genuine failures of the same tool still give a defect. (f) `read_file` did not change. (g) No other reader of the old text breaks: the tool-error category, the start-up sweep of recorded faults, tests, golden files and pinned source. (h) The edited tests still compare as much as before for `read_file`, and each edit says why. (i) The tracker entries and the PR paragraph claim no more than the diff does, leave slice 1's lines alone and carry the commit date. Accepted effects to check, intended: a policy that cannot decide a path (a path that cannot be followed, a floor that cannot be read) refuses it and is marked too, as in `read_file`; faults recorded with the old text are not dismissed by the start-up sweep; on the opt-in strict broker route the model and the detectors still see only a reason code (entry L10 of #1820). Out of scope: `standing_orders_lookup`, `run_command`, the policy itself, slice 1's commits, any file under `ui/`. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `detect_tool_defect` and `collect_tool_fault_batch`; the model, which reads the text; `dismiss_caller_input_faults` (`fault_report.py:579-629`).

## 9. Implementation

### Q-1: `src/probos/cognitive/swe_harness/tools.py` (base `:922-924`, `CodebaseReadSourceTool.invoke`; commit C4)

SEARCH:
```python
                    raise WorkspaceResultError("source_changed") from exc
                raise
            if read is not None:
```
REPLACE:
```python
                    raise WorkspaceResultError("source_changed") from exc
                if not isinstance(exc, FileAccessDenied):
                    raise  # BF-1127 (#2251): as in read_file, only the policy's refusal is marked; any other error is a failure
                return ToolResult(error=f"codebase_read_source refused: {exc}. {_READ_REFUSAL_NEXT}")  # BF-1127 (#2251): marked, so the two fault detectors skip it; AD-1361: the next action
            if read is not None:
```

### Q-2: `tests/test_ad1361_refusal_next_actions.py` (base `:44`, the read sentence's tools)

SEARCH:
```python
    _READ_NEXT: ("read_file",),
```
REPLACE:
```python
    _READ_NEXT: ("read_file", "codebase_read_source"),  # BF-1127 (#2251): the second reader's refusal ends with it too
```

### Q-3: `tests/test_ad1361_refusal_next_actions.py` (base `:54`, the census)

SEARCH:
```python
    "CodebaseFindTestsTool": 3, "CodebaseGetImportsTool": 3, "CodebaseReadSourceTool": 4,
```
REPLACE:
```python
    "CodebaseFindTestsTool": 3, "CodebaseGetImportsTool": 3,
    "CodebaseReadSourceTool": 5,  # BF-1127 (#2251): 4 before; the read policy's refusal has its own return, with the read sentence
```

### Q-4: `tests/test_bf948_list_files_read_policy.py` (base `:28`, the import)

SEARCH:
```python
from probos.cognitive.swe_harness.tools import ListFilesTool, ReadFileTool
```
REPLACE:
```python
from probos.cognitive.swe_harness.tools import CodebaseReadSourceTool, ListFilesTool, ReadFileTool
```

### Q-5: `tests/test_bf948_list_files_read_policy.py` (base `:318-320`, the pairs of either reader)

SEARCH:
```python
def _pairs(*results: Any) -> SimpleNamespace:
    """The loop's pairs for ``read_file`` results, through the adapter it uses."""
    calls = [ToolCallRequest(name="read_file", arguments={}, id=f"r{n}") for n in range(len(results))]
```
REPLACE:
```python
def _pairs(tool_id: str, *results: Any) -> SimpleNamespace:
    """The loop's pairs for *tool_id*'s results, through the adapter it uses."""
    calls = [ToolCallRequest(name=tool_id, arguments={}, id=f"r{n}") for n in range(len(results))]
```

### Q-6: `tests/test_bf948_list_files_read_policy.py` (base `:328-338`, P's parameters, docstring and refusal)

SEARCH:
```python
async def test_read_file_answers_refused_only_for_the_policys_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A resolver failure that is not the policy's refusal reaches ``read_file``'s existing handlers, a missing file as
    ``File not found:`` and any other failure as ``read_file failed:``; neither carries the refusal mark, so both still
    count: two of the second are the run's defect, and two real refusals beside them are neither fault nor success
    evidence."""
    scene = _scene(tmp_path)
    reader = ReadFileTool(_runtime(scene, read_roots=[scene.allowed]))
    refused = await reader.invoke({"path": str(scene.outside / SECRET_NAME)})
    assert refused.error == _READ_OUTSIDE  # premise (AD-1361: with the next action)
```
REPLACE:
```python
@pytest.mark.parametrize(
    ("tool", "argument"), [(ReadFileTool, "path"), (CodebaseReadSourceTool, "file_path")],
    ids=["read_file", "codebase_read_source"],
)
async def test_read_file_answers_refused_only_for_the_policys_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: Any, argument: str,
) -> None:
    """Both readers (BF-1127, #2251: ``codebase_read_source`` answered the policy's refusal as ``failed:``). A failure of
    the path check that is not the policy's refusal reaches the reader's existing handlers, a missing file as
    ``File not found:`` and any other failure as ``<tool id> failed:``; neither carries the refusal mark, so both still
    count: two of the second are the run's defect, and two real refusals beside them are neither fault nor success
    evidence. Two real refusals alone give neither detector anything."""
    scene = _scene(tmp_path)
    reader = tool(_runtime(scene, read_roots=[scene.allowed]))
    refused = await reader.invoke({argument: str(scene.outside / SECRET_NAME)})
    assert refused.error == _READ_OUTSIDE.replace("read_file", reader.tool_id, 1)  # AD-1361: with the next action
    twice = _pairs(reader.tool_id, refused, refused)
    assert detect_tool_defect(twice) is None
    alone = collect_tool_fault_batch(twice, classify_error=classify_tool_fault_error)
    assert alone.tools == () and alone.same_run is None
```

### Q-7: `tests/test_bf948_list_files_read_policy.py` (base `:348-356`, P's failures)

SEARCH:
```python
    gone = await reader.invoke({"path": ok})
    assert gone.error == f"File not found: {ok}" and not is_caller_input_error("read_file", gone.error)
    monkeypatch.setattr(swe_tools, "resolve_for_runtime", _broken)
    broken = await reader.invoke({"path": ok})
    assert broken.error == "read_file failed: policy layer broke"
    outcome = _pairs(refused, refused, broken, broken)
    defect = detect_tool_defect(outcome)
    assert defect is not None
    assert (defect.tool_id, defect.error_text, defect.count) == ("read_file", broken.error, 2)
```
REPLACE:
```python
    gone = await reader.invoke({argument: ok})
    assert gone.error == f"File not found: {ok}" and not is_caller_input_error(reader.tool_id, gone.error)
    monkeypatch.setattr(swe_tools, "resolve_for_runtime", _broken)
    broken = await reader.invoke({argument: ok})
    assert broken.error == f"{reader.tool_id} failed: policy layer broke"
    outcome = _pairs(reader.tool_id, refused, refused, broken, broken)
    defect = detect_tool_defect(outcome)
    assert defect is not None
    assert (defect.tool_id, defect.error_text, defect.count) == (reader.tool_id, broken.error, 2)
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C5)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2251 (YYYY-MM-DD), BF-1127 slice 2 -- a correct refusal to read a protected source file no longer counts as a broken tool.**
- **Cause.** `read_file` and `codebase_read_source` ask the same read policy. `read_file` answers its refusal with the tool's policy mark; `codebase_read_source` answered it as `codebase_read_source failed: `, so an agent that asked twice in one run had a fault filed against a tool that did its job.
- **Change.** `codebase_read_source` answers as `read_file` does: its own name, ` refused: `, the policy's reason and the next action. What is refused is the same, and every other error is still a failure. Restart; no UI change, no new setting. Tests: the test in `tests/test_bf948_list_files_read_policy.py` that runs `read_file` through both detectors, with genuine failures as the control, now runs both readers; the census in `tests/test_ad1361_refusal_next_actions.py` counts the new return. Contract `prompts/bf-1127-s2-codebase-read-source-refusal-carries-the-policy-mark.md`.
- **Not in this slice.** `standing_orders_lookup` and `run_command` still return a policy's refusal without the mark; each needs its own decision. Faults recorded with the old text stay until they are dismissed by hand.
- **The Captain sees.** No new faults on the Bridge for this refusal. The agent reads that it was refused, why, and what to do next.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C5)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2251 -- BF-1127 slice 2: both readers answer the read policy in one way (YYYY-MM-DD, #2251)
- **The rule.** When the read policy refuses the path of a `read_file` or `codebase_read_source` call, the answer begins with the tool's id and ` refused: ` and ends with the next action. Only the policy's own decision about the path is marked. A denial that the verified reader raises later, such as a file that changed while it was read, is still a failure, because it reports the state of the host and not a decision about the request.
- **A policy that cannot decide refuses.** A path that cannot be followed, or a floor that cannot be read, is refused by design, so that answer is marked too, as slice 1 decided for the write rules.
- **Rejected.** Marking in the tool's outer handler: it would also mark the verified reader's denials. One helper for both readers: it would move `read_file`'s return for no change in behaviour.

```

## 10. PR body paragraph (after slice 1's)

> **BF-1127 slice 2 (#2251): the read policy's refusal of `codebase_read_source` carries the tool's policy mark.** `read_file` and `codebase_read_source` ask the same read policy, but `codebase_read_source` answered its refusal as `codebase_read_source failed: `, without the mark by which `detect_tool_defect` and `collect_tool_fault_batch` skip a policy's answer. So two identical, correct refusals in one run were filed as a defect of the tool, and the agent was given no next action. It now answers as `read_file` does. What is refused is the same. A refused promised read is still `source_changed`, and every other error, a denial raised by the verified reader included, is still a failure. The test that runs `read_file` through the loop's adapter and both detectors, with two genuine failures as the control, now runs both readers, and the census of error returns counts the new one. Each mutant of the contract's table is detected. No setting, schema or UI file changes. Not in this change: `standing_orders_lookup` and `run_command`, whose refusals carry no mark either, and faults recorded earlier with the old text. Refs #2251, #1820.

## 11. What this does not change

- **What is refused.** `resolve_read_path`, the floor, `security_infra.read_roots`, and the reasons (`security/file_access.py`).
- **`read_file`, `list_files` and slice 1's four returns.**
- **The recovery branch.** A promised read whose path is refused is answered `source_changed` (V1, V2).
- **The verified reader's own denial (a limit).** For a fresh read it is still `codebase_read_source failed: `, so two identical ones in one run count as a defect. That is `read_file`'s behaviour too (D2).
- **The missing-parameter answer** `file_path is required` (`:915`) carries no mark. Same class as the note in section 11 of slice 1's contract; add this tool's name to that text for #1820.
- **The strict broker route (a limit).** Entry bf-972/975 L10 of #1820, unchanged.
- **Faults already recorded (a limit).** The start-up sweep dismisses an open fault only if its text is marked (`fault_report.py:579-629`).
- **The comment on `POLICY_REFUSAL_MARK`** (`protocol.py:99-102`) names `read_file` and `list_files` as examples of who gives the mark. It did not list the writers either, and stays.
- **The Copilot adapter's tool of the same name** (`cognitive/copilot_adapter.py:576`) reads through the code index and has its own answers.
- **Shared files:** the tracker files, by top insertion; regenerate the ledger pair after any merge.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2), each a new entry above slice 1's; slice 1's lines do not change. `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#2251`, in slice 1's form, so `scripts/gen_ad_ledger.py` reads neither as an entry head. No roadmap row.

- **Before the PR:** one comment on #2251 that says slice 2 adds `codebase_read_source`, because the issue's title names only `write_file` and `edit_file`.
- **After the merge of both slices:** close #2251 by hand with the merge commit.
- **#1820:** no entry covers this tool, so slice 2 ticks nothing there. Slice 1's tick of bf-972/975 L9 is unchanged. Add the text of section 2 (`standing_orders_lookup`, `run_command`) after a duplicate search.

## 13. Acceptance criteria

- [ ] The red-before run gave 2 failed and 33 passed; every Q block applied, each SEARCH matched once.
- [ ] `codebase_read_source` answers the read policy's refusal with its own mark, the reason and the next action (P).
- [ ] Two refusals alone give neither detector anything; two genuine failures beside them still give the defect (P).
- [ ] A missing file and a broken policy layer are not marked (P); a refused promised read is `source_changed` (V1, V2).
- [ ] The census counts five returns for the tool (C).
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] F1a to F1d green on the staged tree; no test changed but the ones named.
- [ ] `git diff` of `tools.py` against `0559a3130` shows one line removed and three added, in `CodebaseReadSourceTool.invoke`.
- [ ] The trackers carry the commit date, hold none of the status words and leave slice 1's lines alone; `--check` passes.
- [ ] #2251 closed after both slices merged.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 9 `Q-` headings in document order (Q-1 to Q-7, Q-K1, Q-K2): 9 SEARCH/REPLACE blocks, no new file. Blocks per file: `tools.py` 1, `test_ad1361_refusal_next_actions.py` 2, `test_bf948_list_files_read_policy.py` 4, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C3 1; C4 3; C5 4 (2 if the generator changes nothing). Placeholders: the date in C5 (2). New test functions 0; existing test functions whose body changes 1 (P); test tables changed 2 (`_REFUSED_BY`, `_ERROR_RETURNS`); test helpers changed 1 (`_pairs`); new nodes 1 (P from 1 to 2). Mutants 6, no-op controls 2. Scripts outside the repository: 0.

## 14. Verified Against Codebase (2026-12-24; `0559a3130`, this worktree)

```
src/probos/cognitive/swe_harness/tools.py:522-582      read_file: the path check's handler :535-540, the outer handlers :566-582
tools.py:903-951                              codebase_read_source: the same call :905, the handler that re-raises :920-923, "failed:" :951
tools.py:44,60                                RecoverRead and FileAccessDenied already imported
tools.py:469-471                              _READ_REFUSAL_NEXT; :83 the logger line; one occurrence each of N1's and N2's Old
tools.py:379-398                              _verified_source_result: a denial is source_changed for a promise, re-raised for a fresh read
tools.py:1071-1072,1603-1607                  standing_orders_lookup and run_command: the refusals recorded and not built
src/probos/security/file_access.py:80-86,353-391,641-651   FileAccessDenied (its str is the reason), the policy's raises, resolve_for_runtime
src/probos/execution/workspace_results.py:270-286      SourceRecoveryScope.validate raises WorkspaceResultError only
src/probos/tools/protocol.py:99-115           the mark and is_caller_input_error
src/probos/fault_report.py:392-416,579-629    detect_tool_defect; the start-up sweep (caller of the mark at :600)
src/probos/fault_detection.py:266,286-317,336-346      collect_tool_fault_batch: a marked result gives neither fault nor success evidence
src/probos/tools/executor.py:335-365          the category signatures: none occurs in "codebase_read_source refused: " or in the read sentence
src/probos/cognitive/swe_harness/result_offload.py:297-354,371-403   a promised path reaches the tool with a RecoverRead directive
tests/test_ad1361_refusal_next_actions.py:43-61,118-127,168-185      _REFUSED_BY, _ERROR_RETURNS, S and C
tests/test_bf948_list_files_read_policy.py:43-46,318-359             _READ_OUTSIDE, _pairs (one caller), P
tests/test_ad1240_tool_result_delivery.py:1243-1290,1329-1378,3214-3326,3435-3514   the "failed:" cases; V1 and V2 with FileAccessDenied
tests/test_ad1200_repository_instruction_wire.py:544-563             a denied reader: any error text without the marker passes
prompts/bf-948-list-files-read-policy.md:1759,1828-1829              the deferral; its line number (:805-808) is of an older tree
PROGRESS.md:1-7; DECISIONS.md:11-16           the two tracker anchors and slice 1's entries
.github/agents/orchestrator.agent.md:176,178,181       Broad-gate currency; Batched execution; Selected gate status: not in effect
```

**What differs from the premise as given:** nothing in the code. `CodebaseReadSourceTool` has the same text and line numbers at the tip as on main, because slice 1 replaced four lines in place. In the BF-948 contract the deferral is L13 at `:1828`, with this tool's line at `:1829`.

**Executed while drafting.** Nothing of the product and no pytest: file reads, repository searches, `git log`, `git show`, `git status`, `git ls-files`, `gh issue view`, `gh issue list`. No scratch script was written. Every count (35 nodes, 2 red before, the mutant cells, 100 nodes in F1b) comes from reading the tests. The function counts of section 7 come from counting `def test_` lines.

## 15. Absence Verified (2026-12-24)

**Every refusal return in `tools.py` at the tip**, from all `ToolResult(` and `return refused` lines and the refusal constants:

| Tool | Return | Who refuses | Marked |
|---|---|---|---|
| `read_file` | `:540` | read policy | yes (BF-948) |
| `list_files` | `:678`, `:692` | pattern rule, read policy | yes (BF-948) |
| **`codebase_read_source`** | **`:951`, with every other error** | **read policy** | **no: this slice** |
| `standing_orders_lookup` | `:1072` | read policy, and identity failures | no: recorded |
| `write_file` | `:1172`, `:1176`, `:1180` | three write rules | yes (BF-1127 slice 1, BF-975) |
| `edit_file` | `:1269`, `:1273`, `:1277` | three write rules | yes (BF-1127 slice 1, BF-975) |
| `apply_patch` | `:1447`, `:1461` | strict route; write rules and read policy | yes (AD-1332) |
| `run_command` | `:1604-1607` | command policy, escalation service | no: recorded |

The other error returns are missing or wrong parameters, results not found, engine outcomes and failures. `codebase_query`, `codebase_find_callers`, `codebase_find_tests`, `codebase_get_imports` and `system_self_model` have no policy refusal of their own.

```
A1  CLAIM: no test but the census pins today's answer of codebase_read_source to a policy refusal
    RUN:   grep "codebase_read_source (failed|refused)|_READ_REFUSAL_NEXT|Do not repeat this call with the same path|read another file"
           over the repository (py, json, jsonl, txt, md, yaml, ts, tsx); grep "\} (failed|refused):" over tests/*.py;
           grep "codebase_read_source|CodebaseReadSourceTool" over tests
    FOUND: the literal only in tools.py and prompts; the read sentence in test_ad1361..., test_bf948... and test_bf953... (read_file);
           "{reader} failed:" in test_ad1240...:1287,1290,3241,3318, for a directory, a permission and an I/O error, which stay failures;
           test_bf908...:367 calls the path check and not invoke; test_ad1200...:560 accepts any error text
    HOLDS: yes, by search; F1 and the gate are the check by execution
A2  CLAIM: no golden file lists this answer
    RUN:   the greps of A1 over tests/fixtures
    FOUND: three goldens name the tool (ad1152_agentic_off, ad1179_tool_definition, ad1200_no_instructions): its definition, and the
           cases of successful reads; none holds an error text of it
    HOLDS: yes
A3  CLAIM: no file pins a line number or the source text of the changed lines
    RUN:   grep "swe_harness[./...]tools|swe_tools" over tests, scripts, config, ui/src, .github, docs/development; then the lines in the
           two ad1346 fixtures, guard_name_allowlist.txt, gate-flake-record.json and workspace-tool-results.md
    FOUND: censuses keyed by file and scope for RunCommandTool, WriteFileTool and EditFileTool; two guard names; a log line; prose
    HOLDS: yes, by search
A4  CLAIM: _pairs of test_bf948... has one caller, and no other module imports it or P
    RUN:   grep "_pairs\(|test_bf948_list_files_read_policy|test_read_file_answers_refused_only" over tests
    FOUND: the call at :353; test_ad1361... and test_bf953... import other names (their import lines read); other _pairs are local
    HOLDS: yes
A5  CLAIM: nothing already repairs this, and no tracker entry covers it
    RUN:   git log --all -S"codebase_read_source refused" -- src tests since 2026-12-01; gh issue list --state all --search
           codebase_read_source; the body and every comment of #1820, #1754, #1419, #1743 and #1722 searched for the name
    FOUND: no commit; eight issues, none with this in its title. #1820 and #1754 never name the tool. #1419 N-1 is another defect
           (relative tests/ paths); #1743 names the tool for slice notes; #1722 for its approval tier. #1608, #1723, #1724, #1444 and
           #1625 were judged by title
    HOLDS: yes, within that search
A6  CLAIM: only the two detectors and the start-up sweep read the mark
    RUN:   grep "is_caller_input_error\(|POLICY_REFUSAL_MARK" over src/probos
    FOUND: fault_detection.py:296, fault_report.py:401 and :600, and the definition
    HOLDS: yes
```

**Not verified:**
- Anything by execution: the red-before run, F1, F2, the mutation table, the broad gate.
- The number of nodes in F1a's `test_bf953` and in F1c and F1d.
- Whether the generator changes the ledger pair for C5.
- The live vessel: whether a fault with the old text is recorded there.
- The unmerged branches of the other lane.

## 16. Prior Art and Blind Spots

- **Internal.** BF-948 gave the mark its meaning, a policy's decision and never the tool's own failure, and wrote the handler that Q-1 copies. AD-1361 added the next action and its census. AD-1240 owns the recovery branch. Slice 1 decided that a rule that cannot verify is a refusal. All kept.
- **External.** None searched: this is ProbOS's own fault bookkeeping, with no outside analogue. No row of `docs/research/reference-projects.md` was examined or updated.
- **Blind spots, each decided.** (1) Copying the handler could swallow the recovery answer: the branch stays first, and M3 with V1 and V2 holds it. (2) A policy that cannot decide hides a host problem from the fault records: accepted, D3, as in `read_file`; for a floor that cannot be read `file_access.py:375` logs a WARNING with the cause's name. (3) The read sentence now serves two tools, so it may never name `read_file`: S checks it against both. (4) The verified reader's denial for a fresh read stays a failure without a test for either reader: recorded in section 11. (5) A path that itself holds a category word cannot change the category: the policy's reasons do not echo the path, except the text of an operating-system error at `file_access.py:365`, as today.
