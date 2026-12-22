# AD-1332 S1 (#1535): the Apply Patch tool, its gate parity and its guidance

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: after F1 (1 failed: the AD-1200 pinned base), Q-37 and Q-38 normalise that test's native requests as Q-35/Q-36 do; Q-39 and Q-40 date the Codex and Aider rows of `docs/research/reference-projects.md` (C1 now 21 paths); census item 11 records the whole-repository search for request, tool and prompt pins.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: after review round 1 (ten findings), the write rules judge every path under both roots (the checkout and Write File's `<checkout>/src`); the undo walks each path again; every file read is checked as UTF-8 and a move reports its endings and BOM; a failed replace removes its own temporary file or names it; a file target that is another target's directory is refused; the undeclared-parameter answer is marked; the strict broker's denial is a never-ran refusal (`agentic_dispatch._NEVER_RAN_REFUSALS`, Q-41 to Q-43, C1 now 23 paths); the BOM counts in a decode offset; the description states the patch bound; `_Operation.line` is deleted. Census items 4 and 10 re-counted, item 12 added; T3b, T11b, T14e, T21b new, T8, T9, T12, T17a, T17b, T17d extended (35 functions, 86 cases); M37 to M47 new, M23 and M34 to M36 re-anchored.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: after review round 2 (six findings, one P1), every file a patch reads passes `read_file`'s read policy (`file_access.ReadFloor`, imported by the new Q-44) before it is read; an undo makes a file the call created writable before removing it; the temporary name is `.apply_patch-<hex>.tmp`; a path component ending in a space or a dot is refused in planning (D2's claim about `os.path.abspath` corrected); patch text that does not encode as UTF-8 is `apply_patch_invalid:`; section 7's Windows expectation reads all mutants killed. Census item 13 added; T3c, T3d, T22, T23, T24 new and T3b's temporary-name pattern rewritten (40 functions, 96 cases); M48 to M53 new, no earlier anchor moved; C1 stays at 23 paths, F1 at 35 files.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: after review round 2, finding 7, a line led by a space, `-` or `+` is never read as the end-of-file or end-of-patch line (D5): `_hunks` and `parse_patch` compare those two with `str.rstrip`. T11 and T17c gain one case each (40 functions, 98 cases); M54 and M55 new, no earlier anchor moved; C1 and F1 unchanged.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22: after review round 3 (four findings; the round-three brake decided rescope), the last line of a patch is compared with `str.strip` again, as the first is (finding 2; the end-of-file check keeps `str.rstrip`); on Windows a read-only file is refused in planning as a delete or a move's source (`_check_removable`), and the undo makes no file writable (finding 3: round 2's mode change in `_restore` is removed); `_plan` checks and claims every path and move destination before it reads any file (finding 4); Q-K1's count matches section 6 (finding 1). T3c rewritten (2 cases), T3e, T3f, T17g, T25 new, T17c loses its cut-short case (44 functions, 106 cases); M49 and M55 re-anchored, M56 new (56 mutants); C1 and F1 unchanged.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22: v6 (review round 4, finding 1) states the planning reorder's effect on answers in full (section 6, D3 step 2); no code, test, tracker or count change.
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. Expected values were derived by reading; the oracle and the mutation campaign run later, and a value that differs is a hard stop to the Architect. **Owning issue:** #1535 (slice S1 of two; S2 is the per-turn net diff). Commit bodies end with `Refs #1535.`
**Base:** main `b041719fe5a6a61822c10997065ebaa51c3d8f10` (tree `8a59fdf3`). Every line number, SEARCH anchor and count below was taken with the Grep and Read tools on the clean checkout `G:\tmp\main-read-b041719fe`, not in the draft worktree.
**Number:** AD-1332 is the issue's assigned number (title of #1535; `docs/research/codex-harness-absorption.md:36-37`). The orchestrator ran `scripts/ad_ceiling.py` at 20:56Z (ceiling AD-1433). This call checked: no file under `prompts/` names AD-1332.
**Kind:** one slice: one new engine module, six changed source files, one new test file, rewrites in thirteen test files and one census table, two reference-project rows, two trackers. One Diff Reviewer round (GPT, security focus) over the whole candidate, one gate, one PR.
**Text:** every hand-authored addition (code, comments, docstrings, test strings, tracker entries, commit and PR text) is ASCII. No added prose line holds the three banned stems.

## 1. Problem and stale premises

`Edit File` changes one string in one file per call and `Write File` one whole file, so a change across several files or hunks costs one model round trip per edit and can stop half-applied. Codex's `apply_patch` takes one multi-file patch and computes every change before writing (`docs/research/codex-harness-absorption.md:36`). This slice adds that tool (issue decisions 1, 3, 4; acceptance lines 1-4 and 6).

**Stale premises in the issue body: build from this list, not from the issue text, where they differ.**

| # | Issue says | Live code (b041719fe) |
|---|---|---|
| P1 | `Edit File` is at `swe_harness/tools.py:978` | `WriteFileTool` is at `tools.py:1122`, `EditFileTool` at `:1214`. Line 978 is in the docstring of `_exception_kind` (`:974-986`). |
| P2 | Path validation lives in `execution/workspace.py` | That module holds the per-agent `WorkspaceManager` (`workspace.py:323`); Write and Edit File never call it (`tools.py:359` imports it only for the AD-1240 read path, `_workspace_result_path` at `:353`). They join a relative path to `_PROJECT_ROOT`, pass an absolute path as is (`:249-252`), then apply three refusals (`:1166-1177`, `:1263-1274`). |
| P3 | The tool goes through a consensus gate | No consensus seam exists on the native-tool path (`publish_finding_tool.py:13`). Under `swe_harness/` the only `consensus` hits are Write File's description string (`tools.py:1128`) and a comment (`agentic_loop.py:2316`); `tools/executor.py` has none. |
| P4 | AD-1316 classification as `filesystem` | The effect broker is off by default (`config.py:3898`) and strict-only (`:3919-3922`). The class is chosen by tool-id literal (`effect_broker.py:336`), the adapter by concrete class name (`effect_adapters.py:355-358`); any other class falls to `_OpaqueEffectAdapter` (`:369`), class `tool`, no target authorization. |
| P5 | Edit File preserves line endings | On the default path Edit File reads with `read_text` and writes with `write_text` (`tools.py:1303`, `:1327`; Write File `:1197`): newlines are translated, so endings are not preserved today. Only the strict path works in bytes (`:1301`, `:1323`). |
| P6 | Refuse paths outside the workspace (`_PROJECT_ROOT` in the plan) | `tools._PROJECT_ROOT` is `<checkout>/src` (`tools.py:83`, `parents[3]`; pinned by `test_bf943_captain_document_write_refusal.py:176-178`). Confining a patch there would refuse `tests/` and `docs/`. The native build works at the checkout (`builder.py:50`, `:2580` passes `work_dir=str(builder._PROJECT_ROOT)`, the checkout). **Decision:** the patch root is `tools._PROJECT_ROOT.parent`, the checkout. Still stricter than Write File, which takes any absolute path. **Revision (review round 1, finding 1):** the root decides confinement only. The write rules judge each path twice, with the checkout and with `_PROJECT_ROOT` as their root, because BF-943 protects its entries below its root argument (`builder_paths.py:471-476`): judged against the checkout alone, `src/AGENTS.md`, which Write File refuses, was created and then read as repository guidance. |
| P7 | Symlinks refused "unless policy allows" | No allow setting exists anywhere. The strict path refuses reparse points and multi-link targets (`tools.py:180`, `:198`, `:220-225`); the default path follows links. This tool always refuses a link or reparse point below the root, and adds no setting. |
| P8 | (not in the issue) | The AD-548 blocked-paths pre-hook, on by default (`config.py:3175-3181`, installed at `finalize.py:2216-2217`), reads only the `path` and `file_path` parameters and `run_command`'s command (`policies.py:49-59`). A patch carries its paths inside `patch`, so without a change it would pass the hook unread. S1 makes the hook read every path a patch names (decision D8). |

## 2. Decisions

**D1, interface.** Tool id `apply_patch`, name `Apply Patch`, `ToolType.UTILITY_AGENT`, class `ApplyPatchTool` in `swe_harness/tools.py` (the module the adapter registry keys on). `input_schema` is `{"type": "object", "properties": {"patch": {"type": "string"}}, "required": ["patch"]}`; the bound is in code (`MAX_PATCH_CHARS = 262_144` characters) and in the description, not a schema keyword (no other native tool uses one). The description (`apply_patch.APPLY_PATCH_DESCRIPTION`, under 2,000 characters, pinned by T17a) holds the grammar, the rules and one worked example. Success output is text: a head line and one line per file with its action, its line endings (`lf`, `crlf`, `mixed`, `none`), `BOM kept` when it has one, and each hunk's match level and line (`hunk 2 exact at line 6`). Errors name the file, the hunk and the reason:
- `apply_patch_invalid: <reason>. Nothing was written: read the files again and send the whole patch again.` for the caller's input (format errors, patch text that is not UTF-8 text, a hunk that does not match or matches twice, an add onto an existing file, a missing file, a file target that is another target's directory); an undeclared parameter is `apply_patch_invalid: ` followed by the shared helper's text (`protocol.py:217-222`);
- `apply_patch refused: <reason>. Nothing was written. <_WRITE_REFUSAL_NEXT>` for a policy answer (any of the three write rules, `read_file`'s read policy for a file the patch reads, outside the checkout, a path component that ends in a space or a dot, a link or reparse point, an alternate data stream, a non-UTF-8 file, a file over `MAX_FILE_BYTES`, on Windows a read-only file as a delete or a move's source, and a call arriving with a strict dispatch context);
- `apply_patch failed: <file>: <reason>; the N change(s) already made were undone, so every file is as it was.` for a write failure or a file changed on disk;
- `apply_patch failed: <file>: <reason>; these files could not be restored and are left changed: <list>.` when the undo fails, when a path being undone now goes through a link or reparse point, or when a failed write's own temporary file could not be removed (the list then names that temporary file; logged at ERROR).

**BF-975 mark.** Both fault detectors (`fault_report.detect_tool_defect`, `fault_report.py:337`, its checks at `:401` and `:600`; `fault_detection.collect_tool_fault_batch`, `fault_detection.py:237`, check at `:296`) skip a result for which `protocol.is_caller_input_error(tool_id, error)` holds (`protocol.py:106-115`): the error starts with `<tool id>_invalid:` or `<tool id> refused: ` (`:97`, `:103`). Every input error and refusal of this tool carries one of the two marks; both `failed` forms carry neither, so a real write fault still counts. One intended difference from Write File: Write File marks only the Captain-document refusal (`tools.py:1173`) and leaves the constitution and protected-file refusals unmarked, recorded as limit L9 of `prompts/bf-972-975-search-threads-and-running-code.md:172`, not as a design. This tool marks all three as the protocol defines the mark (`protocol.py:99-102`). The refusal itself is identical. **Revision (round 1, findings 6 and 7):** the shared undeclared-parameter answer (`protocol.py:217-222`, unmarked) is returned behind `apply_patch_invalid: `. The strict broker's denial never reaches the tool: the executor turns it into `ToolResult(error="patch_targets_unsupported")` (`executor.py:906`), and a reason code cannot carry a mark (`authority.py:109`, checked at `:1775` and `:2493`), so the code joins `agentic_dispatch._NEVER_RAN_REFUSALS` (`:346-350`), which the strip in front of both detectors drops (`:2257`, `native_builder.py:192`, `agentic_dispatch.py:4662`).

