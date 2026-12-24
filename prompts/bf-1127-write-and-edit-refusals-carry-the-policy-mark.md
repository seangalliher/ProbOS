# BF-1127 (#2251): the Constitution and protected-config refusals of write_file and edit_file carry the policy mark

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (v2, after review round 1: one P3 finding, the decision entry said that the WARNING shows the host problem behind a "cannot verify" refusal, and it does not; the changes are listed at the end of section 13)
**Status:** v2, ready for review round 2. Its author executed nothing (section 14, last paragraph). **Owning issue:** #2251, which this item finishes. The authored part of each commit body ends with `Refs #2251.`; only the repository's standing attribution trailer follows it. The orchestrator closes #2251 by hand after the merge, because the text rule below leaves no closing keyword.
**Base:** main `8ec495e93` (the merge of #2250). Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1127, allocated by the orchestrator (highest before it: BF-1126 in git subjects and prompt files, BF-1125 in issue titles). No AD.
**Decision:** begin the four unmarked refusals with the tool's mark, as their neighbours do (consult `nextitem5`, rank 1; entry bf-972/975 L9 of #1820).
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** product: four lines of `cognitive/swe_harness/tools.py`. Tests: three existing test functions in three files; no new test file. Counts are at the end of section 13.
**Text:** all new text is ASCII. No added line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

When an agent asks `write_file` or `edit_file` to change the Federation Constitution or a protected configuration file, the tool refuses. That is correct. If the agent asks twice in one run, ProbOS files a fault against the tool.

- **The mark.** A tool begins its policy's refusal with its own id and ` refused: ` (`POLICY_REFUSAL_MARK`, `src/probos/tools/protocol.py:99-103`). `is_caller_input_error` recognises it (`:106-115`), and both fault detectors skip a marked result: `detect_tool_defect` (`src/probos/fault_report.py:401`) and `collect_tool_fault_batch` (`src/probos/fault_detection.py:296`).
- **The gap.** Each tool applies three write rules in the same order. Only the middle one is marked:

| Rule | `write_file` | `edit_file` | Marked today |
|---|---|---|---|
| AD-1344, the Constitution | `tools.py:1172` | `:1269` | no |
| BF-943, a Captain's document | `:1176` | `:1273` | yes (BF-975) |
| BF-911, a protected config or credential file | `:1180` | `:1277` | no |

  `apply_patch` applies the same three rules and marks every refusal of them (`:1461`).
- **Why the noise filter does not help.** The same-run count is taken before it (`fault_detection.py:266`), and the refusal texts match no signature of `classify_tool_error` for a plain path (`src/probos/tools/executor.py:335-365`). #1820 records a probe on an older head: two identical refusals gave a same-run defect and one batch defect.
- **Three tests pin or miss it.** `tests/test_ad1361_refusal_next_actions.py:101` expects the unmarked text for two of the three rules. `tests/test_bf911_protected_config_write_refusal.py:686-690` (T45) compares `edit_file`'s whole answer with the unmarked text; **the consult missed this one** (it called that file's checks substring checks). R14 (`tests/test_search_threads_and_running_code.py:461-494`) runs the real tools through both detectors, for the Captain-document rule only.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | How to mark | **The literal text at each return, as `:1176` and `:1273` have it.** `_WRITE_REFUSAL_NEXT` stays at the end. |
| D2 | The "cannot verify" refusals of the same rules | **Marked too.** They come back through the same four returns, and BF-943's "cannot verify" refusal and `apply_patch`'s are already marked. The rule decided to refuse; the tool did not fail. |
| D3 | A new test file | **None.** R14 already has the seam (real tool, the loop's adapter, both detectors) and the control (two genuine failures of the same tool still give a defect). Two more cases for it cover the four returns. A new file would copy its scenario. |
| D4 | The two tests that pin the old text | **Updated, with the reason inline.** Neither is deleted or weakened: both still compare the whole text. |

**The options for D1, ranked.** None changes what is refused.

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | The literal at each of the four returns | same form as the neighbours; four lines; the log lines and the order stay |
| 2 | One helper that builds all six returns | fewer literals, but the census in `test_ad1361_refusal_next_actions.py:52-61` counts the `ToolResult(error=...)` calls per class, so its table would change for no change in behaviour |
| 3 | Put the mark into the rules' own texts | the rules serve eight writers that do not share a tool id |
| 4 | Teach the detectors the rules' texts | a second way to say the same thing; a reworded rule would silently bring the fault back |

**The option rejected for D2:** leave "cannot verify" unmarked, so that a host problem shows up as a fault. It would need the rules to return a kind beside the text, and it would differ from BF-943 and `apply_patch`. Each refusal still logs its WARNING, which names the rule that refused and its reason code. That line is the same for an ordinary refusal by that rule, so it does not show the host problem; the cause (the step that failed and the exception's name) is in the text the tool returns.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for the policy mark on two write refusals (#2251)`. Path: this file.
1. **C1, the change.** Apply Q-5 to Q-10 (the tests) first and run the red-before command (section 6) on the unchanged product: 9 nodes fail and 8 pass. Then apply Q-1 to Q-4, stage, and run F1 (section 7). Subject: `Constitution and protected-config refusals carry the tool's policy mark (#2251)`. Paths: `src/probos/cognitive/swe_harness/tools.py`, `tests/test_ad1361_refusal_next_actions.py`, `tests/test_search_threads_and_running_code.py`, `tests/test_bf911_protected_config_write_refusal.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1 at `G:\probos-scratch\bf-1127\mut`, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: two write refusals carry the policy mark (#2251)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**May not:** edit `builder_paths.py`, `file_access.py`, `protocol.py`, `fault_report.py`, `fault_detection.py`, `skill_framework.py`, any configuration file, any other test, or any file under `ui/` (the other lane's); add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run gives anything but 9 failed and 8 passed.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test other than the three named here needs a change.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Captain boundary.** Inside the Delegated AD Execution envelope. The wording and the mark of a refusal change. What is refused, the order of the rules, the log lines, every authority, default, flag, setting and schema stay as they are.
- **It would need the Captain** only if someone wants to loosen a write rule or to delete faults already recorded.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests

Three existing test functions change. No new function.

| Id | Test function | Nodes | Claim | On the base with Q-5 to Q-10 |
|---|---|---|---|---|
| U | `test_write_refusals_name_the_next_action` (`test_ad1361_refusal_next_actions.py`) | 6: `[<tool>-<rule function>]`, two tools and three rules | the whole answer is the mark, the rule's text and the next action, for each rule | 4 fail (Constitution and protected, both tools), 2 pass |
| R14 | `test_r14_a_refusal_carries_the_tools_mark_and_is_no_tool_defect` (`test_search_threads_and_running_code.py`) | 10: `[<tool>-<case>]`, cases `package`, `dotenv`, `document` and the new `constitution`, `vault` | the real rule refuses, nothing is written, the answer begins with the mark and the rule's own text, two of them give neither detector a defect, and two genuine failures beside them still do | 4 fail (the new nodes, at the assert on the start of the text), 6 pass |
| T45 | `test_a_config_path_attribute_that_raises_is_refused_not_reported_missing` (`test_bf911_protected_config_write_refusal.py`) | 1 | D2: a "cannot verify" refusal of `edit_file` carries the mark, with and without the effect dispatch context | 1 fails |

Together 17 nodes; on the unchanged product 9 fail and 8 pass. Derived by reading: U and T45 compare the whole text; R14's new nodes stop at `error.startswith(...)`.

**Why R14's new cases reach the intended rule.** `config/standing_orders/federation.md`: the Constitution rule is asked first and refuses a path by its last three components, before it touches the disk (`builder_paths.py:152-161`, `:179-181`). `credential_vault.json`: it names neither the Constitution nor a Captain's document nor the running package, and the file does not exist, so the first two rules let it through; BF-911 then refuses it by its last component (`file_access.py:593-595`, `PROTECTED_LEAF_NAMES` at `:74-77`). Both paths are relative, so they lie under the temporary `_PROJECT_ROOT` of the `vessel` scenario.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once (the script asserts the count before writing). All are in `src/probos/cognitive/swe_harness/tools.py`. One command for every row and for the red-before run, with the scratch tree's own `PYTHONPATH`:

`PY -m pytest tests/test_ad1361_refusal_next_actions.py::test_write_refusals_name_the_next_action tests/test_search_threads_and_running_code.py::test_r14_a_refusal_carries_the_tools_mark_and_is_no_tool_defect tests/test_bf911_protected_config_write_refusal.py::test_a_config_path_attribute_that_raises_is_refused_not_reported_missing -q -n 0`

It collects 17 nodes. The count is pytest's number of failed nodes. In the table U, R14 and T45 are section 5's; `c` is the case of the Constitution rule (`constitution_write_refusal` in U, `constitution` in R14) and `p` that of BF-911's rule (`protected_write_refusal` in U, `vault` in R14).

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 `write_file`, Constitution: no mark | `f"write_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule)` | `f"{refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule)` | U `write_file-c`, R14 `write_file-c`: 2 |
| M2 `write_file`, protected: no mark | `f"write_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule)` | `f"{refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule)` | U `write_file-p`, R14 `write_file-p`: 2 |
| M3 `edit_file`, Constitution: no mark | `f"edit_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule)` | `f"{refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule)` | U `edit_file-c`, R14 `edit_file-c`: 2 |
| M4 `edit_file`, protected: no mark | `f"edit_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule)` | `f"{refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule)` | U `edit_file-p`, R14 `edit_file-p`, T45: 3 |
| M5 `edit_file` answers with the other tool's id | `f"edit_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule)` | `f"write_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule)` | U `edit_file-p`, R14 `edit_file-p`, T45: 3 |
| M6 the next action is lost | `f"write_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule)` | `f"write_file refused: {refused}")  # BF-1127 (#2251, AD-1344 rule)` | U `write_file-c`: 1 |
| N1 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 no-op control | `_WRITE_REFUSAL_NEXT = (` | `_WRITE_REFUSAL_NEXT = (  # control` | 0 |

**Campaign of record:** one run of the whole table on C1. Record the C1 tree id, the sha256 of `tools.py` and of the three test files, and the results. A Builder whose files match does not repeat it; if `tools.py` or a test file differs later, rerun all rows (they take seconds each).

## 7. Focused commands, gate

One process at a time on a quiet host. If one command passes 10 minutes, split it by file.

- **F1 (C1, staged):** `PY -m pytest tests/test_search_threads_and_running_code.py tests/test_ad1361_refusal_next_actions.py tests/test_bf911_protected_config_write_refusal.py tests/test_ad1344_constitution_write_refusal.py tests/test_bf943_captain_document_write_refusal.py tests/test_ad544_native_tools.py tests/test_bf965_unoffered_tool_refusal.py tests/test_ad1332_s1_apply_patch.py tests/test_ad1332_s2_turn_net_diff.py tests/test_ad1179_tool_schema_golden.py tests/test_ad1316_real_effect_routes.py tests/test_bf948_list_files_read_policy.py tests/test_ad1356_s1_input_errors.py tests/test_bf1010_fault_resolution.py tests/test_ad1346_admission_file_write_census.py tests/test_bf890_command_env.py tests/test_bf892_spawn_env_guard.py tests/test_bf925_guard_names.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py -q -n 0`
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Why these files.** 20 files:

| Group | Files | Test functions (counted by `def test_` lines) |
|---|---|---|
| Edited | `test_search_threads_and_running_code` 22, `test_ad1361` 6, `test_bf911` 45 | 73 |
| Run the real `write_file` or `edit_file`, or `apply_patch`'s share of the sentence | `test_ad1344` 39, `test_bf943` 41, `test_ad544` 17, `test_bf965` 19, `test_ad1332_s1` 44, `test_ad1332_s2` 71, `test_ad1179` 6 (golden of the definitions), `test_ad1316` 53 | 290 |
| The mark's own contract and the start-up sweep that reads it | `test_bf948` 15, `test_ad1356_s1` 5, `test_bf1010` 18 | 38 |
| Read the source of `tools.py` or of the whole package | `test_ad1346_admission_file_write_census` 9, `test_bf890` 18, `test_bf892` 6, `test_bf925` 6, `test_ad1270b` 55, `test_ad1324_srp_layout` 3 | 97 |

498 test functions. The node count is larger (parametrised cases) and was not counted; it is the base's count plus 4, all in R14.

**After the merge and a restart:** nothing to stage on purpose. A fault filed earlier with the old text stays until someone dismisses it (section 11).

**Gate (main session):** one full canonical broad gate over all three commits, `PY scripts/run_test_gate.py --label bf-1127 --receipt logs/gates/bf-1127.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`).

## 8. Review brief (GPT Diff Reviewer, round 2)

"Item #2251 (BF-1127), one candidate of three commits. `write_file` and `edit_file` refuse a write to the Constitution (AD-1344) or to a protected configuration or credential file (BF-911), but without the tool's policy mark, so two identical correct refusals in one run were filed as a tool defect. The four returns now begin with `<tool id> refused: `, as the Captain-document refusal beside them does. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) Every refusal by one of the three write rules in `write_file` and `edit_file` begins with that tool's own id and the mark, and `is_caller_input_error` accepts it; name any return of these rules that does not. (b) What is refused, the order of the rules, the log lines, the rule's text and the next-action sentence are as before; nothing is written on a refusal. (c) Two identical refusals in one run give no defect in `detect_tool_defect` or `collect_tool_fault_batch`, and two identical genuine failures of the same tool still give one. (d) No genuine failure gained the mark: `write_file failed: `, `edit_file failed: `, `File not found: ` and the missing-parameter answers are as before. (e) No other reader of these texts breaks: the tool-error category, the turn's net diff, the start-up sweep of recorded faults, tests, golden files and pinned source. (f) The three edited tests still compare as much as before, and each edit says why. (g) The tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. About a 'cannot verify' refusal the `DECISIONS.md` entry claims exactly this: the existing WARNING, which this change leaves alone, names the rule that refused and its reason code, and is the same line as for an ordinary refusal by that rule; the cause (the step that failed and the exception's name) is in the text the tool returns. No tracker entry and no sentence of the PR paragraph says that the log shows the cause. Accepted effects to check, intended: a refusal of the 'cannot verify' kind is marked too, so a host problem that stops the check files no fault, its WARNING shows only the rule that refused and its reason code, and its cause is only in the text the tool returns; faults recorded with the old text are not dismissed by the start-up sweep; on the opt-in strict broker route the model and the detectors still see only a reason code (entry L10 of #1820). Out of scope: L10, the office writers, the rules themselves, any file under `ui/`. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `detect_tool_defect` and `collect_tool_fault_batch`; the model, which reads the text; `dismiss_caller_input_faults` (`fault_report.py:579`), whose docstring says the detectors file no such fault.