**D2, the root and the path rules (no allow setting).** For every path the patch names, a move's destination and a delete's file included, in this order: a NUL character or a `:` after the drive (an alternate data stream) is refused; a component of the path as written (split on `/` and `\` after the drive) that ends in a space or a dot, other than `.` and `..`, is refused on every platform (**revision, review round 2, finding 4:** this draft said `os.path.abspath` drops trailing dots and spaces; on Windows it calls `nt._getfullpathname`, Win32 `GetFullPathNameW`, after `normpath`, `ntpath.py:538-541`, which drops them from the last component only, so `fresh /child.txt` kept an inner `fresh ` that the ancestor check saw as another name than `fresh` while the file system merged them; refusing the spelling makes every later comparison, the ancestor, duplicate, below-checkout, write-rule and link checks, see one spelling per name); the path is made absolute against the checkout (`os.path.abspath`); the three write rules run on that absolute path in Write File's order (AD-1344 constitution, BF-943 Captain document, BF-911 protected file), each rule twice, first with the checkout and then with `_PROJECT_ROOT` (`<checkout>/src`, Write File's root) as its root, so a path either root protects is refused; the tool calls each rule once per root, as the three rules' signatures stay as they are (a relative path, an absolute path and a move's destination are judged alike, all made absolute first); the path must lie strictly below the checkout; then every existing component below the checkout is examined with `os.lstat`, and a link or reparse point (`S_ISLNK`, or bit `0x400` of `st_file_attributes` read through `getattr`) is refused, as is a non-directory above the last component. The rules receive the absolute path so they judge exactly what the engine writes (Write File gives them the text it received, relative to `<checkout>/src`).

**D3, atomicity.** Algorithm (`apply_patch.apply_patch_text`):
1. Parse the whole patch (`parse_patch`). Nothing is read from disk. Patch text that does not encode as UTF-8 (a surrogate code point, which a model's JSON can decode from an escape) is `PatchInvalid` here, before planning (review round 2, finding 5); every path, added line, hunk line and anchor is a part of that text, and file text is decoded strictly, so nothing that reaches `write_atomic` can fail to encode.
2. Plan (`_plan`), in two passes. First, in patch order, each operation's path and then its move destination are checked (D2) and claimed (`claim_both`): refuse a path named twice (compared with `os.path.normcase`), a path that lies below another path of the patch (one would have to be the other's directory), and more than `MAX_FILES = 64` paths. No file is read in this pass, so a path any D2 check refuses, a move destination included, is refused before the read policy is asked or a byte is read, whatever the files hold (review round 3, finding 4: v4 read and decoded a move's source before checking its destination). Every refusal of this pass therefore precedes every answer of the second pass, the existence checks and hunk failures included (review round 4, finding 1). Then, in patch order: an add's path must be absent; ask the read policy for each updated, moved or deleted file before reading it (`refuse_read`, which the tool backs with `file_access.ReadFloor`, the policy `read_file` applies; a refusal is `PatchRefused` naming the file and the policy, never content: review round 2, finding 1); read each such file once into memory (`_snapshot`: regular file only, at most `MAX_FILE_BYTES = 8_388_608` bytes) with its SHA-256 and permission bits; on Windows refuse a delete's file or a move's source whose permission bits lack `stat.S_IWRITE` (`_check_removable`, `PatchRefused`: Windows does not remove a read-only file, so the step could never complete, and the engine changes no pre-existing file's mode; review round 3, finding 3; on POSIX nothing is refused, as removing a file needs only a writable directory); decode it (`_decoded`, D4) whatever the operation; match every hunk against the snapshot (`_updated`); compute every file's new bytes. Held in memory: the patch text, and for each touched file its snapshot and its new bytes.
3. Apply (`_apply`): writes in patch order (updates in place, adds, move destinations), then deletes in patch order (deleted files, moved files' old names). Before each step `_still_as_matched` walks the path again and re-hashes the file (or checks a new path is still absent); a difference stops the run. Each write goes to a new temporary file `.apply_patch-<uuid4 hex>.tmp` (49 characters, whatever the target's name: review round 2, finding 3) in the target's directory (created with mode `"xb"`), takes the old file's permission bits, and is moved over the target with `os.replace`; a failed step makes its own temporary file writable again (it may carry a read-only mode by then) and removes it, and if that removal fails, `TemporaryFileLeft` names the file and the call ends in `PatchRestoreError`, never in "every file is as it was". The target's own permission bits are never changed.
4. On any exception in step 3, `_restore` undoes the steps already done, last first, walking each path again first (`_check_components`): an update or delete is rewritten from its snapshot through the same temporary-file path, an added or moved-to file is removed, and the undo changes no file's mode (review round 3, finding 3: round 2 made such a file writable first, and a path swapped for a hard link to another file then changed that file's mode; step 2's Windows refusal means a moved-to file is never read-only there, so the only mode change left is `write_atomic`'s on its own temporary file), a file that cannot be removed is listed, and a path that now goes through a link or reparse point is not followed but listed. If every undo succeeds the call raises `PatchFailed`; if any fails, `PatchRestoreError` names every file left changed.
What an undo cannot restore is written in the module docstring (Q-1): an outside change between the last hash check and the replace; a directory created for an added file; the identity of a written file (`os.replace` installs a new file: another hard link, alternate data streams, owner and ACL entries are not carried over; permission bits are); a process killed mid-write. A Windows sharing violation on `os.replace` (the target open in another process without delete sharing) is a `PermissionError`: the patch fails, the earlier steps are undone, the error carries the exception text; no retry (the model can resend). The time-of-check gap between plan and write is narrowed by the re-walk and the re-hash in step 3 and is removed only by the strict route's locks, which a later slice adds.

**D4, bytes, endings, encoding.** Every file the patch reads (updated, moved or deleted) is decoded as UTF-8 after an optional BOM is set aside; a decode error is a refusal naming the byte offset in the file, the BOM counted. A move without hunks keeps its bytes and reports the file's endings and BOM. Lines are split on LF keeping each line's own ending (CRLF, LF or none for an unbroken last line). Hunk lines are compared by their text only. An untouched line keeps its bytes; a context line keeps the file's own text and ending (so a trailing-whitespace match does not rewrite it); an added line takes the ending most lines use (CRLF only when CRLF lines outnumber LF lines, so LF on a tie or with no line break). A file that had no last line break keeps none; a file that had one keeps one. The BOM is put back. An added file is LF text with no BOM. The patch text's own CRLFs are read as LF before parsing.

**D5, grammar and fuzzy bound.** The Codex envelope and headers: `*** Begin Patch`, `*** Add File: <path>` followed by `+` lines, `*** Delete File: <path>`, `*** Update File: <path>` with an optional `*** Move to: <path>` on the next line and hunks, `*** End Patch`. A hunk opens with `@@` or `@@ <anchor>` (the first may be implicit) and holds lines starting with space, `-` or `+`; an empty line inside a hunk is an empty context line unless only blank lines remain before the next header or the end; `*** End of File` after a hunk anchors it at the end of the file. **Revision (review round 2, finding 7, narrowed by review round 3, finding 2):** inside a hunk or an added file's body a line is a directive or header only when its first character is the directive's own `*` (trailing whitespace ignored), so a line led by a space, `-` or `+` is a hunk line whatever its text: the end-of-file check compares `str.rstrip`, not `str.strip`; the header, move and `@@` checks already compare the line's own first character. The first and the last line of the patch are compared with `str.strip`, whitespace ignored on both sides, so a frame line led by a space or a tab still opens or ends the patch (v4 compared the last line with `str.rstrip` and so refused such a last line on every patch). Known limit: a patch cut short exactly after an update hunk's context line whose text is `*** End Patch` reads that line as its end and applies without the lost tail (section 17). Matching: exact, then trailing whitespace ignored (`str.rstrip`) on both sides; nothing looser. At the first level with any match, more than one match fails with every place named (up to five); an anchor is matched the same way and the hunk is searched after it. Hunks of one file apply in order from where the previous hunk ended. A hunk with no context lines inserts at that point, or at the end with `*** End of File`.

**D6, strict broker.** `_ApplyPatchEffectAdapter` in `effect_adapters.py`, chosen by module `probos.cognitive.swe_harness.tools` and class name `ApplyPatchTool`: effect class `filesystem`, adapter kind `opaque` (so the executor never hands the tool a single strict target, `executor.py:880-882`, and the broker asks no single-target authorization, `effect_broker.py:259`), idempotency `non_idempotent`, retry `blocked`, `denial_reason=APPLY_PATCH_DENIAL_REASON` (`"patch_targets_unsupported"`): the broker records the denial and never invokes (`effect_broker.py:525-546`). The executor returns it as `ToolResult(error="patch_targets_unsupported")` (`executor.py:906`) with `effect_outcome` `denied`; the code is a member of `agentic_dispatch._NEVER_RAN_REFUSALS` (Q-41, Q-42), so neither fault detector counts it, and the structured reason stays as it is in the result text, its `reason_code` metadata (`executor.py:914`) and the authority's record. `_classify` also names `apply_patch` a filesystem effect (`effect_broker.py:336`) for a broker without `prepare_tool`. The tool itself refuses a call that arrives with `_effect_dispatch_context` in its context. The coverage report `effect_coverage_report` (`effect_broker.py:110-134`) is not edited.

**D7, guidance.** The grammar lives in the tool description. `_HARNESS_TOOL_IDS_BUILD` gains `apply_patch` after `write_file` (`native_builder.py:47-57`); the inline prompt gains one sentence after "for new files." (`:261-262`): ``Prefer one `apply_patch` call per logical change over many `edit_file` calls; it changes several files at once, all or nothing.``

**D8, blocked paths.** `make_blocked_paths_hook` adds, for `apply_patch`, every path that `apply_patch.patch_paths(params["patch"])` finds: each line starting with one of the four header strings, read line by line without checking the rest of the format (so a patch that does not parse is still screened). The match stays a substring match, as for Write File.

**D9, no DECISIONS restatement in code.** The decisions are recorded in `DECISIONS.md` (Q-K2): grammar, fuzzy bound, root and no-allow path rule, the adapter that refuses at prepare.

**Rejected heavier designs (one line each).** A unified-diff grammar beside Codex's: doubles the parser and tests, and line numbers are what models get wrong. Full strict-broker support now: needs multi-target authorization and locking in `authority.py`; the issue does not need it for S1 (off by default). A retry loop on sharing violations: the model can resend, and a retry widens the time-of-check gap. Offloading the result text through AD-1240: the result is a few lines per file. Running the engine in a thread: cancellation would leave writes running after the call returned; it runs on the loop as Write File does, bounded by `MAX_FILES` and `MAX_FILE_BYTES`.

## 3. Gate parity (each line is an acceptance item with its test)

- [ ] `write_perms` rank map (`tools.py:1543-1548`) applied at registration (`:1582`): `(ApplyPatchTool(runtime), write_perms)` in `entries` (Q-6). T13; mutant M21.
- [ ] The three refusals on every path (`tools.py:1166-1177`, `:1263-1274` for Write and Edit File): `ApplyPatchTool._write_rule_refusal` calls `constitution_write_refusal`, `captain_document_write_refusal`, `protected_write_refusal` in that order for every path, including a move's destination and a delete's file, each rule with the checkout and with `_PROJECT_ROOT` (Write File's root) as its root, so the protected set is the union of both. T8 (12 cases, the doubles record each root), T9 (3, one a Captain document below `src/`); mutants M9, M34-M37.
- [ ] Refusal outside the checkout and through any link or reparse point, no allow setting, at plan time, before each write and before each undo. T5 (4), T6 (3), T21, T21b; mutants M5-M7, M32, M38.
- [ ] Every file read (update, move, delete) is UTF-8; the offset counts the BOM; a move reports endings and BOM. T11b, T12 (4); mutants M15, M39, M40, M45.
- [ ] A failed replace leaves no temporary file, or names it. T3b (2, Windows); mutants M41, M42.
- [ ] A file target that is another target's directory is refused in planning. T17d; mutant M43.
- [ ] Alternate data stream refused. T7; mutant M8.
- [ ] Effect-broker class by tool-id literal (`effect_broker.py:336`). T14d; mutant M24.
- [ ] Dedicated adapter by concrete class name (`effect_adapters.py:355-358`), refusing at prepare; an unregistered class of the same name falls to `_OpaqueEffectAdapter` (`:369`), so the branch is required. T14a, T14b, T14c; mutants M22, M23.
- [ ] Tool tier: unlisted, so critical (`test_ad1356_s2_tool_effect_table.py:93-119`); `effect_tiers` is not edited. T15.
- [ ] Parallel allowlist: `apply_patch` stays off `PARALLEL_SAFE_TOOL_IDS` (`agentic_loop.py:157`), and off plan mode. T15.
- [ ] The tool refuses a call carrying a strict dispatch context. T16; mutant M20.
- [ ] AD-548 blocked paths read every path the patch names. T20 (4); mutant M25.
- [ ] Refusals and input errors carry the BF-975 marks, the undeclared-parameter answer included, and two of them in one run are neither a same-run defect nor batch evidence; failures do not. T2, T4, T5, T8, T17b; mutant M44.
- [ ] The strict broker's denial, through the real broker, executor and authority, is dropped as a never-ran refusal before both fault detectors; the raw run would count it. T14e; mutant M46.
- [ ] The description states the patch bound. T17a; mutant M47.
- [ ] Round 2, finding 1: every file the patch reads (an update's, a move's source, a delete's) passes `read_file`'s read policy (`file_access.ReadFloor`, composed once per call) before a byte of it is read; across the executor a file `read_file` refuses is refused as all three, marked, neutral for both detectors. An add's path and a move's destination are written, not read: the write rules judge them. T22 (3); mutants M48, M53.
- [ ] Round 2, finding 2, as rescoped by round 3, finding 3: on Windows a read-only file is refused in planning as a delete or a move's source, marked, before any write; on POSIX such a move applies and keeps the mode; the undo changes no file's mode, so a path swapped for a hard link to another file leaves that file's mode as it was. T3c (2, Windows), T3e (POSIX), T3f; mutant M49.
- [ ] Round 2, finding 3: the temporary name does not depend on the target's name. T3d, T3b; mutant M50.
- [ ] Round 2, finding 4: a path component ending in a space or a dot is refused in planning, before any write starts. T23 (4); mutant M51.
- [ ] Round 2, finding 5: patch text that does not encode as UTF-8 is marked caller input, across the executor and both detectors. T24; mutant M52.
- [ ] Round 2, finding 7: a context line whose text is `*** End of File` is a context line. T11; mutant M54.
- [ ] Round 3, finding 2: the first and the last line are compared with whitespace stripped on both sides, so an add-only or a delete-only patch whose last line is led by a space or a tab applies. T17g (4); mutant M55.
- [ ] Round 3, finding 4: every path and move destination passes D2's checks and is claimed before any file is read; a malformed move destination is the component refusal whatever its source holds, and the read policy is asked about no file. T25 (2); mutant M56.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #1535.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-137` matches.

0. **C0, the contract.** Subject: `Build prompt for the apply_patch tool of #1535, slice 1`. Path: `prompts/ad-1332-s1-apply-patch-tool.md`.
1. **C1, the change and its tests.** Apply Q-1 to Q-44. **Then `git add` the 23 C1 paths before running F1:** the AD-1344 write-site census lists tracked files with `git ls-files` (`test_ad1344_constitution_write_refusal.py:796-802`), so an unstaged `apply_patch.py` makes Q-29's three rows stale and fails T35. Run F1 and F2 (section 8). Subject: `apply_patch: one multi-file patch per call, all or nothing, under the write rules (#1535)`. Body: a new native tool applies a Codex-format patch (add, update with hunks, move, delete) after every path is checked and every hunk matched against byte snapshots; files are written through a temporary file and os.replace, deletes last, and a failure undoes what was done; line endings, BOM and last line break kept, non-UTF-8 refused; paths stay below the checkout, cross no link, reparse point or stream (walked again before each write and each undo), and pass the three write rules of write_file under both the checkout and write_file's root; every file a patch reads passes read_file's read policy first; a path component ending in a space or a dot and patch text that is not UTF-8 are refused as caller input; every path and move destination is checked before any file is read; on Windows a read-only file is not deleted or moved, and an undo changes no file's mode; write_file's permission ladder; the strict broker refuses it at prepare, and that denial is a never-ran refusal for the fault detectors; the blocked-paths hook reads the paths a patch names; the native build offers it with one line of guidance; 44 new test functions (106 cases); counts, censuses and pins in thirteen test files and the file-write census table updated; the Codex and Aider rows of the reference-project list dated. Paths: `src/probos/cognitive/swe_harness/apply_patch.py`, `src/probos/cognitive/swe_harness/tools.py`, `src/probos/cognitive/swe_harness/policies.py`, `src/probos/cognitive/swe_harness/native_builder.py`, `src/probos/execution/effect_adapters.py`, `src/probos/execution/effect_broker.py`, `tests/test_ad1332_s1_apply_patch.py`, `tests/test_ad544_native_tools.py`, `tests/test_ad1200_repository_instruction_wire.py`, `tests/test_ad1240_tool_result_delivery.py`, `tests/test_ad1356_s1_recovery_reads.py`, `tests/test_ad1356_s2_tool_effect_table.py`, `tests/test_ad1361_refusal_next_actions.py`, `tests/test_ad1346_admission_file_write_census.py`, `tests/fixtures/ad1346_file_write_census.py`, `tests/test_ad1344_constitution_write_refusal.py`, `tests/test_bf943_captain_document_write_refusal.py`, `tests/test_bf911_protected_config_write_refusal.py`, `tests/test_ad1320_agentic_budget_awareness.py`, `tests/test_ad1152_agentic_correlation.py`, `docs/research/reference-projects.md`, `src/probos/cognitive/agentic_dispatch.py`, `tests/test_ad1156_plan_execute_mode.py` (the last two added by the round-1 repair: finding 7's never-ran member and the one test that pins that set exactly).
2. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then run F3. Subject: `Trackers: the apply_patch tool, slice 1 (#1535)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **One Diff Reviewer round over the whole candidate** (GPT `Diff Reviewer`, security and data-integrity focus: section 8), then the gate, then the PR.

**May not:** edit `effect_tiers.py`, `agentic_loop.py`, `authority.py`, `executor.py`, `builder_paths.py`, `file_access.py`, `config.py`, Write or Edit File's code, the AD-1179 golden or its three guard files, the AD-1152 golden JSON, the AD-1200 golden JSON (`tests/fixtures/ad1200_no_instructions_golden.json`), or any existing test other than the thirteen files and the census table named in C1. In `agentic_dispatch.py` only Q-41 and Q-42 (one import line, one set member); `effect_broker.py` only Q-9; the fault detectors not at all.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a new or rewritten test whose result differs from section 6; a mutant marked killed in section 7 that survives; any F1 test red outside the new file and the rewrites; `test_default_off_matches_pinned_base` reporting any key but the two Q-35/Q-36 handle; `test_no_instructions_actual_requests_match_pinned_base` red after Q-37/Q-38; T14e's executor result other than `error == "patch_targets_unsupported"` with `effect_outcome` `denied` (the `strict_runtime` authority answering first, with another reason, is a premise failure, not a test to rewrite); T3b, T3c or T3f skipped on the Windows host (T3f skips itself only when `os.link` fails in its setup probe: the host's file system makes no hard link, a premise failure; T3e is skipped there by design); T22's `read_file` premise answering anything but `read_file refused: `, or a T22 or T24 call answered by the executor or registry itself (a permission or hook refusal) instead of the tool (premise failures of the `_executor` wiring, not tests to rewrite); T3d erroring at its own setup write (the host refuses long paths: a premise failure).

## 5. Check: the consumer census (Grep tool on `G:\tmp\main-read-b041719fe`, whole `src/` and `tests/`)

1. **`register_native_swe_tools`** over `tests/`: 31 lines in 11 files (ad1200 2, ad1240 3, ad1328_s2a 4, ad1328_s2b 3, ad1356_s1 3, ad1356_s2 3, ad544 4, bf890 4, bf910 1, bf943 2, bf965 2), matching the orchestrator's count. Six lines assert a count of 12: `test_ad1200_repository_instruction_wire.py:124`, `test_ad1240_tool_result_delivery.py:703`, `:4222`, `test_ad1356_s1_recovery_reads.py:35`, `test_ad1356_s2_tool_effect_table.py:67`, `test_ad544_native_tools.py:131` (Q-16 to Q-21 make each 13). None pins a tool-id set except `test_ad544:133-138` (Q-16 adds `apply_patch`). The others call it for `run_command` (ad1328_s2a `:602-627`, bf890 `:443-449`), capture its kwargs (ad1328_s2b `:707-728`), or build a registry for a loop (bf943 `:223`, bf965 `:157`); bf910 names it in a docstring. Over `src/`: `finalize.py:2174`, `:2209` (no count check) and its def.
2. **Adapter names** `_EffectAdapterRegistry|effect_adapters|_NativeFileEffectAdapter|_OpaqueEffectAdapter` over `src/` and `tests/`: 17 lines in 10 files; tests: `test_ad1316_governed_effect_broker.py` 1, `test_ad1316_real_effect_routes.py` 1, `test_ad1328_s2a_run_command_tool.py` 2. None enumerates the registry's branches; `effect_coverage_report` is untouched.
3. **`edit_file`** over `src/`: `effect_broker.py:336`, `agentic_loop.py:148` (comment), `native_builder.py:49`, `:261`, and `tools.py` (Edit File's own lines). Every per-tool-id table that names it gets `apply_patch` or is decided: the broker set (Q-9), the build list (Q-13), the prompt (Q-14); the parallel allowlist comment needs nothing.
4. **Gates keyed on a path parameter** (`params.get("path")`, `params["path"]`, `("path", "file_path")` over `src/`): 13 lines (re-counted in the round-1 repair); the only cross-tool gate is `policies.py:49` (D8, Q-10 to Q-12) and the strict adapter `effect_adapters.py:89` (D6); `agent_work_runner.py:199` is `read_file` only; the rest are each tool's or agent's own parameter.
5. **Write-rule censuses** (`callers ==|_EXPECTED_CALLERS|_WRITE_SITES` over `tests/`): AD-1344 `_EXPECTED_CALLERS` (`test_ad1344_constitution_write_refusal.py:732-742`) and `_WRITE_SITES` (`:760-792`, census scope includes `src/probos/cognitive/swe_harness`, `:743-747`); BF-943 `_EXPECTED_CALLERS` (`test_bf943_captain_document_write_refusal.py:59-64`, asserted at `:781`, consistency at `:787`); BF-911 `_EXPECTED_CALLERS` (`test_bf911_protected_config_write_refusal.py:948-957`, asserted at `:991`, consistency at `:1000`). Q-27 to Q-32 add `ApplyPatchTool._write_rule_refusal` to all three and the engine's three write sites to AD-1344's table. `test_ad1343_stop_seam_inventory.py:136` is an unrelated stop-seam census.
6. **File-write census** (`FILE_WRITE_FILES|file_write_files\(\)|file_write_points\(\)` over `tests/`): `test_ad1346_admission_file_write_census.py:164-195` pins 78 files, kinds `System 73`, and per-name counts. The new module adds one file and three points (`open` 24->25 for the `"xb"` temporary file, `replace` 28->29, `unlink` 73->74; `os.chmod`, `mkdir`, `read_bytes` and `handle.write` are not points under `ad1346_file_write_census.py:39-59`). Q-24 to Q-26.
7. **AD-1361 error-return census** (`test_ad1361_refusal_next_actions.py:164-181`) counts `ToolResult(error=...)` per class in `tools.py`: `ApplyPatchTool` has 8 (Q-23; the round-1 repair adds the marked undeclared-parameter return). `_REFUSED_BY` (`:43-48`) gains `apply_patch` for `_WRITE_NEXT` (Q-22). `test_bf943...py:538-545` forbids spelling `st_file_attributes` in `tools.py`; the engine spells it in `apply_patch.py` only.
8. **Native builder pins.** `test_ad1320_agentic_budget_awareness.py:629-631` pins `native_builder.py` by git blob; Q-33/Q-34 replace the byte pin by the property it protected (no `budget_awareness`), as `:634-641` already did for `continue_or_ask.py` (AD-1323 amendment 3); a new blob cannot be computed here without running code. `tests/fixtures/ad1152_agentic_off_golden.json:756-830` captures the native build request: the system prompt (`:760`) and the offered tools (`:766-`). Q-35/Q-36 remove exactly one `apply_patch` definition and one guidance sentence from each recorded native request after asserting each occurs once, as `_ScriptedClient.complete` already drops AD-1324's fields (`test_ad1152_agentic_correlation.py:140-144`); the golden and its digest stay. `base_source_blobs` (`golden.json:4-14`) is read by no test (Grep: one hit, the JSON itself). `native_builder` over `tests/`: the other readers (`test_ad546`, `test_bf754:629-633` source scan of `_select_build_tools`, `test_ad983d:223` compares two prompts, `test_standing_orders_layout:311` the constitution text at the head of the prompt, `test_bf965:443` extends the list, `test_ad1337_render_seam.py:594` scans another line) are unaffected.
9. **AD-1179 golden and guards** (`EXPECTED_TOOL_IDS|build_pinned_instances|build_pinned_definitions` over `tests/`: 29 lines in 4 files). The coverage set and the instance list are explicit (`test_ad1179_tool_schema_golden.py:48-75`, `:103-161`); adding a class to `tools.py` changes neither, so the golden JSON, `test_ad1179_parameter_vocabulary_guards.py:186`, `test_ad1179_schema_vocabulary_guards.py` and `test_ad1189_deferred_tool_schemas.py:2100` pass unchanged and are not edited. The orchestrator's list named them as certain breaks; that premise does not hold.
10. **Run where.** F1 runs the new file, the thirteen rewritten files, the five unchanged register-site files, the three adapter readers, the two blocked-paths files (`test_ad548_blocked_paths_policy.py`, `test_ad549_harness_config_metadata.py`), four native-builder readers, the three AD-1179 files and the four other readers of the never-ran set not already listed (item 12): 35 files. Gate only: `test_ad1224_durable_tool_start.py` (wires the harness), `test_ad1337_render_seam.py`, `test_ad1147_parallel_tools.py`, `test_ad1208_cost_bounded_turns.py` and the other readers of `PARALLEL_SAFE_TOOL_IDS` and `PLAN_MODE_TOOL_IDS` (Grep `PARALLEL_SAFE_TOOL_IDS|PLAN_MODE_TOOL_IDS` over `tests/`, re-counted in the round-1 repair: 53 lines in 15 files, of which `test_ad1240`, `test_ad1356_s2`, `test_bf965` and `test_ad1156` run in F1; neither set changes).
11. **Request, tool-list and prompt pins, whole repository (revision, 2026-12-21).** Item 8's text search missed a pin that stores only digests: `tests/test_ad1200_repository_instruction_wire.py` fingerprints (bytes and sha256) every native build request against `tests/fixtures/ad1200_no_instructions_golden.json` (`:36`, `:300-302`, `:325-329`), so F1 failed there. Q-37 and Q-38 normalise its eight `native/...` cases. Its four `work_item/...` cases need nothing: that route offers a native tool only through a grant (`agentic_dispatch.py:3165-3171`, union `:3857-3863`; no `write_file` or `edit_file` literal in that module), the test grants only the read tool (`:160`), and their system prompt is the work item's own instructions (`:162`), not the native one. Each native result fingerprint (`:302`) holds no tool list or prompt (`native_builder.py:202-219`), and its token figure is the reply's measured 7 (`agentic_loop.py:949-954`), not an estimate over the request. The searches (Grep and Glob on `G:\tmp\main-read-b041719fe`):
    - Glob `tests/fixtures/**/*golden*`: 7 files: four JSON (AD-1152, AD-1179, AD-1200, AD-1240) and the AD-1028 directory (two text files, one capture module).
    - Grep `ad1152_agentic_off_golden|ad1179_tool_definition_golden|ad1200_no_instructions_golden|ad1240_below_threshold_golden|ad1028_golden|GOLDEN_PATH` over `*.py`, whole checkout: 22 lines, none under `scripts/` or `src/`. Readers: AD-1152 correlation (`:52`, `:634`, `:654`; F1; Q-35/Q-36); AD-1152 crew token usage (`:53`, `:1229`: the persisted `SubtaskResult` field names only; gate only; in the wide net, passed); AD-1179 (`:44`; F1; unchanged, item 9); AD-1200 (`:36`; F1; Q-37/Q-38); AD-1240 (`:124`, read at `:279`: one stand-in tool on its own registry with its own prompt, `:233-254`, no native tool; F1, passed), also read by `test_ad1337_render_seam.py:533` through the same capture (gate only; in the wide net, passed); eleven AD-1028 test files (DM and Ward Room context text; Grep `write_file|edit_file|read_file|"function"` in that directory: 0; gate only; unchanged).
    - Grep `def _fingerprint|_fingerprint\(` over `tests/`: 51 lines in 15 files. Only AD-1200 and AD-1240 fingerprint LLM requests; `test_ad1142_crew_child_compaction.py` is in the wide net (passed); the rest digest memos, enrollment, dreams and the sigma harness.
    - Grep `sha256\(.*(request|json\.dumps|_json_bytes|system_prompt)` over `tests/`: 4 lines: AD-1152 correlation `:625`, `:641`, `:695` (all on the observation Q-36 normalises) and `test_ad1196_did_key_binding.py:234` (DID documents).
    - Grep `(?i)pinned[_ ]?(base|request|prompt|tool|offer|definition)` over `tests/`: 16 lines in 6 files: AD-1152, AD-1179, AD-1189 (wide net, passed), AD-1200, `test_bf821_pinned_address.py` (network address) and `ablation/sigma_rig.py:281` (a config).
    - Grep `native_harness|NativeBuilderHarness|\.run_build\(|_select_build_tools|_compose_system_prompt` over `tests/`: 11 test files plus the AD-1152 golden: F1 runs `test_ad1152_agentic_correlation.py`, `test_ad1200_repository_instruction_wire.py`, `test_ad1240_tool_result_delivery.py`, `test_ad546_native_builder_harness.py`, `test_ad549_harness_config_metadata.py`, `test_bf754_mcp_callable_definitions.py`, `test_bf965_unoffered_tool_refusal.py`; the wide net ran `test_ad1200_repository_instruction_transport.py`, `test_ad1205_fault_paths.py`, `test_ad1224_durable_tool_start.py`, `test_bf680_token_usage_fallback.py` (all passed).
    - Grep `"write_file"|"edit_file"|write_file\b` over `tests/fixtures/`: 3 files: the AD-1179 and AD-1152 goldens (handled) and `eval/decomposer_cases.json` (decomposer intents, read by `test_agent_evals.py`, wide net, passed).
    - Grep `\.requests\[\d+\]\.tools|request\.tools|req\.tools|\["tools"\]` over `tests/`: 194 lines in 57 files. These read DM, work-item, MCP or plan-mode offers, which carry a native tool only by grant; none grants `apply_patch` (Grep `apply_patch` over the base `tests/`: 0, absence A1). Exact-offer assertions among them are the gate's to judge.
    - Other request goldens read: `test_ad1327_verifier_independence.py:358-375` (judge request, `"tools": None`), `test_ad1347_s2_chain_tags.py:265-278` (compose prompt), `test_ad1246_long_run_units.py:728-738` (run_python schema text): none reaches the native build.
12. **Round-1 repair: every name changed or added (Grep on the candidate `G:\tmp\bld-ad1332s1b`, whole `src/` and `tests/`, `*.py`, unless a base path is named).**
    - `_NEVER_RAN_REFUSALS|without_never_ran_refusals|_without_deferred_schema_refusals`: src 10 lines (`agentic_dispatch.py` 7, `native_builder.py` 2, `agentic_loop.py:178` a comment); tests 7 lines in 6 files. Only `test_ad1156_plan_execute_mode.py:543-548` pins the set whole (Q-43). Membership or behaviour only, unaffected by one more member: `test_ad1189_deferred_tool_schemas.py:2493`, `test_ad1347_s3_execution.py:572`, `test_ad1356_s1_unknown_tools.py:107`, `test_bf947_confinement_answer.py:40` (these four join F1), `test_bf965_unoffered_tool_refusal.py:187` (already F1).
    - `patch_targets_unsupported`: 3 lines (`effect_adapters.py`, the new test twice). After Q-7 the adapter names the constant `APPLY_PATCH_DENIAL_REASON`; the tests keep the literal, so a changed value fails T14a.
    - `unknown parameter`: 22 lines in 15 files; the one about `apply_patch` is T17b (rewritten). `refuse_undeclared_params` over tests: `test_ad1179_parameter_vocabulary_guards.py` (helper tests and a probe; its tool loop reads the explicit pinned instances, `:113-114`, which hold no `ApplyPatchTool`) and `test_bf1015_s1_read_record.py` (another tool). No test pins the helper's text for every native tool.
    - `_write_rule_refusal`: `tools.py` (def and its one use) and the three rule-caller tables, which key on the qualified name (`test_bf943...py:782`, `_callers`); the signature change (the `root` parameter goes) reaches no test.
    - Engine names (`write_atomic|remove_file|_restore\b|TemporaryFileLeft|_decoded|APPLY_PATCH_DESCRIPTION|MAX_PATCH_CHARS|APPLY_PATCH_DENIAL_REASON` gives 120 hits in 37 files, nearly all other modules' own `_restore` and `write_atomic`); narrowed with `swe_harness import apply_patch|swe_harness\.apply_patch|patch_engine|apply_patch\.py`: `tools.py`, `policies.py:15` (`patch_paths`), the new test, the AD-1344 write-site rows (`write_atomic` open and `os.replace`, `remove_file` `os.unlink`: unchanged, `os.chmod` is not in `_OS_WRITES`, `test_ad1344...py:749-750`) and the AD-1346 census (unchanged: `chmod` is not a point, `ad1346_file_write_census.py:39-54`).
    - `agentic_dispatch.py` pins (Grep `probos/cognitive/agentic_dispatch\.py"` over the base `tests/`: 12 lines): seam registries keyed by function, `test_ad1337_render_seam.py:604` compares a line with a computed line, the AD-1152 golden's `base_source_blobs` (read by no test, A10). `test_ad1324_srp_layout.py` and `architecture-baseline.yaml:366` cover the class `WorkItemAgenticExecutor`, which Q-41/Q-42 do not touch.
    - The AD-1361 census counts `ToolResult(error=...)` calls per class (`test_ad1361...py:167-184`): the marked undeclared return makes `ApplyPatchTool` 8 (Q-23).
    - The description: removed by name in the AD-1152 and AD-1200 normalisations (Q-35, Q-37), absent from the AD-1179 pinned instances; `test_ad1179_schema_vocabulary_guards.py` reads no description (Grep `description`: 0).
    - F1 runs every file above that pins or reads a changed name; gate only: none of them.
13. **Round-2 repair: every name changed or added (Grep on the candidate `G:\tmp\bld-ad1332s1c`, whole `src/` and `tests/`, `*.py`, unless a base path is named; run 2026-12-21).**
    - `engine\._snapshot|engine\._plan|engine\.write_atomic|engine\.parse_patch|\bapply_patch_text\b|refuse_read|_read_refusal|patch_engine\.`: `apply_patch_text` is defined once (`apply_patch.py:646`) and called once in `src/` (`tools.py:1417`, rewritten by Q-4) and once in `tests/` (the new file's `_engine` helper, `:91`, rewritten), with one docstring mention (`:5`); `refuse_read` and `_read_refusal` as code: 0 (the one `_read_refusal` substring hit is the unrelated test name `test_ad1361_refusal_next_actions.py:131`); the other hits are `patch_engine.` uses inside `ApplyPatchTool` and other modules' own `engine` variables (`engine._snapshots` in four metrics test files). In `apply_patch.py` `_snapshot(` and `_plan(` occur only at their definitions and their one call each (`:354`, `:522`; `:490`, `:653`).
    - The temporary pattern (`\.tmp\b|\[0-9a-f\]\{32\}|apply_patch-` over `src/probos/cognitive/swe_harness` and `tests/`): in this tool's code only `apply_patch.py:565` (Q-1) and the new test's T3b (`:213`, `endswith(".tmp")`, unchanged; `:227`, the regex, rewritten); every other hit is another module's own temporary name or id. Contract texts naming the pattern: D3 and section 17 (both rewritten); the module docstring now names it; the AD-1344 `_PATCH` row text and the AD-1346 row name no pattern (unchanged).
    - `ReadFloor` over the base `src/`: `file_access.py:671` (the class), `agents/directory_list.py:107`, `agents/file_search.py:161` (imports); `code_search.py` has its own `_ReadFloor`. Over the base `tests/`: `test_search_threads_and_running_code.py:130-136`, `:230-232` (patch `ReadFloor.permits` inside their own tests; no caller census). No test pins the `file_access` import block of `tools.py` (Grep `resolve_read_path,|workspace_exempt_roots,|reader_spelling,` over `tests/`: 2 hits, both tests' own imports). Q-44 adds the import; `file_access.py` is not edited.
    - Census effects: the AD-1361 error-return census counts `ToolResult(error=...)` per class (`test_ad1361...py:164-181`); the repair adds no such call, so `ApplyPatchTool` stays at 8. `os.chmod` is a point in neither census (`ad1346_file_write_census.py:41-44`, `test_ad1344...py:749-750`); `str.replace` with two arguments is not a `PATH_MOVES` point (`ad1346_file_write_census.py:53-54`); `remove_file` is called as a bare name, not on a receiver, so `PINNED_WRITES` (`:57`) adds nothing (as in round 1). Both censuses keep the counts of Q-24 to Q-29.
    - The new texts (`ends in a space or a dot|UTF-8 encodable|lone surrogate` over the same scope, then `surrogate code point|not UTF-8 text|does not keep` over the whole `src/` and `tests/`): no pin of this tool's new text anywhere; T12's `is not UTF-8 text (byte ...)` assertion is an exact match on another message and stays as it is; the other hits are other modules' own text. `belief_conflicts_tool.py:166` holds a private strict-UTF-8 helper of its own; the engine uses one `text.encode("utf-8")` call rather than reach into another tool's private name.
    - Run where: the new and rewritten tests are all in `tests/test_ad1332_s1_apply_patch.py` (F1). No file joins F1 (still 35 files); C1 stays at 23 paths (Q-44 edits `tools.py`, already one of them). Gate only: none added.
14. **Round-3 repair: every name changed, added or removed (Grep tool on the candidate `G:\tmp\bld-ad1332s1d`, run 2026-12-22).**
    - New names `_check_removable|claim_both` and the refusal text `Windows cannot remove` over `tests/`: 0 hits; over `*.py` of the whole candidate, the two names: 0 hits. The refusal travels inside the existing `PatchRefused` branch of `ApplyPatchTool.invoke` (`tools.py:1444-1446`), so the AD-1361 error-return census (8 for the class) and the AD-1344 and AD-1346 write censuses are unchanged: the repair adds no `ToolResult(error=...)` call and no write call, and removes an `os.chmod`, which neither census counts (item 13).
    - Renamed or retired test names: `test_a_read_only_move_on_windows_leaves_no_copy` (T3c, renamed `test_a_read_only_file_is_not_moved_or_deleted_on_windows`) and the T17c id `cut-short-at-a-context-line-reading-end-patch` occur only in the candidate's new test file (`:262`, `:801`); no other file names them.
    - Reordered planning: `_plan` and `_snapshot` have no caller outside `apply_patch.py` (item 13), so the two passes reach only `apply_patch_text`'s callers, `ApplyPatchTool.invoke` and the new test file.

## 6. Check: what each new or rewritten test proves

| Test | Proves |
|---|---|
| T1 | Acceptance 1: add, update with two hunks in a CRLF file, delete, one call; tree equals the expected bytes; CRLF kept; output text pinned |
| T2 | Acceptance 2: the last hunk of the last file fails; no file changes; the error names `b.txt hunk 2 of 2`; marked |
| T3 (2) | Acceptance 3: a test double fails the last write, or the first delete; earlier writes are rewritten from snapshots and added and moved-to files removed; tree identical |
| T3b (2, Windows only) | A read-only target makes the real `os.replace` fail after the temporary file took its mode: the temporary file is made writable and removed, the target is unchanged and still read-only, and the error says every file is as it was; when that removal fails too (test double), `PatchRestoreError` names the temporary file |
| T3c (2, Windows only) | Round 2, finding 2, rescoped by round 3, finding 3: a read-only file as a move's source and as a delete is `PatchRefused` with the text `a.txt is read-only; Windows cannot remove it, so this tool does not delete or move it`; `write_atomic` is never called (double), the file keeps its bytes and its read-only mode, no destination |
| T3d | Round 2, finding 3: a 240-character target basename updates and leaves no temporary file (the earlier pattern made a 278-character component) |
| T3e (POSIX only) | Round 3, finding 3: a `0o444` file moves; only `moved.txt` is left, with the bytes and mode `0o444` |
| T3f | Round 3, finding 3: after the first of two adds, a double swaps `new.txt` for a hard link to `orig.txt` (outside the patch), makes `orig.txt` read-only and fails the second write; `orig.txt` keeps its bytes and stays read-only; Windows: `PatchRestoreError` naming `new.txt` (the read-only link is not removed); POSIX: `PatchFailed`, every file as it was. Skipped only when `os.link` fails in its setup probe (no special privilege is needed for a hard link on NTFS; the link is made before the file is marked read-only) |
| T4 | A failed undo names the file left changed, logs ERROR, carries no mark |
| T5 (4) | Acceptance 4: relative escape, absolute path, move destination, delete source outside the checkout: refused, nothing written |
| T6 (3) | Acceptance 4: a directory link (junction on Windows) on an update, an add and a move destination: refused |
| T21 | The walk runs again before each write: a link swapped in after matching stops the patch and the added file is removed |
| T21b | The walk runs again before each undo: a directory written earlier is moved aside and a link to an outside directory takes its name, a later write fails; the outside file keeps its bytes and the error names the file left changed instead of saying every file is as it was |
| T7 | An alternate data stream path is refused |
| T8 (12) | Each write rule alone refuses each of four positions; the add before it is not written; the rules saw the absolute path; every rule judged the path it let through under both roots, the checkout and `<checkout>/src` (the doubles record the root) |
| T9 (3) | The real rules refuse a Captain document as a move destination, a credential file as a delete, and `src/AGENTS.md` as an add (protected only under Write File's root) |
| T10a, T10b, T10c (2) | Trailing-whitespace match reported; an indentation difference does not match; a match in two places fails at the exact and at the trailing level |
| T11 (11) | LF, CRLF, mixed (tie and CRLF majority), BOM, no last line break, append after an unbroken line, insert at end, CRLF patch text, anchor that names one of two places; round 2, finding 7: a context line whose text is `*** End of File` is a context line, not the directive |
| T11b | A move without hunks keeps the bytes and reports the file's endings and BOM |
| T12 (4) | A non-UTF-8 file is refused by name as an update, a delete and a move without hunks; with a BOM the offset counts it (byte 6, not 3) |
| T13 | Registered with Write File's exact permission map; 13 tools |
| T14a-d | Dedicated adapter refuses at prepare; a same-named foreign class gets the opaque adapter; the broker request carries the refusal; the classifier says filesystem (T14b and T15 are guards: they pass on the base too) |
| T14e | Real broker, executor and authority (`test_ad1328_s2a`'s `strict_runtime`): two calls come back as `patch_targets_unsupported`, `denied`, nothing written; the raw run counts as a same-run defect and batch evidence (premise), the never-ran strip leaves neither |
| T15 | Critical tier; not parallel; not plan mode |
| T16 | A dispatch context is refused |
| T17a, T17b | Interface pinned, the description states the patch bound; undeclared parameter (marked; two of them in one run are neither a defect nor batch evidence, while the helper's unmarked text would be) and non-text patch refused |
| T17c (10), T17d (7), T17e, T17f | Format errors, plan errors (a file target that is another's directory among them), size bound, length bound |
| T17g (4) | Round 3, finding 2: an add-only patch (`new.txt` written as `n\n`) and a delete-only patch (`old.txt` removed), each ending with ` *** End Patch` and with `\t*** End Patch`, apply |
| T18 | The native build offers `apply_patch` after `write_file` and its prompt holds the sentence once |
| T19 | A file changed after matching stops the patch and undoes the earlier write |
| T20 (4) | The blocked-paths hook refuses a blocked add, a blocked move destination and an unparsed patch naming a blocked path, and lets a pattern in file content through |
| T22 (3) | Round 2, finding 1, across a plain `ToolExecutor` with the registered permissions and the default AD-548 hook: a file under a runtime data directory below the checkout, which `read_file` refuses (premise), is refused as an update, a move's source and a delete; bytes kept, no destination, the text names the policy and no content; marked; two in one run are neither a defect nor batch evidence |
| T23 (4) | Round 2, finding 4: `fresh /child.txt`, `fresh.../child.txt`, `note.` and a move destination `sub /moved.txt` are refused in planning; `write_atomic` is never called and no file or directory is created |
| T24 | Round 2, finding 5, across the executor: patch text holding a surrogate code point is `apply_patch_invalid:` naming the character; two in one run are neither a defect nor batch evidence; nothing written |
| T25 (2) | Round 3, finding 4: an update of `b.txt`, then a move of `a.txt` (text, then binary) to `sub /moved.txt`: `PatchRefused` with the component text in both cases; the recording `refuse_read` is called for no file (the engine asks it before every read); tree unchanged |
| Q-16 to Q-21 | Six tool-count assertions read 13; Q-16 also checks `apply_patch` is registered in `engineering` |
| Q-22, Q-23 | AD-1361 tables classify the new class's 8 error returns and its refusal sentence |
| Q-24 to Q-26 | File-write census: 79 files, `System` 74, three new points, one new row |
| Q-27 to Q-32 | Rule-caller censuses and AD-1344's write-site table include the new scope and sites |
| Q-33, Q-34 | `native_builder.py` still holds no `budget_awareness` |
| Q-35, Q-36 | The AD-1152 default-off observation equals the golden once the one named addition is removed; any other drift still fails |
| Q-37, Q-38 | The AD-1200 pinned base holds: every native request offers `apply_patch` once and holds the sentence once, and with both removed its fingerprint equals the golden; the work-item cases stay pinned whole, so `apply_patch` reaching that offer fails; it also fails under M26 and M27 |
| Q-39, Q-40 | No test: the reference-project rows for Codex and Aider carry this AD's date and citation |
| Q-41, Q-42 | No test of their own: T14e and Q-43 prove the never-ran member |
| Q-43 | The AD-1156 pin of the whole never-ran set names the new member; any other change to the set still fails |

New: 44 functions, 106 collected cases (T1 1, T2 1, T3 2, T3b 2, T3c 2, T3d 1, T3e 1, T3f 1, T4 1, T5 4, T6 3, T21 1, T21b 1, T7 1, T8 12, T9 3, T10a 1, T10b 1, T10c 2, T11 11, T11b 1, T12 4, T13 1, T14a-d 4, T14e 1, T15 1, T16 1, T17a 1, T17b 1, T17c 10, T17d 7, T17e 1, T17f 1, T17g 4, T18 1, T19 1, T20 4, T22 3, T23 4, T24 1, T25 2). On POSIX T3b's 2 cases and T3c's 2 are collected and skipped; on Windows T3e's 1 is. Round 3 adds four functions (T3e, T3f, T17g, T25) and eight cases (T3c +1, T3e 1, T3f 1, T17c -1, T17g 4, T25 2), and changes two expectations: T3c's move now ends in `PatchRefused` in planning instead of `PatchFailed` after the undo, and T17c's cut-short case is retired (its text now parses: the known limit of D5). The planning reorder changes no other case. In general a first-pass answer (a D2 refusal or a claim refusal) now precedes every second-pass answer, so a patch's answer changes whenever such a refusal comes, in patch order, after an operation the second pass would refuse or fail: an add onto an existing path, a move onto an existing path, the read policy's refusal, a failed or refused read (missing, not a regular file, over `MAX_FILE_BYTES`), the Windows read-only refusal, a decode error, or a hunk that does not match or matches twice (review round 4, finding 1). A test that records reads, as T25 does, also sees fewer of them. No existing case holds such a pair: In the move-destination cases of T5, T6, T8, T9 and T23 the source is a valid readable file and the destination's refusal is the only error, so the exception and text stay; T8's rule doubles see the same paths in the same order (each operation's path, then its destination); T17d's three claim cases (named-twice, too-many-files, file-and-its-directory) end in the same claim refusal, now from the first pass, each patch's only error; T11b, T12, T22 and T17d's other four cases (add-onto-existing, move-onto-existing, delete-a-directory, missing-file) name no path D2 or a claim refuses, so their answer comes from the second pass as before. Round 2 adds five functions (T3c, T3d, T22, T23, T24) and ten cases, and changes one passing expectation: T3b temporary-named matches the new temporary name. Round 2, finding 7 adds one case to T11 and one to T17c and no function; no existing case changes its expectation (no case writes a directive line led by a space, a tab, `-` or `+`). Changed expectations of cases that passed on the first candidate: T12's one case keeps its text and gains three siblings; T17b's undeclared answer now starts with `apply_patch_invalid: `; T8 gains the root assertion; no other passing case changes. **Campaign of record:** record the C1 tree id and the sha256 of the 23 C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 7.

## 7. Mutation table (on the C1 tree; each mutant alone, then reverted; each old text occurs once in its C1 file)

| Label | Path | Old text | New text | Killed by |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/swe_harness/apply_patch.py` | `    raise PatchInvalid(f"{display} hunk {hunk.number} of {total}: its {what} is not in the file {where}")` | `    return start, EXACT` | T2 |
| M2 | same | `                write_atomic(target, before, mode)` | `                pass` | T3 (2) |
| M3 | same | `                remove_file(target)` | `                pass` | T3 (2) |
| M4 | same | `    if hashlib.sha256(path.read_bytes()).digest() != before_sha:` | `    if False:` | T19 |
| M5 | same | `    if target == base or not target.is_relative_to(base):` | `    if target == base:` | T5 (4) |
| M6 | same | `        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT:` | `        if False:` | T6 (3), T21 |
| M7 | same | same as M6 | `        if stat.S_ISLNK(info.st_mode):` | T6 (3), T21 on Windows (junctions); accepted survivor on POSIX, where the test links are symlinks and `S_ISLNK` holds |
| M8 | same | `    if ":" in os.path.splitdrive(path_text)[1]:` | `    if False:` | T7 |
| M9 | same | `    if refused is not None:` | `    if False:` | T8 (12), T9 (2) |
| M10 | same | `    for level, norm in ((EXACT, _as_is), (TRAILING_WHITESPACE, str.rstrip)):` | `    for level, norm in ((EXACT, _as_is), (TRAILING_WHITESPACE, str.strip)):` | T10b |
| M11 | same | `        if len(hits) == 1:` | `        if hits:` | T10c (2) |
| M12 | same | `    return "\r\n" if crlf > lf else "\n"` | `    return "\n"` | T1; T11 crlf, mixed-crlf-majority, bom |
| M13 | same | `    return (_BOM + data if bom else data), _style(settled), bom, tuple(reports)` | `    return data, _style(settled), bom, tuple(reports)` | T11 bom |
| M14 | same | `    if settled and not trailing:` | `    if False:` | T11 no-last-line-break, append-after-unbroken-last-line |
| M15 | same | `        text = raw.decode("utf-8")` | `        text = raw.decode("utf-8", "replace")` | T12 |
| M16 | same | `        if key in seen:` | `        if False:` | T17d named-twice |
| M17 | same | `            if os.path.lexists(target):` | `            if False:` | T17d add-onto-existing |
| M18 | same | `        if os.path.lexists(destination):` | `        if False:` | T17d move-onto-existing |
| M19 | same | `    if hunk.anchor is not None:` | `    if False:` | T11 anchor |
| M20 | `src/probos/cognitive/swe_harness/tools.py` | `        if strict_dispatch is not None:` | `        if False:` | T16 |
| M21 | same | `        (ApplyPatchTool(runtime), write_perms),  # AD-1332 S1 (#1535): write_file's ladder` | `        (ApplyPatchTool(runtime), read_perms),` | T13 |
| M22 | `src/probos/execution/effect_adapters.py` | `        if module == "probos.cognitive.swe_harness.tools" and name == "ApplyPatchTool":` | `        if False:` | T14a, T14c |
| M23 | same | `            denial_reason=APPLY_PATCH_DENIAL_REASON,` (re-anchored in the round-1 repair; was the literal) | `            denial_reason="",` | T14a, T14c, T14e |
| M24 | `src/probos/execution/effect_broker.py` | `        elif tool_id in {"write_file", "edit_file", "apply_patch"}:  # AD-1332 S1 (#1535)` | `        elif tool_id in {"write_file", "edit_file"}:` | T14d |
| M25 | `src/probos/cognitive/swe_harness/policies.py` | `            if tool_id == "apply_patch":  # AD-1332 S1 (#1535): every path the patch's header lines name` | `            if False:` | T20 (3 refusing cases) |
| M26 | `src/probos/cognitive/swe_harness/native_builder.py` | `    "apply_patch",  # AD-1332 S1 (#1535)` | `    # "apply_patch",` | T18; `test_default_off_matches_pinned_base` (Q-35's count) |
| M27 | same | ``            "Prefer one `apply_patch` call per logical change over many `edit_file` calls; "`` | `            ""` | T18; `test_default_off_matches_pinned_base` |
| M28 | `src/probos/cognitive/swe_harness/apply_patch.py` | `        if left:` | `        if False:` | T4 |
| M29 | same | `    if info.st_size > MAX_FILE_BYTES:` | `    if False:` | T17e |
| M30 | same | `        if len(seen) >= MAX_FILES:` | `        if False:` | T17d too-many-files |
| M31 | same | `    if not stat.S_ISREG(info.st_mode):` | `    if False:` | T17d delete-a-directory (the read then raises `OSError`, not `PatchInvalid`) |
| M32 | same | `    _check_components(base, path, display)` | `    pass` | T21 |
| M33 | same | `    if len(text) > MAX_PATCH_CHARS:` | `    if False:` | T17f |
| M34 | `src/probos/cognitive/swe_harness/tools.py` | `            refused = constitution_write_refusal(path_text, root)  # AD-1344: apply_patch` (12 spaces since the round-1 repair; was 8) | `            refused = None` | T8 constitution (4) |
| M35 | same | `            refused = captain_document_write_refusal(path_text, root)  # BF-943: apply_patch` (12 spaces; was 8) | `            refused = None` | T8 Captain document (4), T9 captain and src-agents |
| M36 | same | `            refused = protected_write_refusal(path_text, root=root, runtime=self._runtime)  # BF-911: apply_patch` (12 spaces; was 8) | `            refused = None` | T8 protected (4), T9 credential |
| M37 | same | `        roots = (_PROJECT_ROOT.parent, _PROJECT_ROOT)  # the patch root, then write_file's root` | `        roots = (_PROJECT_ROOT.parent,)` | T8 (12, the root assertion), T9 src-agents (finding 1) |
| M38 | `src/probos/cognitive/swe_harness/apply_patch.py` | `            _check_components(base, target, display)  # an undo never follows a link swapped in` | `            pass` | T21b (finding 2) |
| M39 | same | `        bom, text = _decoded(operation.path, before)  # every file the patch reads, a delete's too` | `        bom, text = False, ""` | T12 delete and move, T11b (finding 3) |
| M40 | same | `            data, endings, reports = before, _style(_split(text)), ()` | `            data, endings, reports = before, "unchanged", ()` | T11b (finding 3) |
| M41 | same | `                os.chmod(temporary, stat.S_IREAD \| stat.S_IWRITE)  # this call's own temporary file` | `                pass` | T3b temporary-removed on Windows; no POSIX case (T3b is skipped there) (finding 4) |
| M42 | same | `                    raise TemporaryFileLeft(temporary, exc, cleanup) from exc` | `                    pass` | T3b temporary-named on Windows (finding 4) |
| M43 | same | `            if key.startswith(other + os.sep) or other.startswith(key + os.sep):` | `            if False:` | T17d file-and-its-directory (finding 5) |
| M44 | `src/probos/cognitive/swe_harness/tools.py` | `            return ToolResult(error=f"apply_patch_invalid: {refusal.error}")` | `            return refusal` | T17b (finding 6) |
| M45 | `src/probos/cognitive/swe_harness/apply_patch.py` | `        offset = exc.start + (len(_BOM) if bom else 0)` | `        offset = exc.start` | T12 bom (finding 8) |
| M46 | `src/probos/cognitive/agentic_dispatch.py` | `    APPLY_PATCH_DENIAL_REASON,  # AD-1332 S1 (#1535): the strict broker refused apply_patch before invoking it` | `    # APPLY_PATCH_DENIAL_REASON,` | T14e; `test_the_plan_mode_refusal_is_a_policy_outcome` (Q-43) (finding 7) |
| M47 | `src/probos/cognitive/swe_harness/apply_patch.py` | `    f"A patch holds at most {MAX_PATCH_CHARS:,} characters.\n"` | `    ""` | T17a (finding 9) |
| M48 | same | `        if unreadable is not None:` | `        if False:` | T22 (3) (round 2, finding 1) |
| M49 | same | `    if os.name == "nt" and not mode & stat.S_IWRITE:` (re-anchored in the round-3 repair; was the undo's `os.chmod` line, now removed) | `    if False:` | T3c (2) on Windows; no POSIX case (T3c is skipped there, and off Windows the guard is false anyway) (round 3, finding 3) |
| M50 | same | `    temporary = target.with_name(f".apply_patch-{uuid.uuid4().hex}.tmp")` | `    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")` | T3d; T3b temporary-named on Windows (round 2, finding 3) |
| M51 | same | `    if any(part not in (".", "..") and part != part.rstrip(" .") for part in parts):` | `    if False:` | T23 (4) (round 2, finding 4) |
| M52 | same | `        text.encode("utf-8")` | `        pass` | T24 (round 2, finding 5) |
| M53 | `src/probos/cognitive/swe_harness/tools.py` | `        if floor.permits(path_text):` | `        if True:` | T22 (3) (round 2, finding 1) |
| M54 | `src/probos/cognitive/swe_harness/apply_patch.py` | `        if line.rstrip() == END_OF_FILE:` | `        if line.strip() == END_OF_FILE:` | T11 context-line-reading-end-of-file (round 2, finding 7) |
| M55 | same | `    if last == first or lines[last].strip() != END:` (re-anchored in the round-3 repair; old and new text swapped) | `    if last == first or lines[last].rstrip() != END:` | T17g (4) (round 3, finding 2) |
| M56 | same | `    claimed = [claim_both(operation) for operation in operations]  # every path claimed before any file is read` | `    claimed = (claim_both(operation) for operation in operations)` | T25 (2): the generator claims each operation just before its reads, so `b.txt` passes the read policy (both cases) and the binary `a.txt` is never reached either (round 3, finding 4) |

In the M41 row `\|` is the Markdown escape of the one `|` in the code; the old text has a single `|`. **Round 3** moves no anchor of M1 to M48 or M50 to M54: it adds `_check_removable` after `_snapshot`, two lines (`claim_both`'s `target = claim(...)` and its return) and the `claimed` line before the loop in `_plan`, changes the loop header, the removable-check call, the update test (`if move is None:`), unpacks `move_to, destination = move` and rewrites the two move lines after M18 (M18's `        if os.path.lexists(destination):` keeps its text and 8-space indentation), and deletes the `os.chmod` line in `_restore` (M3's `                remove_file(target)` keeps its text, now directly under `if before is None:`); M16, M17, M30, M39, M40, M43 and M48 keep their lines inside `_plan`. M49 and M55 are re-anchored and M56 is new (rows above). Round 2 moves no anchor of M1 to M47: its engine edits add lines beside M3 (the `os.chmod` line above `                remove_file(target)` in `_restore`), M8 (the component rule after it in `_checked`; `os.path.splitdrive(path_text)[1]` now occurs in two lines, but M8's whole old text still occurs once), M15 (the encodability check uses `text.encode`, M15's line is `text = raw.decode`) and M33 (the check follows it in `parse_patch`), and none of them changes an anchored line. M9's old text `    if refused is not None:` still occurs once, because the new read check names its value `unreadable`. In `tools.py` the edits add `_read_refusal` and two call lines in `invoke`, beside M34 to M37 and M44 without changing them. Anchors the round-1 engine edits leave as they were: M1 to M6, M8 to M19, M28 to M33 (M2 and M3 keep their text and 16-space indentation inside the rewritten `_restore`; M15's line moves into `_decoded` unchanged; M13 and M14 stay in `_updated`). Moved anchors: M23, M34, M35, M36 (new text in their rows). Finding 10 is a deletion and needs no mutant. Round 2, finding 7 moves no anchor of M1 to M53: it changes two lines no row anchors (the end-of-patch check in `parse_patch`, the end-of-file check in `_hunks`) and adds one comment line above the second; M54 and M55 anchor the two changed lines (after round 3 the module's one `rstrip()` call is M54's line; M55's line uses `strip()`).

56 mutants (M54 and M55 from review round 2, finding 7; M56 from review round 3, finding 4), every one expected killed on Windows (where the gate runs; review round 2, finding 6: this line said 46 of 47, but T6 and T21 kill M7 there, and the campaign of record on the round-2 candidate killed all 47). Off Windows: M7 is the one accepted survivor (its row), and M41, M42 and M49 have no case, as T3b and T3c run on Windows only. The round-2 campaign (47 of 47 killed on the candidate `G:\tmp\bld-ad1332s1c`) stands for that candidate; on the rebuilt C1 the full table runs again, M48 to M56 new or re-anchored since that campaign (its files differ). No mutant for "deletes run last": an undo restores the same tree in either order, so the order matters only when an undo fails or the process dies, which no test can observe without a kill. No mutant for docstrings, the rest of the description text (T17a pins its bound and markers) or the tracker blocks.

## 8. Focused commands, gate, review brief

From the worktree root, single process, after staging the C1 paths:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1332_s1_apply_patch.py tests/test_ad544_native_tools.py tests/test_ad1200_repository_instruction_wire.py tests/test_ad1240_tool_result_delivery.py tests/test_ad1356_s1_recovery_reads.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1361_refusal_next_actions.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1344_constitution_write_refusal.py tests/test_bf943_captain_document_write_refusal.py tests/test_bf911_protected_config_write_refusal.py tests/test_ad1320_agentic_budget_awareness.py tests/test_ad1152_agentic_correlation.py tests/test_ad1328_s2a_startup_and_doctor.py tests/test_ad1328_s2b_seam_and_wiring.py tests/test_bf890_run_command_env.py tests/test_bf910_standing_orders_lookup.py tests/test_bf965_unoffered_tool_refusal.py tests/test_ad1316_governed_effect_broker.py tests/test_ad1316_real_effect_routes.py tests/test_ad1328_s2a_run_command_tool.py tests/test_ad548_blocked_paths_policy.py tests/test_ad549_harness_config_metadata.py tests/test_ad546_native_builder_harness.py tests/test_ad983d_deferred_capability.py tests/test_standing_orders_layout.py tests/test_bf754_mcp_callable_definitions.py tests/test_ad1179_tool_schema_golden.py tests/test_ad1179_parameter_vocabulary_guards.py tests/test_ad1179_schema_vocabulary_guards.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1189_deferred_tool_schemas.py tests/test_ad1347_s3_execution.py tests/test_ad1356_s1_unknown_tools.py tests/test_bf947_confinement_answer.py -q -n 0` (35 files, census items 10 and 12).
- **F2 (C1):** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check`.
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1332-s1 --receipt logs/gates/ad-1332-s1.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

**Review brief (GPT Diff Reviewer, one round over C1 and C2).** "#1535 slice S1: a native `apply_patch` tool (`swe_harness/apply_patch.py` engine, `ApplyPatchTool` in `tools.py`). Verify these properties: (1) no file is written, created or removed before every path of the patch is checked and every hunk matched (plan before apply in `apply_patch_text`); (2) every path, a move destination and a delete's file included, passes the three write rules on the absolute path the engine writes, each rule under both `_PROJECT_ROOT.parent` and `_PROJECT_ROOT` (so nothing Write File refuses, such as `src/AGENTS.md`, is written), then lies strictly below `_PROJECT_ROOT.parent`, holds no NUL or stream colon, and crosses no link or reparse point below the root, at plan time, again just before its write and again just before its undo; (3) a failure in the apply phase undoes every step already done from the snapshots, an undo never writes through a link swapped in, and an undo failure, an un-walkable path or a temporary file that could not be removed reaches the model as a list of files left changed, never as "every file is as it was"; (4) a file changed after matching stops the run; (5) untouched lines keep their bytes, the BOM and last-line-break state are kept, every file the patch reads (update, move, delete) is UTF-8 or refused with its file offset, and a move reports its endings and BOM; (6) matching is exact then trailing-whitespace only, a match in two places fails, and a file target that is another target's directory is refused in planning; (7) registration uses `write_perms`; under the strict broker the dedicated adapter refuses at prepare with class `filesystem` and kind `opaque`, the tool refuses a dispatch context, and the broker's denial (`patch_targets_unsupported`) is dropped as a never-ran refusal before both fault detectors; (8) the AD-548 hook reads every header path of a patch; (9) refusals and input errors carry the BF-975 marks, the undeclared-parameter answer included, failures do not; (10) the description states `MAX_PATCH_CHARS`; (10a, round 2) every file a patch reads (an update's, a move's source, a delete's) passes `read_file`'s read policy (`file_access.ReadFloor`) before a byte of it is read, so a file `read_file` refuses, such as one under a runtime data directory below the checkout, is never read, relocated or deleted, and the refusal is marked and echoes no content; the temporary name does not depend on the target's name; a path component ending in a space or a dot is refused in planning before any write; patch text that does not encode as UTF-8 is marked caller input, never a tool failure; (10b, round 2, finding 7) a hunk line led by a space, `-` or `+` is never read as `*** End of File`, a header, a move or an `@@` line, an added file's `+` line is never read as a header; (10c, round 3) the first and the last line are compared with whitespace stripped on both sides, so a last line led by a space or a tab still ends any patch (a patch cut short at a context line reading `*** End Patch` is the recorded known limit of D5); on Windows a read-only file is refused in planning as a delete or a move's source, marked, before any write, and the undo changes no file's mode, so a path swapped for a hard link to another file never makes that file writable; every path and move destination passes D2's checks and is claimed before the read policy is asked about any file or a byte is read; (11) the rewritten tests change only counts, census rows, the native-builder pin, the AD-1152 and AD-1200 normalisations and the AD-1156 never-ran set, each with its reason inline; tracker and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:** the native build loop (offer and prompt); the DM and agent-work routes (offer by grant, tier critical, filed for the Captain); the two fault detectors and the never-ran strip in front of them; the AD-548 pre-hook; the strict broker and the executor's rendering of its denial; `discover_build_repository_instructions` (reads `AGENTS.md` files, so the write rules must keep refusing them under both roots); the file-write and rule-caller censuses.

## 9. Implementation

### Q-1: `src/probos/cognitive/swe_harness/apply_patch.py` (new file; commit C1)

```python
"""AD-1332 S1 (#1535): the engine of the native ``apply_patch`` tool. It parses a multi-file patch, matches every hunk
against byte snapshots of the files, then writes all of the patch or none of it.

The format is the one OpenAI Codex documents for its own apply_patch tool (that repository is licensed Apache-2.0).
This module is written from the public format description; no code is copied. ``tools.ApplyPatchTool`` is its one
caller: it passes the root every path must lie below, a callable for the three write rules ``WriteFileTool`` applies
and a callable for the read policy ``ReadFileTool`` applies.

Order of work. The whole patch is parsed; patch text that is not UTF-8 text (it holds a surrogate code point) is
refused there, so no added or hunk line can carry one to a write. Every path is checked: no component may end in a
space or a dot (Windows drops those characters from the last component and keeps them in an inner one, so a text
comparison and the file system would disagree), then the caller's write rules on the absolute path, then this
module's own rules (below the root, no link or reparse point below the root, no alternate data stream); every path
and move destination of the patch passes these checks before any file is read. Every file the patch updates, moves
or deletes must then pass the caller's read policy before a byte of it is read; it is read once into a byte snapshot
with its SHA-256, and every hunk is matched against its snapshot. On Windows a file the patch would delete or move
away must not be read-only: Windows does not remove a read-only file, and this module never changes the mode of a
file that existed before the patch, so such a patch is refused before anything is written. Only then is anything
written. Each added, updated or moved file is written to a new temporary file in its own directory, named
``.apply_patch-<hex>.tmp`` whatever the target's name, and moved over its name with ``os.replace``. The deletes, a
moved file's old name among them, go last. Just before each write or delete the path is walked again and the file is
hashed again; a file that changed since it was matched stops the run. A failure at any write or delete undoes what
was already done, last first, from the snapshots, each path walked again first: an undo never writes or removes
through a link or reparse point that appeared after the write, and lists that file as left changed instead. An undo
changes no file's mode.

What an undo cannot restore, so no caller assumes more:
- a change another process makes to a file between that last hash check and its replace;
- a directory created for an added file, which stays;
- the identity of a written file: ``os.replace`` installs a new file, so another hard link to the old file, its
  alternate data streams, its owner and its access-control entries are not carried over (its permission bits are),
  on a successful write as on an undo;
- a process killed while the patch is written, which can leave a temporary file and part of the patch on disk.
An undo that itself fails, a path that can no longer be walked, or a failed write's temporary file that cannot be
removed raises :class:`PatchRestoreError`, which names every such file.

Bytes. Every file the patch updates, moves or deletes must be UTF-8 text. A file is matched and written as UTF-8 text with its own line endings: an untouched line keeps its ending, a
context line keeps the file's own text, and an added line takes the ending most lines of the file use (LF on a tie
and in a file with no line break). A BOM and the presence or absence of a last line break are kept. A file that is
not UTF-8 is refused by name. An added file is written as LF text with no BOM. The patch text's own line endings do
not matter.

Matching. A hunk's context and removed lines must equal the file's lines exactly, or else with trailing whitespace
ignored on both sides; nothing looser. A hunk that matches in more than one place, at the first level that matches at
all, fails, and so does an ``@@`` line that names more than one line.
"""

from __future__ import annotations

import hashlib
import os
import stat
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

BEGIN = "*** Begin Patch"
END = "*** End Patch"
ADD = "*** Add File: "
DELETE = "*** Delete File: "
UPDATE = "*** Update File: "
MOVE = "*** Move to: "
END_OF_FILE = "*** End of File"
_HEADERS = (ADD, DELETE, UPDATE, MOVE)
#: The longest patch text the tool takes, in characters.
MAX_PATCH_CHARS = 262_144
#: The most files one patch may name; a move names two.
MAX_FILES = 64
#: The largest file a patch may update, move or delete, in bytes. Each is held twice in memory while a patch runs.
MAX_FILE_BYTES = 8_388_608
#: The two match levels, in the order they are tried.
EXACT = "exact"
TRAILING_WHITESPACE = "trailing-whitespace"
_BOM = b"\xef\xbb\xbf"
#: The reparse-point bit of ``st_file_attributes``, read through ``getattr`` so the walk runs where lstat has no such
#: field.
_REPARSE_POINT = 0x400

APPLY_PATCH_DESCRIPTION = (
    "Add, update, move or delete several files in one call, all or nothing: every hunk is matched before any file "
    "is written, and a failure leaves every file as it was. Prefer one apply_patch call per logical change over "
    "many single edits. Paths are relative to the project root, the directory that holds src/ and tests/. "
    "Format:\n"
    "*** Begin Patch\n"
    "*** Add File: <path>\n"
    "+<each line of the new file>\n"
    "*** Update File: <path>\n"
    "@@ <a line just above the change>\n"
    " <unchanged context line>\n"
    "-<line to remove>\n"
    "+<line to add>\n"
    "*** Delete File: <path>\n"
    "*** End Patch\n"
    "The @@ line may be left out or bare. Put *** Move to: <new path> right after an *** Update File: line to "
    "rename that file. Give about three context lines around each change; a hunk must match the file exactly, or "
    "with only trailing whitespace differing, in exactly one place. Put *** End of File after a hunk that ends at "
    "the last line. Line endings, a BOM and a missing last line break are kept. UTF-8 text files only.\n"
    f"A patch holds at most {MAX_PATCH_CHARS:,} characters.\n"
    "Example:\n"
    "*** Begin Patch\n"
    "*** Update File: src/app.py\n"
    "@@ def main():\n"
    "     print(\"start\")\n"
    "-    return 1\n"
    "+    return 0\n"
    "*** Add File: src/util.py\n"
    "+VALUE = 1\n"
    "*** End Patch"
)


class PatchInvalid(Exception):
    """The patch text, or a hunk of it against its file, is wrong: the caller's input. Nothing was written."""


class PatchRefused(Exception):
    """A path is one the write rules or this module's path rules refuse, the read policy refuses to read a file the
    patch reads, or a file is not UTF-8 text or is over the size bound. Nothing was written."""


class PatchFailed(Exception):
    """A write or delete failed, or a file changed on disk; every change already made was undone."""


class PatchRestoreError(Exception):
    """A write or delete failed and undoing the changes already made failed too; ``left_changed`` names the files."""

    def __init__(self, message: str, left_changed: list[str]) -> None:
        super().__init__(message)
        self.left_changed = left_changed


class TemporaryFileLeft(Exception):
    """A write failed and the temporary file it created could not be removed; ``path`` names that file."""

    def __init__(self, path: Path, cause: BaseException, cleanup: OSError) -> None:
        super().__init__(
            f"{type(cause).__name__}: {cause}; its temporary file {path.name} could not be removed "
            f"({type(cleanup).__name__}: {cleanup})"
        )
        self.path = path


@dataclass(frozen=True)
class _Hunk:
    """One hunk of an update: its number in its file, its ``@@`` anchor, its (mark, text) lines, and whether it ends
    the file."""

    number: int
    anchor: str | None
    lines: tuple[tuple[str, str], ...]
    end_of_file: bool


@dataclass(frozen=True)
class _Operation:
    kind: str
    path: str
    move_to: str | None = None
    added: tuple[str, ...] = ()
    hunks: tuple[_Hunk, ...] = ()


@dataclass(frozen=True)
class FileChange:
    """One file of an applied patch, as the tool reports it."""

    action: str
    path: str
    move_to: str | None = None
    endings: str = ""
    bom: bool = False
    hunks: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Write:
    target: Path
    display: str
    data: bytes
    before: bytes | None
    before_sha: bytes | None
    mode: int | None


@dataclass(frozen=True)
class _Delete:
    target: Path
    display: str
    before: bytes
    before_sha: bytes
    mode: int


def patch_paths(text: str) -> list[str]:
    """Every path a header line of ``text`` names (add, update, delete, move), read line by line without checking the
    rest of the format, so a caller can screen a patch that does not parse."""
    found: list[str] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        for header in _HEADERS:
            if line.startswith(header):
                found.append(line[len(header):].strip())
    return found


def parse_patch(text: str) -> list[_Operation]:
    """The operations of ``text`` in order; :class:`PatchInvalid` naming the patch line for text outside the format,
    or the character for text that is not UTF-8 text. Every path, added line, hunk line and anchor is a part of
    ``text``, so once ``text`` encodes, none of them can fail to encode at a write."""
    if len(text) > MAX_PATCH_CHARS:
        raise PatchInvalid(f"the patch is {len(text)} characters; this tool takes at most {MAX_PATCH_CHARS}")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise PatchInvalid(
            f"the patch text is not UTF-8 text: it holds a surrogate code point at character {exc.start}"
        ) from None
    lines = text.replace("\r\n", "\n").split("\n")
    first = 0
    while first < len(lines) and not lines[first].strip():
        first += 1
    if first >= len(lines) or lines[first].strip() != BEGIN:
        raise PatchInvalid(f"the first line must be {BEGIN!r}")
    last = len(lines) - 1
    while last > first and not lines[last].strip():
        last -= 1
    if last == first or lines[last].strip() != END:
        raise PatchInvalid(f"the last line must be {END!r}")
    operations: list[_Operation] = []
    index = first + 1
    while index < last:
        line = lines[index]
        number = index + 1
        if not line.strip():
            index += 1
        elif line.startswith(ADD):
            path = _header_path(line, ADD, number)
            index, added = _added_lines(lines, index + 1, last)
            operations.append(_Operation("add", path, added=added))
        elif line.startswith(DELETE):
            operations.append(_Operation("delete", _header_path(line, DELETE, number)))
            index += 1
        elif line.startswith(UPDATE):
            path = _header_path(line, UPDATE, number)
            index += 1
            move_to = None
            if index < last and lines[index].startswith(MOVE):
                move_to = _header_path(lines[index], MOVE, index + 1)
                index += 1
            index, hunks = _hunks(lines, index, last)
            if not hunks and move_to is None:
                raise PatchInvalid(f"line {number}: {path} has no hunk and no {MOVE.strip()!r} line")
            operations.append(_Operation("update", path, move_to=move_to, hunks=hunks))
        else:
            raise PatchInvalid(
                f"line {number}: expected {ADD.strip()!r}, {DELETE.strip()!r}, {UPDATE.strip()!r} or {END!r}, "
                f"found {line[:80]!r}"
            )
    if not operations:
        raise PatchInvalid("the patch names no file")
    return operations


def _header_path(line: str, header: str, number: int) -> str:
    path = line[len(header):].strip()
    if not path:
        raise PatchInvalid(f"line {number}: {header.strip()!r} names no path")
    return path


def _blank_run_ends_section(lines: list[str], index: int, last: int) -> bool:
    """Whether the blank lines from ``index`` run to the end of the patch or to a file header."""
    while index < last and not lines[index].strip():
        index += 1
    return index == last or (lines[index].startswith("*** ") and lines[index].strip() != END_OF_FILE)


def _added_lines(lines: list[str], index: int, last: int) -> tuple[int, tuple[str, ...]]:
    added: list[str] = []
    while index < last and not lines[index].startswith("*** "):
        line = lines[index]
        if not line.strip() and _blank_run_ends_section(lines, index, last):
            break
        if not line.startswith("+"):
            raise PatchInvalid(f"line {index + 1}: each line of an added file starts with '+'")
        added.append(line[1:])
        index += 1
    return index, tuple(added)


def _hunks(lines: list[str], index: int, last: int) -> tuple[int, tuple[_Hunk, ...]]:
    hunks: list[_Hunk] = []
    anchor: str | None = None
    body: list[tuple[str, str]] = []
    opened = False

    def finish(end_of_file: bool, at: int) -> None:
        if not body:
            raise PatchInvalid(f"line {at}: hunk {len(hunks) + 1} has no lines")
        hunks.append(_Hunk(len(hunks) + 1, anchor, tuple(body), end_of_file))

    while index < last:
        line = lines[index]
        # A directive line starts with its own "*": a line led by a space, "-" or "+" is a hunk line whatever its text.
        if line.rstrip() == END_OF_FILE:
            if not opened:
                raise PatchInvalid(f"line {index + 1}: {END_OF_FILE!r} follows no hunk line")
            finish(True, index + 1)
            anchor, body, opened = None, [], False
            index += 1
            continue
        if line.startswith("*** "):
            break
        if not line.strip() and _blank_run_ends_section(lines, index, last):
            break
        if line == "@@" or line.startswith("@@ "):
            if opened:
                finish(False, index + 1)
            anchor, body, opened = (line[3:] if line != "@@" else None), [], True
        elif line[:1] in (" ", "-", "+"):
            body.append((line[0], line[1:]))
            opened = True
        elif line == "":
            body.append((" ", ""))
            opened = True
        else:
            raise PatchInvalid(f"line {index + 1}: a hunk line starts with ' ', '-' or '+', found {line[:80]!r}")
        index += 1
    if opened:
        finish(False, index)
    return index, tuple(hunks)


def _checked(root: Path, path_text: str, refuse: Callable[[str], str | None]) -> Path:
    """The absolute path ``path_text`` names (relative to ``root``) once every path rule lets it through."""
    if "\x00" in path_text:
        raise PatchRefused(f"{path_text!r} holds a NUL character")
    if ":" in os.path.splitdrive(path_text)[1]:
        raise PatchRefused(f"{path_text!r} holds ':' after its drive, which names an alternate data stream on Windows")
    parts = os.path.splitdrive(path_text)[1].replace("\\", "/").split("/")
    if any(part not in (".", "..") and part != part.rstrip(" .") for part in parts):
        raise PatchRefused(
            f"{path_text!r} has a path component that ends in a space or a dot, which Windows does not keep"
        )
    candidate = Path(path_text)
    target = Path(os.path.abspath(candidate if candidate.is_absolute() else root / candidate))
    refused = refuse(str(target))
    if refused is not None:
        raise PatchRefused(refused)
    base = Path(os.path.abspath(root))
    if target == base or not target.is_relative_to(base):
        raise PatchRefused(f"{path_text!r} is outside the project tree")
    _check_components(base, target, path_text)
    return target


def _check_components(base: Path, target: Path, path_text: str) -> None:
    """:class:`PatchRefused` when a component of ``target`` below ``base`` is a link or reparse point, and
    :class:`PatchInvalid` when one above the last is not a directory. The walk ends at the first that does not
    exist."""
    parts = target.relative_to(base).parts
    current = base
    for position, part in enumerate(parts, start=1):
        current = current / part
        try:
            info = os.lstat(current)
        except (FileNotFoundError, NotADirectoryError):
            return
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT:
            raise PatchRefused(f"{path_text!r} goes through a link or reparse point at {current}")
        if position < len(parts) and not stat.S_ISDIR(info.st_mode):
            raise PatchInvalid(f"{path_text}: {current} is not a directory")


def _snapshot(target: Path, display: str) -> tuple[bytes, int]:
    """The bytes and permission bits of the regular file ``target``."""
    try:
        info = os.lstat(target)
    except FileNotFoundError:
        raise PatchInvalid(f"{display} does not exist") from None
    if not stat.S_ISREG(info.st_mode):
        raise PatchInvalid(f"{display} is not a regular file")
    if info.st_size > MAX_FILE_BYTES:
        raise PatchRefused(f"{display} is {info.st_size} bytes; this tool changes files of at most {MAX_FILE_BYTES} bytes")
    return target.read_bytes(), stat.S_IMODE(info.st_mode)


def _check_removable(display: str, mode: int) -> None:
    """:class:`PatchRefused` on Windows when the file a delete or a move would remove is read-only: Windows does not
    remove a read-only file, so the step would fail after the writes, and this module never changes the mode of a
    file that existed before the patch. On POSIX removing a file needs only a writable directory: nothing is refused."""
    if os.name == "nt" and not mode & stat.S_IWRITE:
        raise PatchRefused(f"{display} is read-only; Windows cannot remove it, so this tool does not delete or move it")


def _split(text: str) -> list[tuple[str, str]]:
    """``text`` as (line, ending) pairs; the ending is CRLF, LF, or empty for a last line with no break."""
    lines: list[tuple[str, str]] = []
    start = 0
    while start < len(text):
        stop = text.find("\n", start)
        if stop < 0:
            lines.append((text[start:], ""))
            break
        if stop > start and text[stop - 1] == "\r":
            lines.append((text[start:stop - 1], "\r\n"))
        else:
            lines.append((text[start:stop], "\n"))
        start = stop + 1
    return lines


def _counts(lines: list[tuple[str, str]]) -> tuple[int, int]:
    """How many lines end with CRLF and how many with LF."""
    return sum(1 for _body, end in lines if end == "\r\n"), sum(1 for _body, end in lines if end == "\n")


def _new_ending(lines: list[tuple[str, str]]) -> str:
    """The ending an added line takes: the one most lines use, LF on a tie or with no line break."""
    crlf, lf = _counts(lines)
    return "\r\n" if crlf > lf else "\n"


def _style(lines: list[tuple[str, str]]) -> str:
    """``lf``, ``crlf``, ``mixed`` or ``none`` (no line break) for ``lines``."""
    crlf, lf = _counts(lines)
    if crlf and lf:
        return "mixed"
    return "crlf" if crlf else "lf" if lf else "none"


def _as_is(text: str) -> str:
    return text


def _find(
    display: str, bodies: list[str], wanted: list[str], start: int, hunk: _Hunk, total: int, what: str,
    *, end_of_file: bool = False,
) -> tuple[int, str]:
    """Where ``wanted`` lies in ``bodies`` at or after ``start`` (at the very end with ``end_of_file``), and the level
    that found it; :class:`PatchInvalid` when no level finds it or the first level that finds it finds it twice."""
    span = len(wanted)
    last = len(bodies) - span
    candidates = ([last] if last >= start else []) if end_of_file else list(range(start, last + 1))
    for level, norm in ((EXACT, _as_is), (TRAILING_WHITESPACE, str.rstrip)):
        normed = [norm(body) for body in bodies]
        want = [norm(text) for text in wanted]
        hits = [at for at in candidates if normed[at:at + span] == want]
        if len(hits) == 1:
            return hits[0], level
        if hits:
            places = ", ".join(str(at + 1) for at in hits[:5])
            raise PatchInvalid(
                f"{display} hunk {hunk.number} of {total}: its {what} matches at lines {places} ({level}); "
                "give more context lines or an @@ line so that it names one place"
            )
    where = "at the end of the file" if end_of_file else f"at or after line {start + 1}"
    raise PatchInvalid(f"{display} hunk {hunk.number} of {total}: its {what} is not in the file {where}")


def _locate(display: str, bodies: list[str], hunk: _Hunk, cursor: int, total: int) -> tuple[int, str]:
    """Where ``hunk`` applies, searching from ``cursor`` (after its ``@@`` line when it names one), and how it
    matched."""
    start = cursor
    if hunk.anchor is not None:
        at, _level = _find(display, bodies, [hunk.anchor], start, hunk, total, "@@ line")
        start = at + 1
    old = [text for mark, text in hunk.lines if mark != "+"]
    if not old:
        return (len(bodies) if hunk.end_of_file else start), EXACT
    return _find(display, bodies, old, start, hunk, total, "context", end_of_file=hunk.end_of_file)


def _decoded(display: str, before: bytes) -> tuple[bool, str]:
    """Whether ``before`` starts with a BOM, and its text after the BOM; :class:`PatchRefused` naming the offset in the
    file (the BOM counted) when it is not UTF-8."""
    bom = before.startswith(_BOM)
    raw = before[len(_BOM):] if bom else before
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        offset = exc.start + (len(_BOM) if bom else 0)
        raise PatchRefused(f"{display} is not UTF-8 text (byte {offset}); this tool changes UTF-8 text files only") from None
    return bom, text


def _updated(display: str, before: bytes, hunks: tuple[_Hunk, ...]) -> tuple[bytes, str, bool, tuple[str, ...]]:
    """The bytes after ``hunks``, the file's endings, whether it has a BOM, and how each hunk matched."""
    bom, text = _decoded(display, before)
    lines = _split(text)
    bodies = [body for body, _end in lines]
    ending = _new_ending(lines)
    trailing = not lines or lines[-1][1] != ""
    out: list[tuple[str, str]] = []
    reports: list[str] = []
    cursor = 0
    for hunk in hunks:
        at, level = _locate(display, bodies, hunk, cursor, len(hunks))
        out.extend(lines[cursor:at])
        taken = 0
        for mark, body in hunk.lines:
            if mark == "+":
                out.append((body, ending))
                continue
            original = lines[at + taken]
            taken += 1
            if mark == " ":
                out.append(original)
        cursor = at + taken
        reports.append(f"hunk {hunk.number} {level} at line {at + 1}")
    out.extend(lines[cursor:])
    settled = [(body, end or ending) for body, end in out]
    if settled and not trailing:
        settled[-1] = (settled[-1][0], "")
    data = "".join(body + end for body, end in settled).encode("utf-8")
    return (_BOM + data if bom else data), _style(settled), bom, tuple(reports)


def _plan(
    operations: list[_Operation], root: Path, refuse: Callable[[str], str | None],
    refuse_read: Callable[[str], str | None],
) -> tuple[list[FileChange], list[_Write], list[_Delete]]:
    """Every check and every match of the patch, and the writes and deletes it needs; nothing touches the disk but
    reads. Every path and move destination is checked and claimed before any file is read; every file it reads
    passes ``refuse_read`` before a byte of it is read."""
    seen: dict[str, str] = {}
    changes: list[FileChange] = []
    writes: list[_Write] = []
    deletes: list[_Delete] = []

    def claim(path_text: str) -> Path:
        target = _checked(root, path_text, refuse)
        key = os.path.normcase(str(target))
        if key in seen:
            raise PatchInvalid(f"{path_text} is named twice in the patch (also as {seen[key]}); give each file one operation")
        for other, other_text in seen.items():
            if key.startswith(other + os.sep) or other.startswith(key + os.sep):
                raise PatchInvalid(f"{path_text} and {other_text} cannot both be files: one would be the other's directory")
        if len(seen) >= MAX_FILES:
            raise PatchInvalid(f"the patch names more than {MAX_FILES} files")
        seen[key] = path_text
        return target

    def claim_both(operation: _Operation) -> tuple[_Operation, Path, tuple[str, Path] | None]:
        """An operation's path, then its move destination (with its text), checked and claimed."""
        target = claim(operation.path)
        return operation, target, None if operation.move_to is None else (operation.move_to, claim(operation.move_to))

    claimed = [claim_both(operation) for operation in operations]  # every path claimed before any file is read
    for operation, target, move in claimed:
        if operation.kind == "add":
            if os.path.lexists(target):
                raise PatchInvalid(f"{operation.path} already exists; change it with {UPDATE.strip()!r}")
            data = "".join(line + "\n" for line in operation.added).encode("utf-8")
            writes.append(_Write(target, operation.path, data, None, None, None))
            changes.append(FileChange("add", operation.path, endings="lf" if operation.added else "none"))
            continue
        unreadable = refuse_read(str(target))  # the read policy, before a byte of the file is read
        if unreadable is not None:
            raise PatchRefused(f"{operation.path}: {unreadable}")
        before, mode = _snapshot(target, operation.path)
        if operation.kind == "delete" or move is not None:
            _check_removable(operation.path, mode)  # a delete's file or a move's source
        bom, text = _decoded(operation.path, before)  # every file the patch reads, a delete's too
        digest = hashlib.sha256(before).digest()
        if operation.kind == "delete":
            deletes.append(_Delete(target, operation.path, before, digest, mode))
            changes.append(FileChange("delete", operation.path))
            continue
        if operation.hunks:
            data, endings, bom, reports = _updated(operation.path, before, operation.hunks)
        else:
            data, endings, reports = before, _style(_split(text)), ()
        if move is None:
            writes.append(_Write(target, operation.path, data, before, digest, mode))
            changes.append(FileChange("update", operation.path, endings=endings, bom=bom, hunks=reports))
            continue
        move_to, destination = move
        if os.path.lexists(destination):
            raise PatchInvalid(f"{move_to} already exists; a move needs a new path")
        writes.append(_Write(destination, move_to, data, None, None, mode))
        deletes.append(_Delete(target, operation.path, before, digest, mode))
        changes.append(FileChange("move", operation.path, move_to=move_to, endings=endings, bom=bom, hunks=reports))
    return changes, writes, deletes


def _still_as_matched(base: Path, path: Path, display: str, before_sha: bytes | None) -> None:
    """Just before a write or delete: the path rules again, and the file as it was matched (absent for a new one)."""
    _check_components(base, path, display)
    if before_sha is None:
        if os.path.lexists(path):
            raise PatchFailed(f"{display} appeared on disk after the patch was matched")
        return
    if hashlib.sha256(path.read_bytes()).digest() != before_sha:
        raise PatchFailed(f"{display} changed on disk after the patch was matched; read it again and send the patch again")


def write_atomic(target: Path, data: bytes, mode: int | None) -> None:
    """Write ``data`` to a new temporary file beside ``target``, give it ``mode`` when one is given, then move it over
    ``target`` with ``os.replace``. The temporary name is ``.apply_patch-<hex>.tmp``, 49 characters whatever the
    target's name, so any valid target name can be written. When a later step fails, the temporary file this call
    created is made writable again (``mode`` may have made it read-only, and Windows does not remove a read-only file)
    and removed; when it cannot be removed, :class:`TemporaryFileLeft` names it. The permission bits of ``target``
    itself are never changed."""
    temporary = target.with_name(f".apply_patch-{uuid.uuid4().hex}.tmp")
    created = False
    try:
        with open(temporary, "xb") as handle:
            created = True
            handle.write(data)
        if mode is not None:
            os.chmod(temporary, mode)
        os.replace(temporary, target)
    except BaseException as exc:
        if created:
            try:
                os.chmod(temporary, stat.S_IREAD | stat.S_IWRITE)  # this call's own temporary file
                remove_file(temporary)
            except FileNotFoundError:
                pass
            except OSError as cleanup:
                if isinstance(exc, Exception):
                    raise TemporaryFileLeft(temporary, exc, cleanup) from exc
        raise


def remove_file(path: Path) -> None:
    """Remove one file: a delete of the patch, an added file being undone, or a temporary file."""
    os.unlink(path)


def _shown(base: Path, path: Path) -> str:
    """``path`` relative to ``base``, with forward slashes, as the tool reports a file."""
    return path.relative_to(base).as_posix()


def _restore(base: Path, done: list[tuple[Path, str, bytes | None, int | None]]) -> list[str]:
    """Undo ``done``, last first, each path walked again first; the files that could not be restored. A path that
    now goes through a link or reparse point is not followed: it is listed, as is a temporary file left behind. An
    undo changes no file's mode: a path another process has swapped for a link to some other file is never made
    writable, and a file that cannot be removed is listed."""
    left: list[str] = []
    for target, display, before, mode in reversed(done):
        try:
            _check_components(base, target, display)  # an undo never follows a link swapped in
            if before is None:
                remove_file(target)
            else:
                write_atomic(target, before, mode)
        except TemporaryFileLeft as exc:
            left.extend([display, _shown(base, exc.path)])
        except Exception:
            left.append(display)
    return left


def _apply(root: Path, writes: list[_Write], deletes: list[_Delete]) -> None:
    """The writes in patch order, then the deletes; any failure undoes what was done."""
    base = Path(os.path.abspath(root))
    done: list[tuple[Path, str, bytes | None, int | None]] = []
    current = ""
    try:
        for write in writes:
            current = write.display
            _still_as_matched(base, write.target, write.display, write.before_sha)
            write.target.parent.mkdir(parents=True, exist_ok=True)
            write_atomic(write.target, write.data, write.mode)
            done.append((write.target, write.display, write.before, write.mode))
        for delete in deletes:
            current = delete.display
            _still_as_matched(base, delete.target, delete.display, delete.before_sha)
            remove_file(delete.target)
            done.append((delete.target, delete.display, delete.before, delete.mode))
    except Exception as exc:
        known = isinstance(exc, (PatchFailed, PatchRefused, PatchInvalid, TemporaryFileLeft))
        reason = str(exc) if known else f"{type(exc).__name__}: {exc}"
        left = _restore(base, done)
        if isinstance(exc, TemporaryFileLeft):
            left.insert(0, _shown(base, exc.path))
        if left:
            raise PatchRestoreError(
                f"{current}: {reason}; these files could not be restored and are left changed: {', '.join(left)}", left,
            ) from exc
        undone = f"the {len(done)} change(s) already made were undone" if done else "no file had been changed yet"
        raise PatchFailed(f"{current}: {reason}; {undone}, so every file is as it was") from exc


def apply_patch_text(
    text: str, *, root: Path, refuse: Callable[[str], str | None], refuse_read: Callable[[str], str | None],
) -> list[FileChange]:
    """Apply the patch ``text`` to files below ``root``, all or nothing (module docstring). ``refuse`` gives the reason
    a write rule refuses an absolute path, or None; ``refuse_read`` gives the reason the read policy refuses to read
    one, or None, and is asked for every file the patch reads (an update's, a move's source, a delete's) before a byte
    of it is read. An add's path and a move's destination are written, not read: ``refuse`` judges them.

    Raises :class:`PatchInvalid` or :class:`PatchRefused` (nothing written), :class:`PatchFailed` (every change
    already made undone) or :class:`PatchRestoreError` (names the files left changed)."""
    operations = parse_patch(text)
    changes, writes, deletes = _plan(operations, root, refuse, refuse_read)
    _apply(root, writes, deletes)
    return changes


def render_changes(changes: list[FileChange]) -> str:
    """The tool's success text: one line per file with its action, its line endings and how each hunk matched."""
    lines = [f"apply_patch applied {len(changes)} file change(s), all of them:"]
    for change in changes:
        if change.action == "add":
            lines.append(f"added {change.path} (endings: {change.endings})")
        elif change.action == "delete":
            lines.append(f"deleted {change.path}")
        else:
            name = change.path if change.move_to is None else f"{change.path} -> {change.move_to}"
            verb = "updated" if change.move_to is None else "moved"
            bom = ", BOM kept" if change.bom else ""
            hunks = "; ".join(change.hunks) if change.hunks else "content unchanged"
            lines.append(f"{verb} {name} (endings: {change.endings}{bom}): {hunks}")
    return "\n".join(lines)
```

### Q-2: `src/probos/cognitive/swe_harness/tools.py` (base `:5-8`, the module docstring; commit C1)

SEARCH:
```python
Each adapter satisfies AD-423a ``Tool`` Protocol. ``register_native_swe_tools``
batch-registers all twelve into the AD-423a/b ``ToolRegistry`` under the
``engineering`` domain with rank-keyed ``default_permissions`` aligned to
AD-423b's permission ladder.
```
REPLACE:
```python
Each adapter satisfies AD-423a ``Tool`` Protocol. ``register_native_swe_tools``
batch-registers all of them into the AD-423a/b ``ToolRegistry`` under the
``engineering`` domain with rank-keyed ``default_permissions`` aligned to
AD-423b's permission ladder. AD-544 shipped twelve; AD-1332 S1 (#1535) adds the
thirteenth, ``ApplyPatchTool`` (its engine is ``apply_patch.py``).
```

### Q-3: `src/probos/cognitive/swe_harness/tools.py` (base `:27-32`, imports; commit C1)

SEARCH:
```python
from probos.cognitive.standing_orders import (
    is_standing_order_name,
    standing_order_names,
    standing_orders_dir,
)
from probos.execution.command_env import build_command_env
```
REPLACE:
```python
from probos.cognitive.standing_orders import (
    is_standing_order_name,
    standing_order_names,
    standing_orders_dir,
)
from probos.cognitive.swe_harness import apply_patch as patch_engine
from probos.execution.command_env import build_command_env
```

### Q-4: `src/probos/cognitive/swe_harness/tools.py` (base `:1340-1345`, after `EditFileTool`; commit C1)

SEARCH:
```python
            return ToolResult(error=f"edit_file failed: {exc}")


# --------------------------------------------------------------------------
# Shell tools (Trust 0.5+ Commander / WRITE)
```
REPLACE:
```python
            return ToolResult(error=f"edit_file failed: {exc}")


class ApplyPatchTool:
    """AD-1332 S1 (#1535): apply one multi-file patch, all or nothing (the engine is ``swe_harness/apply_patch.py``).

    Paths are relative to the checkout (``_PROJECT_ROOT.parent``, the native build's working directory) and must lie
    below it. Every path in the patch, a move's destination and a delete's file included, passes the three write rules
    ``WriteFileTool`` applies (AD-1344, BF-943, BF-911), judged on the absolute path the engine writes, each under the
    checkout and under ``_PROJECT_ROOT`` (Write File's root), then the engine's own rules: no link or reparse point below the checkout and no alternate data stream. Every
    file the patch reads (an update's, a move's source, a delete's) also passes ``read_file``'s read policy
    (``file_access.ReadFloor``) before a byte of it is read, so a patch cannot read, relocate or delete a file
    ``read_file`` refuses. No setting allows more. Under the strict effect broker ``effect_adapters._ApplyPatchEffectAdapter`` refuses the call at prepare; a
    call that still arrives with a dispatch context is refused here. Runs on the event loop, as ``WriteFileTool``
    does, bounded by the engine's ``MAX_FILES`` and ``MAX_FILE_BYTES``.
    """

    tool_id: str = "apply_patch"
    name: str = "Apply Patch"
    tool_type: ToolType = ToolType.UTILITY_AGENT
    description: str = patch_engine.APPLY_PATCH_DESCRIPTION
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"patch": {"type": "string"}},
        "required": ["patch"],
    }
    output_schema: dict[str, Any] = {"type": "string"}

    def __init__(self, runtime: "ProbOSRuntime") -> None:
        self._runtime = runtime

    def _write_rule_refusal(self, path_text: str) -> str | None:
        """The reason the first of ``WriteFileTool``'s three write rules refuses the absolute ``path_text``, or None.

        Each rule judges it under two roots: the checkout, which this tool confines to, and ``_PROJECT_ROOT``
        (``<checkout>/src``), which Write File gives the same rules. BF-943 protects its entries below its root
        argument, so judging under the checkout alone would let ``src/AGENTS.md`` through, which Write File refuses."""
        roots = (_PROJECT_ROOT.parent, _PROJECT_ROOT)  # the patch root, then write_file's root
        for root in roots:
            refused = constitution_write_refusal(path_text, root)  # AD-1344: apply_patch
            if refused is not None:
                logger.warning("AD-1344 ApplyPatchTool refused operation=apply_patch reason_code=constitution_refused")
                return refused
        for root in roots:
            refused = captain_document_write_refusal(path_text, root)  # BF-943: apply_patch
            if refused is not None:
                logger.warning("BF-943 ApplyPatchTool refused operation=apply_patch reason_code=captain_document_refused")
                return refused
        for root in roots:
            refused = protected_write_refusal(path_text, root=root, runtime=self._runtime)  # BF-911: apply_patch
            if refused is not None:
                logger.warning("BF-911 ApplyPatchTool refused operation=apply_patch reason_code=protected_write_refused")
                return refused
        return None

    @staticmethod
    def _read_refusal(floor: ReadFloor, path_text: str) -> str | None:
        """AD-1332 S1 (review round 2): why ``read_file``'s policy refuses to read the absolute ``path_text``, or None.

        ``floor`` is ``file_access.ReadFloor``, composed as ``read_file``'s own policy is: the runtime data directory
        and the config files refused, the agent workspace exempt, the operator's read roots when set. The three write
        rules do not cover the whole data directory, which ``--data-dir`` may place below the checkout. An add's path
        and a move's destination are written, not read; the write rules judge them."""
        if floor.permits(path_text):
            return None
        return (
            "read_file's policy refuses to read it (the runtime's data directory, a config file or a credential file, "
            "or a path outside the operator's read roots), so this tool does not read, move or delete it"
        )

    async def invoke(
        self, params: dict[str, Any], context: dict[str, Any] | None = None
    ) -> ToolResult:
        refusal = refuse_undeclared_params(self, params)
        if refusal is not None:
            # Marked as the caller's input (BF-975), so repeated misnamed keys are not tool-defect evidence.
            return ToolResult(error=f"apply_patch_invalid: {refusal.error}")
        patch = params.get("patch")
        if not isinstance(patch, str) or not patch.strip():
            return ToolResult(
                error=(
                    f"apply_patch_invalid: patch must be the patch text, from '{patch_engine.BEGIN}' to "
                    f"'{patch_engine.END}'."
                )
            )
        strict_dispatch = (context or {}).get("_effect_dispatch_context")
        if strict_dispatch is not None:
            logger.warning("AD-1332 ApplyPatchTool refused operation=apply_patch reason_code=strict_broker_unsupported")
            return ToolResult(
                error=f"apply_patch refused: the strict effect broker cannot yet authorize the files of a patch. {_WRITE_REFUSAL_NEXT}"
            )
        try:
            floor = ReadFloor(self._runtime)  # read_file's policy, composed once per call
            changes = patch_engine.apply_patch_text(
                patch, root=_PROJECT_ROOT.parent, refuse=self._write_rule_refusal,
                refuse_read=lambda path_text: self._read_refusal(floor, path_text),
            )
        except patch_engine.PatchInvalid as exc:
            return ToolResult(
                error=f"apply_patch_invalid: {exc}. Nothing was written: read the files again and send the whole patch again."
            )
        except patch_engine.PatchRefused as exc:
            logger.warning("AD-1332 ApplyPatchTool refused operation=apply_patch reason_code=path_refused")
            return ToolResult(error=f"apply_patch refused: {exc}. Nothing was written. {_WRITE_REFUSAL_NEXT}")
        except patch_engine.PatchRestoreError as exc:
            logger.error(
                "AD-1332 ApplyPatchTool could not undo a failed patch operation=apply_patch left_changed=%d",
                len(exc.left_changed),
            )
            return ToolResult(error=f"apply_patch failed: {exc}.")
        except patch_engine.PatchFailed as exc:
            logger.warning("AD-1332 ApplyPatchTool failed operation=apply_patch reason_code=write_failed")
            return ToolResult(error=f"apply_patch failed: {exc}.")
        except Exception as exc:
            logger.warning("AD-1332 ApplyPatchTool failed operation=apply_patch error_type=%s", type(exc).__name__)
            return ToolResult(error=f"apply_patch failed: {type(exc).__name__}: {exc}. Nothing was written.")
        return ToolResult(output=patch_engine.render_changes(changes))


# --------------------------------------------------------------------------
# Shell tools (Trust 0.5+ Commander / WRITE)
```

### Q-5: `src/probos/cognitive/swe_harness/tools.py` (base `:1531-1532`, `register_native_swe_tools`'s docstring; commit C1)

SEARCH:
```python
) -> int:
    """AD-544: Register all 12 native SWE tools into the registry.
```
REPLACE:
```python
) -> int:
    """AD-544: Register all 13 native SWE tools into the registry (AD-1332 S1 adds apply_patch).
```

### Q-6: `src/probos/cognitive/swe_harness/tools.py` (base `:1565-1567`, the entries; commit C1)

SEARCH:
```python
        (WriteFileTool(runtime), write_perms),
        (EditFileTool(runtime), write_perms),
        # BF-890: the operator's declared names (execution.command_env_passthrough).
```
REPLACE:
```python
        (WriteFileTool(runtime), write_perms),
        (EditFileTool(runtime), write_perms),
        (ApplyPatchTool(runtime), write_perms),  # AD-1332 S1 (#1535): write_file's ladder
        # BF-890: the operator's declared names (execution.command_env_passthrough).
```

### Q-7: `src/probos/execution/effect_adapters.py` (base `:325-328`, before `_OpaqueEffectAdapter`; commit C1)

SEARCH:
```python
class _OpaqueEffectAdapter(_BaseEffectAdapter):
    def prepare(
        self,
        *,
```
REPLACE:
```python
#: AD-1332 S1 (#1535): the reason the strict broker refuses ``ApplyPatchTool`` before invoking it. The executor returns
#: it as the call's error text, so ``agentic_dispatch._NEVER_RAN_REFUSALS`` names it: a call that never ran is no
#: tool-defect evidence. A reason code matches ``authority._REASON_CODE_RE`` and so cannot carry the BF-975 mark.
APPLY_PATCH_DENIAL_REASON = "patch_targets_unsupported"


class _ApplyPatchEffectAdapter(_BaseEffectAdapter):
    """AD-1332 S1 (#1535): ``ApplyPatchTool`` under the strict broker. A patch names many files and the strict route
    authorizes and locks one target (``_NativeFileEffectAdapter``), so the call is refused at prepare until a later
    slice gives a patch's targets strict support. A filesystem effect that is not idempotent and is not retried; the
    kind stays opaque so no single strict target is handed to the tool."""

    kind = "opaque"

    def prepare(
        self,
        *,
        tool_id: str,
        params: dict[str, Any],
        context: dict[str, Any],
    ) -> PreparedEffect:
        return PreparedEffect(
            requested_tool_id=tool_id,
            resolved_tool_id=tool_id,
            effect_class="filesystem",
            adapter_kind="opaque",
            canonical_target=_digest("probos.apply-patch-target.v1", tool_id),
            parameter_shape_sha256=_shape(context),
            continuation_binding_sha256=_digest(
                "probos.apply-patch-continuation.v1",
                {"patch": _digest("probos.apply-patch-text.v1", params.get("patch"))},
            ),
            isolation_binding_sha256="",
            idempotency="non_idempotent",
            retry_disposition="blocked",
            denial_reason=APPLY_PATCH_DENIAL_REASON,
        )


class _OpaqueEffectAdapter(_BaseEffectAdapter):
    def prepare(
        self,
        *,
```

### Q-8: `src/probos/execution/effect_adapters.py` (base `:357-359`, the registry; commit C1)

SEARCH:
```python
        if module == "probos.cognitive.swe_harness.tools" and name == "EditFileTool":
            return _NativeFileEffectAdapter(tool=tool, edit=True)
        if module == "probos.tools.code_execution_tool" and name == "CodeExecutionTool":
```
REPLACE:
```python
        if module == "probos.cognitive.swe_harness.tools" and name == "EditFileTool":
            return _NativeFileEffectAdapter(tool=tool, edit=True)
        if module == "probos.cognitive.swe_harness.tools" and name == "ApplyPatchTool":
            return _ApplyPatchEffectAdapter()  # AD-1332 S1 (#1535): refused at prepare
        if module == "probos.tools.code_execution_tool" and name == "CodeExecutionTool":
```

### Q-9: `src/probos/execution/effect_broker.py` (base `:335-338`, `_classify`; commit C1)

SEARCH:
```python
            effect_class = explicit_class
        elif tool_id in {"write_file", "edit_file"}:
            effect_class = "filesystem"
        elif tool_id == "run_command":
```
REPLACE:
```python
            effect_class = explicit_class
        elif tool_id in {"write_file", "edit_file", "apply_patch"}:  # AD-1332 S1 (#1535)
            effect_class = "filesystem"
        elif tool_id == "run_command":
```

### Q-10: `src/probos/cognitive/swe_harness/policies.py` (base `:26-28`, the docstring; commit C1)

SEARCH:
```python
    - For ``run_command``: substring match against the ``command`` and
      ``working_directory`` params (if present).
    - All other tools: hook returns True (no path semantics, no enforcement).
```
REPLACE:
```python
    - For ``run_command``: substring match against the ``command`` and
      ``working_directory`` params (if present).
    - For ``apply_patch`` (AD-1332 S1): substring match against each path a
      header line of the ``patch`` param names (``apply_patch.patch_paths``).
    - All other tools: hook returns True (no path semantics, no enforcement).
```

### Q-11: `src/probos/cognitive/swe_harness/policies.py` (base `:12-15`, imports; commit C1)

SEARCH:
```python
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)
```
REPLACE:
```python
import logging
from typing import Any, Callable

from probos.cognitive.swe_harness.apply_patch import patch_paths

logger = logging.getLogger(__name__)
```

### Q-12: `src/probos/cognitive/swe_harness/policies.py` (base `:52-61`, the targets; commit C1)

SEARCH:
```python
            if tool_id == "run_command":
                if "command" in params and params["command"] is not None:
                    check_targets.append(str(params["command"]))
                if (
                    "working_directory" in params
                    and params["working_directory"] is not None
                ):
                    check_targets.append(str(params["working_directory"]))

            for target in check_targets:
```
REPLACE:
```python
            if tool_id == "run_command":
                if "command" in params and params["command"] is not None:
                    check_targets.append(str(params["command"]))
                if (
                    "working_directory" in params
                    and params["working_directory"] is not None
                ):
                    check_targets.append(str(params["working_directory"]))
            if tool_id == "apply_patch":  # AD-1332 S1 (#1535): every path the patch's header lines name
                check_targets.extend(patch_paths(str(params.get("patch") or "")))

            for target in check_targets:
```

### Q-13: `src/probos/cognitive/swe_harness/native_builder.py` (base `:47-51`, the build tool list; commit C1)

SEARCH:
```python
_HARNESS_TOOL_IDS_BUILD = [
    "read_file",
    "edit_file",
    "write_file",
    "list_files",
```
REPLACE:
```python
_HARNESS_TOOL_IDS_BUILD = [
    "read_file",
    "edit_file",
    "write_file",
    "apply_patch",  # AD-1332 S1 (#1535)
    "list_files",
```

### Q-14: `src/probos/cognitive/swe_harness/native_builder.py` (base `:261-263`, the inline prompt; commit C1)

SEARCH:
```python
            "Use `edit_file` for surgical changes within existing files; use `write_file` "
            "for new files. Use `run_command pytest <path>` to validate before claiming "
            "completion. End your final response with the final file content as either "
```
REPLACE:
```python
            "Use `edit_file` for surgical changes within existing files; use `write_file` "
            "for new files. "
            "Prefer one `apply_patch` call per logical change over many `edit_file` calls; "
            "it changes several files at once, all or nothing. "
            "Use `run_command pytest <path>` to validate before claiming "
            "completion. End your final response with the final file content as either "
```

### Q-15: `tests/test_ad1332_s1_apply_patch.py` (new file; commit C1)

```python
"""AD-1332 S1 (#1535): the apply_patch tool, its gate parity with write_file and edit_file, and its guidance.

Tool-level cases run on a checkout under tmp_path: ``swe_tools._PROJECT_ROOT`` is pointed at ``<checkout>/src``, as
tests/test_bf943_captain_document_write_refusal.py does, so the tool's root (that directory's parent) is the temporary
checkout and nothing in the repository can be written. Engine-level cases call ``apply_patch_text`` with
``root=tmp_path`` and no write rule. A step that must fail late is a test double over the engine's own
``write_atomic`` or ``remove_file``; every other step is the real one.
"""

from __future__ import annotations

import logging
import os
import re
import stat
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import agentic_dispatch
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.builder import BuildSpec
from probos.cognitive.swe_harness import apply_patch as engine
from probos.cognitive.swe_harness import native_builder
from probos.cognitive.swe_harness import tools as swe_tools
from probos.cognitive.swe_harness.agentic_loop import PARALLEL_SAFE_TOOL_IDS, AgenticResult
from probos.cognitive.swe_harness.policies import make_blocked_paths_hook
from probos.cognitive.swe_harness.tool_call import ToolCallRequest, ToolCallResult
from probos.cognitive.swe_harness.tools import ApplyPatchTool, register_native_swe_tools
from probos.config import NativeSWEHarnessConfig
from probos.execution.effect_adapters import APPLY_PATCH_DENIAL_REASON, _EffectAdapterRegistry
from probos.execution.effect_broker import GovernedEffectBroker
from probos.fault_detection import collect_tool_fault_batch
from probos.fault_report import detect_tool_defect
from probos.tools.effect_tiers import TIER_CRITICAL, tool_tier
from probos.tools.executor import ToolExecutor
from probos.tools.protocol import ToolPermission, ToolResult, is_caller_input_error
from probos.tools.registry import ToolRegistry
from tests.test_ad546_native_builder_harness import _make_harness
from tests.test_ad1328_s2a_run_command_tool import _invoke, strict_runtime  # noqa: F401 (pytest injects strict_runtime by name)

_WRITE_NEXT = (
    "Do not repeat this call: leave this file as it is, go on with the rest of your task, "
    "and say in your reply what change you wanted."
)
_RULE = "RULE-TEXT-1332"
_RULES = ("constitution_write_refusal", "captain_document_write_refusal", "protected_write_refusal")
_GUIDANCE = (
    "Prefer one `apply_patch` call per logical change over many `edit_file` calls; "
    "it changes several files at once, all or nothing. "
)
_DOUBLE = "disk full (test double)"
_BROKER_CONTEXT = {"_protected_agent_id": "agent-1", "_protected_parameter_shape_sha256": "0" * 64}


def _patch(*lines: str, joiner: str = "\n") -> str:
    return joiner.join(["*** Begin Patch", *lines, "*** End Patch"]) + joiner


#: An update, an add, a delete and a move with a hunk: writes a.txt, b.txt, e.txt, then deletes c.txt and d.txt.
_PATCH_FOUR = _patch(
    "*** Update File: a.txt", "@@", "-a", "+A",
    "*** Add File: b.txt", "+b",
    "*** Delete File: c.txt",
    "*** Update File: d.txt", "*** Move to: e.txt", "@@", "-d", "+D",
)


def _checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, bytes]) -> Path:
    """A checkout under ``tmp_path`` holding ``files``; the tool's root is pointed at it."""
    root = tmp_path / "checkout"
    (root / "src").mkdir(parents=True)
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    monkeypatch.setattr(swe_tools, "_PROJECT_ROOT", root / "src")
    return root


def _tree(root: Path) -> dict[str, bytes]:
    """Every file below ``root`` (with no link below it), by relative POSIX path, with its bytes."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


async def _apply(patch: str, context: dict[str, Any] | None = None) -> Any:
    return await ApplyPatchTool(SimpleNamespace()).invoke({"patch": patch}, context)


def _engine(root: Path, patch: str) -> list[engine.FileChange]:
    return engine.apply_patch_text(patch, root=root, refuse=lambda _path: None, refuse_read=lambda _path: None)


def _link(link: Path, target: Path) -> None:
    """A directory link: a junction on Windows (no privilege needed), a symlink elsewhere."""
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _unlink(link: Path) -> None:
    if os.name == "nt":
        link.rmdir()
    else:
        link.unlink()


def _run_of(*results: ToolResult) -> AgenticResult:
    """An agentic run of apply_patch calls answered by ``results`` in order, as the loop records them."""
    calls = [ToolCallRequest(name="apply_patch", arguments={"patch": "x"}, id=f"call-{n}") for n in range(len(results))]
    answers = [ToolCallResult.from_tool_result(f"call-{n}", result, 0.0) for n, result in enumerate(results)]
    return AgenticResult(tool_calls=calls, tool_results=answers)


def _defect_evidence(run: Any) -> tuple[bool, tuple[str, ...]]:
    """What the two fault detectors make of ``run``: a same-run defect or not, and the tools with batch evidence."""
    batch = collect_tool_fault_batch(run, classify_error=agentic_dispatch.classify_tool_fault_error)
    return detect_tool_defect(run) is not None, tuple(evidence.tool_id for evidence in batch.tools)


def _executor(runtime: Any) -> ToolExecutor:
    """Round 2: the native tools behind a plain executor with the default AD-548 blocked-paths hook, as finalize.py
    wires them (no strict broker)."""
    registry = ToolRegistry()
    register_native_swe_tools(registry, runtime)
    executor = ToolExecutor(registry=registry)
    executor.add_pre_hook(make_blocked_paths_hook(NativeSWEHarnessConfig().blocked_paths))
    return executor


async def _call(executor: ToolExecutor, tool_id: str, params: dict[str, Any]) -> ToolResult:
    """One call as an engineering lieutenant: read_file needs read, apply_patch needs write (the registered maps)."""
    required = ToolPermission.READ if tool_id == "read_file" else ToolPermission.WRITE
    return await executor.invoke(
        "lt-1", tool_id, params, required=required, agent_rank="lieutenant", agent_department="engineering", context={},
    )


# --- T1 to T4: acceptance 1 to 3 ---------------------------------------------------------------------------------


async def test_a_three_file_patch_applies_in_one_call_and_keeps_crlf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T1, acceptance 1: an add, an update with two hunks in a CRLF file and a delete, in one call."""
    crlf = b"".join(b"line %d\r\n" % n for n in range(1, 9))
    root = _checkout(tmp_path, monkeypatch, {"src/app.py": crlf, "docs/old.md": b"old\n"})
    result = await _apply(_patch(
        "*** Add File: src/new.py", "+VALUE = 1", "+",
        "*** Update File: src/app.py", "@@", " line 1", "-line 2", "+line two", " line 3",
        "@@", " line 6", "-line 7", "+line seven", " line 8",
        "*** Delete File: docs/old.md",
    ))
    assert result.error is None, result.error
    assert _tree(root) == {
        "src/app.py": b"line 1\r\nline two\r\nline 3\r\nline 4\r\nline 5\r\nline 6\r\nline seven\r\nline 8\r\n",
        "src/new.py": b"VALUE = 1\n\n",
    }
    assert result.output == "\n".join([
        "apply_patch applied 3 file change(s), all of them:",
        "added src/new.py (endings: lf)",
        "updated src/app.py (endings: crlf): hunk 1 exact at line 1; hunk 2 exact at line 6",
        "deleted docs/old.md",
    ])


async def test_a_patch_whose_last_hunk_fails_changes_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T2, acceptance 2: the first file's hunk and the second file's first hunk match; its second does not."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"one\ntwo\nthree\n", "b.txt": b"alpha\nbeta\ngamma\ndelta\n"})
    before = _tree(root)
    result = await _apply(_patch(
        "*** Update File: a.txt", "@@", " one", "-two", "+2",
        "*** Update File: b.txt", "@@", " alpha", "-beta", "+BETA", "@@", " gamma", "-epsilon", "+E",
    ))
    assert result.error == (
        "apply_patch_invalid: b.txt hunk 2 of 2: its context is not in the file at or after line 3. "
        "Nothing was written: read the files again and send the whole patch again."
    )
    assert is_caller_input_error("apply_patch", result.error)
    assert _tree(root) == before


@pytest.mark.parametrize(("phase", "failing"), [("write", "e.txt"), ("delete", "c.txt")])
async def test_a_late_failure_undoes_every_change_already_made(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, phase: str, failing: str,
) -> None:
    """T3, acceptance 3: a test double fails the last write, or the first delete; the files already written are
    rewritten from their snapshots and the added and moved-to files are removed."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n", "c.txt": b"c\n", "d.txt": b"d\n"})
    before = _tree(root)
    real_write, real_remove = engine.write_atomic, engine.remove_file

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if phase == "write" and target.name == failing:
            raise OSError(_DOUBLE)
        real_write(target, data, mode)

    def remove(path: Path) -> None:
        if phase == "delete" and path.name == failing:
            raise OSError(_DOUBLE)
        real_remove(path)

    monkeypatch.setattr(engine, "write_atomic", write)
    monkeypatch.setattr(engine, "remove_file", remove)
    result = await _apply(_PATCH_FOUR)
    done = 2 if phase == "write" else 3
    assert result.error == (
        f"apply_patch failed: {failing}: OSError: {_DOUBLE}; the {done} change(s) already made were undone, "
        "so every file is as it was."
    )
    assert _tree(root) == before


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to replace a read-only file")
@pytest.mark.parametrize("cleanup_fails", [False, True], ids=["temporary-removed", "temporary-named"])
def test_a_failed_replace_removes_its_temporary_file_or_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cleanup_fails: bool,
) -> None:
    """T3b (round 1, finding 4): a read-only target makes the real os.replace fail after the temporary file took the
    target's read-only mode. The temporary file is made writable and removed, and the target keeps its bytes and its
    read-only mode; when the removal fails too (test double), the error names the temporary file as left behind."""
    target = tmp_path / "a.txt"
    target.write_bytes(b"a\n")
    os.chmod(target, stat.S_IREAD)
    real_remove = engine.remove_file

    def remove(path: Path) -> None:
        if cleanup_fails and path.name.endswith(".tmp"):
            raise OSError(_DOUBLE)
        real_remove(path)

    monkeypatch.setattr(engine, "remove_file", remove)
    try:
        with pytest.raises((engine.PatchFailed, engine.PatchRestoreError)) as caught:
            _engine(tmp_path, _patch("*** Update File: a.txt", "@@", "-a", "+b"))
        message = str(caught.value)
        left = sorted(path.name for path in tmp_path.iterdir() if path.name != "a.txt")
        assert target.read_bytes() == b"a\n" and not os.access(target, os.W_OK)
        assert message.startswith("a.txt: PermissionError: "), message
        if cleanup_fails:
            assert type(caught.value) is engine.PatchRestoreError
            assert len(left) == 1 and re.fullmatch(r"\.apply_patch-[0-9a-f]{32}\.tmp", left[0]), left  # round 2, finding 3
            assert message.endswith(
                f"; its temporary file {left[0]} could not be removed (OSError: {_DOUBLE}); these files could not be "
                f"restored and are left changed: {left[0]}"
            ), message
            assert caught.value.left_changed == [left[0]]
        else:
            assert type(caught.value) is engine.PatchFailed and left == []
            assert message.endswith("; no file had been changed yet, so every file is as it was"), message
    finally:
        for path in tmp_path.iterdir():
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE)


@pytest.mark.skipif(os.name != "nt", reason="only Windows refuses to remove a read-only file")
@pytest.mark.parametrize(
    "lines",
    [("*** Update File: a.txt", "*** Move to: moved.txt"), ("*** Delete File: a.txt",)],
    ids=["move-source", "delete"],
)
def test_a_read_only_file_is_not_moved_or_deleted_on_windows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...],
) -> None:
    """T3c (round 2, finding 2, rescoped by round 3, finding 3): Windows does not remove a read-only file, so a move
    of one, or a delete, could never complete, and the engine changes no pre-existing file's mode. It is refused in
    planning: no write starts, the file keeps its bytes and its read-only mode, and no destination appears. On POSIX
    removing a read-only file needs only a writable directory (T3e)."""
    source = tmp_path / "a.txt"
    source.write_bytes(b"a\n")
    os.chmod(source, stat.S_IREAD)
    started: list[Path] = []
    monkeypatch.setattr(engine, "write_atomic", lambda target, _data, _mode: started.append(target))
    try:
        with pytest.raises(engine.PatchRefused) as caught:
            _engine(tmp_path, _patch(*lines))
        assert str(caught.value) == (
            "a.txt is read-only; Windows cannot remove it, so this tool does not delete or move it"
        )
        assert started == [] and sorted(path.name for path in tmp_path.iterdir()) == ["a.txt"]
        assert source.read_bytes() == b"a\n" and not os.access(source, os.W_OK)
    finally:
        os.chmod(source, stat.S_IREAD | stat.S_IWRITE)


def test_a_long_target_basename_still_updates(tmp_path: Path) -> None:
    """T3d (round 2, finding 3): the temporary file's name does not grow with the target's. A 240-character basename
    (valid: a component holds at most 255) updates and leaves no temporary file; the earlier pattern
    .<name>.<hex>.tmp made a 278-character component here and failed."""
    name = "n" * 236 + ".txt"
    (tmp_path / name).write_bytes(b"a\n")
    _engine(tmp_path, _patch(f"*** Update File: {name}", "@@", "-a", "+b"))
    assert [path.name for path in tmp_path.iterdir()] == [name]
    assert (tmp_path / name).read_bytes() == b"b\n"


@pytest.mark.skipif(os.name == "nt", reason="Windows refuses a read-only move in planning (T3c)")
def test_a_read_only_file_moves_on_posix_and_keeps_its_mode(tmp_path: Path) -> None:
    """T3e (round 3, finding 3): on POSIX removing a read-only file needs only a writable directory, so the move
    of a 0o444 file applies and its new name keeps the mode."""
    source = tmp_path / "a.txt"
    source.write_bytes(b"a\n")
    os.chmod(source, 0o444)
    _engine(tmp_path, _patch("*** Update File: a.txt", "*** Move to: moved.txt"))
    assert sorted(path.name for path in tmp_path.iterdir()) == ["moved.txt"]
    assert (tmp_path / "moved.txt").read_bytes() == b"a\n"
    assert stat.S_IMODE(os.lstat(tmp_path / "moved.txt").st_mode) == 0o444


def test_an_undo_changes_the_mode_of_no_file_swapped_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T3f (round 3, finding 3): before the undo walk another process swaps the file this call added for a hard
    link to a file outside the patch and makes that file read-only (the attribute is the file's, so the link shares
    it). The undo changes no mode: the outside file keeps its bytes and stays read-only. Windows does not remove the
    read-only link, so the error names it as left changed; POSIX removes the link and the error says every file is
    as it was. Without a hard link on this file system the case cannot be set up and is skipped."""
    outside = tmp_path / "orig.txt"
    outside.write_bytes(b"o\n")
    try:
        os.link(outside, tmp_path / "probe.txt")
    except OSError as exc:
        pytest.skip(f"this file system makes no hard link: {exc}")
    os.unlink(tmp_path / "probe.txt")
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if target.name == "other.txt":
            os.unlink(tmp_path / "new.txt")
            os.link(outside, tmp_path / "new.txt")
            os.chmod(outside, stat.S_IREAD)
            raise OSError(_DOUBLE)
        real_write(target, data, mode)

    monkeypatch.setattr(engine, "write_atomic", write)
    try:
        if os.name == "nt":
            with pytest.raises(engine.PatchRestoreError) as caught:
                _engine(tmp_path, _patch("*** Add File: new.txt", "+n", "*** Add File: other.txt", "+t"))
            assert str(caught.value) == (
                f"other.txt: OSError: {_DOUBLE}; these files could not be restored and are left changed: new.txt"
            )
        else:
            with pytest.raises(engine.PatchFailed) as caught:
                _engine(tmp_path, _patch("*** Add File: new.txt", "+n", "*** Add File: other.txt", "+t"))
            assert str(caught.value) == (
                f"other.txt: OSError: {_DOUBLE}; the 1 change(s) already made were undone, so every file is as it was"
            )
        assert outside.read_bytes() == b"o\n" and not os.lstat(outside).st_mode & stat.S_IWRITE
    finally:
        for path in tmp_path.iterdir():
            os.chmod(path, stat.S_IREAD | stat.S_IWRITE)


async def test_a_failed_undo_names_the_files_left_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """T4: the undo of a.txt fails too; the error names it, an ERROR is logged, and the error carries no mark, so
    both fault detectors count it."""
    caplog.set_level(logging.ERROR, logger="probos.cognitive.swe_harness.tools")
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n", "c.txt": b"c\n", "d.txt": b"d\n"})
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if target.name == "e.txt" or (target.name == "a.txt" and data == b"a\n"):
            raise OSError(_DOUBLE)
        real_write(target, data, mode)

    monkeypatch.setattr(engine, "write_atomic", write)
    result = await _apply(_PATCH_FOUR)
    assert result.error == (
        f"apply_patch failed: e.txt: OSError: {_DOUBLE}; these files could not be restored and are left changed: "
        "a.txt."
    )
    assert not is_caller_input_error("apply_patch", result.error)
    assert (root / "a.txt").read_bytes() == b"A\n" and not (root / "b.txt").exists()
    assert any(record.levelno == logging.ERROR and "left_changed=1" in record.getMessage() for record in caplog.records)


# --- T5 to T9: paths and the write rules (acceptance 4, gate parity) ---------------------------------------------


@pytest.mark.parametrize("case", ["relative", "absolute", "move-destination", "delete-source"])
async def test_a_path_outside_the_checkout_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T5, acceptance 4: a path outside the checkout, as written, as a move's destination or as a delete, is
    refused, and nothing is written anywhere under tmp_path."""
    _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    (tmp_path / "victim.txt").write_bytes(b"v\n")
    patch = {
        "relative": _patch("*** Add File: ../outside.txt", "+x"),
        "absolute": _patch(f"*** Add File: {tmp_path / 'elsewhere.txt'}", "+x"),
        "move-destination": _patch("*** Update File: inside.txt", "*** Move to: ../moved.txt"),
        "delete-source": _patch("*** Delete File: ../victim.txt"),
    }[case]
    before = _tree(tmp_path)
    result = await _apply(patch)
    assert (result.error or "").startswith("apply_patch refused: "), result.error
    assert f"is outside the project tree. Nothing was written. {_WRITE_NEXT}" in result.error
    assert is_caller_input_error("apply_patch", result.error)
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("case", ["update-through", "add-through", "move-into"])
async def test_a_path_through_a_link_or_reparse_point_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T6, acceptance 4: a directory link below the checkout (a junction on Windows) is refused on an update, an add
    and a move's destination; there is no setting that allows one."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "target.txt").write_bytes(b"t\n")
    _link(root / "linked", outside)
    try:
        result = await _apply({
            "update-through": _patch("*** Update File: linked/target.txt", "@@", "-t", "+T"),
            "add-through": _patch("*** Add File: linked/new.txt", "+n"),
            "move-into": _patch("*** Update File: inside.txt", "*** Move to: linked/moved.txt"),
        }[case])
    finally:
        _unlink(root / "linked")
    assert (result.error or "").startswith("apply_patch refused: "), result.error
    assert "goes through a link or reparse point" in result.error
    assert _tree(outside) == {"target.txt": b"t\n"}
    assert (root / "inside.txt").read_bytes() == b"i\n"


async def test_a_link_that_appears_before_a_write_stops_the_patch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T21: the path walk runs again just before each write. A directory swapped for a link after matching stops the
    patch, and the file already added is removed."""
    root = _checkout(tmp_path, monkeypatch, {})
    (root / "sub").mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        real_write(target, data, mode)
        if target.name == "first.txt":
            (root / "sub").rmdir()
            _link(root / "sub", outside)

    monkeypatch.setattr(engine, "write_atomic", write)
    try:
        result = await _apply(_patch("*** Add File: first.txt", "+1", "*** Add File: sub/second.txt", "+2"))
    finally:
        sub = root / "sub"
        if sub.is_symlink() or sub.is_junction():
            _unlink(sub)
    assert (result.error or "").startswith(
        "apply_patch failed: sub/second.txt: 'sub/second.txt' goes through a link or reparse point at "
    ), result.error
    assert result.error.endswith("; the 1 change(s) already made were undone, so every file is as it was.")
    assert not (root / "first.txt").exists() and list(outside.iterdir()) == []


async def test_an_undo_does_not_follow_a_link_swapped_in_after_a_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T21b (round 1, finding 2): after sub/a.txt is written, sub is moved aside and a directory link to an outside
    directory takes its name; the next write fails. The undo walks sub/a.txt again, writes nothing through the link,
    and names the file left changed (its new bytes now sit at the moved name) instead of saying every file is as it
    was."""
    root = _checkout(tmp_path, monkeypatch, {"sub/a.txt": b"inside original\n", "b.txt": b"b\n"})
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "a.txt").write_bytes(b"outside original\n")
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        if target.name == "b.txt":
            raise OSError(_DOUBLE)
        real_write(target, data, mode)
        if target.name == "a.txt" and data == b"inside changed\n":
            (root / "sub").rename(root / "moved")
            _link(root / "sub", outside)

    monkeypatch.setattr(engine, "write_atomic", write)
    try:
        result = await _apply(_patch(
            "*** Update File: sub/a.txt", "@@", "-inside original", "+inside changed",
            "*** Update File: b.txt", "@@", "-b", "+B",
        ))
    finally:
        sub = root / "sub"
        if sub.is_symlink() or sub.is_junction():
            _unlink(sub)
    assert result.error == (
        f"apply_patch failed: b.txt: OSError: {_DOUBLE}; these files could not be restored and are left changed: "
        "sub/a.txt."
    )
    assert (outside / "a.txt").read_bytes() == b"outside original\n"
    assert (root / "moved" / "a.txt").read_bytes() == b"inside changed\n"
    assert (root / "b.txt").read_bytes() == b"b\n"


async def test_an_alternate_data_stream_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T7: a ':' after the drive names a stream on Windows and is refused on every platform."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    before = _tree(root)
    result = await _apply(_patch("*** Update File: inside.txt:hidden", "@@", "-i", "+j"))
    assert result.error == (
        "apply_patch refused: 'inside.txt:hidden' holds ':' after its drive, which names an alternate data stream on "
        f"Windows. Nothing was written. {_WRITE_NEXT}"
    )
    assert _tree(root) == before


_POSITIONS = {
    "add": ({}, ("*** Add File: victim.txt", "+x")),
    "update": ({"victim.txt": b"v\n"}, ("*** Update File: victim.txt", "@@", "-v", "+w")),
    "move-destination": ({}, ("*** Update File: inside.txt", "*** Move to: victim.txt")),
    "delete": ({"victim.txt": b"v\n"}, ("*** Delete File: victim.txt",)),
}


@pytest.mark.parametrize("position", list(_POSITIONS))
@pytest.mark.parametrize("rule", _RULES)
async def test_each_write_rule_refuses_every_path_of_a_patch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rule: str, position: str,
) -> None:
    """T8, gate parity: each of write_file's three rules, alone, refuses the patch when it refuses one path, wherever
    that path stands; the file added before it in the same patch is not written, and the rules saw the absolute
    path the engine would write. Round 1, finding 1: every rule judged the path it let through under both roots,
    the checkout and write_file's <checkout>/src, so judging under one root alone fails here."""
    files, lines = _POSITIONS[position]
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n", **files})
    asked: list[tuple[str, str, Path]] = []

    def judge(name: str) -> Any:
        def rule_double(path: str, root: Any = None, **_kwargs: Any) -> str | None:
            asked.append((name, path, Path(root)))
            return _RULE if name == rule and path.endswith("victim.txt") else None

        return rule_double

    for name in _RULES:
        monkeypatch.setattr(swe_tools, name, judge(name))
    before = _tree(root)
    result = await _apply(_patch("*** Add File: first.txt", "+1", *lines))
    assert result.error == f"apply_patch refused: {_RULE}. Nothing was written. {_WRITE_NEXT}"
    assert is_caller_input_error("apply_patch", result.error)
    assert _tree(root) == before
    assert str(root / "victim.txt") in {path for _name, path, _root in asked}
    first = str(root / "first.txt")
    assert {(name, judged) for name, path, judged in asked if path == first} == {
        (name, judged) for name in _RULES for judged in (root, root / "src")
    }


@pytest.mark.parametrize(
    ("lines", "files", "start"),
    [
        (
            ("*** Update File: inside.txt", "*** Move to: CLAUDE.md"), {},
            "apply_patch refused: Captain document write refused (BF-943)",
        ),
        (
            ("*** Delete File: credential_vault.json",), {"credential_vault.json": b"{}\n"},
            "apply_patch refused: Protected write refused (BF-911)",
        ),
        (
            ("*** Add File: src/AGENTS.md", "+x"), {},
            "apply_patch refused: Captain document write refused (BF-943)",
        ),
    ],
    ids=["captain-document-move-destination", "credential-file-delete", "captain-document-below-src"],
)
async def test_the_real_write_rules_refuse_a_move_destination_and_a_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...], files: dict[str, bytes], start: str,
) -> None:
    """T9: the real BF-943 and BF-911 rules, under the checkout and under <checkout>/src. Round 1, finding 1:
    src/AGENTS.md is a Captain document only under write_file's root, so it is refused only when both roots judge."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n", **files})
    before = _tree(root)
    result = await _apply(_patch(*lines))
    assert (result.error or "").startswith(start), result.error
    assert _tree(root) == before


# --- T10 to T12: matching and bytes ----------------------------------------------------------------------------


def test_trailing_whitespace_is_the_loosest_match(tmp_path: Path) -> None:
    """T10a: a context line that differs only in trailing whitespace matches, reported as such."""
    (tmp_path / "f.py").write_bytes(b"def f():\n    x = 1   \n    return x\n")
    [change] = _engine(tmp_path, _patch("*** Update File: f.py", "@@", " def f():", "-    x = 1", "+    x = 2"))
    assert (tmp_path / "f.py").read_bytes() == b"def f():\n    x = 2\n    return x\n"
    assert change.hunks == ("hunk 1 trailing-whitespace at line 1",)


def test_a_hunk_differing_in_indentation_does_not_match(tmp_path: Path) -> None:
    """T10b: nothing looser than trailing whitespace: leading indentation is meaning in Python."""
    (tmp_path / "f.py").write_bytes(b"if a:\n    b = 1\n")
    message = "f.py hunk 1 of 1: its context is not in the file at or after line 1"
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        _engine(tmp_path, _patch("*** Update File: f.py", "@@", " if a:", "-b = 1", "+b = 2"))
    assert (tmp_path / "f.py").read_bytes() == b"if a:\n    b = 1\n"


@pytest.mark.parametrize(
    ("data", "lines", "message"),
    [
        (b"x = 1\ny = 2\nx = 1\ny = 2\n", ("@@", " x = 1", "-y = 2", "+y = 3"), "matches at lines 1, 3 (exact)"),
        (b"x = 1 \nx = 1\t\n", ("@@", "-x = 1", "+z"), "matches at lines 1, 2 (trailing-whitespace)"),
    ],
    ids=["exact", "trailing-whitespace"],
)
def test_a_hunk_that_matches_in_two_places_fails(
    tmp_path: Path, data: bytes, lines: tuple[str, ...], message: str,
) -> None:
    """T10c: at the first level that matches at all, two matches fail with both places named."""
    (tmp_path / "f.py").write_bytes(data)
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        _engine(tmp_path, _patch("*** Update File: f.py", *lines))
    assert (tmp_path / "f.py").read_bytes() == data


_BYTE_CASES = [
    pytest.param(b"a\nb\nc\n", ("@@", " a", "-b", "+B", " c"), "\n", b"a\nB\nc\n", id="lf"),
    pytest.param(b"a\r\nb\r\nc\r\n", ("@@", " a", "-b", "+B", " c"), "\n", b"a\r\nB\r\nc\r\n", id="crlf"),
    pytest.param(b"a\r\nb\nc\r\nd\n", ("@@", " a", "-b", "+B", " c"), "\n", b"a\r\nB\nc\r\nd\n", id="mixed-tie-takes-lf"),
    pytest.param(b"a\r\nb\r\nc\n", ("@@", " a", "-b", "+B"), "\n", b"a\r\nB\r\nc\n", id="mixed-crlf-majority"),
    pytest.param(b"\xef\xbb\xbfa\r\nb\r\n", ("@@", " a", "-b", "+B"), "\n", b"\xef\xbb\xbfa\r\nB\r\n", id="bom"),
    pytest.param(b"a\nb", ("@@", " a", "-b", "+B", "*** End of File"), "\n", b"a\nB", id="no-last-line-break"),
    pytest.param(b"a", ("@@", " a", "+b", "*** End of File"), "\n", b"a\nb", id="append-after-unbroken-last-line"),
    pytest.param(b"a\n", ("@@", "+b", "*** End of File"), "\n", b"a\nb\n", id="insert-at-end"),
    pytest.param(b"a\nb\n", ("@@", " a", "-b", "+B"), "\r\n", b"a\nB\n", id="crlf-patch-text"),
    pytest.param(
        b"def f():\n    return 1\ndef g():\n    return 1\n", ("@@ def g():", "-    return 1", "+    return 2"), "\n",
        b"def f():\n    return 1\ndef g():\n    return 2\n", id="anchor",
    ),
    pytest.param(
        b"a\n*** End of File\nb\n", ("@@", " a", " *** End of File", "-b", "+B"), "\n",
        b"a\n*** End of File\nB\n", id="context-line-reading-end-of-file",
    ),
]


@pytest.mark.parametrize(("data", "lines", "joiner", "expected"), _BYTE_CASES)
def test_endings_bom_and_last_line_break_are_kept(
    tmp_path: Path, data: bytes, lines: tuple[str, ...], joiner: str, expected: bytes,
) -> None:
    """T11: untouched lines keep their bytes, an added line takes the majority ending (LF on a tie), the BOM and the
    last line break are kept, the patch text's own endings do not matter, and an @@ line picks one of two places."""
    (tmp_path / "f.txt").write_bytes(data)
    _engine(tmp_path, _patch("*** Update File: f.txt", *lines, joiner=joiner))
    assert (tmp_path / "f.txt").read_bytes() == expected


def test_a_move_without_hunks_reports_the_files_endings_and_bom(tmp_path: Path) -> None:
    """T11b (round 1, finding 3): a move with no hunk keeps the bytes and reports the file's endings and BOM."""
    data = b"\xef\xbb\xbfa\r\nb\r\n"
    (tmp_path / "f.txt").write_bytes(data)
    [change] = _engine(tmp_path, _patch("*** Update File: f.txt", "*** Move to: g.txt"))
    assert (change.endings, change.bom, change.hunks) == ("crlf", True, ())
    assert _tree(tmp_path) == {"g.txt": data}
    assert engine.render_changes([change]) == (
        "apply_patch applied 1 file change(s), all of them:\nmoved f.txt -> g.txt (endings: crlf, BOM kept): content unchanged"
    )


@pytest.mark.parametrize(
    ("data", "lines", "offset"),
    [
        (b"caf\xe9\n", ("*** Update File: f.txt", "@@", "-caf", "+cafe"), 3),
        (b"\xef\xbb\xbfcaf\xe9\n", ("*** Update File: f.txt", "@@", "-caf", "+cafe"), 6),
        (b"caf\xe9\n", ("*** Delete File: f.txt",), 3),
        (b"caf\xe9\n", ("*** Update File: f.txt", "*** Move to: g.txt"), 3),
    ],
    ids=["update", "bom", "delete", "move"],
)
async def test_a_file_that_is_not_utf8_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, data: bytes, lines: tuple[str, ...], offset: int,
) -> None:
    """T12: a file that does not decode as UTF-8 is refused with its byte offset in the file, whatever the patch does
    with it (round 1, findings 3 and 8: a delete and a move are checked too, and a BOM counts in the offset); nothing
    is written."""
    root = _checkout(tmp_path, monkeypatch, {"f.txt": data})
    before = _tree(root)
    result = await _apply(_patch(*lines))
    assert result.error == (
        f"apply_patch refused: f.txt is not UTF-8 text (byte {offset}); this tool changes UTF-8 text files only. "
        f"Nothing was written. {_WRITE_NEXT}"
    )
    assert _tree(root) == before


# --- T13 to T16: registration, broker, tier ----------------------------------------------------------------------


def test_registration_gives_apply_patch_the_write_ladder() -> None:
    """T13: registered with exactly write_file's rank-keyed permissions."""
    registry = ToolRegistry()
    assert register_native_swe_tools(registry, SimpleNamespace()) == 13
    patch, write = registry.get("apply_patch"), registry.get("write_file")
    assert patch is not None and write is not None
    assert patch.domain == "engineering"
    assert patch.default_permissions == write.default_permissions == {
        "ensign": "none", "lieutenant": "write", "commander": "write", "senior_officer": "full",
    }


def test_the_dedicated_adapter_refuses_apply_patch_at_prepare() -> None:
    """T14a: the strict broker's adapter for the real tool: filesystem, opaque kind, not idempotent, not retried,
    refused."""
    adapter = _EffectAdapterRegistry().for_tool(ApplyPatchTool(SimpleNamespace()), "apply_patch")
    prepared = adapter.prepare(tool_id="apply_patch", params={"patch": "x"}, context={})
    assert type(adapter).__name__ == "_ApplyPatchEffectAdapter"
    assert (
        prepared.effect_class, prepared.adapter_kind, prepared.idempotency, prepared.retry_disposition,
        prepared.denial_reason,
    ) == ("filesystem", "opaque", "non_idempotent", "blocked", "patch_targets_unsupported")


def test_a_class_of_that_name_elsewhere_falls_to_the_opaque_adapter() -> None:
    """T14b: the adapter is chosen by module and class name. Without its branch a patch tool would be the opaque
    class "tool", which authorizes no target, so the branch is required."""

    class ApplyPatchTool:
        tool_id = "apply_patch"

    adapter = _EffectAdapterRegistry().for_tool(ApplyPatchTool(), "apply_patch")
    prepared = adapter.prepare(tool_id="apply_patch", params={"patch": "x"}, context={})
    assert type(adapter).__name__ == "_OpaqueEffectAdapter"
    assert (prepared.effect_class, prepared.denial_reason) == ("tool", "")


async def test_the_broker_request_carries_the_refusal() -> None:
    """T14c: through the broker's own prepare_tool, the request is refused before any invocation."""
    broker = GovernedEffectBroker(authority=object(), runtime_session_id="session-1", lease_seconds=30, max_attempts=1)
    request = await broker.prepare_tool(
        tool=ApplyPatchTool(SimpleNamespace()), requested_tool_id="apply_patch", resolved_tool_id="apply_patch",
        params={"patch": "x"}, context=dict(_BROKER_CONTEXT),
    )
    assert (request.effect_class, request.adapter_kind, request.preflight_denial_reason) == (
        "filesystem", "opaque", "patch_targets_unsupported",
    )


def test_the_classifier_names_apply_patch_a_filesystem_effect() -> None:
    """T14d: a broker without prepare_tool classes the tool by id, as it does write_file."""
    broker = GovernedEffectBroker(authority=object(), runtime_session_id="session-1", lease_seconds=30, max_attempts=1)
    request = broker.classify_tool("apply_patch", {"patch": "x"}, ToolPermission.WRITE, dict(_BROKER_CONTEXT))
    assert (request.effect_class, request.idempotency) == ("filesystem", "non_idempotent")


async def test_the_strict_route_denial_never_counts_as_a_tool_defect(
    strict_runtime: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T14e (round 1, finding 7), across the executor: under the real broker, executor and authority
    (test_ad1328_s2a's strict_runtime), the dedicated adapter's denial comes back as the bare reason code and the tool
    never runs. The raw run would be a same-run defect and batch evidence (the premise); the never-ran strip the native
    build and the DM route apply leaves neither detector anything."""
    _layout, _authority, _broker, registry, executor = strict_runtime
    root = _checkout(tmp_path, monkeypatch, {})
    registry.register(ApplyPatchTool(SimpleNamespace()), default_permissions=None)
    results: list[ToolResult] = []
    for n in range(2):
        results.append(await _invoke(
            executor, "apply_patch", {"patch": _patch("*** Add File: x.txt", "+x")}, f"key-{n}", provider_id=f"call-{n}",
        ))
    for result in results:
        assert result.error == APPLY_PATCH_DENIAL_REASON == "patch_targets_unsupported"
        assert (result.metadata["effect_outcome"], result.metadata["reason_code"]) == (
            "denied", "patch_targets_unsupported",
        )
    assert _tree(root) == {}
    run = _run_of(*results)
    assert _defect_evidence(run) == (True, ("apply_patch",))
    assert _defect_evidence(agentic_dispatch.without_never_ran_refusals(run)) == (False, ())


def test_apply_patch_is_critical_sequential_and_outside_plan_mode() -> None:
    """T15: unlisted in the tier table, so critical; off the parallel allowlist; not a plan-mode read."""
    assert tool_tier("apply_patch", reads_confined=True) == TIER_CRITICAL
    assert tool_tier("apply_patch", reads_confined=False) == TIER_CRITICAL
    assert "apply_patch" not in PARALLEL_SAFE_TOOL_IDS
    assert "apply_patch" not in PLAN_MODE_TOOL_IDS


async def test_a_call_with_a_dispatch_context_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T16: a call that reaches the tool with a strict dispatch context is refused and writes nothing."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n"})
    result = await _apply(_patch("*** Update File: a.txt", "@@", "-a", "+b"), {"_effect_dispatch_context": object()})
    assert result.error == (
        f"apply_patch refused: the strict effect broker cannot yet authorize the files of a patch. {_WRITE_NEXT}"
    )
    assert (root / "a.txt").read_bytes() == b"a\n"


# --- T17: interface and the format -------------------------------------------------------------------------------


def test_the_tool_interface() -> None:
    """T17a: one required text parameter; the description holds every marker and the patch bound (round 1, finding
    9) and stays under 2,000 characters."""
    tool = ApplyPatchTool(SimpleNamespace())
    assert (tool.tool_id, tool.name) == ("apply_patch", "Apply Patch")
    assert tool.input_schema == {"type": "object", "properties": {"patch": {"type": "string"}}, "required": ["patch"]}
    assert len(tool.description) <= 2000
    assert "A patch holds at most 262,144 characters." in tool.description
    for marker in (engine.BEGIN, engine.ADD, engine.UPDATE, engine.MOVE, engine.DELETE, engine.END_OF_FILE, engine.END):
        assert marker.strip() in tool.description, marker


async def test_an_undeclared_parameter_or_a_patch_that_is_not_text_is_refused() -> None:
    """T17b: an extra key and a patch that is not text are the caller's input. Round 1, finding 6: the extra key's
    answer carries the mark, so two of them in one run are neither a same-run defect nor batch evidence, while the
    shared helper's unmarked text would be both."""
    tool = ApplyPatchTool(SimpleNamespace())
    unknown = await tool.invoke({"patch": "x", "path": "a.txt"})
    assert unknown.error == "apply_patch_invalid: apply_patch: unknown parameter(s) path. Accepted: patch."
    assert _defect_evidence(_run_of(unknown, unknown)) == (False, ())
    unmarked = ToolResult(error=unknown.error[len("apply_patch_invalid: "):])
    assert _defect_evidence(_run_of(unmarked, unmarked)) == (True, ("apply_patch",))  # premise
    not_text = await tool.invoke({"patch": 7})
    assert not_text.error == (
        "apply_patch_invalid: patch must be the patch text, from '*** Begin Patch' to '*** End Patch'."
    )


_PARSE_CASES = [
    pytest.param("*** Add File: a\n+x\n*** End Patch\n", "the first line must be '*** Begin Patch'", id="no-begin"),
    pytest.param("*** Begin Patch\n*** Add File: a\n+x\n", "the last line must be '*** End Patch'", id="no-end"),
    pytest.param("*** Begin Patch\n*** End Patch\n", "the patch names no file", id="no-file"),
    pytest.param(
        "*** Begin Patch\nhello\n*** End Patch\n",
        "line 2: expected '*** Add File:', '*** Delete File:', '*** Update File:' or '*** End Patch', found 'hello'",
        id="unknown-line",
    ),
    pytest.param(
        "*** Begin Patch\n*** Add File: a.txt\nx\n*** End Patch\n",
        "line 3: each line of an added file starts with '+'", id="add-line-without-plus",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n@@\n*x\n*** End Patch\n",
        "line 4: a hunk line starts with ' ', '-' or '+', found '*x'", id="bad-hunk-line",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n*** End Patch\n",
        "line 2: a.txt has no hunk and no '*** Move to:' line", id="update-with-nothing",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n@@\n@@\n-a\n*** End Patch\n", "line 4: hunk 1 has no lines",
        id="empty-hunk",
    ),
    pytest.param(
        "*** Begin Patch\n*** Delete File: \n*** End Patch\n", "line 2: '*** Delete File:' names no path",
        id="header-without-path",
    ),
    pytest.param(
        "*** Begin Patch\n*** Update File: a.txt\n*** End of File\n*** End Patch\n",
        "line 3: '*** End of File' follows no hunk line", id="end-of-file-without-hunk",
    ),
]


@pytest.mark.parametrize(("text", "message"), _PARSE_CASES)
def test_text_outside_the_format_is_refused(text: str, message: str) -> None:
    """T17c: each format error names its patch line."""
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        engine.parse_patch(text)


_PLAN_CASES = [
    pytest.param(
        {"a.txt": b"a\n"}, _patch("*** Update File: a.txt", "@@", "-a", "+b", "*** Delete File: a.txt"),
        "a.txt is named twice in the patch (also as a.txt)", id="named-twice",
    ),
    pytest.param(
        {"a.txt": b"a\n"}, _patch("*** Add File: a.txt", "+x"),
        "a.txt already exists; change it with '*** Update File:'", id="add-onto-existing",
    ),
    pytest.param(
        {"a.txt": b"a\n", "b.txt": b"b\n"}, _patch("*** Update File: a.txt", "*** Move to: b.txt"),
        "b.txt already exists; a move needs a new path", id="move-onto-existing",
    ),
    pytest.param({"d/keep.txt": b"k\n"}, _patch("*** Delete File: d"), "d is not a regular file", id="delete-a-directory"),
    pytest.param(
        {}, _patch("*** Update File: missing.txt", "@@", "-a", "+b"), "missing.txt does not exist", id="missing-file",
    ),
    pytest.param(
        {}, _patch(*[line for n in range(65) for line in (f"*** Add File: f{n}.txt", "+x")]),
        "the patch names more than 64 files", id="too-many-files",
    ),
    pytest.param(
        {}, _patch("*** Add File: fresh/child.txt", "+c", "*** Add File: fresh", "+f"),
        "fresh and fresh/child.txt cannot both be files: one would be the other's directory", id="file-and-its-directory",
    ),
]


@pytest.mark.parametrize(("files", "patch", "message"), _PLAN_CASES)
def test_a_patch_the_files_do_not_fit_is_refused(
    tmp_path: Path, files: dict[str, bytes], patch: str, message: str,
) -> None:
    """T17d: plan errors write nothing."""
    for name, data in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(data)
    before = _tree(tmp_path)
    with pytest.raises(engine.PatchInvalid, match=re.escape(message)):
        _engine(tmp_path, patch)
    assert _tree(tmp_path) == before


def test_a_file_over_the_size_bound_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T17e: a file over MAX_FILE_BYTES is refused before it is read."""
    monkeypatch.setattr(engine, "MAX_FILE_BYTES", 4)
    (tmp_path / "a.txt").write_bytes(b"12345")
    with pytest.raises(engine.PatchRefused, match=re.escape("a.txt is 5 bytes; this tool changes files of at most 4 bytes")):
        _engine(tmp_path, _patch("*** Delete File: a.txt"))
    assert (tmp_path / "a.txt").read_bytes() == b"12345"


def test_a_patch_over_the_length_bound_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """T17f: a patch over MAX_PATCH_CHARS is refused before parsing."""
    monkeypatch.setattr(engine, "MAX_PATCH_CHARS", 10)
    text = _patch("*** Delete File: a.txt")
    with pytest.raises(engine.PatchInvalid, match=re.escape(f"the patch is {len(text)} characters; this tool takes at most 10")):
        engine.parse_patch(text)


@pytest.mark.parametrize("last_line", [" *** End Patch", "\t*** End Patch"], ids=["space", "tab"])
@pytest.mark.parametrize(
    ("files", "body", "after"),
    [
        pytest.param({}, "*** Add File: new.txt\n+n\n", {"new.txt": b"n\n"}, id="add-only"),
        pytest.param({"old.txt": b"o\n"}, "*** Delete File: old.txt\n", {}, id="delete-only"),
    ],
)
def test_a_last_line_led_by_whitespace_still_ends_the_patch(
    tmp_path: Path, files: dict[str, bytes], body: str, after: dict[str, bytes], last_line: str,
) -> None:
    """T17g (round 3, finding 2): the first and the last line of a patch are compared with whitespace stripped on
    both sides, as before round 2, so a last line led by a space or a tab still ends the patch: the added file is
    written, the deleted file removed."""
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    _engine(tmp_path, f"*** Begin Patch\n{body}{last_line}\n")
    assert _tree(tmp_path) == after


# --- T18 to T20: guidance, the hash check, blocked paths ---------------------------------------------------------


def test_the_native_builder_offers_apply_patch_and_names_it_once() -> None:
    """T18: the build offers apply_patch after write_file, and its inline prompt holds the guidance sentence once."""
    ids = native_builder._HARNESS_TOOL_IDS_BUILD
    assert ids.index("apply_patch") == ids.index("write_file") + 1
    registry = ToolRegistry()
    register_native_swe_tools(registry, SimpleNamespace())
    harness = _make_harness(registry=registry)
    names = [definition["function"]["name"] for definition in harness._select_build_tools()]
    assert "apply_patch" in names
    assert harness._compose_system_prompt(BuildSpec(title="t", description="d")).count(_GUIDANCE) == 1


async def test_a_file_changed_after_matching_stops_the_patch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T19: b.txt changes on disk while a.txt is written; its hash check stops the patch and a.txt is restored."""
    root = _checkout(tmp_path, monkeypatch, {"a.txt": b"a\n", "b.txt": b"b\n"})
    real_write = engine.write_atomic

    def write_then_change(target: Path, data: bytes, mode: int | None) -> None:
        real_write(target, data, mode)
        if target.name == "a.txt":
            (root / "b.txt").write_bytes(b"changed\n")

    monkeypatch.setattr(engine, "write_atomic", write_then_change)
    result = await _apply(_patch("*** Update File: a.txt", "@@", "-a", "+A", "*** Update File: b.txt", "@@", "-b", "+B"))
    assert result.error == (
        "apply_patch failed: b.txt: b.txt changed on disk after the patch was matched; read it again and send the "
        "patch again; the 1 change(s) already made were undone, so every file is as it was."
    )
    assert (root / "a.txt").read_bytes() == b"a\n" and (root / "b.txt").read_bytes() == b"changed\n"


@pytest.mark.parametrize(
    ("patch", "allowed"),
    [
        (_patch("*** Add File: config/.env", "+A=1"), False),
        (_patch("*** Update File: notes.txt", "*** Move to: src/probos/security/notes.txt"), False),
        (_patch("*** Add File: notes.txt", "+see .env and src/probos/security/ for details"), True),
        ("*** Delete File: .env\n", False),
    ],
    ids=["add", "move-destination", "pattern-in-content-only", "not-a-patch"],
)
def test_the_blocked_paths_hook_reads_each_path_a_patch_names(patch: str, allowed: bool) -> None:
    """T20: the AD-548 hook screens every header path of a patch, even one that does not parse, and not file
    content."""
    hook = make_blocked_paths_hook([".env", "src/probos/security/"])
    assert hook({"tool_id": "apply_patch", "params": {"patch": patch}, "agent_id": "agent-1"}) is allowed


# --- T22 to T24: review round 2 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lines",
    [
        ("*** Update File: data/private.txt", "@@", "-secret", "+public"),
        ("*** Update File: data/private.txt", "*** Move to: public.txt"),
        ("*** Delete File: data/private.txt",),
    ],
    ids=["update", "move-source", "delete"],
)
async def test_a_file_read_file_refuses_is_not_read_moved_or_deleted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...],
) -> None:
    """T22 (round 2, finding 1), across the executor: a runtime data directory below the checkout (--data-dir may
    name one) holds a file read_file refuses. Through a plain executor with the registered permissions and the
    default AD-548 hook, read_file refuses it (the premise), and apply_patch refuses it as an update, a move's source
    and a delete before reading a byte: the file keeps its bytes, the move's destination is absent, the refusal names
    the policy and not the content, and two such refusals in one run are neither a same-run defect nor batch
    evidence."""
    root = _checkout(tmp_path, monkeypatch, {"data/private.txt": b"secret\n"})
    executor = _executor(SimpleNamespace(data_dir=str(root / "data")))
    premise = await _call(executor, "read_file", {"path": str(root / "data" / "private.txt")})
    assert (premise.error or "").startswith("read_file refused: "), premise.error
    before = _tree(root)
    results = [await _call(executor, "apply_patch", {"patch": _patch(*lines)}) for _ in range(2)]
    for result in results:
        assert (result.error or "").startswith(
            "apply_patch refused: data/private.txt: read_file's policy refuses to read it"
        ), result.error
        assert result.error.endswith(f"Nothing was written. {_WRITE_NEXT}") and "secret" not in result.error
        assert is_caller_input_error("apply_patch", result.error)
    assert _tree(root) == before and not (root / "public.txt").exists()
    assert _defect_evidence(_run_of(*results)) == (False, ())


@pytest.mark.parametrize(
    ("lines", "bad"),
    [
        (("*** Add File: fresh", "+f", "*** Add File: fresh /child.txt", "+c"), "fresh /child.txt"),
        (("*** Add File: fresh", "+f", "*** Add File: fresh.../child.txt", "+c"), "fresh.../child.txt"),
        (("*** Add File: note.", "+n"), "note."),
        (("*** Update File: inside.txt", "*** Move to: sub /moved.txt"), "sub /moved.txt"),
    ],
    ids=["inner-space", "inner-dots", "last-dot", "move-destination"],
)
async def test_a_component_ending_in_a_space_or_a_dot_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: tuple[str, ...], bad: str,
) -> None:
    """T23 (round 2, finding 4): Windows drops a trailing space or dot from the last component and keeps it in an
    inner one, so such a spelling is refused in planning, on every platform, before any path is claimed: no write
    starts and nothing is created."""
    root = _checkout(tmp_path, monkeypatch, {"inside.txt": b"i\n"})
    before = _tree(root)
    started: list[Path] = []
    real_write = engine.write_atomic

    def write(target: Path, data: bytes, mode: int | None) -> None:
        started.append(target)
        real_write(target, data, mode)

    monkeypatch.setattr(engine, "write_atomic", write)
    result = await _apply(_patch(*lines))
    assert result.error == (
        f"apply_patch refused: {bad!r} has a path component that ends in a space or a dot, which Windows does not "
        f"keep. Nothing was written. {_WRITE_NEXT}"
    )
    assert is_caller_input_error("apply_patch", result.error)
    assert started == [] and _tree(root) == before
    assert sorted(path.name for path in root.iterdir()) == ["inside.txt", "src"]


async def test_a_patch_that_is_not_utf8_text_is_the_callers_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T24 (round 2, finding 5), across the executor: a model's JSON can decode an escaped lone surrogate into the
    patch. The engine refuses the text before planning, as the caller's input, so two such answers in one run are
    neither a same-run defect nor batch evidence, and nothing is written."""
    root = _checkout(tmp_path, monkeypatch, {})
    executor = _executor(SimpleNamespace())
    patch = _patch("*** Add File: a.txt", "+caf" + chr(0xD800))
    offset = patch.index(chr(0xD800))
    results = [await _call(executor, "apply_patch", {"patch": patch}) for _ in range(2)]
    for result in results:
        assert result.error == (
            f"apply_patch_invalid: the patch text is not UTF-8 text: it holds a surrogate code point at character "
            f"{offset}. Nothing was written: read the files again and send the whole patch again."
        )
    assert _tree(root) == {}
    assert _defect_evidence(_run_of(*results)) == (False, ())


# --- T25: review round 3 -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("source", [b"a\n", b"\xff\xfe\x00\n"], ids=["text-source", "binary-source"])
def test_a_malformed_move_destination_is_refused_before_any_file_is_read(tmp_path: Path, source: bytes) -> None:
    """T25 (round 3, finding 4): every path and move destination is checked and claimed before any file is read.
    An update of b.txt comes first and a move of a.txt to a malformed destination second: the answer is the
    component refusal whatever a.txt holds (a binary a.txt is not answered with a decode offset), the read policy,
    which the engine asks before each read, is asked about no file, and nothing changes."""
    (tmp_path / "a.txt").write_bytes(source)
    (tmp_path / "b.txt").write_bytes(b"b\n")
    before = _tree(tmp_path)
    reads: list[str] = []

    def refuse_read(path_text: str) -> str | None:
        reads.append(path_text)
        return None

    patch = _patch("*** Update File: b.txt", "@@", "-b", "+B", "*** Update File: a.txt", "*** Move to: sub /moved.txt")
    with pytest.raises(engine.PatchRefused) as caught:
        engine.apply_patch_text(patch, root=tmp_path, refuse=lambda _path: None, refuse_read=refuse_read)
    assert str(caught.value) == (
        "'sub /moved.txt' has a path component that ends in a space or a dot, which Windows does not keep"
    )
    assert reads == [] and _tree(tmp_path) == before
```

### Q-16: `tests/test_ad544_native_tools.py` (base `:127-138`; commit C1)

SEARCH:
```python
def test_register_native_swe_tools_registers_twelve() -> None:
    registry = ToolRegistry()
    runtime = _stub_runtime()
    count = register_native_swe_tools(registry, runtime)
    assert count == 12
    # Every tool registered with engineering domain
    for tool_id in (
        "read_file", "list_files", "codebase_query", "codebase_find_callers",
        "codebase_find_tests", "codebase_get_imports", "codebase_read_source",
        "standing_orders_lookup", "system_self_model", "write_file",
        "edit_file", "run_command",
    ):
```
REPLACE:
```python
def test_register_native_swe_tools_registers_thirteen() -> None:
    registry = ToolRegistry()
    runtime = _stub_runtime()
    count = register_native_swe_tools(registry, runtime)
    assert count == 13  # AD-1332 S1 (#1535): apply_patch is the thirteenth
    # Every tool registered with engineering domain
    for tool_id in (
        "read_file", "list_files", "codebase_query", "codebase_find_callers",
        "codebase_find_tests", "codebase_get_imports", "codebase_read_source",
        "standing_orders_lookup", "system_self_model", "write_file",
        "edit_file", "apply_patch", "run_command",
    ):
```

### Q-17: `tests/test_ad1200_repository_instruction_wire.py` (base `:123-125`; commit C1)

SEARCH:
```python
    )
    assert register_native_swe_tools(registry, runtime) == 12
    return runtime
```
REPLACE:
```python
    )
    assert register_native_swe_tools(registry, runtime) == 13  # AD-1332 S1 (#1535): apply_patch
    return runtime
```

### Q-18: `tests/test_ad1240_tool_result_delivery.py` (base `:702-704`; commit C1)

SEARCH:
```python
    assert store.root.is_relative_to(owned) and runtime.data_dir.is_relative_to(owned)
    assert register_native_swe_tools(registry, runtime) == 12
    executor = ToolExecutor(registry=registry)
```
REPLACE:
```python
    assert store.root.is_relative_to(owned) and runtime.data_dir.is_relative_to(owned)
    assert register_native_swe_tools(registry, runtime) == 13  # AD-1332 S1 (#1535): apply_patch
    executor = ToolExecutor(registry=registry)
```

### Q-19: `tests/test_ad1240_tool_result_delivery.py` (base `:4221-4222`; commit C1)

SEARCH:
```python
    rig.runtime.data_dir = owned / "data"
    assert register_native_swe_tools(rig.runtime.tool_registry, rig.runtime) == 12
```
REPLACE:
```python
    rig.runtime.data_dir = owned / "data"
    assert register_native_swe_tools(rig.runtime.tool_registry, rig.runtime) == 13  # AD-1332 S1 (#1535): apply_patch
```

### Q-20: `tests/test_ad1356_s1_recovery_reads.py` (base `:34-35`; commit C1)

SEARCH:
```python
    rig.runtime.workspace_results = store
    assert register_native_swe_tools(rig.tools, rig.runtime) == 12
```
REPLACE:
```python
    rig.runtime.workspace_results = store
    assert register_native_swe_tools(rig.tools, rig.runtime) == 13  # AD-1332 S1 (#1535): apply_patch
```

### Q-21: `tests/test_ad1356_s2_tool_effect_table.py` (base `:66-67`; commit C1)

SEARCH:
```python
    rig.runtime.workspace_results = store
    assert register_native_swe_tools(rig.tools, rig.runtime) == 12
```
REPLACE:
```python
    rig.runtime.workspace_results = store
    assert register_native_swe_tools(rig.tools, rig.runtime) == 13  # AD-1332 S1 (#1535): apply_patch
```

### Q-22: `tests/test_ad1361_refusal_next_actions.py` (base `:44-47`, `_REFUSED_BY`; commit C1)

SEARCH:
```python
    _READ_NEXT: ("read_file",),
    _LIST_NEXT: ("list_files",),
    _WRITE_NEXT: ("write_file", "edit_file"),
    _STANDING_ORDERS_NEXT: ("standing_orders_lookup",),
```
REPLACE:
```python
    _READ_NEXT: ("read_file",),
    _LIST_NEXT: ("list_files",),
    _WRITE_NEXT: ("write_file", "edit_file", "apply_patch"),  # AD-1332 S1 (#1535): its refusals end with it too
    _STANDING_ORDERS_NEXT: ("standing_orders_lookup",),
```

### Q-23: `tests/test_ad1361_refusal_next_actions.py` (base `:55-57`, `_ERROR_RETURNS`; commit C1)

SEARCH:
```python
    "StandingOrdersLookupTool": 5, "SystemSelfModelTool": 1, "WriteFileTool": 6, "EditFileTool": 7,
    "RunCommandTool": 4,
}
```
REPLACE:
```python
    "StandingOrdersLookupTool": 5, "SystemSelfModelTool": 1, "WriteFileTool": 6, "EditFileTool": 7,
    "RunCommandTool": 4,
    # AD-1332 S1 (#1535): an undeclared parameter, a non-text patch and the five engine outcomes are input errors
    # (apply_patch_invalid:), refusals that end with the write sentence (apply_patch refused:) or failures; one refusal
    # is the strict route's.
    "ApplyPatchTool": 8,
}
```

### Q-24: `tests/test_ad1346_admission_file_write_census.py` (base `:167-169`; commit C1)

SEARCH:
```python
    assert len(found) == 78, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 73, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73
```
REPLACE:
```python
    assert len(found) == 79, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py; AD-1332 S1 (#1535) adds swe_harness/apply_patch.py
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 74, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73; AD-1332 S1: 73 -> 74
```

### Q-25: `tests/test_ad1346_admission_file_write_census.py` (base `:181-188`; commit C1)

SEARCH:
```python
        "unlink": 73,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 28,
        "rename": 2,
        "open": 24,
```
REPLACE:
```python
        # AD-1332 S1 (#1535) (swe_harness/apply_patch.py): unlink +1 (remove_file), replace +1 and open +1 (write_atomic's
        # "xb" temporary file).
        "unlink": 74,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 29,
        "rename": 2,
        "open": 25,
```

### Q-26: `tests/fixtures/ad1346_file_write_census.py` (base `:202-203`, the row table; commit C1)

SEARCH:
```python
    "src/probos/cognitive/swe_harness/tools.py": System(SHIP, "WriteFileTool.invoke and EditFileTool.invoke write the text they are passed or edit, with no author id (D239); _locked_native_target opens a target read-write"),
    # AD-1346 M3e4c3d: the ship's (D239, D269).
```
REPLACE:
```python
    "src/probos/cognitive/swe_harness/tools.py": System(SHIP, "WriteFileTool.invoke and EditFileTool.invoke write the text they are passed or edit, with no author id (D239); _locked_native_target opens a target read-write"),
    "src/probos/cognitive/swe_harness/apply_patch.py": System(SHIP, "AD-1332 S1: write_atomic writes, and remove_file deletes, the files a patch names, with no author id (D239), each path checked first by ApplyPatchTool; an undo rewrites them from byte snapshots"),
    # AD-1346 M3e4c3d: the ship's (D239, D269).
```

### Q-27: `tests/test_ad1344_constitution_write_refusal.py` (base `:734-736`, `_EXPECTED_CALLERS`; commit C1)

SEARCH:
```python
    ("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke"),
    ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke"),
    ("src/probos/agents/file_writer.py", "FileWriterAgent.act"),
```
REPLACE:
```python
    ("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke"),
    ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke"),
    ("src/probos/cognitive/swe_harness/tools.py", "ApplyPatchTool._write_rule_refusal"),  # AD-1332 S1 (#1535)
    ("src/probos/agents/file_writer.py", "FileWriterAgent.act"),
```

### Q-28: `tests/test_ad1344_constitution_write_refusal.py` (base `:758-760`; commit C1)

SEARCH:
```python
_VAULT = "the credential vault's own file (constructor-injected)"
_RECORDINGS = "expired recordings under the recordings directory"
_WRITE_SITES: dict[tuple[str, str, str], str] = {
```
REPLACE:
```python
_VAULT = "the credential vault's own file (constructor-injected)"
_RECORDINGS = "expired recordings under the recordings directory"
_PATCH = "AD-1332 S1: a path ApplyPatchTool._write_rule_refusal judged before the patch's first write, or a temporary file beside it"
_WRITE_SITES: dict[tuple[str, str, str], str] = {
```

### Q-29: `tests/test_ad1344_constitution_write_refusal.py` (base `:777-779`, `_WRITE_SITES`; commit C1)

SEARCH:
```python
    ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke", ".write_text"): _GUARDED,
    ("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke", ".write_text"): _GUARDED,
    ("src/probos/skill_framework.py", "DocxAgent.create_docx", ".save"): _GUARDED,
```
REPLACE:
```python
    ("src/probos/cognitive/swe_harness/apply_patch.py", "write_atomic", "open"): _PATCH,
    ("src/probos/cognitive/swe_harness/apply_patch.py", "write_atomic", "os.replace"): _PATCH,
    ("src/probos/cognitive/swe_harness/apply_patch.py", "remove_file", "os.unlink"): _PATCH,
    ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke", ".write_text"): _GUARDED,
    ("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke", ".write_text"): _GUARDED,
    ("src/probos/skill_framework.py", "DocxAgent.create_docx", ".save"): _GUARDED,
```

### Q-30: `tests/test_bf943_captain_document_write_refusal.py` (base `:59-60`, `_EXPECTED_CALLERS`; commit C1)

SEARCH:
```python
_EXPECTED_CALLERS = {("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke"),
                     ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke"),
```
REPLACE:
```python
_EXPECTED_CALLERS = {("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke"),
                     ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke"),
                     ("src/probos/cognitive/swe_harness/tools.py", "ApplyPatchTool._write_rule_refusal"),  # AD-1332 S1
```

### Q-31: `tests/test_bf943_captain_document_write_refusal.py` (base `:779-780`, T30's docstring; commit C1)

SEARCH:
```python
    def test_census_the_rule_is_called_by_the_inventoried_writers(self) -> None:
        """T30, census A: the callers are the eight writers; the build lane's modules are not among them."""
```
REPLACE:
```python
    def test_census_the_rule_is_called_by_the_inventoried_writers(self) -> None:
        """T30, census A: the callers are the eight writers and apply_patch's rule check (AD-1332 S1); the build lane's modules are not among them."""
```

### Q-32: `tests/test_bf911_protected_config_write_refusal.py` (base `:948-951`, `_EXPECTED_CALLERS`; commit C1)

SEARCH:
```python
_EXPECTED_CALLERS = {
    ("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke"),
    ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke"),
    ("src/probos/agents/file_writer.py", "FileWriterAgent.act"),
```
REPLACE:
```python
_EXPECTED_CALLERS = {
    ("src/probos/cognitive/swe_harness/tools.py", "WriteFileTool.invoke"),
    ("src/probos/cognitive/swe_harness/tools.py", "EditFileTool.invoke"),
    ("src/probos/cognitive/swe_harness/tools.py", "ApplyPatchTool._write_rule_refusal"),  # AD-1332 S1 (#1535)
    ("src/probos/agents/file_writer.py", "FileWriterAgent.act"),
```

### Q-33: `tests/test_ad1320_agentic_budget_awareness.py` (base `:10-14`, imports; commit C1)

SEARCH:
```python
from __future__ import annotations

import hashlib
import re
import math
```
REPLACE:
```python
from __future__ import annotations

import re
import math
```

### Q-34: `tests/test_ad1320_agentic_budget_awareness.py` (base `:616-632`, the native-builder pin; commit C1)

SEARCH:
```python
def test_native_builder_and_continue_or_ask_are_untouched_negative_pins() -> None:
    # Git blob id from the contract; native_builder.py is still pinned byte-exact.
    # AD-1240 (#1239): native_builder.py now assigns the workspace-results slot and merges the delivery
    # context (7 added lines); the protected property (no budget_awareness in this file) is unchanged.
    # The blob before AD-1240 was 764d0f86d2fc339e83ec8f3a71cc3631c26876b3.
    # #1796 (review round 1): run_build hands its fault observer the run without
    # never-ran refusals (one import, one call argument, a four-line comment); the
    # protected property (no budget_awareness in this file) is unchanged.
    # The blob before #1796 was 24179141cc441e31e176227fc767b39b950ac976.
    # AD-1337 S3 (#1560): native_builder.py now assigns the render seam's masker slot from its executor (a two-line
    # comment, one import, one blank line, one assignment); the protected property (no budget_awareness in this
    # file) is unchanged.
    # The blob before AD-1337 S3 was 6641aa6aa67c91244efc6189d7044397bd46eaf1.
    rel, blob = "cognitive/swe_harness/native_builder.py", "5f0fac6ffc9ef52e0c4f04068f65df9832f24877"
    data = (_SRC / rel).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == blob, rel
    assert b"budget_awareness" not in data
```
REPLACE:
```python
def test_native_builder_and_continue_or_ask_are_untouched_negative_pins() -> None:
    # native_builder.py was pinned byte-exact by git blob id until AD-1332 S1.
    # AD-1240 (#1239): native_builder.py now assigns the workspace-results slot and merges the delivery
    # context (7 added lines); the protected property (no budget_awareness in this file) is unchanged.
    # The blob before AD-1240 was 764d0f86d2fc339e83ec8f3a71cc3631c26876b3.
    # #1796 (review round 1): run_build hands its fault observer the run without
    # never-ran refusals (one import, one call argument, a four-line comment); the
    # protected property (no budget_awareness in this file) is unchanged.
    # The blob before #1796 was 24179141cc441e31e176227fc767b39b950ac976.
    # AD-1337 S3 (#1560): native_builder.py now assigns the render seam's masker slot from its executor (a two-line
    # comment, one import, one blank line, one assignment); the protected property (no budget_awareness in this
    # file) is unchanged.
    # The blob before AD-1337 S3 was 6641aa6aa67c91244efc6189d7044397bd46eaf1.
    # AD-1332 S1 (#1535): native_builder.py now offers apply_patch and names it in one prompt sentence. As with
    # continue_or_ask.py below (AD-1323 amendment 3), the byte pin gives way to the property it protected: no
    # budget_awareness in this file. The last pinned blob was 5f0fac6ffc9ef52e0c4f04068f65df9832f24877.
    rel = "cognitive/swe_harness/native_builder.py"
    data = (_SRC / rel).read_bytes().replace(b"\r\n", b"\n")
    assert b"budget_awareness" not in data
```

### Q-35: `tests/test_ad1152_agentic_correlation.py` (base `:60-63`, after `_DEFAULT_CONFIG_RULE`; commit C1)

SEARCH:
```python
    "See docs/development/agentic-event-correlation.md, 'Validation lineage'."
)
LOOP_EVENTS = (
```
REPLACE:
```python
    "See docs/development/agentic-event-correlation.md, 'Validation lineage'."
)
# AD-1332 S1 (#1535): the native build now offers apply_patch and names it in one sentence of its prompt. The golden
# keeps the base's request: each is asserted present exactly once in every recorded native request, then removed, so
# any other change to that request still fails, as _ScriptedClient drops AD-1324's defaulted fields.
_APPLY_PATCH_GUIDANCE = (
    "Prefer one `apply_patch` call per logical change over many `edit_file` calls; "
    "it changes several files at once, all or nothing. "
)


def _without_apply_patch(requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for recorded in requests:
        request = recorded["request"]
        names = [tool["function"]["name"] for tool in request["tools"]]
        assert names.count("apply_patch") == 1, names
        request["tools"] = [tool for tool in request["tools"] if tool["function"]["name"] != "apply_patch"]
        assert request["system_prompt"].count(_APPLY_PATCH_GUIDANCE) == 1
        request["system_prompt"] = request["system_prompt"].replace(_APPLY_PATCH_GUIDANCE, "")
    return requests


LOOP_EVENTS = (
```

### Q-36: `tests/test_ad1152_agentic_correlation.py` (base `:604-606`, the persisted native requests; commit C1)

SEARCH:
```python
            "plan_seed_hash": plan_seed, "plan_hash": plan_hash,
            "native_requests": crew_runtime.llm_client.requests,
            "native_result": build_result,
```
REPLACE:
```python
            "plan_seed_hash": plan_seed, "plan_hash": plan_hash,
            "native_requests": _without_apply_patch(crew_runtime.llm_client.requests),
            "native_result": build_result,
```

### Q-37: `tests/test_ad1200_repository_instruction_wire.py` (base `:269-273`, after `_request_dict`; commit C1)

Choice (a) of the revision: normalise, as Q-35 does for AD-1152. The golden keeps the base's fingerprints, and every native request must offer `apply_patch` exactly once and hold the sentence exactly once; anything else that changes a native request still fails. What it gives up: this test no longer pins the `apply_patch` definition's bytes (T17a pins its interface) or where the sentence sits (T18 pins it once). Rejected (b), regenerating the fingerprints: the golden's `base` key (`_BASE`, `:37`) would then name a commit whose requests it no longer holds, so the test would stop comparing against the pinned base and would compare against this candidate, and it needs a run this contract does not make. The constant repeats Q-35's literal on purpose: each pin holds the sentence it checks.

SEARCH:
```python
    assert data.pop("exact_tier") is False  # AD-1324 amendment 1: default-off exact-tier flag
    return data


async def _capture_no_instructions(
```
REPLACE:
```python
    assert data.pop("exact_tier") is False  # AD-1324 amendment 1: default-off exact-tier flag
    return data


# AD-1332 S1 (#1535): the native build now offers apply_patch and names it in one sentence of its prompt. The pinned
# base keeps the base's request: each is asserted present exactly once in every native request, then removed, so any
# other change to that request still fails. The work-item cases offer granted tools only and are not normalised.
_APPLY_PATCH_GUIDANCE = (
    "Prefer one `apply_patch` call per logical change over many `edit_file` calls; "
    "it changes several files at once, all or nothing. "
)


def _native_request_dict(req: Any) -> dict[str, Any]:
    data = _request_dict(req)
    names = [tool["function"]["name"] for tool in data["tools"]]
    assert names.count("apply_patch") == 1, names
    data["tools"] = [tool for tool in data["tools"] if tool["function"]["name"] != "apply_patch"]
    assert data["system_prompt"].count(_APPLY_PATCH_GUIDANCE) == 1
    data["system_prompt"] = data["system_prompt"].replace(_APPLY_PATCH_GUIDANCE, "")
    return data


async def _capture_no_instructions(
```

### Q-38: `tests/test_ad1200_repository_instruction_wire.py` (base `:300-302`, the native cases only; commit C1)

The work-item line (`:312`) has the same text as `:301`, so the SEARCH starts at the `native/` key to match once.

SEARCH:
```python
            cases[f"native/{location}/{mode}"] = {
                "requests": [_fingerprint(_request_dict(req), fixture) for req in llm.requests],
                "result": _fingerprint(result, fixture),
```
REPLACE:
```python
            cases[f"native/{location}/{mode}"] = {
                "requests": [_fingerprint(_native_request_dict(req), fixture) for req in llm.requests],
                "result": _fingerprint(result, fixture),
```

### Q-39: `docs/research/reference-projects.md` (base `:29`, the Codex row; commit C1)

Depth stays `absorption` (the dedicated note); the date is this contract's WebFetch of `codex-rs/apply-patch/src/parser.rs` and `seek_sequence.rs` (section 17).

SEARCH:
```markdown
| OpenAI Codex | 2026-10-14 | absorption | `codex-harness-absorption.md` |
```
REPLACE:
```markdown
| OpenAI Codex | 2026-12-21 | absorption | `codex-harness-absorption.md`; AD-1332 S1 (#1535) Prior Art, `prompts/ad-1332-s1-apply-patch-tool.md` (checked: the apply_patch grammar in `codex-rs/apply-patch/src/parser.rs`; `seek_sequence.rs` tries four passes and takes the first match, with no ambiguity check) |
```

### Q-40: `docs/research/reference-projects.md` (base `:35`, the Aider row; commit C1)

Depth stays `checked`; the date is this contract's WebFetch of Aider's unified-diff page (section 17).

SEARCH:
```markdown
| Aider | 2026-10-18 | checked | AD-360 (pre-edit dirty commit, edit-lint-test-reflect); AD-989 (lexical search); BF-904a (#1585) Prior Art, `prompts/bf-904a-native-build-git-hardening.md` (`--git-commit-verify` default False) |
```
REPLACE:
```markdown
| Aider | 2026-12-21 | checked | AD-360 (pre-edit dirty commit, edit-lint-test-reflect); AD-989 (lexical search); BF-904a (#1585) Prior Art, `prompts/bf-904a-native-build-git-hardening.md` (`--git-commit-verify` default False); AD-1332 S1 (#1535) Prior Art, `prompts/ad-1332-s1-apply-patch-tool.md` (unified-diff format and flexible patching, not adopted) |
```

### Q-41: `src/probos/cognitive/agentic_dispatch.py` (base `:77-78`, the effect-adapter import; commit C1)

Round-1 repair, finding 7. The module already imports from `effect_adapters`; one name is added to that line, so no line below moves.

SEARCH:
```python
from probos.execution.effect_adapters import StrictEffectPrivacyProjector
from probos.tools.browser.lifecycle import BrowserUse
```
REPLACE:
```python
from probos.execution.effect_adapters import APPLY_PATCH_DENIAL_REASON, StrictEffectPrivacyProjector
from probos.tools.browser.lifecycle import BrowserUse
```

### Q-42: `src/probos/cognitive/agentic_dispatch.py` (base `:348-350`, `_NEVER_RAN_REFUSALS`; commit C1)

SEARCH:
```python
    CONFINED_CALL_ANSWERED, UNREGISTERED_TOOL_REFUSAL,
    UNOFFERED_TOOL_REFUSAL,  # BF-965 (#1796): the loop refused a tool outside the offer
})
```
REPLACE:
```python
    CONFINED_CALL_ANSWERED, UNREGISTERED_TOOL_REFUSAL,
    UNOFFERED_TOOL_REFUSAL,  # BF-965 (#1796): the loop refused a tool outside the offer
    APPLY_PATCH_DENIAL_REASON,  # AD-1332 S1 (#1535): the strict broker refused apply_patch before invoking it
})
```

### Q-43: `tests/test_ad1156_plan_execute_mode.py` (base `:540-548`, the never-ran set; commit C1)

This test pins the set whole, so one more member fails it (census item 12). It keeps the literal, not the imported name, so a changed value fails here as well as in T14a.

SEARCH:
```python
    # AD-1356 S1.1: nor one refused because its tool id is not registered; BF-965 (#1796): nor one the loop refused
    # because its tool was not offered.
    assert never_ran == {
        _REFUSAL, agentic_dispatch._DEFERRED_SCHEMA_REFUSAL,
        agentic_dispatch.CONFINED_CALL_FILED, agentic_dispatch.CONFINED_CALL_NOT_FILED,
        agentic_dispatch.CONFINED_CALL_ANSWERED, agentic_dispatch.UNREGISTERED_TOOL_REFUSAL,
        agentic_dispatch.UNOFFERED_TOOL_REFUSAL,
    }
```
REPLACE:
```python
    # AD-1356 S1.1: nor one refused because its tool id is not registered; BF-965 (#1796): nor one the loop refused
    # because its tool was not offered; AD-1332 S1 (#1535): nor an apply_patch call the strict broker refused at
    # prepare, which reaches the run as its bare reason code.
    assert never_ran == {
        _REFUSAL, agentic_dispatch._DEFERRED_SCHEMA_REFUSAL,
        agentic_dispatch.CONFINED_CALL_FILED, agentic_dispatch.CONFINED_CALL_NOT_FILED,
        agentic_dispatch.CONFINED_CALL_ANSWERED, agentic_dispatch.UNREGISTERED_TOOL_REFUSAL,
        agentic_dispatch.UNOFFERED_TOOL_REFUSAL, "patch_targets_unsupported",
    }
```

### Q-44: `src/probos/cognitive/swe_harness/tools.py` (base `:57-67`, the `file_access` import; commit C1; review round 2, finding 1)

SEARCH:
```python
from probos.security.file_access import (
    FileAccessDenied,
    permitted_read_roots,
    protected_read_roots,
    protected_write_refusal,
```
REPLACE:
```python
from probos.security.file_access import (
    FileAccessDenied,
    ReadFloor,
    permitted_read_roots,
    protected_read_roots,
    protected_write_refusal,
```

### Q-K1: `PROGRESS.md` (top insertion; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1332 (YYYY-MM-DD), #1535 -- slice S1: the apply_patch tool changes several files in one call, all or nothing, under the write rules of write_file and edit_file.**
- **Change.** New engine `cognitive/swe_harness/apply_patch.py` (Codex patch format: add, update with hunks, move, delete) and `ApplyPatchTool` in `swe_harness/tools.py`, registered with `write_file`'s permission ladder and offered to the native build with one sentence of guidance. Every path is checked and every hunk matched against byte snapshots before any write; files are written through a temporary file and `os.replace`, deletes last, and a failure undoes what was done. Paths pass the three write rules under both the checkout and write_file's root, stay below the checkout and cross no link, reparse point or stream (walked again before each write and each undo); the AD-548 blocked-paths hook reads the paths a patch names; the strict broker refuses the tool at prepare and the fault detectors treat that denial as a call that never ran. Every path and move destination is checked before any file is read, and every file a patch reads passes read_file's read policy first; on Windows a read-only file is not deleted or moved, and an undo changes no file's mode. Line endings, BOM and the last line break are kept; a non-UTF-8 file is refused. 44 new test functions (106 cases) in `tests/test_ad1332_s1_apply_patch.py`; counts, censuses and pins in thirteen test files and the file-write census table updated for the new tool and module. Contract `prompts/ad-1332-s1-apply-patch-tool.md`; decisions in `DECISIONS.md`.
- **Not in this slice.** The per-turn net diff (S2), strict-broker support for a patch's targets, the episode record.

```

### Q-K2: `DECISIONS.md` (append after the last entry; commit C2)

SEARCH:
```markdown
all killed. Rollback is a Git revert.
```
REPLACE:
```markdown
all killed. Rollback is a Git revert.

## AD-1332 (YYYY-MM-DD), #1535 -- apply_patch: one multi-file patch per call, all or nothing (slice S1)

**Decision.** The native tool `apply_patch` takes one patch in the format OpenAI Codex documents for its own tool (that repository is Apache-2.0; ProbOS's engine is written from the public format description, no code copied): add, update with `@@` hunks, move, delete. Every path is checked and every hunk matched against byte snapshots before any write; files are written through a temporary file and `os.replace`, deletes last, and a failure undoes what was done. Contract: `prompts/ad-1332-s1-apply-patch-tool.md`.
- **Grammar.** The Codex format only; a unified diff is not accepted (it leans on line numbers a model gets wrong, and two grammars would double the parser and its tests).
- **Fuzzy bound.** A hunk matches exactly, else with trailing whitespace ignored; nothing looser (leading indentation is meaning in Python). A hunk that matches in two places at that level fails.
- **Paths, no allow setting.** Every path, a move's destination and a delete's file included, passes the three write rules of `write_file`, each judged under the checkout and under `write_file`'s own root (`<checkout>/src`), so nothing `write_file` refuses is written; it lies below the checkout and crosses no link, reparse point or alternate data stream, checked again before each write and each undo, and no component of it ends in a space or a dot; every path and move destination is checked before any file is read. Every file the patch reads (an update's, a move's source, a delete's) passes `read_file`'s read policy before it is read. On Windows a read-only file is refused as a delete or a move's source, as Windows does not remove one and the tool changes no existing file's mode (an undo included). No setting relaxes this.
- **Strict broker.** `_ApplyPatchEffectAdapter` classes the call `filesystem`, not idempotent, not retried, and refuses it at prepare until strict support for a patch's many targets is built. Its reason code is a never-ran refusal for the fault detectors.
```

## 10. PR body paragraph

> **AD-1332 S1 (#1535): the apply_patch tool.** A new native tool applies one Codex-format patch (add, update with hunks, move, delete) across several files in one call, all or nothing: every path is checked and every hunk matched against byte snapshots before any write; each file is written through a temporary file and `os.replace`, deletes last; a late failure undoes the earlier steps, and an undo failure names the files left changed. Line endings, BOM and the last line break are kept; non-UTF-8 files are refused. Matching is exact, then trailing-whitespace only; a hunk that matches twice fails. Every path, a move's destination and a delete's file included, passes write_file's three write rules under both the checkout and write_file's root, stays below the checkout and crosses no link, reparse point or stream, checked again before each write and each undo; no setting allows more. Every file a patch reads (an update's, a move's source, a delete's) passes read_file's read policy first, so a patch cannot read, relocate or delete a file read_file refuses; a path component ending in a space or a dot and patch text that is not UTF-8 are refused as caller input, every path and move destination is checked before any file is read, and on Windows a read-only file is not deleted or moved. Gate parity: write_file's permission ladder; critical tier; not parallel; the strict broker refuses it at prepare through a dedicated adapter, and that denial is a never-ran refusal for the fault detectors; the AD-548 blocked-paths hook now reads a patch's paths. The native build offers it with one sentence of guidance. 44 new test functions (106 cases); tool counts, rule-caller and file-write censuses, the AD-1361 table, the native-builder pin, the AD-1156 never-ran set and the AD-1152 and AD-1200 golden normalisations updated, each with its reason inline. Write File and Edit File are unchanged. Refs #1535.

## 11. What this does not change

- `WriteFileTool` and `EditFileTool` code and behaviour, including Write File's relative base (`<checkout>/src`, P6) and its description text (`tools.py:1128`, which still says "Consensus-gated downstream"; the AD-1179 golden pins it).
- `effect_tiers.py`, `agentic_loop.py` (`PARALLEL_SAFE_TOOL_IDS`), `agent_mode.py`, `authority.py`, `executor.py`, `effect_coverage_report`, `config.py` (no field added), `builder_paths.py`, `file_access.py`, `fault_report.py`, `fault_detection.py`; in `agentic_dispatch.py` nothing but one import name and one never-ran member (Q-41, Q-42).
- The other strict preflight denials (`shell_isolation_unproven`, `code_isolation_unproven`, `command_policy_*`) reach the detectors as bare reason codes too; considered, deferred (they belong to their own tools, not to this slice).
- The AD-1179 golden JSON and its three guard files, `test_ad1189_deferred_tool_schemas.py`, the AD-1152 golden JSON and its digest, the AD-1200 golden JSON.
- The per-turn net diff, the episode record, `run_command` writes, AD-1240 offload (S2 and later).
- **Shared files:** `PROGRESS.md` (top insertion), `DECISIONS.md` (append) and the ledger pair: regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1); `DECISIONS.md` (Q-K2, this is an AD); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row. `docs/research/reference-projects.md`: the Codex and Aider rows, Q-39 and Q-40 in C1 (no test, script or `src/` file reads it: section 16, A16).

## 13. Acceptance criteria

- [ ] Acceptance 1: a three-file patch (add, update with two hunks, delete) applies in one call; the tree equals the expected bytes; CRLF kept (T1).
- [ ] Acceptance 2: a patch whose last hunk fails changes no file and the error names that hunk (T2).
- [ ] Acceptance 3: a late write or delete failure (test double) undoes the earlier changes (T3); a failed undo names the files left changed and is logged at ERROR (T4).
- [ ] Acceptance 4: paths outside the checkout, through a link or reparse point, or naming a stream are refused (T5, T6, T7, T21), and an undo follows no link swapped in (T21b); every path a write rule protects under the checkout or under `<checkout>/src` is refused (T8, T9).
- [ ] Round-1 properties: a failed replace leaves no temporary file or names it (T3b, Windows); every file read is UTF-8 with its file offset and a move reports endings and BOM (T11b, T12); a file target that is another target's directory is refused (T17d); the undeclared-parameter answer is marked and neutral for both detectors (T17b); the strict denial is neutral for both detectors across the real executor (T14e); the description states the patch bound (T17a).
- [ ] Round-2 properties: a file `read_file` refuses is refused as an update, a move's source and a delete across the executor, marked and neutral for both detectors (T22); a long target name updates (T3d); a component ending in a space or a dot is refused before any write (T23); patch text that is not UTF-8 is marked caller input across the executor (T24); a context line whose text is `*** End of File` stays a context line (T11).
- [ ] Round-3 properties: a last line led by a space or a tab ends an add-only or a delete-only patch (T17g); on Windows a read-only file is refused in planning as a delete or a move's source (T3c), on POSIX such a move applies (T3e), and an undo changes the mode of no file swapped in (T3f); a malformed move destination is refused before any file is read, whatever its source holds (T25).
- [ ] Acceptance 6: the existing edit tools' tests pass. The only edits to existing tests are the intended updates of section 6 (Q-16 to Q-38 and Q-43), each with its reason inline: the AD-1156 never-ran set (one member), six tool counts (a 13th tool), three rule-caller censuses and one write-site census (a new caller scope and three write sites), the file-write census (one module, three points), the AD-1361 error-return census (a new class), the native-builder byte pin (replaced by its protected property) and the AD-1152 and AD-1200 golden normalisations (one named addition removed from each native request). No assertion about Write File's or Edit File's behaviour changes.
- [ ] Every item of section 3 (gate parity) holds with its test.
- [ ] M1 to M56 as section 7 states; results recorded with the C1 tree id and the 23 files' sha256.
- [ ] F1, F2, F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] Only the 23 C1 paths and the 4 C2 paths staged.
- [ ] The Codex and Aider rows of `docs/research/reference-projects.md` read as Q-39 and Q-40 state.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-137` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** One responsibility per unit: parsing, planning, applying and rendering in the engine, policy and registration in the tool. The tool reaches the engine through its public names only; tests reach `write_atomic` and `remove_file` through public names. Exception tiers: input errors and refusals return marked results; a write failure log-and-degrades with the undo done; a failed undo is logged at ERROR and reaches the caller with the file list; an unexpected exception in the plan phase log-and-degrades with nothing written. No config field (zero-config boot unchanged). Boundaries tested: empty file, no line break, BOM, mixed endings, CRLF patch text, missing and directory targets, duplicates, both bounds. Tests are order-independent: each builds its own checkout under `tmp_path` and patches module names with `monkeypatch`.

**Counts for the build script:** 46 `Q-` headings (Q-1 to Q-44, Q-K1, Q-K2): 44 SEARCH/REPLACE blocks (Q-2 to Q-14, Q-16 to Q-44, Q-K1, Q-K2) and 2 new files (Q-1, Q-15). Staged paths: C1 23, C2 4. Tests: 44 new functions, 106 collected cases (T3b's 2 and T3c's 2 skipped off Windows, T3e's 1 skipped on Windows); rewritten: 6 count assertions (Q-16 also renames its function and adds `apply_patch` to its id loop), 2 AD-1361 table entries, 2 file-write census assertions and 1 census row, 5 rule-census entries (3 tables) and 1 docstring, 1 native-builder pin with its import, 1 AD-1152 helper and its call, 1 AD-1200 helper and its call, 1 AD-1156 set assertion; 2 reference-project rows; the collected counts of the rewritten files do not change. Mutants: 56, all expected killed on Windows; off Windows M7 is the one accepted survivor and M41, M42, M49 have no case.

## 14. Captain boundary and license posture

Nothing in S1 needs the Captain. No security, governance or audit control is weakened: every path meets the same three write rules as Write File, under Write File's root as well as the checkout, plus confinement, link and stream refusals Write File does not have, and every file it reads passes the read policy `read_file` applies (review round 2: without it a move could relocate a file `read_file` refuses to a readable name); the permission ladder is Write File's; the strict broker refuses the tool rather than admitting it as an opaque `tool` effect; the tool stays off the parallel allowlist; the AD-548 hook covers it, which removes the one bypass the plan did not name (P8). The intended difference in fault marking (D1) changes which repeated refusals count as tool defects, not whether anything is refused. No persisted schema, wire format or public API changes (the tool is additive; the AD-1179 golden is untouched; the AD-1152 and AD-1200 goldens are unchanged and each test removes one named addition). No dependency is added. Strict-profile vessels do not get the tool until a later slice; strict mode is off by default (`config.py:3898`).

**License posture.** OpenAI Codex (`openai/codex`) is licensed Apache-2.0 (its `LICENSE`, checked 2026-12-21). This slice re-implements the patch format from its public description (the grammar in the module documentation of `codex-rs/apply-patch/src/parser.rs`, read through WebFetch) and from the behaviour described in this contract. No Codex source is copied, translated line by line or vendored; ProbOS's matcher deliberately differs (two levels instead of four, ambiguity fails instead of taking the first match). No notice file is needed because no Apache-2.0 material is included; the module docstring and DECISIONS entry name the format's origin.

## 15. Verified Against Codebase (2026-12-21; read on `G:\tmp\main-read-b041719fe`, main `b041719fe`)

```
src/probos/cognitive/swe_harness/tools.py:1-9           module docstring (Q-2 :5-8)
src/probos/cognitive/swe_harness/tools.py:26-32         builder_paths and standing_orders imports (Q-3)
src/probos/cognitive/swe_harness/tools.py:83            _PROJECT_ROOT = parents[3] of the module file  (<checkout>/src)
src/probos/cognitive/swe_harness/tools.py:180,198,220-225  strict path: reparse point and multi-link refusals
src/probos/cognitive/swe_harness/tools.py:249-252       _resolve_path: absolute passes, relative joins _PROJECT_ROOT
src/probos/cognitive/swe_harness/tools.py:353,359       _workspace_result_path imports WorkspaceManager (read path only)
src/probos/cognitive/swe_harness/tools.py:470-473       _WRITE_REFUSAL_NEXT
src/probos/cognitive/swe_harness/tools.py:974-986       _exception_kind (the issue's :978)
src/probos/cognitive/swe_harness/tools.py:1122-1211     WriteFileTool; rules :1166-1177; mark :1173; write_text :1197; description :1128
src/probos/cognitive/swe_harness/tools.py:1214-1340     EditFileTool; rules :1263-1274; mark :1270; read_text :1303; write_text :1327
src/probos/cognitive/swe_harness/tools.py:1340-1345     Q-4 anchor
src/probos/cognitive/swe_harness/tools.py:1524-1591     register_native_swe_tools; docstring :1532; write_perms :1543-1548; entries :1555-1579; register :1582
src/probos/cognitive/builder_paths.py:137-141,164       constitution refusal text; constitution_write_refusal
src/probos/cognitive/builder_paths.py:216-235           CAPTAIN_DOCUMENT_PATHS (CLAUDE.md, .env, ...)
src/probos/cognitive/builder_paths.py:243-247,452       Captain document refusal text; captain_document_write_refusal
src/probos/security/file_access.py:74-77                PROTECTED_LEAF_NAMES (credential_vault.json)
src/probos/security/file_access.py:471                  getattr(runtime, "config_path", None)
src/probos/security/file_access.py:552-553,563          protected refusal text; protected_write_refusal(path, *, root, runtime)
src/probos/tools/protocol.py:94-103                     CALLER_INPUT_ERROR_MARK, POLICY_REFUSAL_MARK
src/probos/tools/protocol.py:106-115                    is_caller_input_error
src/probos/tools/protocol.py:196-221                    refuse_undeclared_params ("<id>: unknown parameter(s) ...")
src/probos/fault_report.py:337,401,600                  detect_tool_defect and its two mark checks
src/probos/fault_detection.py:237,296                   collect_tool_fault_batch and its mark check
src/probos/execution/effect_broker.py:110-134           effect_coverage_report (not edited)
src/probos/execution/effect_broker.py:155-172           kw-only constructor; self._adapters = _EffectAdapterRegistry()
src/probos/execution/effect_broker.py:197-241           classify_tool
src/probos/execution/effect_broker.py:243-320           prepare_tool; native_file authorization only :259
src/probos/execution/effect_broker.py:322-362           _classify; filesystem set :336 (Q-9)
src/probos/execution/effect_broker.py:525-546           preflight denial recorded, invoke never called
src/probos/execution/effect_broker.py:953               class GovernedEffectBroker(_EffectDispatchMixin), no own __init__
src/probos/execution/effect_adapters.py:22-31           _digest, _shape
src/probos/execution/effect_adapters.py:75-152          _NativeFileEffectAdapter (one params["path"] :89)
src/probos/execution/effect_adapters.py:325-346         _OpaqueEffectAdapter: class "tool", no denial (Q-7 anchor)
src/probos/execution/effect_adapters.py:349-369         _EffectAdapterRegistry.for_tool (Q-8 :357-359)
src/probos/execution/effect_types.py:11-26,121-133      literals (adapter kind "opaque", class "filesystem"); PreparedEffect
src/probos/tools/executor.py:849-861,880-882            prepare_tool path; strict target only for native_file
src/probos/config.py:3175-3181                          blocked_paths default (".env", "src/probos/security/", ...)
src/probos/config.py:3898,3919-3922                     effect_broker_enabled False; requires strict
src/probos/startup/finalize.py:2174-2175,2209-2217      registration (no count check) and the blocked-paths hook
src/probos/cognitive/swe_harness/policies.py:12-15,20-81  hook; keys :49; run_command :52-59 (Q-10 to Q-12)
src/probos/cognitive/swe_harness/agentic_loop.py:145-164  PARALLEL_SAFE_TOOL_IDS (:157)
src/probos/cognitive/swe_harness/native_builder.py:47-57  _HARNESS_TOOL_IDS_BUILD (Q-13)
src/probos/cognitive/swe_harness/native_builder.py:221-227,256-267  _select_build_tools; inline prompt (Q-14 :261-263)
src/probos/cognitive/builder.py:50,2578-2580            builder _PROJECT_ROOT (checkout); work_dir=str(_PROJECT_ROOT)
src/probos/tools/publish_finding_tool.py:13             "no consensus seam exists on the native-tool path"
src/probos/execution/workspace.py:323                   class WorkspaceManager
src/probos/types.py:310-321                             LLMRequest.system_prompt, .tools
pyproject.toml:9,184,199                                python >=3.12; asyncio_mode auto; addopts -n 16
tests/test_ad544_native_tools.py:127-151                count 12 and id loop (Q-16)
tests/test_ad1200_repository_instruction_wire.py:123-125   == 12 (Q-17)
tests/test_ad1240_tool_result_delivery.py:702-704,4221-4222   == 12 twice (Q-18, Q-19)
tests/test_ad1356_s1_recovery_reads.py:34-35            == 12 (Q-20)
tests/test_ad1356_s2_tool_effect_table.py:66-67,93-119  == 12 (Q-21); unlisted tool is critical
tests/test_ad1361_refusal_next_actions.py:43-57,164-181 _REFUSED_BY, _ERROR_RETURNS, the census (Q-22, Q-23)
tests/test_ad1346_admission_file_write_census.py:161-195   WF1 (Q-24, Q-25)
tests/fixtures/ad1346_file_write_census.py:39-59,202-203   points; tools.py row (Q-26)
tests/test_ad1344_constitution_write_refusal.py:732-742,743-747,758-760,777-779,796-802,861-899   censuses (Q-27 to Q-29)
tests/test_bf943_captain_document_write_refusal.py:59-64,176-178,538-545,779-787   census; _PROJECT_ROOT is <checkout>/src; stat spelling scan (Q-30, Q-31)
tests/test_bf911_protected_config_write_refusal.py:948-957,989-1000   census (Q-32)
tests/test_ad1320_agentic_budget_awareness.py:10-14,616-641   hashlib's one use :631; blob pin; continue_or_ask precedent :634-641 (Q-33, Q-34)
tests/test_ad1152_agentic_correlation.py:51-63,133-147,569-607,630-641   rule text; AD-1324 field drop; native request capture; comparison (Q-35, Q-36)
tests/fixtures/ad1152_agentic_off_golden.json:4-14,756-830   base_source_blobs; native request (system_prompt :760, tools :766-)
tests/test_ad1179_tool_schema_golden.py:44-75,103-161   explicit coverage set and instance list (not edited)
tests/test_ad546_native_builder_harness.py:14-39,61-73  _FakeRegistry, _make_harness, _compose_system_prompt
tests/test_ad1200_instruction_file_access.py:36-51      junction helper pattern (_winapi.CreateJunction, rmdir)
scripts/gen_ad_ledger.py:132-137                        status words
DECISIONS.md:15344                                      last line ("... all killed. Rollback is a Git revert.", once)
PROGRESS.md:1-3                                         "# ProbOS Progress", blank, BF-1101 head
-- revision, 2026-12-21, read in this call on the same checkout --
tests/test_ad1200_repository_instruction_wire.py:36,37  _GOLDEN path; _BASE
tests/test_ad1200_repository_instruction_wire.py:160,162   work item grants only the read tool; its own instructions
tests/test_ad1200_repository_instruction_wire.py:264-273   _request_dict and the next def (Q-37 anchor)
tests/test_ad1200_repository_instruction_wire.py:300-302,311-312   native case keys (Q-38 anchor); the work-item line repeats :301
tests/test_ad1200_repository_instruction_wire.py:325-329,483-485   the pinned-base test; the trace-only second reader
src/probos/cognitive/swe_harness/native_builder.py:202-219   run_build result keys (no tools, no prompt)
src/probos/cognitive/swe_harness/agentic_loop.py:949-954   tokens_used > 0 is charged as measured
src/probos/cognitive/swe_harness/agentic_loop.py:1863-1885   both request shapes carry system_prompt and tools
src/probos/cognitive/swe_harness/tool_call.py:957-965   definition shape {"type", "function": {"name", ...}}
src/probos/cognitive/agentic_dispatch.py:3165-3171,3857-3863   granted ids; the offer union
tests/test_ad1240_tool_result_delivery.py:124,233-254,279   its golden; one stand-in tool; the comparison
tests/test_ad1337_render_seam.py:533                    reads the AD-1240 golden through delivery_tests
tests/test_ad1152_crew_token_usage.py:52-59,1229-1230   imports GOLDEN_PATH; reads persisted result field names only
docs/research/reference-projects.md:29,35               Codex 2026-10-14 absorption; Aider 2026-10-18 checked (Q-39, Q-40)
-- round-1 repair, 2026-12-21, read in this call (base G:\tmp\main-read-b041719fe unless the candidate G:\tmp\bld-ad1332s1b is named) --
candidate tools.py:85,1168,1172,1176                   _PROJECT_ROOT parents[3]; Write File gives the rules _PROJECT_ROOT
candidate tools.py:1373,1377,1381,1409                 apply_patch gave the rules the checkout (finding 1)
src/probos/cognitive/builder_paths.py:452-499          captain_document_write_refusal: roots = [running checkout, writer root] :471-476
src/probos/cognitive/builder_paths.py:164-209          constitution_write_refusal: root joins a relative path and names a candidate :183-193
src/probos/cognitive/builder_paths.py:216-235          CAPTAIN_DOCUMENT_PATHS holds "AGENTS.md" (:222)
src/probos/security/file_access.py:563-601             protected_write_refusal: root joins a relative path only (:586-588)
src/probos/repository_instructions.py:272              discover_build_repository_instructions (the consumer of finding 1)
src/probos/tools/protocol.py:196-223                   refuse_undeclared_params: unmarked "<id>: unknown parameter(s) ..." (:217-222)
src/probos/execution/authority.py:109,1775,2493        _REASON_CODE_RE [a-z][a-z0-9_]{0,127}: a reason code cannot carry a mark
src/probos/execution/authority.py:2281-2312            denial order; native_file only checks preflight_denial_reason (:2299-2304)
src/probos/execution/effect_broker.py:525-546          preflight denial: outcome "denied", result None
src/probos/tools/executor.py:902-920                   result None -> ToolResult(error=reason_code) :906; metadata :912,:914
src/probos/cognitive/agentic_dispatch.py:77            from probos.execution.effect_adapters import StrictEffectPrivacyProjector (Q-41)
src/probos/cognitive/agentic_dispatch.py:344-350       _NEVER_RAN_REFUSALS (Q-42)
src/probos/cognitive/agentic_dispatch.py:2210,2239-2284   classify_tool_fault_error; the strip, output in _NEVER_RAN_REFUSALS :2257
src/probos/cognitive/agentic_dispatch.py:4662          the DM route's defect view through the strip
src/probos/cognitive/swe_harness/native_builder.py:192  the native build's fault observer through the strip
src/probos/cognitive/swe_harness/agentic_loop.py:1018  class AgenticResult
src/probos/cognitive/swe_harness/tool_call.py:670,680,696-708   ToolCallRequest, ToolCallResult, from_tool_result (error -> output)
src/probos/fault_report.py:337-341,392-402             detect_tool_defect(outcome, *, one optional keyword); mark skip :401
src/probos/fault_detection.py:182-204,237-343          ToolFaultEvidence.tool_id; ToolFaultBatch.tools; mark skip :296; tools built :336-343
tests/test_ad1156_plan_execute_mode.py:34,539-548      imports agentic_dispatch; the whole never-ran set (Q-43)
tests/test_ad1328_s2a_run_command_tool.py:854-893,905-921   strict_runtime (real authority, broker, executor); _invoke
tests/test_ad1189_deferred_tool_schemas.py:39-49,2492-2505  ToolCallRequest import; detectors imported; AgenticResult(tool_calls, tool_results)
tests/test_ad1361_refusal_next_actions.py:167-184      the census counts ToolResult(error=...) per class
tests/test_ad1344_constitution_write_refusal.py:749-750   _METHOD_WRITES, _OS_WRITES (no chmod)
tests/fixtures/ad1346_file_write_census.py:39-54       points (no chmod)
tests/test_ad1179_parameter_vocabulary_guards.py:113-114   tools by id from the pinned instances only
docs/development/architecture-baseline.yaml:366-370    agentic_dispatch row keys the class WorkItemAgenticExecutor
pyproject.toml                                         no line-length setting (Grep line-length: 0)
# Round-2 repair (read 2026-12-21; the candidate lines on G:\tmp\bld-ad1332s1c, the rest on the base)
candidate apply_patch.py:318-333                       _checked: NUL, stream colon, os.path.abspath, refuse, below base, walk
candidate apply_patch.py:354-364                       _snapshot reads bytes with no read-policy call (finding 1)
candidate apply_patch.py:500-511                       claim: string ancestor and duplicate comparison on normcase keys (finding 4)
candidate apply_patch.py:518,522                       added bytes encoded in _plan (finding 5); _snapshot called (finding 1)
candidate apply_patch.py:540                           a move's destination _Write carries the source's mode (finding 2)
candidate apply_patch.py:565                           temporary = .<target name>.<uuid4 hex>.tmp (finding 3)
candidate apply_patch.py:601-605                       _restore removes a created file with remove_file only (finding 2)
candidate tools.py:1417,1434-1436                      the engine call; the generic except returns an unmarked failure (finding 5)
src/probos/cognitive/swe_harness/tools.py:57-67        the file_access import block (Q-44 adds ReadFloor)
src/probos/cognitive/swe_harness/tools.py:515-537      read_file: resolve_for_runtime(relative_base=_PROJECT_ROOT); FileAccessDenied -> "read_file refused: "
src/probos/cognitive/swe_harness/tools.py:1537-1548    read_perms (lieutenant read), write_perms (lieutenant write)
src/probos/security/file_access.py:80-86               FileAccessDenied(path, reason)
src/probos/security/file_access.py:313-391             resolve_read_path: NUL, links followed, credential leaf, floor, exempt, permitted roots
src/probos/security/file_access.py:417-453             permitted_read_roots (empty unless read_roots set); protected_read_roots = data dir + config files
src/probos/security/file_access.py:563-617             protected_write_refusal: credential leaf names and config files only, not the data directory
src/probos/security/file_access.py:620-651             _protected_data_dir (runtime.data_dir); workspace_exempt_roots; resolve_for_runtime
src/probos/security/file_access.py:671-696             ReadFloor: composed once as resolve_for_runtime is; permits() False on a refusal
src/probos/execution/workspace.py:70-82                _platform_data_dir honours PROBOS_DATA_DIR
tests/conftest.py:17-20,96-107                         PROBOS_DATA_DIR per worker: a sibling of each test's tmp_path, not a parent
src/probos/tools/executor.py:492,508-524,810-826       ToolExecutor(registry=...); add_pre_hook; invoke forwards kwargs when no broker
src/probos/tools/registry.py:276-321,364-376           resolve_permission (rank map); check_and_invoke(required, agent_department, agent_rank, context)
src/probos/config.py:3155,3175-3182                    NativeSWEHarnessConfig.blocked_paths default (three patterns)
src/probos/startup/finalize.py:2216-2217               the blocked-paths hook added when blocked_paths is set
README.md:213                                          the data directory is wherever --data-dir points
<python home>/Lib/ntpath.py:523,538-541                abspath = nt._getfullpathname(normpath(path)) (venv home from D:\ProbOS\.venv\pyvenv.cfg: uv cpython-3.12)
tests/test_note_taker_save.py:406-408                  an existing target-independent temporary name (".<16 hex>.tmp")
src/probos/tools/belief_conflicts_tool.py:166          a private strict-UTF-8 check in another tool (not reused)
# Round-2 repair, finding 7 (read 2026-12-21 with the Grep tool on G:\tmp\bld-ad1332s1c)
candidate apply_patch.py:289                           if line.strip() == END_OF_FILE: (strip drops a context line's leading space)
candidate apply_patch.py:212                           lines[last].strip() != END (the same two-sided strip on the last line)
candidate apply_patch.py:207                           lines[first].strip() != BEGIN (kept: no body line precedes it)
candidate apply_patch.py:260                           _blank_run_ends_section: strip only on a line already starting "*** " (kept)
Q-1 parse_patch, _hunks, _added_lines, patch_paths     ADD, DELETE, UPDATE, MOVE by startswith; "@@" by == or startswith("@@ "); body end by startswith("*** ")
# Round-3 repair (read 2026-12-22 with the Grep and Read tools on G:\tmp\bld-ad1332s1d, the staged round-3 candidate)
candidate apply_patch.py:222                           lines[first].strip() != BEGIN (two-sided)
candidate apply_patch.py:227                           lines[last].rstrip() != END (finding 2: one-sided, rejects " *** End Patch")
candidate apply_patch.py:305                           line.rstrip() == END_OF_FILE (kept: round 2, finding 7)
candidate apply_patch.py:385                           _snapshot returns stat.S_IMODE(info.st_mode) (the mode _check_removable reads)
candidate apply_patch.py:536,547,562                   claim(operation.path); _snapshot(target, ...); claim(operation.move_to) after it (finding 4)
candidate apply_patch.py:565-566                       a move is a _Write of the destination with the source's mode plus a _Delete of the source
candidate apply_patch.py:615                           remove_file is os.unlink (Windows refuses a read-only file)
candidate apply_patch.py:632-634                       if before is None: os.chmod(target, S_IREAD | S_IWRITE); remove_file(target) (finding 3)
candidate apply_patch.py:650-660                       writes first, then deletes, each after _still_as_matched
candidate apply_patch.py                               no os.name use (Grep "os\.name": 0 lines), so M49's new anchor occurs once
candidate tools.py:473-476                             _WRITE_REFUSAL_NEXT: "Do not repeat this call: leave this file as it is, ..."
candidate tools.py:1444-1446                           PatchRefused -> "apply_patch refused: {exc}. Nothing was written. {_WRITE_REFUSAL_NEXT}", reason_code=path_refused
```

## 16. Absence Verified (2026-12-21, Grep and Glob tools on `G:\tmp\main-read-b041719fe`)

```
A1  CLAIM: no apply_patch tool, class or patch grammar exists in src/ or tests/
    RUN:   Grep "apply_patch|ApplyPatch|Begin Patch" over the checkout excluding prompts/
    FOUND: docs/research/codex-harness-absorption.md, docs/development/roadmap-era-5-completed.md:3738,
           decisions-era-5-unification.md:2344 (an AD-835b note on tool formats); nothing in src/ or tests/
    HOLDS: yes

A2  CLAIM: the new names are free
    RUN:   Grep "patch_paths|_without_apply_patch|patch_targets_unsupported|patch_engine|_write_rule_refusal" over src/ and
           tests/ (*.py); Glob src/probos/cognitive/swe_harness/apply_patch.py; Glob tests/test_ad1332*
    FOUND: routers/config.py:276-277 (a local variable patch_paths in another module); no file
    HOLDS: yes

A3  CLAIM: no consensus seam on the native-tool path
    RUN:   Grep "(?i)consensus" in src/probos/cognitive/swe_harness and in src/probos/tools/executor.py
    FOUND: tools.py:1128 (Write File's description string), agentic_loop.py:2316 (comment); executor.py 0
    HOLDS: yes

A4  CLAIM: Write and Edit File do not call execution/workspace.py
    RUN:   Grep "^class WorkspaceManager|execution\.workspace import|execution import workspace\b" over src/probos
    FOUND: tools.py:359 only, inside _workspace_result_path (:353), the AD-1240 read path
    HOLDS: yes

A5  CLAIM: the only cross-tool gate keyed on a path parameter is the AD-548 hook (and the strict adapter)
    RUN:   Grep "params\.get\([\"']path[\"']\)|params\[[\"']path[\"']\]|\(\"path\", \"file_path\"\)" over src/probos
    FOUND: 13 lines (re-counted 2026-12-21, round-1 repair): agent_work_runner.py:199 (read_file only), six lines
           in five agents' own modules (file_reader.py has two), effect_adapters.py:89, policies.py:49, tools.py:525,
           :676, :1158, :1252 (each tool's own)
    HOLDS: yes

A6  CLAIM: no other per-tool-id table names edit_file in src/
    RUN:   Grep "edit_file" over src/probos
    FOUND: effect_broker.py:336, agentic_loop.py:148 (comment), native_builder.py:49, :261, tools.py (Edit File's lines)
    HOLDS: yes

A7  CLAIM: only six test lines pin the native tool count
    RUN:   Grep "register_native_swe_tools" over tests/ (31 lines, 11 files), read each hit's context;
           Grep "(list_tools|all_tools|\.tools\(\)|len\(registry|len\(rig\.tools|tool_count).{0,40}(== ?1[0-9]|== ?[2-9][0-9])" over tests/
    FOUND: the six "== 12" lines of census item 1; the second search finds test_ad1224_durable_tool_start.py:1571, twelve
           concurrent read_file calls on a fake registry (unrelated)
    HOLDS: yes

A8  CLAIM: no test enumerates the classes of swe_harness/tools.py other than the AD-1361 census
    RUN:   Grep "getmembers\(.*(tools|native)|vars\((native|swe_tools|tools)\)|dir\((native|swe_tools)\)" over tests/ (0);
           Grep "resolve_effect_target|supports_strict_effect_target" over tests/ (test_ad1316_real_effect_routes.py 6,
           test_ad544_native_tools.py 1: Write and Edit File only)
    HOLDS: yes

A9  CLAIM: the AD-1179 golden and guards do not change when a tool class is added
    RUN:   Grep "EXPECTED_TOOL_IDS|build_pinned_instances|build_pinned_definitions" over tests/ (29 lines, 4 files)
    FOUND: all four derive from the explicit set at test_ad1179_tool_schema_golden.py:48-75 and the instance list :125-161
    HOLDS: yes

A10 CLAIM: the AD-1152 golden's base_source_blobs are read by no test
    RUN:   Grep "base_source_blobs" over tests/
    FOUND: tests/fixtures/ad1152_agentic_off_golden.json:4 only
    HOLDS: yes

A11 CLAIM: no test pins the native build offer as a whole list or set
    RUN:   Grep "\"codebase_find_callers\", \"codebase_find_tests\"|\"run_command\", \"codebase_query\"" over tests/ (0);
           Grep "_HARNESS_TOOL_IDS_BUILD|surgical changes|for new files\. Use|native_builder" over tests/ (read each)
    FOUND: test_bf965:443 extends the list; the AD-1152 golden (Q-35/Q-36); no list or set equality elsewhere
    HOLDS: yes

A12 CLAIM: no test pins the docstrings Q-2 and Q-5 rewrite
    RUN:   Grep "Register all 12|all twelve|12 ``Tool``|Registered %d native" over tests/
    FOUND: nothing
    HOLDS: yes

A13 CLAIM: hashlib has one use in test_ad1320_agentic_budget_awareness.py
    RUN:   Grep "hashlib" in that file
    FOUND: :12 (import), :631 (the blob assertion Q-34 removes)
    HOLDS: yes

A14 CLAIM: no prompt in this worktree uses AD-1332
    RUN:   Grep "AD-1332\b" over prompts/ in D:\ProbOS-worktrees\draft-2076
    FOUND: nothing
    HOLDS: yes

A15 (revision, 2026-12-21) CLAIM: the work-item route offers no native write tool without a grant
    RUN:   Grep "^\s+exec_ids\s*=|\"write_file\"|\"edit_file\"" in src/probos/cognitive/agentic_dispatch.py
    FOUND: :3245 exec_ids = ["run_python"] only; no write_file or edit_file literal
    HOLDS: yes

A16 (revision, 2026-12-21) CLAIM: no script, source file or test reads docs/research/reference-projects.md
    RUN:   Grep "reference-projects" over *.py, whole checkout
    FOUND: nothing
    HOLDS: yes

A17 (revision, 2026-12-21) CLAIM: the new AD-1200 names are free
    RUN:   Grep "_APPLY_PATCH_GUIDANCE|_native_request_dict|apply_patch" in the candidate's
           tests/test_ad1200_repository_instruction_wire.py
    FOUND: :124 only (Q-17's comment)
    HOLDS: yes

A18 (round-1 repair, 2026-12-21) CLAIM: _Operation.line has no reader
    RUN:   Grep "\.line\b|_Operation\(" in the candidate's apply_patch.py and the new test
    FOUND: apply_patch.py:212, :214, :226 (the three constructor calls); no reader
    HOLDS: yes

A19 (round-1 repair) CLAIM: the new names are free in src/ and tests/ of the candidate
    RUN:   Grep "TemporaryFileLeft|_decoded|APPLY_PATCH_DENIAL_REASON|_shown\b" in the candidate's apply_patch.py,
           effect_adapters.py, agentic_dispatch.py and the new test; Grep "patch_targets_unsupported" over src/, tests/
    FOUND: over the whole candidate src/ and tests/ 141 hits in 49 files, all other modules' own _shown or _decoded
           names; none in those four files (the names are module-local); patch_targets_unsupported: effect_adapters.py:354 and the new test
           (:462, :486) only
    HOLDS: yes

A20 (round-1 repair) CLAIM: only test_ad1156 pins the never-ran set whole
    RUN:   Grep "_NEVER_RAN_REFUSALS|without_never_ran_refusals|_without_deferred_schema_refusals" over the candidate's
           tests/ (7 lines, 6 files); read each
    FOUND: test_ad1156_plan_execute_mode.py:543-548 (equality); the rest are membership or behaviour checks
    HOLDS: yes

A21 (round-2 repair) CLAIM: the write rules do not refuse an ordinary file under a runtime data directory
    RUN:   Read file_access.py:563-617 (protected_write_refusal) on the base
    FOUND: refused only for a PROTECTED_LEAF_NAMES leaf, a protected config file by name or by stat identity, or an
           unverifiable path; no data-directory root is consulted
    HOLDS: yes (finding 1's premise; T22 also checks it, as its update case reaches the read check)

A22 (round-2 repair) CLAIM: no test or census pins the new or changed names outside the new file
    RUN:   census item 13's four searches on the candidate (apply_patch_text and engine names; the temporary pattern;
           ReadFloor and the file_access import; the new texts)
    FOUND: only the new file's _engine helper (:91), T3b's regex (:227) and the tool's own call (tools.py:1417)
    HOLDS: yes

A23 (round-2 repair) CLAIM: no existing case uses a path whose component ends in a space or a dot
    RUN:   Read every patch path of Q-15's T1 to T21b and T17c/T17d tables in this contract
    FOUND: none (the nearest, config/.env, ends in "v")
    HOLDS: yes
```

## 17. Prior Art and Blind Spots

Date used for overdue checks: 2026-12-21.
- **Codex `apply_patch` grammar** (`codex-rs/apply-patch/src/parser.rs` module documentation, WebFetch 2026-12-21): `*** Begin Patch`, optional environment id, add, delete, update with optional move, `@@` context headers (bare allowed), `+`/`-`/space lines, `*** End of File`; lenient mode strips a heredoc wrapper. **Adopted** the envelope, headers, bare `@@` and end-of-file anchor. **Rejected** the environment id (no meaning here) and heredoc stripping (the patch arrives as a JSON string, not through a shell).
- **Codex `seek_sequence`** (`codex-rs/apply-patch/src/seek_sequence.rs`, WebFetch): four passes (exact, trim end, full trim, Unicode punctuation normalisation), returns the first match, no ambiguity check. **Adapted:** two passes only (full trim would ignore Python indentation; punctuation normalisation could match a different string literal), and a second match fails instead of taking the first.
- **Aider unified diffs** (`aider.chat/docs/unified-diffs.html`) and its flexible patching that normalises mismatched hunks; **rejected** for this slice: a second grammar, and looser matching than the bound above. **Diff-XYZ** (arXiv 2510.12487) found search-replace formats strongest for stronger models: a reason `edit_file` stays as is beside the new tool.
- **Internal:** `docs/research/codex-harness-absorption.md:36-37` (the gap); AD-1240's design retries Windows sharing violations within a budget (DECISIONS AD-1240): **not adopted** here (one replace per file; the model can resend; a retry widens the time-of-check gap).
- **Reference projects** (`docs/research/reference-projects.md`): OpenAI Codex (row `:29`, last reviewed 2026-10-14, not overdue at the 90-day interval) and Aider (`:35`, 2026-10-18, not overdue) were examined for this AD. Row updates: Q-39 (Codex: date 2026-12-21, depth stays `absorption`) and Q-40 (Aider: date 2026-12-21, depth stays `checked`), each citing this section. Considered, deferred (overdue, not relevant to patch application): Hermes Agent (`:50`, 2026-06-06), AgentSkills.io (`:69`, 2026-06-06), MCP Apps (`:70`, 2026-04-08).

**Blind spots, decided:**
- **The blocked-paths pre-hook** would have let a patch through unread (P8): built (D8).
- **`_PROJECT_ROOT` is `src/`** (P6): the patch root is its parent. Write File's own relative base stays `<checkout>/src`, so `write_file("tests/x.py")` lands in `src/tests/`: a separate finding for its own issue, not changed here.
- **A replaced file is a new file** (hard links, streams, ACL entries, owner): written into the module docstring; permission bits are carried.
- **A killed process** can leave `.apply_patch-<hex>.tmp` files and part of a patch: documented; no journal in S1.
- **Substring patterns and backslash spellings** in the blocked-paths hook: same weakness as for Write File; not widened here.
- **Strict-profile vessels** lose the tool until the later slice; strict is off by default.
- **Case-insensitive file systems:** duplicates compared with `os.path.normcase`; an add onto a differently-cased existing name is "already exists".
- **Event-loop blocking:** bounded by 64 files of at most 8 MiB, as Write File blocks today; a thread was rejected for cancellation semantics.
- **Round 1 (review), decided:** (1) a rule's root is part of what it protects: BF-943 protects entries below its root argument, so the tool judges each rule under both roots, calling the unchanged rules twice rather than widening their signatures (a rule taking several roots would change three shared functions and their censuses for one caller); (2) an undo is a write too and walks its path again; (4) a temporary file this call made read-only must be made writable before Windows removes it; (7) the never-ran strip, not the adapter or the executor, is where a broker denial becomes neutral: a reason code cannot carry the BF-975 mark (`authority.py:109`) and `executor.py` stays out of the slice. Considered, deferred: the other strict preflight denials share finding 7's shape (section 11).
- **Round 2 (review), decided:** (1) a tool that reads a file must apply the read policy of the tool that reads files: the engine asks a `refuse_read` callable before `_snapshot`, and the tool backs it with the existing public `file_access.ReadFloor` (composed once per call, as `directory_list.py` and `file_search.py` already use it), so `file_access.py` stays unedited and no match line, offset or hash is produced for a file `read_file` refuses; no third read of a file's bytes (the reviewer measured two reads per update; the policy adds one path resolution per read file and the root composition once per call). Applying it to an add's path or a move's destination was rejected: those are written, not read, and the write rules judge them. Considered, deferred: Write and Edit File apply no read floor either (Grep `resolve_for_runtime|ReadFloor|permitted_read_roots|protected_read_roots|resolve_read_path` in the base `tools.py`: 13 lines, none between `WriteFileTool` at `:1122` and the end of `EditFileTool` at `:1340`); Edit File reads and rewrites a file `read_file` refuses but relocates nothing and echoes no content, a question for its own issue. (2) Undo handles the attribute rather than a planning refusal: the undo already removes only files the call created, so making such a file writable first changes no pre-existing file's mode and keeps D3's list of what an undo cannot restore as it was; a Windows-only planning refusal would add a platform rule for one case while a read-only delete or update already fails safely at apply time (T3b). (3) A short, target-independent temporary name, as `note_taker` uses (`test_note_taker_save.py:406-408`). (4) Refuse the spelling rather than canonicalise: canonicalising inner components by hand would copy a Windows rule the engine cannot verify without the file system, while a refusal makes every comparison see one spelling; the cost is that a POSIX name ending in a dot or a space cannot be patched (write it with `write_file`). Considered, deferred: 8.3 short names (a duplicate through one is caught by the re-hash at apply time, `_still_as_matched`) and reserved device names (the reviewer's untested Git-portability note). (5) Check the whole patch text once, before parsing: every later string is a part of it. (7) A directive line starts with its own `*`: the realistic case is a patch against documentation or a stored test patch whose context holds a literal `*** End of File`. Codex's own frame check trims both the first and the last line (`check_start_and_end_lines_strict` in `codex-rs/apply-patch/src/parser.rs`, WebFetch 2026-12-21); this engine keeps that for the first line and compares the last with `str.rstrip`, so a patch cut short after a context line reading `*** End Patch` is refused instead of applied without its tail. Considered, deferred: a whitespace-only context line (` `) at the end of a hunk before a header is still dropped as a separating blank line (D5's blank-line rule); it changes no written byte, only how much context the hunk must match. (Round 3 replaced the round-2 choices in (2) and in (7)'s last-line comparison: next entry.)
- **Round 3 (review; the round-three brake decided rescope), decided:** (2) the last line is compared with `str.strip` again, as Codex's frame check and this engine's first line are: v4's `str.rstrip` refused, on every patch, a last line led by whitespace, which applied before (an add-only patch cannot hold a context line, so nothing there was ambiguous). Known limit, recorded and not pinned by a test: a patch cut short exactly after an update hunk's context line whose text is `*** End Patch` reads that line as its end and applies without the lost tail; a truncated patch usually ends elsewhere and is refused as `no-end`. Rejected: keeping `rstrip` only when an update hunk is open, a context-dependent frame rule for a truncation corner. (3) Refuse in planning rather than handle in the undo: a move is a write plus a later `os.unlink` of the source, and Windows does not unlink a read-only file, so a read-only move or delete on Windows could never complete; refusing it costs no capability, and with it the undo needs no mode change, which removes by construction the path-substitution edge round 3 found (the undo's `os.chmod` followed a hard link to a file outside the patch). Rejected: checking the created file's identity before the mode change (a gap between check and change stays, and the mode-changing mechanism with it). The refusal is `PatchRefused` like the size and UTF-8 refusals (`_snapshot`, `_decoded`), so it is marked and neutral for both detectors; the shared next-action text ("leave this file as it is ... say in your reply what change you wanted") fits it. Considered, deferred: refusing an update of a read-only file on Windows in planning too (today `os.replace` fails at apply time and T3b covers the outcome; not needed for finding 3). (4) Two passes in `_plan`: every path and move destination is checked and claimed before any read, so a refusal never depends on what a file holds and no file is read for a patch D2 refuses. Rejected: claiming a move's destination before its own source only (a later operation's malformed path would still follow an earlier operation's read).