## 9. Implementation

### Q-1: `src/probos/cognitive/swe_harness/tools.py` (base `:1172`, `write_file`, the Constitution rule)

SEARCH:
```python
                return ToolResult(error=f"{refused}. {_WRITE_REFUSAL_NEXT}")  # AD-1361 (AD-1344 rule): write_file names the next action
```
REPLACE:
```python
                return ToolResult(error=f"write_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule): marked, so the two fault detectors skip it; AD-1361: the next action
```

### Q-2: `src/probos/cognitive/swe_harness/tools.py` (base `:1180`, `write_file`, the protected-config rule)

SEARCH:
```python
                return ToolResult(error=f"{refused}. {_WRITE_REFUSAL_NEXT}")  # AD-1361 (BF-911 rule): write_file names the next action
```
REPLACE:
```python
                return ToolResult(error=f"write_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule): marked, so the two fault detectors skip it; AD-1361: the next action
```

### Q-3: `src/probos/cognitive/swe_harness/tools.py` (base `:1269`, `edit_file`, the Constitution rule)

SEARCH:
```python
                return ToolResult(error=f"{refused}. {_WRITE_REFUSAL_NEXT}")  # AD-1361 (AD-1344 rule): edit_file names the next action
```
REPLACE:
```python
                return ToolResult(error=f"edit_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, AD-1344 rule): marked, so the two fault detectors skip it; AD-1361: the next action
```

### Q-4: `src/probos/cognitive/swe_harness/tools.py` (base `:1277`, `edit_file`, the protected-config rule)

SEARCH:
```python
                return ToolResult(error=f"{refused}. {_WRITE_REFUSAL_NEXT}")  # AD-1361 (BF-911 rule): edit_file names the next action
```
REPLACE:
```python
                return ToolResult(error=f"edit_file refused: {refused}. {_WRITE_REFUSAL_NEXT}")  # BF-1127 (#2251, BF-911 rule): marked, so the two fault detectors skip it; AD-1361: the next action
```

### Q-5: `tests/test_ad1361_refusal_next_actions.py` (base `:88-90`, U's docstring)

SEARCH:
```python
    """Each write rule as the tool returns it: the rule's text (marked for the Captain-document rule, as BF-975 left
    it), then the next action. The target is a temporary file, so nothing outside ``tmp_path`` could be written even
    if a refusal were lost."""
```
REPLACE:
```python
    """Each write rule as the tool returns it: the tool's policy mark (BF-975 for the Captain-document rule, BF-1127 for
    the other two), the rule's text, then the next action. The target is a temporary file, so nothing outside
    ``tmp_path`` could be written even if a refusal were lost."""
```

### Q-6: `tests/test_ad1361_refusal_next_actions.py` (base `:101`, U's expected text)

SEARCH:
```python
    base = f"{tool_id} refused: {_RULE}" if rule == "captain_document_write_refusal" else _RULE
```
REPLACE:
```python
    base = f"{tool_id} refused: {_RULE}"  # BF-1127 (#2251): every rule's; this line expected two of the three unmarked
```

### Q-7: `tests/test_search_threads_and_running_code.py` (base `:462`, R14's cases)

SEARCH:
```python
@pytest.mark.parametrize("given", ["probos/security/file_access.py", ".env", "CODEOWNERS"], ids=["package", "dotenv", "document"])
```
REPLACE:
```python
@pytest.mark.parametrize(("given", "rule"), [
    ("probos/security/file_access.py", "Captain document write refused (BF-943"),
    (".env", "Captain document write refused (BF-943"),
    ("CODEOWNERS", "Captain document write refused (BF-943"),
    ("config/standing_orders/federation.md", "Constitution write refused (AD-1344)"),  # BF-1127 (#2251)
    ("credential_vault.json", "Protected write refused (BF-911)"),  # BF-1127 (#2251)
], ids=["package", "dotenv", "document", "constitution", "vault"])
```

### Q-8: `tests/test_search_threads_and_running_code.py` (base `:465-470`, R14's parameters and docstring)

SEARCH:
```python
    vessel: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tool_id: str, given: str,
) -> None:
    """R14 (kills W6, W7): write_file and edit_file answer the documents rule's refusal of a package path, the writer-root
    ``.env`` and a document as ``<tool id> refused: <the rule's text>``. Passed to both detectors as the tools return
    them, two identical refusals in one run give neither a defect; two identical genuine failures of the same tool
    beside them still do (the premise and the control)."""
```
REPLACE:
```python
    vessel: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tool_id: str, given: str, rule: str,
) -> None:
    """R14 (kills W6, W7): write_file and edit_file answer the documents rule's refusal of a package path, the writer-root
    ``.env`` and a document as ``<tool id> refused: <the rule's text>``, and since BF-1127 the Constitution rule's
    refusal (AD-1344) and the protected-file rule's (BF-911) too. Passed to both detectors as the tools return
    them, two identical refusals in one run give neither a defect; two identical genuine failures of the same tool
    beside them still do (the premise and the control)."""
```

### Q-9: `tests/test_search_threads_and_running_code.py` (base `:478`, R14's text check)

SEARCH:
```python
    assert error.startswith(f"{tool_id} refused: Captain document write refused (BF-943"), error
```
REPLACE:
```python
    assert error.startswith(f"{tool_id} refused: {rule}"), error
```

### Q-10: `tests/test_bf911_protected_config_write_refusal.py` (base `:685-687`, T45's expected text)

SEARCH:
```python
    # AD-1361 (#1743 item 2): edit_file returns the rule's refusal followed by the next action.
    answered = (
        f"{refusal}. Do not repeat this call: leave this file as it is, go on with the rest of your task, "
```
REPLACE:
```python
    # AD-1361 (#1743 item 2): edit_file returns the rule's refusal followed by the next action. BF-1127 (#2251): it begins
    # with the tool's policy mark, a "cannot verify" refusal like this one too; this text was expected without the mark.
    answered = (
        f"edit_file refused: {refusal}. Do not repeat this call: leave this file as it is, go on with the rest of your task, "
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2251 (YYYY-MM-DD), BF-1127 -- a correct refusal to touch the Constitution or a protected config file no longer counts as a broken tool.**
- **Cause.** `write_file` and `edit_file` apply three write rules. Only the Captain-document refusal began with the tool's policy mark (`<tool> refused: `), which is how the two fault detectors tell a policy's answer from a failure. An agent that asked twice in one run for the Constitution or a protected file therefore had a fault filed against a tool that did its job.
- **Change.** The four other refusals in `cognitive/swe_harness/tools.py` begin with the mark as well, also when a rule refuses because it cannot verify the path. What is refused, the reason and the next-action sentence are the same. Restart; no UI change, no new setting. Tests: two more cases of R14 in `tests/test_search_threads_and_running_code.py` run the real tools through both detectors, with genuine failures as the control; two tests that expected the unmarked text are updated. Contract `prompts/bf-1127-write-and-edit-refusals-carry-the-policy-mark.md`.
- **Not in this item.** On the opt-in strict broker route a refusal still reaches the detectors as a bare reason code (#1820, bf-972/975 L10). Faults recorded with the old text stay until they are dismissed by hand.
- **The Captain sees.** No new faults on the Bridge for these refusals. The agent reads the same reason with the tool's name in front.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2251 -- BF-1127: every write rule's refusal carries the tool's mark (YYYY-MM-DD, #2251)
- **The rule.** When one of the three write rules (the Constitution, the Captain's documents, protected config and credential files) refuses a call of `write_file`, `edit_file` or `apply_patch`, the answer begins with the tool's id and ` refused: `. The mark is what keeps a policy's answer out of the fault records; the rules' own texts carry none, because writers without a tool id use them too.
- **"Cannot verify" is a refusal, not a failure.** A rule that cannot examine a path refuses the write by design, so that answer is marked as well. The existing WARNING line names the rule that refused and its reason code, the same as for an ordinary refusal; it does not show why the check failed. That cause (the step that failed and the exception's name) is in the text the tool returns.
- **Rejected.** Teaching the detectors the rules' texts: a reworded rule would silently bring the false fault back. One shared helper for all returns: it would change the census of refusals for no change in behaviour.

```

## 10. PR body paragraph

> **BF-1127 (#2251): the Constitution and protected-config refusals of `write_file` and `edit_file` carry the tool's policy mark.** Both tools apply three write rules, and only the Captain-document refusal began with `<tool id> refused: `, the mark by which `detect_tool_defect` and `collect_tool_fault_batch` skip a policy's answer. So two identical, correct refusals of the Constitution (AD-1344) or of a protected config or credential file (BF-911) in one run were filed as a defect of the tool. The four returns now begin with the mark, also for a refusal because the rule cannot verify the path. What is refused, the order of the rules, the log lines, the reason and the next-action sentence are the same. R14 of `tests/test_search_threads_and_running_code.py` gains the two rules: it runs the real tools through the loop's adapter and both detectors, with two genuine failures of the same tool as the control. Two tests that expected the unmarked text now expect the mark, each with the reason inline. Each mutant of the contract's table is detected. No setting, schema or UI file changes. Not in this change: the opt-in strict broker route, where a refusal still arrives as a reason code (#1820, bf-972/975 L10), and faults recorded earlier with the old text. Refs #2251, #1820.

## 11. What this does not change

- **What is refused.** The three rules (`builder_paths.py`, `file_access.py`), their order, their texts and their log lines.
- **The strict broker route (a limit).** With the opt-in strict profile the loop replaces a refused call's output by a reason code, so the mark reaches neither the detectors nor the model. That is entry bf-972/975 L10 of #1820, unchanged.
- **Faults already recorded (a limit).** `dismiss_caller_input_faults` (`fault_report.py:579-629`) dismisses open faults whose text is marked. A fault recorded with the old text is not, so it stays until someone dismisses it.
- **The Word, PowerPoint and Excel writers.** They raise `PermissionError` for the same rules (`skill_framework.py:210-221`, `:270-281`, `:425-436`, `:558-569`). Traced by reading: they answer mesh intents, not tool calls. The only wrapper of a mesh intent as a tool, `_MeshIntentTool` (`agentic_dispatch.py:1593`), is built from `_MESH_TOOL_SPECS` (`:2005`), which names `web_search`, `read_page` and `http_fetch` and no office intent; the detectors read tool results only. So no route from these writers to the detectors was found (A4). How the intent bus reports the exception was not traced.
- **`FileWriterAgent`** (the mesh `write_file` intent) uses the same rules and keeps its own error shape; it is not the tool.
- **The missing-parameter answers** (`path is required` and the like) carry no mark and stay as they are. Two identical ones in one run still count as a defect. **Considered, deferred;** text for #1820: "By reading: `write_file` and `edit_file` answer a missing `path`, `content`, `old_text` or `new_text` without the `_invalid:` mark of AD-1356 S1.2 (`tools.py:1164`, `:1166`, `:1259`, `:1261`), so two identical ones in one run are a same-run tool defect, although the call's input was wrong. Neighbour of bf-972/975 L9."
- **Shared files:** the four tracker files, by top insertion; regenerate the ledger pair after any merge.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#2251`, so `scripts/gen_ad_ledger.py` reads neither as an entry head, as for #2246. No roadmap row. After the merge: close #2251 with the merge commit; on #1820 tick entry **bf-972/975 L9** with a reference to #2251, and add the text of section 11 about the missing-parameter answers after a duplicate search.

## 13. Acceptance criteria

- [ ] The red-before run gave 9 failed and 8 passed; every Q block applied, each SEARCH matched once.
- [ ] `write_file` and `edit_file` mark the refusal of each of the three rules, "cannot verify" included (U, R14, T45).
- [ ] Two identical refusals give neither detector a defect; two genuine failures still do (R14).
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] F1 green on the staged tree; no test changed but the three named.
- [ ] `git diff` of `tools.py` shows four changed lines and nothing else.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #2251 closed after the merge and the entry on #1820 ticked.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 12 `Q-` headings in document order (Q-1 to Q-10, Q-K1, Q-K2): 12 SEARCH/REPLACE blocks, no new file. Blocks per file: `tools.py` 4, `test_ad1361_refusal_next_actions.py` 2, `test_search_threads_and_running_code.py` 3, `test_bf911_protected_config_write_refusal.py` 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 4; C2 4. Placeholders: the date in C2 (2). New test functions 0; existing test functions changed 3; new nodes 4 (R14 from 6 to 10). Mutants 6, no-op controls 2. Scripts outside the repository: 0.

**Against v1:** text only; no code or test block, SEARCH text, count, mutant or section number changed.
- Header: the **Revised by:** line is new; **Status:** says v2 and that its author executed nothing.
- Section 2, the paragraph on the option rejected for D2, last sentence: what the WARNING names, and where the cause is.
- Section 8: the heading says round 2; property (g) states the exact claim about a "cannot verify" refusal; the first accepted effect no longer says that the WARNING reports the host problem.
- Q-K2, REPLACE, the entry "Cannot verify" is a refusal, not a failure: its last sentence is replaced by two (the line count is unchanged).
- Section 16, blind spot (2): the same qualification.
- This list.
- Read to confirm the finding: the four WARNING lines are constant texts (`tools.py:1171`, `:1179`, `:1268`, `:1276`); the stage and the exception's name are only in the returned text (`builder_paths.py:145-149`, `:251-255`; `file_access.py:556-560`).

## 14. Verified Against Codebase (2026-12-24; `8ec495e93`, this worktree)

```
src/probos/cognitive/swe_harness/tools.py:1167-1180    write_file: the three rules in order; :1172 and :1180 unmarked, :1176 marked
tools.py:1264-1277                            edit_file: the same; :1269 and :1277 unmarked, :1273 marked
tools.py:473-476                              _WRITE_REFUSAL_NEXT; :83 the logger line; one occurrence each of N1's and N2's Old
tools.py:1389-1411,1459-1461                  apply_patch: the three rules, and one marked return for them
src/probos/tools/protocol.py:94-115           the two marks and is_caller_input_error
src/probos/fault_report.py:392-416            detect_tool_defect skips a marked result, then counts (tool, text) pairs
src/probos/fault_detection.py:266,286-317     collect_tool_fault_batch: the same-run count first, then the mark, then the noise filter
src/probos/fault_report.py:579-600            the start-up sweep: only a marked text of an open fault
src/probos/tools/executor.py:335-365          the category signatures: none occurs in "write_file refused: " or "edit_file refused: "
src/probos/cognitive/agentic_dispatch.py:2211-2229     classify_tool_fault_error: exact host texts, then classify_tool_error
src/probos/cognitive/agentic_dispatch.py:4688,4727; swe_harness/native_builder.py:207   the routes that run the detectors
src/probos/cognitive/builder_paths.py:137-209 the Constitution rule: refused, or "cannot verify", all one text to the caller
builder_paths.py:216-255,452-508              the Captain-document list and rule; "cannot verify" included
src/probos/security/file_access.py:74-77,552-617       the protected names, the texts and the rule
tests/test_ad1361_refusal_next_actions.py:82-104       U: the six nodes and the pinned text
tests/test_search_threads_and_running_code.py:240-256,447-494   the vessel scenario, _outcome, R14; "#1806" is in _BUILT, so no xfail
tests/test_bf911_protected_config_write_refusal.py:661-692      T45: outcomes == [answered, answered]
tests/test_ad1344_constitution_write_refusal.py:528-609; test_bf911...:508-600; test_bf943...:725-775   substring checks only
tests/test_ad1361_refusal_next_actions.py:52-61,168-185         the census counts returns, not texts
pyproject.toml:194,209                        asyncio_mode auto; the default addopts, overridden by -n 0
PROGRESS.md:1-2; DECISIONS.md:11-12           the two tracker anchors, one occurrence each
.github/agents/orchestrator.agent.md:176,181  Broad-gate currency; Selected gate status: not in effect
```

**Executed while drafting.** Nothing of the product and no pytest: file reads, repository searches, `git show`, `git status`, `gh issue view` and line counts. No scratch script was written. Every count (17 nodes, 9 red before, the mutant cells) comes from reading the tests. The function counts of section 7 come from counting `def test_` lines.

## 15. Absence Verified (2026-12-24)

```
A1  CLAIM: no test but U and T45 pins an unmarked text of the four returns
    RUN:   rg -o "Do not repeat this call|say in your reply what change|write refused" over tests; rg "\.error\b|WriteFileTool|EditFileTool"
           over test_ad1344... and test_bf911...; rg "startswith\(|error ==" over test_bf943...
    FOUND: the write sentence in test_ad1332_s1_apply_patch.py:45-46 (apply_patch, already marked), test_ad1361...:33-34 (U) and
           test_bf911...:687-688 (T45). "write refused" in test_ad1332_s1...:563-571 (apply_patch), test_bf911...:797,
           test_search_threads...:478 (R14) and two unrelated files. The other refusal checks ask "_AD in" or "_BF in"
    HOLDS: yes, by search; F1 and the gate are the check by execution
A2  CLAIM: no golden file, corpus, script, setting, document or UI source holds these texts
    RUN:   rg -l "Do not repeat this call|write refused \(|write_file refused|edit_file refused" over ui/src, ui/tests, config, scripts,
           .github and docs; the same words over tests/ with every file type (A1)
    FOUND: none
    HOLDS: yes
A3  CLAIM: no file pins the source text or a line number of the four lines
    RUN:   rg "swe_harness[/\\\"', .]+tools|tools\.py" over tests, scripts, config, src, ui, .github; rg "swe_harness[./]tools" over
           docs/development; rg "AD-1344 rule|BF-911 rule" over src, tests, scripts, config, docs, prompts
    FOUND: censuses keyed by file and scope (ad1346 fixtures, test_ad1344...:734-783, test_bf911...:949-951, test_bf943...:59-61),
           guard_name_allowlist.txt:22-23 (other names), a comment in test_ad1332_s2...:943, one flake record, one document, and old prompts.
           bf-mutation-corpus-v1.json names no swe_harness/tools line
    HOLDS: yes, by search; the files that read the source are in F1
A4  CLAIM: no office intent is offered as a tool, so its PermissionError reaches no detector
    RUN:   rg -l "docx_|pptx_|xlsx_" over src/probos and config; rg "_MeshIntentTool\(|_MESH_TOOL_SPECS" over src/probos;
           rg "detect_tool_defect\(|collect_tool_fault_batch\(|observe_completed_tool_run\(" over src/probos
    FOUND: skill_framework.py and dm/artifact_extractor.py only; one construction from _MESH_TOOL_SPECS (three names, none of them
           office); the detectors run on a tool loop's outcome
    HOLDS: yes for the repository's code; a tool that an operator adds at run time was not considered
A5  CLAIM: nothing else marks these refusals or already repairs this
    RUN:   rg "POLICY_REFUSAL_MARK|is_caller_input_error" over src; rg "write_refusal" over src; rg "BF-1127|bf1127" over src, tests,
           scripts, config, docs and prompts
    FOUND: the definition, the two detectors and the sweep; in tools.py the three rules are called only by write_file, edit_file and
           apply_patch; BF-1127 nowhere
    HOLDS: yes
```

**Not verified:**
- Anything by execution: the red-before run, F1, F2, the mutation table, the broad gate; #1820's probe was not rerun.
- The number of nodes F1 collects.
- The live vessel: whether a fault with the old text is recorded there, and whether it runs the strict profile.
- How the intent bus reports the office writers' `PermissionError`.
- The unmerged branches of the other lane.

## 16. Prior Art and Blind Spots

- **Internal.** BF-948 gave the mark its meaning, a policy's decision and never the tool's own failure; kept. BF-975 marked the neighbour and recorded this entry. AD-1361 added the next action and its census; kept. AD-1332 S1 marked `apply_patch` from the start, so this brings the two older writers in line. BF-1010's sweep relies on the detectors filing no such fault.
- **External.** None searched: this is ProbOS's own fault bookkeeping, with no outside analogue. No row of `docs/research/reference-projects.md` was examined or updated.
- **Blind spots, each decided.** (1) The exact-text test T45, which the consult missed: Q-10. (2) A refusal that hides a host problem ("cannot verify"): accepted, D2; the WARNING stays, but it names only the rule that refused and its reason code, and the cause is in the text the tool returns. (3) A path that itself contains a category word, such as `denied`, already changes the tool-error category; the mark adds no such word, so categories stay. (4) An agent that ignores the refusal and repeats it forever no longer produces a fault: right, since the tool is sound; the loop's step limit still ends the run. (5) The strict route, the old faults and the office writers: section 11. (6) The missing-parameter answers: considered, deferred, section 11.
