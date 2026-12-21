# AD-1391 S7 (#1968): the gate wrapper prints the host's live kernel token count once per run, and the profile records the Captain's base-move ruling of 2026-12-04

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Status:** ready to apply after the host restart; nothing here is executed (no pytest, no python, no campaign in the drafting call). **Owning issue:** #1968 (AD-1391). The PR refers to it with `Refs #1968`; D0 is parked and the issue stays in progress after this PR.
**Base:** main `56a086f07c926b209b76a911ed716eeb11dfa44e`, read in the worktree `D:\ProbOS-worktrees\s2` (the orchestrator states its tree equals main's; the bridge refused `git rev-parse` there, so the drafting call did not confirm the commit itself).
**Number:** AD-1391 S7, the next free slice of AD-1391 (section 17, A5). No new AD, no BF: both directions are the Captain's on #1968, which is AD-1391; the wrapper is not defective (the line is new observability) and the profile text is a record the ruling asked for, so neither is a BF. The ceiling stated for this lane is AD-1433 (NEXT AD-1434), not used.
**Kind:** two slices in one PR and one gate. Slice 1 edits one bullet of the orchestrator profile and adds one test that pins it. Slice 2 adds an advisory, read-only line to the gate wrapper's console and gate log.
**License posture:** no new dependency (`ctypes` is the standard library).
**Estimated size:** about 85 production lines in `scripts/run_test_gate.py` (3 constants groups, 3 functions, 4 lines in `main`), 1 profile line rewritten, about 250 test lines (two append blocks), 2 tracker blocks.
**Estimated tests:** 11 new functions, 24 collected (10 functions and 23 cases in `tests/test_run_test_gate.py`, 1 in `tests/test_ad1391_s5_standing_orders.py`); none changed, none removed.
**Text:** all new text is ASCII. No added prose line (comment, docstring, profile text, tracker, commit or PR text, this contract) holds the three banned stems; code that calls an existing API by its own name may.

## 1. Interface

| Item | Value |
|---|---|
| Wrapper constants | `HOST_TOKEN_TAG = b"Toke"`, `HOST_TOKEN_RESTART_DUE = 3_000_000`, private layout and buffer constants |
| Pure parser | `_pool_tag_live_count(raw: bytes, tag: bytes = HOST_TOKEN_TAG) -> int` (raises `ValueError`) |
| Reader | `_read_host_token_count() -> int` (raises `OSError` off Windows, on a 32-bit interpreter, on a failed status, past the size limit or the attempt limit; `ValueError` from the parser) |
| Line | `_host_token_line() -> str`, raises no `Exception` |
| Printed at | `main`, inside `with log_path.open("x", ...) as log, GateLock(lock_path):`, after the admission checks and before `if worktree_errors:`: once per run that holds the lock, in a full run, a `--preflight-only` run and a run the admission checks refuse |
| Profile | the **Base move after a gate** bullet of `.github/agents/orchestrator.agent.md` (one line), rewritten in place |
| Receipt label | `ad-1391-s7` |

**The line** (one of three forms, ending in a newline):
- `HOST TOKENS: 1,234 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.`
- `HOST TOKENS: 4,000,000 live kernel token objects (pool tag Toke), above 3,000,000: a host restart is due (#1968).`
- `HOST TOKENS: unavailable (OSError: not a Windows host).`

No manifest key, receipt key, phase, exit code or log schema changes.

## 2. Problem

| Item | Evidence | Consequence |
|---|---|---|
| The profile still calls the base-move narrowing pending | `orchestrator.agent.md:177`, last sentence: "it is proposed and not in effect, and until he answers such a move is gated again" | contradicts the Captain's ruling of 2026-12-04 (#1968 comment 7420778370), which says it is recorded in this bullet the next time a pull request edits the file |
| The bullet's tracker clause re-gates every tracker overlap | `:177`, "or into a file of the batch, the trackers included (2026-11-27; ...)" | false under the ruling's conditions (a) to (e) |
| Two more sentences of the bullet are false under the ruling (found in this call) | `:177`, "and adds no rule of its own" (the Captain's ruling is a rule recorded here); "a tracker overlap after a green re-gate means a third gate" (a green re-gate is a green gate, so a tracker-only overlap that meets (a) to (e) leaves it standing) | a reader follows a rule the Captain narrowed |
| The host's token leak is invisible from the gate | `scripts/run_test_gate.py` reads no host state beyond `_running_pytest_processes` (`:1014`); #1968 comment 7884839178 | whether the Windows update stopped the leak, or whether it returns, shows only through slower gates |

## 3. Solution

**Slice 1, the profile.** One SEARCH and REPLACE block (P-1) replaces the whole bullet line, because the bullet is a single line. Five edits inside it, and nothing else in the file:
1. **Heading:** "(Architect rulings of 2026-11-27, 2026-11-30 and 2026-12-03, which the Captain can overrule, and the Captain's ruling of 2026-12-04)".
2. **"adds no rule of its own"** becomes "adds no rule of its own beyond the Captain's ruling at its end" (found in this call; see the answer to the orchestrator: drop it if the Captain's three edits are to stay literal, at the cost of a sentence that contradicts the ruling's own text).
3. **Tracker clause:** "the trackers included unless the move meets the five conditions of the Captain's ruling below".
4. **Third gate:** "a tracker overlap after a green re-gate that fails one of those five conditions means a third gate" (found in this call; same note as edit 2).
5. **Last sentence** replaced by the ruling: a bold label with the authority line "#1968 comment 7420778370, 2026-12-04", the ruling's opening sentence, the five conditions (a) to (e) in the Captain's words (verbatim; no word changed), "If any one condition fails, the move is merged, regenerated and gated again.", and "Everything else in the ruling of comment 7388360795 is unchanged, including the cases that always re-gate and the second-move rule, and both lanes apply it."

Sentences judged still true and left as they are: the receipt sentence ("The receipt binds the commit that is pushed ..."), the clean-move sentence, the source-overlap case, the running-gate sentence, the re-gate procedure ("After it, merge `origin/main` ...": it is the procedure when a condition fails or the move is of another kind), the second-move rule, and the withdrawal of the 2026-12-03 clause. X-2 pins the recorded ruling (S7-T11).

**Slice 2, the line.**
- **Reader.** `NtQuerySystemInformation`, class 22 (`SystemPoolTagInformation`), no elevation, in this process (so the reading starts no child process and leaks no token itself). Layout, 64-bit: a `ULONG` count at offset 0, entries of 40 bytes from offset 8; in an entry, the tag (4 ASCII bytes) at +0, paged allocations (`ULONG`) at +4, paged frees (`ULONG`) at +8. A first buffer of 256 KiB; on `STATUS_INFO_LENGTH_MISMATCH` (`0xC0000004`, compared after masking the signed `NTSTATUS` to 32 bits) the buffer grows to the larger of twice its size and the returned length plus 64 KiB, at most 4 calls and never past 64 MiB. Live objects are `(allocations - frees) mod 2**32`, because both counters wrap. `ctypes` is imported inside the Windows branch only, as `_WindowsJob.__init__` already does (`:369`); a 32-bit interpreter is refused (its layout differs).
- **Never fails a run.** `_host_token_line` catches `Exception` (log-and-degrade: the reason is printed on the line, which is the log), collapses the reason to one line with `_safe_exception_text` (`:2284`, capped at 500 characters), and lets `KeyboardInterrupt` through as the rest of the wrapper does. Off Windows (PR CI's Linux suite) the line reads `unavailable (OSError: not a Windows host)`.
- **Where.** After the admission checks (the second tree snapshot, `:3022-3027`) and before `if worktree_errors:` (`:3028`), so it prints once in every run that holds the gate lock, before the preflight commands (`:3044`) and before any `PREFLIGHT FAIL:` report. Both `_write_console` and the log handle receive it.
- **Summary safety.** `_gate_summary` takes the last line the summary pattern matches in the whole log (`:90-93`, `:1801-1803`, `:2242`, `:3343`); the pattern needs a duration at the line's end, and every form of the line ends in `.` after constant text, so it can never be taken for a pytest summary (S7-T4, S7-T5).
- **One figure, no second.** The line carries the count only. The total paged pool would need a second interface (a performance counter); the tag's own paged bytes would be a second figure without a threshold. The count is the figure the Q&A reports and #1968's comments use.

**The threshold, 3,000,000 (the one home of these figures).**
- Per leaked token: `Toke` held 12.8 GB of paged pool for 6,327,602 live objects at 10:14Z, about 2.0 KB each; with its companion tags, 16.4 GB paged and 0.9 GB non-paged, about 2.7 KB per leaked token (#1968 comment 7884839178).
- The lanes' worker rule: 12 workers need an idle commit charge of about 51% or less; the commit limit read 153.3 GB; the idle commit after the 12-06 boot was 28.6% to 42.7% (#1968 comment 7883645022, citing #2173 comment 7315893793 and #1968 comment 7876255126).
- From the worst post-boot idle reading (42.7%) to 51% is 8.3 points of 153.3 GB, about 12.7 GB, or about 4.6 million leaked tokens at 2.7 KB; from the best (28.6%), about 12.6 million.
- Rate: 18,350 an hour on average since the 12-06 boot (comment 7884839178); 24,129 an hour in the orchestrator's series of 2026-12-20 (stated in the drafting request; this call did not read the CSV). 3,000,000 is reached after about 163 hours (6.8 days) at the first rate and 124 hours (5.2 days) at the second.
- Gate time: 12-worker gates took 24 minutes on 12-06 and 12-07 and 37 by 12-13 (comment 7883645022), about seven days after the boot, which at the average rate is about 3.1 million tokens (an estimate; no reading of the count exists for that day).
- **Choice:** 3,000,000 is below the 4.6 million at which the worst post-boot baseline loses 12 workers, so the note appears before the worker count falls, and it is reached at about the host age by which 12-worker gates had grown by half. **Not established:** the true count on 12-13; whether process start latency scales with the count; any host but the Captain's (the constant is this host's; another host's commit limit would move it).

Heavier designs rejected (one line each):
- **A manifest or receipt field** (`host_tokens`): changes a shared contract read by the wave orchestrator, `nightly_status.py` and the validators kept outside the repository, for a figure no reader acts on.
- **A refusal or warning exit above the threshold:** changes verdicts; the Captain asked for a printed line.
- **The paged pool total from a performance counter:** a second interface for a second figure.
- **A configurable threshold:** a CLI flag or setting for one host's constant; considered, not in S7.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #1968.`; subjects carry no `AD-` or `BF-` token. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

1. **Contract.** Subject: `Build prompt for the host token line and the base-move record (#1968)`. Path: `prompts/ad-1391-s7-host-tokens-and-base-move-record.md`.
2. **Apply** M1, then M2 (section 9), each with its focused run.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Wrapper.** Subject: `The gate wrapper prints the host's live kernel token count once per run`. Paths: `scripts/run_test_gate.py`, `tests/test_run_test_gate.py`.
   - **Profile.** Subject: `The profile records the Captain's base-move ruling of 2026-12-04`. Paths: `.github/agents/orchestrator.agent.md`, `tests/test_ad1391_s5_standing_orders.py`.
   - **Trackers.** Subject: `Trackers: the host token line and the base-move record (#1968)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

## 5. Application: may and may not

- **May:** apply the seven blocks; run the focused commands of section 9, the mutation campaign of section 8, `gen_ad_ledger.py`, `git diff --check`.
- **May not:** edit any other text of `.github/agents/orchestrator.agent.md` (the **Selected gate status** line stays "not in effect"; the **Selected gate** and **Gate workers** bullets are untouched); add a manifest, receipt or phase field; import `ctypes` at module level; call the real `NtQuerySystemInformation` from a new test.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising line endings (main moved after `56a086f`: report which block; K-1 and K-2 re-anchor above whatever entry is first, as section 7 says);
  - a focused test red outside the new tests;
  - `tests/test_standing_orders_layout.py::test_no_sentence_is_duplicated_across_instruction_files` red (a sentence of P-1 found elsewhere);
  - a mutant marked killed below that survives.

## 6. Implementation

### P-1: `.github/agents/orchestrator.agent.md` (base `:177`, the whole bullet line)

SEARCH:
```markdown
- **Base move after a gate (Architect rulings of 2026-11-27, 2026-11-30 and 2026-12-03; the Captain can overrule them)**: This records how **Broad-gate currency** and the canonical wrapper's receipt rule below apply when main moves after a broad gate began, and adds no rule of its own. The receipt binds the commit that is pushed, and a merge commit made after the gate has no receipt of its own. A clean move, during the gate or after the push, that touches no file of the batch and nothing under `src/`, `tests/`, `scripts/`, the CI files or the dependency files leaves the gate standing: push the gated head unchanged and let GitHub's merge ref combine it with main, provided the merged tree differs from the gated tree by exactly the moved paths, the tests that read a moved file pass on the merged tree, `scripts/gen_ad_ledger.py --check` reports it current, and CI on the merge ref is green before the merge (2026-11-27, #1820 comment 7210904892; 2026-11-30; 2026-12-03). Any other move means gating the merged head again: a move under those paths, or into a file of the batch, the trackers included (2026-11-27; on 2026-11-30 a tracker conflict forced a new merge commit with no receipt of its own, #1968 comment 7287546265); and a move that touches a source or test file the batch also changes, where the Diff Reviewer also reads every hunk settled by hand (2026-12-03, #1968 comment 7388360795). A running gate does not reserve main: it finishes and is the batch's own evidence, and a red one is triaged on the unmerged head first. After it, merge `origin/main` into the branch, regenerate the ledger pair with `--check` passing, run the tracker-merge verifier and keep its output, re-freeze, run preflight, commit, gate once more with the same flags and push that head unchanged (2026-12-03). A second move while the merged head is prepared is merged in too and gated once; a tracker overlap after a green re-gate means a third gate, and its cost goes into the report (2026-11-30, 2026-12-03). The 2026-12-03 ruling's clause that let a clean, non-overlapping move of a source file keep the gate is withdrawn (Architect, 2026-12-03, recorded in section 21 of `prompts/ad-1391-s6-bf-mutation-corpus.md`), because it contradicted the 2026-11-27 boundary and **Broad-gate currency**. A narrowing that would keep a green gate after a move outside those paths that overlaps the batch only in `PROGRESS.md`, `DECISIONS.md` and the ledger pair, under five conditions, was put to the Captain on #1968 (comments 7287546265, 7351053762 and 7388360795); it is proposed and not in effect, and until he answers such a move is gated again.
```
REPLACE:
```markdown
- **Base move after a gate (Architect rulings of 2026-11-27, 2026-11-30 and 2026-12-03, which the Captain can overrule, and the Captain's ruling of 2026-12-04)**: This records how **Broad-gate currency** and the canonical wrapper's receipt rule below apply when main moves after a broad gate began, and adds no rule of its own beyond the Captain's ruling at its end. The receipt binds the commit that is pushed, and a merge commit made after the gate has no receipt of its own. A clean move, during the gate or after the push, that touches no file of the batch and nothing under `src/`, `tests/`, `scripts/`, the CI files or the dependency files leaves the gate standing: push the gated head unchanged and let GitHub's merge ref combine it with main, provided the merged tree differs from the gated tree by exactly the moved paths, the tests that read a moved file pass on the merged tree, `scripts/gen_ad_ledger.py --check` reports it current, and CI on the merge ref is green before the merge (2026-11-27, #1820 comment 7210904892; 2026-11-30; 2026-12-03). Any other move means gating the merged head again: a move under those paths, or into a file of the batch, the trackers included unless the move meets the five conditions of the Captain's ruling below (2026-11-27; on 2026-11-30 a tracker conflict forced a new merge commit with no receipt of its own, #1968 comment 7287546265); and a move that touches a source or test file the batch also changes, where the Diff Reviewer also reads every hunk settled by hand (2026-12-03, #1968 comment 7388360795). A running gate does not reserve main: it finishes and is the batch's own evidence, and a red one is triaged on the unmerged head first. After it, merge `origin/main` into the branch, regenerate the ledger pair with `--check` passing, run the tracker-merge verifier and keep its output, re-freeze, run preflight, commit, gate once more with the same flags and push that head unchanged (2026-12-03). A second move while the merged head is prepared is merged in too and gated once; a tracker overlap after a green re-gate that fails one of those five conditions means a third gate, and its cost goes into the report (2026-11-30, 2026-12-03). The 2026-12-03 ruling's clause that let a clean, non-overlapping move of a source file keep the gate is withdrawn (Architect, 2026-12-03, recorded in section 21 of `prompts/ad-1391-s6-bf-mutation-corpus.md`), because it contradicted the 2026-11-27 boundary and **Broad-gate currency**. **The Captain's ruling (#1968 comment 7420778370, 2026-12-04).** When a lane has a green gate and main moves before it pushes, the gate stands without a rerun if the move meets all five of the Architect's conditions: **(a)** It touches no path under `src/`, `tests/`, `scripts/`, `config/` or `.github/`, and none of `pyproject.toml`, `uv.lock`, a conftest file, `ui/package*.json` or the ui build configs. **(b)** It overlaps the branch only in `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Those are merged with the lossless-merge script, and the pair is regenerated with `--check` passing. **(c)** It is covered by the moving lane's own canonical receipt. **(d)** It passes a focused check on the merge commit: the ledger, layout and docs tests, plus the batch's tests. **(e)** CI's full suite is green on the merge ref before merge. If any one condition fails, the move is merged, regenerated and gated again. Everything else in the ruling of comment 7388360795 is unchanged, including the cases that always re-gate and the second-move rule, and both lanes apply it.
```

### W-1: `scripts/run_test_gate.py` (base `:1063-1069`, after `_write_console`)

SEARCH:
```python
def _write_console(text: str) -> None:
    encoding = sys.stdout.encoding or "utf-8"
    safe_text = text.encode(encoding, errors="replace").decode(encoding)
    sys.stdout.write(safe_text)
    sys.stdout.flush()

def _exception_text(exc: BaseException) -> str:
```
REPLACE:
```python
def _write_console(text: str) -> None:
    encoding = sys.stdout.encoding or "utf-8"
    safe_text = text.encode(encoding, errors="replace").decode(encoding)
    sys.stdout.write(safe_text)
    sys.stdout.flush()


# AD-1391 S7 (#1968): the host's live kernel token count (pool tag Toke), printed once per run after the admission
# checks. On the Captain's host each process that creates a child leaves one token object in the kernel, and only a
# restart frees them (#1968 comment 7884839178). The reading is advisory: it changes no exit code, phase, manifest,
# receipt or log schema, and it runs in this process, so it starts no child process of its own.
HOST_TOKEN_TAG = b"Toke"
HOST_TOKEN_RESTART_DUE = 3_000_000  # evidence: section 3 of prompts/ad-1391-s7-host-tokens-and-base-move-record.md
_POOL_TAG_INFORMATION_CLASS = 22  # SystemPoolTagInformation
_POOL_TAG_FIRST_ENTRY = 8  # a ULONG entry count, then the entries, 8-byte aligned (64-bit layout)
_POOL_TAG_ENTRY_BYTES = 40  # tag, paged allocations, paged frees, paged bytes, then the three non-paged fields
_STATUS_INFO_LENGTH_MISMATCH = 0xC0000004
_POOL_TAG_BUFFER_START = 1 << 18
_POOL_TAG_BUFFER_LIMIT = 1 << 26
_POOL_TAG_ATTEMPTS = 4


def _pool_tag_live_count(raw: bytes, tag: bytes = HOST_TOKEN_TAG) -> int:
    """Live objects of ``tag`` in a ``SystemPoolTagInformation`` buffer (64-bit layout).

    Paged allocations minus paged frees, modulo 2**32: both counters are ULONGs that wrap
    on a busy host within weeks, while the live count stays far below 2**32. Raises
    ``ValueError`` when the buffer is shorter than its own entry count says or holds no
    entry for ``tag``.
    """
    if len(raw) < _POOL_TAG_FIRST_ENTRY:
        raise ValueError(f"pool tag buffer of {len(raw)} bytes holds no entry count")
    count = int.from_bytes(raw[0:4], "little")
    end = _POOL_TAG_FIRST_ENTRY + count * _POOL_TAG_ENTRY_BYTES
    if len(raw) < end:
        raise ValueError(f"pool tag buffer of {len(raw)} bytes is shorter than its {count} entries")
    for offset in range(_POOL_TAG_FIRST_ENTRY, end, _POOL_TAG_ENTRY_BYTES):
        if raw[offset : offset + 4] == tag:
            allocations = int.from_bytes(raw[offset + 4 : offset + 8], "little")
            frees = int.from_bytes(raw[offset + 8 : offset + 12], "little")
            return (allocations - frees) % (1 << 32)
    raise ValueError(f"no {tag.decode('ascii', errors='replace')} tag in the pool tag table")


def _read_host_token_count() -> int:
    """The host's live ``Toke`` objects, read with ``NtQuerySystemInformation`` (no elevation needed).

    Windows only: elsewhere it raises ``OSError`` before ``ctypes`` is imported. A call
    with too small a buffer returns STATUS_INFO_LENGTH_MISMATCH and the length it needs;
    the buffer grows and the call is repeated, at most ``_POOL_TAG_ATTEMPTS`` calls and
    never past ``_POOL_TAG_BUFFER_LIMIT`` bytes.
    """
    if os.name != "nt":
        raise OSError("not a Windows host")
    import ctypes

    if ctypes.sizeof(ctypes.c_void_p) != 8:
        raise OSError("the pool tag layout read here is the 64-bit one")
    query = ctypes.WinDLL("ntdll").NtQuerySystemInformation
    query.restype = ctypes.c_long
    size = _POOL_TAG_BUFFER_START
    for _attempt in range(_POOL_TAG_ATTEMPTS):
        buffer = ctypes.create_string_buffer(size)
        returned = ctypes.c_ulong(0)
        status = (
            query(_POOL_TAG_INFORMATION_CLASS, buffer, ctypes.c_ulong(size), ctypes.byref(returned))
            & 0xFFFFFFFF
        )
        if status == _STATUS_INFO_LENGTH_MISMATCH:
            size = max(size * 2, returned.value + 65536)
            if size > _POOL_TAG_BUFFER_LIMIT:
                raise OSError(f"the pool tag table needs more than {_POOL_TAG_BUFFER_LIMIT} bytes")
            continue
        if status != 0:
            raise OSError(f"NtQuerySystemInformation returned status 0x{status:08X}")
        raw = buffer.raw
        if 0 < returned.value < size:
            raw = raw[: returned.value]
        return _pool_tag_live_count(raw)
    raise OSError(f"the pool tag table kept growing past {_POOL_TAG_ATTEMPTS} attempts")


def _host_token_line() -> str:
    """One console and log line with the host's live token count; it raises no ``Exception``.

    A count above ``HOST_TOKEN_RESTART_DUE`` adds that a host restart is due. Any failure
    reads ``unavailable`` with its reason on the same line, and the run goes on. A
    ``KeyboardInterrupt`` propagates, as everywhere in the wrapper.
    """
    try:
        count = _read_host_token_count()
    except Exception as exc:  # log-and-degrade: an advisory reading never stops a gate
        reason = " ".join(_safe_exception_text(exc).split())
        return f"HOST TOKENS: unavailable ({reason}).\n"
    if count > HOST_TOKEN_RESTART_DUE:
        return (
            f"HOST TOKENS: {count:,} live kernel token objects (pool tag Toke), above "
            f"{HOST_TOKEN_RESTART_DUE:,}: a host restart is due (#1968).\n"
        )
    return (
        f"HOST TOKENS: {count:,} live kernel token objects (pool tag Toke); a host restart "
        f"is due above {HOST_TOKEN_RESTART_DUE:,}.\n"
    )


def _exception_text(exc: BaseException) -> str:
```

### W-2: `scripts/run_test_gate.py` (base `:3022-3028`, in `main`)

SEARCH:
```python
            checked_snapshot = _snapshot_tree(repo_root)
            if checked_snapshot != first_snapshot:
                tree_changed = True
                worktree_errors.append(
                    "HEAD, index, or worktree changed during gate admission checks."
                )
            if worktree_errors:
```
REPLACE:
```python
            checked_snapshot = _snapshot_tree(repo_root)
            if checked_snapshot != first_snapshot:
                tree_changed = True
                worktree_errors.append(
                    "HEAD, index, or worktree changed during gate admission checks."
                )
            # AD-1391 S7 (#1968): once per run, after the admission checks and before the preflight commands. It
            # reads the host only and changes no admission result.
            host_token_line = _host_token_line()
            _write_console(host_token_line)
            log.write(host_token_line)
            if worktree_errors:
```

## 7. Tests

### X-1: `tests/test_run_test_gate.py` (base `:3882-3884`, appended after the last test)

SEARCH:
```python
    assert gate._duration_budget_line({**budget, "slow_tests": {}}) == (
        "DURATION BUDGET (report-only): unavailable; see duration_budget in the manifest\n"
    )
```
REPLACE:
```python
    assert gate._duration_budget_line({**budget, "slow_tests": {}}) == (
        "DURATION BUDGET (report-only): unavailable; see duration_budget in the manifest\n"
    )


# --- AD-1391 S7 (#1968): the host's live kernel token count, printed once per run ---------------------------------


def _pool_tag_entry(tag: bytes, allocations: int, frees: int) -> bytes:
    """One 40-byte pool tag entry, 64-bit layout; the non-paged fields hold other values on purpose."""
    return (
        tag
        + allocations.to_bytes(4, "little")
        + frees.to_bytes(4, "little")
        + bytes(4)
        + (123456).to_bytes(8, "little")
        + (70).to_bytes(4, "little")
        + (1).to_bytes(4, "little")
        + (999).to_bytes(8, "little")
    )


def _pool_tag_table(*entries: bytes) -> bytes:
    """A SystemPoolTagInformation buffer: a ULONG count, four bytes of padding, then the entries."""
    return len(entries).to_bytes(4, "little") + bytes(4) + b"".join(entries)


def test_host_token_count_reads_the_tag_entry_at_its_stride(gate: ModuleType) -> None:
    decoy = _pool_tag_entry(b"Abcd", int.from_bytes(b"Toke", "little"), 0)
    raw = _pool_tag_table(decoy, _pool_tag_entry(b"SeAt", 50, 10), _pool_tag_entry(b"Toke", 10, 4))
    assert len(raw) == 8 + 3 * 40, "premise: the 64-bit layout"
    assert raw.find(b"Toke") == 12, "premise: the decoy's allocation field spells the tag off the stride"

    assert gate._pool_tag_live_count(raw) == 6


def test_host_token_count_is_taken_modulo_two_to_the_32(gate: ModuleType) -> None:
    wrapped = _pool_tag_table(_pool_tag_entry(b"Toke", 5, 2**32 - 3))
    assert gate._pool_tag_live_count(wrapped) == 8, "allocations wrapped past 2**32 before frees did"
    assert gate._pool_tag_live_count(_pool_tag_table(_pool_tag_entry(b"Toke", 10, 4))) == 6


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"", "holds no entry count"),
        (b"\x01\x00\x00\x00", "holds no entry count"),
        ((2).to_bytes(4, "little") + bytes(4) + _pool_tag_entry(b"Toke", 10, 4), "shorter than its 2 entries"),
        (_pool_tag_table(_pool_tag_entry(b"SeAt", 1, 0)), "no Toke tag"),
    ],
    ids=["empty", "count-only", "fewer-entries-than-counted", "no-toke-tag"],
)
def test_host_token_count_refuses_a_short_or_tagless_buffer(gate: ModuleType, raw: bytes, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        gate._pool_tag_live_count(raw)


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, "HOST TOKENS: 0 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.\n"),
        (
            3_000_000,
            "HOST TOKENS: 3,000,000 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.\n",
        ),
        (
            3_000_001,
            "HOST TOKENS: 3,000,001 live kernel token objects (pool tag Toke), above 3,000,000: "
            "a host restart is due (#1968).\n",
        ),
    ],
    ids=["none", "at-the-threshold", "above-the-threshold"],
)
def test_host_token_line_states_the_count_and_when_a_restart_is_due(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, count: int, expected: str
) -> None:
    assert gate.HOST_TOKEN_RESTART_DUE == 3_000_000
    monkeypatch.setattr(gate, "_read_host_token_count", lambda: count)

    line = gate._host_token_line()

    assert line == expected
    assert line.isascii() and line.count("\n") == 1
    assert gate._SUMMARY_RE.search(line) is None, "the line can never be taken for a pytest summary"


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (OSError("not a Windows host"), "OSError: not a Windows host"),
        (ValueError("no Toke tag in the pool tag table"), "ValueError: no Toke tag in the pool tag table"),
        (RuntimeError("two\nlines: 3 errors in 5s"), "RuntimeError: two lines: 3 errors in 5s"),
        (_Unprintable(), "_Unprintable: <unprintable>"),
    ],
    ids=["off-windows", "no-tag", "multi-line", "unprintable"],
)
def test_host_token_line_reads_unavailable_with_a_one_line_reason(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, failure: Exception, reason: str
) -> None:
    def fail() -> int:
        raise failure

    monkeypatch.setattr(gate, "_read_host_token_count", fail)

    line = gate._host_token_line()

    assert line == f"HOST TOKENS: unavailable ({reason}).\n"
    assert line.count("\n") == 1 and gate._SUMMARY_RE.search(line) is None


def test_host_token_line_lets_a_keyboard_interrupt_through(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupt() -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(gate, "_read_host_token_count", interrupt)
    with pytest.raises(KeyboardInterrupt):
        gate._host_token_line()


def test_host_token_reader_off_windows_raises_before_importing_ctypes(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "os", SimpleNamespace(name="posix"))
    monkeypatch.setitem(sys.modules, "ctypes", None)  # an import of ctypes would raise ImportError, not OSError
    with pytest.raises(OSError, match="not a Windows host"):
        gate._read_host_token_count()


_NT_MISMATCH = 0xC0000004 - 2**32  # STATUS_INFO_LENGTH_MISMATCH as the signed value ctypes returns
_NT_ACCESS_VIOLATION = 0xC0000005 - 2**32


class _FakePoolTagBuffer:
    def __init__(self, size: int) -> None:
        self.size = size
        self.content = b""

    @property
    def raw(self) -> bytes:
        return self.content + bytes(self.size - len(self.content))


class _FakeULong:
    def __init__(self, value: int = 0) -> None:
        self.value = value


class _FakeQuery:
    """NtQuerySystemInformation: each call takes the next reply, and the last reply repeats."""

    def __init__(self, replies: list[tuple[int, int, bytes]]) -> None:
        self.replies = list(replies)
        self.sizes: list[int] = []
        self.classes: list[int] = []
        self.restype: object = None

    def __call__(
        self, info_class: int, buffer: _FakePoolTagBuffer, length: _FakeULong, returned: _FakeULong
    ) -> int:
        self.classes.append(info_class)
        self.sizes.append(length.value)
        status, needed, content = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        returned.value = needed
        buffer.content = content
        return status


def _fake_ctypes(query: _FakeQuery, *, pointer_bytes: int) -> SimpleNamespace:
    return SimpleNamespace(
        c_void_p=object(),
        c_long=object(),
        c_ulong=_FakeULong,
        sizeof=lambda _kind: pointer_bytes,
        create_string_buffer=_FakePoolTagBuffer,
        byref=lambda value: value,
        WinDLL=lambda _name: SimpleNamespace(NtQuerySystemInformation=query),
    )


@pytest.mark.parametrize("case", ["grows-then-reads", "status-failure", "keeps-growing", "over-the-limit", "32-bit"])
def test_host_token_reader_grows_its_buffer_and_refuses_what_it_cannot_read(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    start, limit = gate._POOL_TAG_BUFFER_START, gate._POOL_TAG_BUFFER_LIMIT
    table = _pool_tag_table(_pool_tag_entry(b"Toke", 10, 4))
    needed = 2 * start + 75_000
    replies = {
        "grows-then-reads": [(_NT_MISMATCH, needed, b""), (0, len(table), table)],
        "status-failure": [(_NT_ACCESS_VIOLATION, 0, b"")],
        "keeps-growing": [(_NT_MISMATCH, 0, b"")],
        "over-the-limit": [(_NT_MISMATCH, limit, b"")],
        "32-bit": [(0, len(table), table)],
    }[case]
    query = _FakeQuery(replies)
    monkeypatch.setattr(gate, "os", SimpleNamespace(name="nt"))
    monkeypatch.setitem(sys.modules, "ctypes", _fake_ctypes(query, pointer_bytes=4 if case == "32-bit" else 8))

    if case == "grows-then-reads":
        assert gate._read_host_token_count() == 6
        assert query.sizes == [start, needed + 65536], "the second buffer holds what the first call asked for"
        assert query.classes == [22, 22]
        return
    message, sizes = {
        "status-failure": ("status 0xC0000005", [start]),
        "keeps-growing": ("kept growing", [start * 2**k for k in range(gate._POOL_TAG_ATTEMPTS)]),
        "over-the-limit": ("needs more than", [start]),
        "32-bit": ("64-bit", []),
    }[case]
    with pytest.raises(OSError, match=message):
        gate._read_host_token_count()
    assert query.sizes == sizes


@pytest.mark.parametrize("mode", ["preflight-only", "full"])
def test_main_prints_the_host_token_line_once_and_changes_no_outcome(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    _stub_gate(gate, monkeypatch)

    def unavailable() -> int:
        raise OSError("not a Windows host")

    results: dict[str, tuple[int, set[str], str, str]] = {}
    for name in ("count", "unavailable", "none"):
        if name == "count":
            monkeypatch.setattr(gate, "_read_host_token_count", lambda: 4_000_000)
        elif name == "unavailable":
            monkeypatch.setattr(gate, "_read_host_token_count", unavailable)
        else:
            monkeypatch.setattr(gate, "_host_token_line", lambda: "")
        (tmp_path / name).mkdir()
        repo = _make_gate_repo(tmp_path / name)
        arguments = ["--repo-root", str(repo), "--label", f"s7-{name}"]
        receipt_path: Path | None = None
        if mode == "preflight-only":
            arguments.append("--preflight-only")
        else:
            receipt_path = repo / "logs" / "gates" / f"s7-{name}.receipt.json"
            arguments += ["--workers", "16", "--receipt", str(receipt_path)]

        exit_code = gate.main(arguments)
        console = capsys.readouterr().out
        manifest = _only_manifest(repo)
        log_text = (repo / str(manifest["log_path"])).read_text(encoding="utf-8")
        if receipt_path is not None:
            assert set(json.loads(receipt_path.read_text(encoding="utf-8"))) == _RECEIPT_KEYS, name
        results[name] = (exit_code, set(manifest), console, log_text)

    assert {name: result[0] for name, result in results.items()} == {"count": 0, "unavailable": 0, "none": 0}
    assert results["count"][1] == results["unavailable"][1] == results["none"][1], "the line adds no manifest key"
    expected = {
        "count": "HOST TOKENS: 4,000,000 live kernel token objects (pool tag Toke), above 3,000,000: "
        "a host restart is due (#1968).\n",
        "unavailable": "HOST TOKENS: unavailable (OSError: not a Windows host).\n",
    }
    for name, line in expected.items():
        _code, _keys, console, log_text = results[name]
        assert console.count("HOST TOKENS:") == 1 and line in console, name
        assert log_text.count("HOST TOKENS:") == 1 and line in log_text, name
        assert log_text.index("HOST TOKENS:") < log_text.index("$ "), f"{name}: printed before the preflight commands"
    assert "HOST TOKENS:" not in results["none"][2] + results["none"][3], "premise: the comparison run prints none"


def test_main_prints_the_host_token_line_when_admission_refuses_the_run(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _stub_gate(gate, monkeypatch)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: ["pid=1 name=python.exe command=pytest"])
    monkeypatch.setattr(gate, "_read_host_token_count", lambda: 12)
    repo = _make_gate_repo(tmp_path)

    exit_code = gate.main(["--repo-root", str(repo), "--preflight-only", "--label", "s7-refused"])
    console = capsys.readouterr().out

    assert exit_code == 2
    line = "HOST TOKENS: 12 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.\n"
    assert console.count("HOST TOKENS:") == 1 and line in console
    assert console.index("HOST TOKENS:") < console.index("PREFLIGHT FAIL:"), "after the checks, before their report"
```

### X-2: `tests/test_ad1391_s5_standing_orders.py` (base `:281-284`, appended after the last test)

SEARCH:
```python
            if name not in text or profile.count(TITLES[name]) != 1:
                missing.append(f"{path.relative_to(REPO_ROOT).as_posix()}: {name}")
    assert missing == []
```
REPLACE:
```python
            if name not in text or profile.count(TITLES[name]) != 1:
                missing.append(f"{path.relative_to(REPO_ROOT).as_posix()}: {name}")
    assert missing == []


# AD-1391 S7 (#1968): the Captain's base-move ruling of 2026-12-04, as the profile's bullet records it.
BASE_MOVE_MARKER = "- **Base move after a gate ("
BASE_MOVE_RULING: tuple[tuple[str, str], ...] = (
    ("authority", "#1968 comment 7420778370, 2026-12-04"),
    (
        "a",
        "**(a)** It touches no path under `src/`, `tests/`, `scripts/`, `config/` or `.github/`, and none of "
        "`pyproject.toml`, `uv.lock`, a conftest file, `ui/package*.json` or the ui build configs.",
    ),
    (
        "b",
        "**(b)** It overlaps the branch only in `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Those are merged "
        "with the lossless-merge script, and the pair is regenerated with `--check` passing.",
    ),
    ("c", "**(c)** It is covered by the moving lane's own canonical receipt."),
    ("d", "**(d)** It passes a focused check on the merge commit: the ledger, layout and docs tests, plus the batch's tests."),
    ("e", "**(e)** CI's full suite is green on the merge ref before merge."),
    ("any-fails", "If any one condition fails, the move is merged, regenerated and gated again."),
    (
        "rest-unchanged",
        "Everything else in the ruling of comment 7388360795 is unchanged, including the cases that always re-gate "
        "and the second-move rule, and both lanes apply it.",
    ),
)


def test_the_base_move_bullet_records_the_captains_ruling() -> None:
    """The ruling said it is recorded in this bullet; dropping a condition or the authority fails here."""
    bullets = [line for line in _section(_live()).split("\n") if line.startswith(BASE_MOVE_MARKER)]
    assert len(bullets) == 1, "premise: one Base move after a gate bullet, inside Gate, Batch and Push"
    bullet = bullets[0]
    heading = bullet.split(")**:", 1)[0]
    assert "the Captain's ruling of 2026-12-04" in heading
    assert [label for label, rule in BASE_MOVE_RULING if bullet.count(rule) != 1] == []
    assert "proposed and not in effect" not in bullet
```

| Label | Test | Covers |
|---|---|---|
| S7-T1 | `test_host_token_count_reads_the_tag_entry_at_its_stride` | offset 8, stride 40, paged fields only, a decoy off the stride |
| S7-T2 | `test_host_token_count_is_taken_modulo_two_to_the_32` | a wrapped allocation counter; the plain case |
| S7-T3 | `test_host_token_count_refuses_a_short_or_tagless_buffer` (4 cases) | empty, count only, fewer entries than counted, no tag |
| S7-T4 | `test_host_token_line_states_the_count_and_when_a_restart_is_due` (3 cases) | below, at and above the threshold; ASCII; one line; summary-safe |
| S7-T5 | `test_host_token_line_reads_unavailable_with_a_one_line_reason` (4 cases) | `OSError`, `ValueError`, a multi-line reason, an unprintable exception |
| S7-T6 | `test_host_token_line_lets_a_keyboard_interrupt_through` | Ctrl+C is not swallowed |
| S7-T7 | `test_host_token_reader_off_windows_raises_before_importing_ctypes` | the lazy import |
| S7-T8 | `test_host_token_reader_grows_its_buffer_and_refuses_what_it_cannot_read` (5 cases) | growth, signed status, failed status, the attempt limit, the size limit, 32-bit; a fake `ctypes`, no real call |
| S7-T9 | `test_main_prints_the_host_token_line_once_and_changes_no_outcome` (2 cases) | once in console and log, before the preflight commands; same exit code and manifest keys as a run without the line; receipt keys unchanged |
| S7-T10 | `test_main_prints_the_host_token_line_when_admission_refuses_the_run` | printed after the checks and before their report; exit 2 unchanged |
| S7-T11 | `test_the_base_move_bullet_records_the_captains_ruling` | heading, authority, (a) to (e), the fail rule, the rest-unchanged sentence; the old text is gone |

No new test calls the real `NtQuerySystemInformation`. The existing tests that run `main` on Windows now make the real read: read-only, no elevation, in-process, and no existing assertion reads the console line by line (section 17, A4). Stubbing it in every file that calls `main` was rejected as churn across shared test files for no assertion. The live check of the real reader is the batch's own gate (section 15).

### Trackers

### K-1: `PROGRESS.md` (base `:1-3`; if main moved, insert above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

**AD-1428 S3b (2026-12-20), #2076 -- at each measured group chat fan-out, the deliberation shadow also stores a reading of AD-1427's settlement log: retractions, those without a counted source, and enforce refusals.**
```
REPLACE:
```markdown
# ProbOS Progress

**AD-1391 S7 (YYYY-MM-DD), #1968 -- the gate wrapper prints the host's live kernel token count (pool tag `Toke`) once per run, and the profile records the Captain's base-move ruling of 2026-12-04.**
- **Cause.** A Windows kernel token leak on the Captain's host (#1968 comment 7884839178) grows the paged pool until a restart, and the lanes' worker rule then lowers the gate's worker count. The profile's **Base move after a gate** bullet still called the Captain's ruling of 2026-12-04 (#1968 comment 7420778370) a proposal.
- **Change.** `scripts/run_test_gate.py` reads the count in-process with `NtQuerySystemInformation` (no elevation; `ctypes` imported only on Windows) and prints one `HOST TOKENS:` line to the console and the gate log after the admission checks, with a restart note above `HOST_TOKEN_RESTART_DUE`; off Windows, or on any failure, the line reads `unavailable` with its reason. No exit code, phase, manifest key, receipt key or log schema changes. The bullet names the ruling in its heading, excepts a tracker-only overlap that meets the five conditions, and states the conditions (a) to (e) with their authority. Contract `prompts/ad-1391-s7-host-tokens-and-base-move-record.md`.
- **The Captain sees.** Every gate and preflight prints the count, so the effect of the Windows update and any return of the leak show in each gate log.

**AD-1428 S3b (2026-12-20), #2076 -- at each measured group chat fan-out, the deliberation shadow also stores a reading of AD-1427's settlement log: retractions, those without a counted source, and enforce refusals.**
```

### K-2: `DECISIONS.md` (base `:13`; if main moved, insert above whatever `### AD-` heading is first)

SEARCH:
```markdown
### AD-1428 S3b -- the retraction reading reuses AD-1427's settlement log and S1's store, flag and hook (2026-12-20, #2076)
```
REPLACE:
```markdown
### AD-1391 S7 -- the gate's host token line is advisory and read-only; the base-move bullet records the Captain's ruling (YYYY-MM-DD, #1968)
- **The rule.** The wrapper reads the host's live `Toke` count once per run, after the admission checks, and prints it; it never changes an outcome and writes no manifest or receipt field. The count is paged allocations minus paged frees modulo 2**32, because both kernel counters wrap. A count above `HOST_TOKEN_RESTART_DUE` adds that a host restart is due.
- **Why.** The leak shows only as slower gates and a lower worker count; one line in every gate log shows whether the Windows update stopped it and catches a return (the Captain's direction of 2026-12-20). The threshold's evidence is section 3 of the contract.
- **Limits.** Windows on a 64-bit interpreter only; one advisory reading, not a verdict; the paged pool total is not read. The profile edit records a decision the Captain already took and adds no rule beyond it.

### AD-1428 S3b -- the retraction reading reuses AD-1427's settlement log and S1's store, flag and hook (2026-12-20, #2076)
```

The Builder replaces `YYYY-MM-DD` in K-1 and K-2 with the commit date.

## 8. Checks and mutation table

Checks (after M1 and M2): `git diff --check`; `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` after K-1, K-2 and the regeneration. `check_architecture_principles.py` scans `src/` only, so it has nothing to say here.

Mutants (all **not executed**; the orchestrator runs them after the restart as the one campaign of record). 25 rows, 24 run locally; M7-12 is killed only where the module loads on Linux (PR CI) and survives on Windows, so it is not run locally.

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M7-1 | W-1 | the tag found with `raw.find(tag)` instead of the stride | T1 |
| M7-2 | W-1 | `_POOL_TAG_FIRST_ENTRY = 4` | T1, T2 |
| M7-3 | W-1 | `% (1 << 32)` removed | T2 |
| M7-4 | W-1 | frees read at +12 | T1, T2 |
| M7-5 | W-1 | the short-buffer check removed | T3 (`fewer-entries-than-counted` returns 6) |
| M7-6 | W-1 | `count > HOST_TOKEN_RESTART_DUE` read as `>=` | T4 `at-the-threshold` |
| M7-7 | W-1 | one text for every count (the restart branch removed) | T4 `above-the-threshold` |
| M7-8 | W-1 | `except Exception` narrowed to `except OSError` | T5 `no-tag`, `multi-line`, `unprintable` |
| M7-9 | W-1 | the reason not collapsed to one line | T5 `multi-line` |
| M7-10 | W-1 | `except BaseException` | T6 |
| M7-11 | W-1 | the `os.name` check removed | T7 (ImportError, not OSError) |
| M7-12 | W-1 | `ctypes.WinDLL("ntdll")` moved to module level | PR CI on Linux (the module does not load); not run locally |
| M7-13 | W-1 | a length mismatch treated as a failure (no retry) | T8 `grows-then-reads` |
| M7-14 | W-1 | the buffer doubled only (returned length ignored) | T8 `grows-then-reads` (sizes) |
| M7-15 | W-1 | the `& 0xFFFFFFFF` mask removed | T8 `grows-then-reads`, `status-failure` |
| M7-16 | W-1 | the attempt bound removed (`while True`) | T8 `keeps-growing` (the size limit's message instead) |
| M7-17 | W-1 | the size limit removed | T8 `over-the-limit` (the attempt limit's message instead) |
| M7-18 | W-1 | the 64-bit check removed | T8 `32-bit` |
| M7-19 | W-2 | the four lines removed | T9, T10 |
| M7-20 | W-2 | `log.write(host_token_line)` removed | T9 |
| M7-21 | W-2 | the lines moved into the admitted branch (after `source_snapshot_before = checked_snapshot`) | T10 |
| M7-22 | W-2 | the lines moved after the preflight loop | T9 (order), T10 |
| M7-P1 | P-1 | condition (e) dropped | T11 |
| M7-P2 | P-1 | the old last sentence kept | T11 |
| M7-P3 | P-1 | the heading without the Captain's ruling | T11 |

## 9. Phases (the orchestrator; checkpoint after each)

- **M1, the line** (W-1, W-2, X-1). Focused, at `-n 0`: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_run_test_gate.py tests/test_ad1391_selected_gate.py tests/test_ad1391_serial_pass.py tests/test_bf1006_gate_worker_exit_log.py tests/test_ad1391_s5_standing_orders.py -q -n 0` (the wrapper's own tests and the main callers; S5 reads `run_test_gate.py`'s phrase count, `tests/test_ad1391_s5_standing_orders.py:75`).
- **M2, the profile** (P-1, X-2). Focused, at `-n 0`: `tests/test_ad1391_s5_standing_orders.py`, `tests/test_standing_orders_layout.py`, `tests/test_ad1373_issue_claim.py`, `tests/test_run_test_gate.py::test_the_default_worker_count_is_the_measured_twelve`.
- **Trackers** (K-1, K-2), then `gen_ad_ledger.py` and `--check`; focused: `tests/test_ad1184_ad_ledger.py`.

Block count: 7 SEARCH and REPLACE blocks (P-1, W-1, W-2, X-1, X-2, K-1, K-2) under 7 headings; no new file.

## 10. Gate (main session only, after the host restart)

`d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s7 --receipt logs/gates/ad-1391-s7.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the staged candidate. Its log's `HOST TOKENS:` line is the first live reading of the real reader (section 15).

## 11. Review (one round, `git diff --cached`)

Brief: "Two slices of #1968. (1) The gate wrapper reads the host's live kernel token count (pool tag Toke) with NtQuerySystemInformation class 22 and prints one line to the console and the gate log once per run. Verify: the line is printed after the admission checks and before the preflight commands, once, in a full run, a preflight-only run and a refused run; no exit code, phase, manifest key, receipt key or log schema changes; nothing the wrapper or another script parses can take the line for a pytest summary; ctypes is imported only on the Windows branch and nothing at module level needs Windows; the parser reads offset 8, stride 40, paged allocations at +4 and paged frees at +8, modulo 2**32; any Exception becomes an unavailable line and KeyboardInterrupt propagates; the buffer growth is bounded in calls and bytes. (2) One bullet of the orchestrator profile records the Captain's ruling of 2026-12-04 (#1968 comment 7420778370). Verify: conditions (a) to (e) match the comment word for word; no other bullet or line of the profile changed (the Selected gate status line still reads not in effect); every sentence of the bullet agrees with the ruling." Consumers: the orchestrator reading a gate log (the line must say what it is and change nothing else), the receipt validators and `scripts/wave-orchestrator.ps1` (receipt and manifest unchanged), and the lanes applying the bullet.

## 12. PR body paragraph

> **AD-1391 S7 (#1968): the host token line and the base-move record.** The gate wrapper now prints one advisory line per run, after its admission checks and before the preflight commands, with the host's live kernel token count (pool tag `Toke`), read in-process with `NtQuerySystemInformation` and no elevation; above `HOST_TOKEN_RESTART_DUE` it adds that a host restart is due, and off Windows or on any failure it reads `unavailable` with its reason. It changes no exit code, phase, manifest, receipt or log schema. It shows whether the Windows update stopped the token leak of #1968 comment 7884839178, and catches a return. The profile's **Base move after a gate** bullet now records the Captain's ruling of 2026-12-04 (#1968 comment 7420778370): a green gate stands when main's move meets the five conditions (a) to (e); the **Selected gate status** line is unchanged. Refs #1968.

## 13. What this does not change

- `.github/agents/orchestrator.agent.md` outside the bullet: the **Selected gate status** line ("not in effect", the D0 park), the **Selected gate**, **Gate workers** and **Run broad gates through the canonical wrapper** bullets.
- The wrapper's manifest, receipt, phases, exit codes, admission rules, worker default and log names; `scripts/wave-orchestrator.ps1`, `scripts/nightly_gate.py`, `scripts/nightly_status.py`; CI.
- Documentation: the wrapper's module docstring (`run_test_gate.py:2`) stays one line and the comment above the constants is the line's one home; `docs/development/nightly-gate.md` describes the nightly, whose wrapper runs print the line without any rule changing; the **Gate workers** text names no idle-commit rule (that rule lives on #2173), so it needs no pointer. Nothing in `docs/development/` must change.
- **Shared files:** `scripts/run_test_gate.py` is the canonical gate (its receipt and manifest are a shared contract with the validators kept outside the repository, the wave orchestrator and `nightly_status.py`): no field is added (section 17, A1). `.github/agents/orchestrator.agent.md` is read by every lane and by four test files (section 17, A3). `PROGRESS.md`, `DECISIONS.md` and the ledger pair: top insertions; regenerate the pair after any merge, never hand-merge.

## 14. Tracking

PROGRESS.md and DECISIONS.md (K-1, K-2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (no BF).

## 15. Acceptance criteria

- [ ] S7-T1 to S7-T11 (24 collected) pass at `-n 0`; the section 9 neighbours pass; M7-1 to M7-22 and M7-P1 to M7-P3 are killed, except M7-12 (Linux only, section 8).
- [ ] The batch's own gate log, on the Captain's host after the restart, holds exactly one `HOST TOKENS:` line with a count (not `unavailable`); the orchestrator records that count beside its own measurement of the restart. A line reading `unavailable` there is a hard stop to the Architect (the reader failed on the host it was written for).
- [ ] The receipt's keys and the manifest's keys are those of a run without S7 (S7-T9).
- [ ] The profile differs from base in the bullet line only; the **Selected gate status** line reads "not in effect".
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of `gen_ad_ledger.py`'s status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** One responsibility per function (parse, read, format); the reader is injected for tests by module attribute, as `_running_pytest_processes` is; DRY: `_safe_exception_text` and `_write_console` reused, the lazy `ctypes` pattern of `_WindowsJob` followed; exceptions: log-and-degrade with the reason on the printed line (justified: advisory), `KeyboardInterrupt` propagates; no private attribute crosses a module boundary; type annotations on every new function; tests order-independent (each uses its own `tmp_path` and `monkeypatch`); no config (a script constant, so ProbOS's zero-config boot is untouched).

## 16. Verified Against Codebase (2026-12-20; main `56a086f` as read in `D:\ProbOS-worktrees\s2`)

```
scripts/run_test_gate.py:2           """Run the ProbOS Python gate only after cheap deterministic preflight checks."""
scripts/run_test_gate.py:6-31        module imports: no ctypes
scripts/run_test_gate.py:90-93       _SUMMARY_RE: ...\bin\s+(?:\d+(?:\.\d+)?s|...)(?:\s*=+)?$, re.MULTILINE
scripts/run_test_gate.py:112         _DURATION_BUDGET_ERROR_LIMIT = 500
scripts/run_test_gate.py:117         DEFAULT_WORKERS = 12
scripts/run_test_gate.py:369-370     import ctypes / from ctypes import wintypes   (inside _WindowsJob.__init__)
scripts/run_test_gate.py:1014-1015   def _running_pytest_processes() -> list[str]: / if os.name == "nt":
scripts/run_test_gate.py:1063-1069   def _write_console(...) ... sys.stdout.flush() / (one blank line) / def _exception_text
scripts/run_test_gate.py:1083-1085   _run_streaming_command writes heading "$ ..." to console and log
scripts/run_test_gate.py:1801-1803   def _extract_summary: last _SUMMARY_RE match
scripts/run_test_gate.py:2242        def _gate_summary(log_text: str) -> str:
scripts/run_test_gate.py:2284-2303   def _safe_exception_text: "TypeName: text", <unprintable>, KeyboardInterrupt re-raised, capped
scripts/run_test_gate.py:2805-2815   def _execute_phase -> _run_streaming_command(...)
scripts/run_test_gate.py:2922        def main(arguments: Sequence[str] | None = None) -> int:
scripts/run_test_gate.py:3009        with log_path.open("x", encoding="utf-8") as log, GateLock(lock_path):
scripts/run_test_gate.py:3016-3021   running_pytest = _running_pytest_processes() ... "Another pytest process is already running"
scripts/run_test_gate.py:3022-3027   checked_snapshot ... "HEAD, index, or worktree changed during gate admission checks."
scripts/run_test_gate.py:3028-3034   if worktree_errors: ... "PREFLIGHT FAIL: {worktree_error}" ... wrapper_exit_code = 3 if tree_changed else 2
scripts/run_test_gate.py:3044        for spec in _preflight_specs(gate_root):
scripts/run_test_gate.py:3321-3325   log_text = log_path.read_text(...)
scripts/run_test_gate.py:3343-3344   summary=_gate_summary(log_text), log_path=str(log_path.relative_to(repo_root))
tests/test_run_test_gate.py:15       from types import ModuleType, SimpleNamespace
tests/test_run_test_gate.py:33-35    @pytest.fixture(scope="module") def gate()
tests/test_run_test_gate.py:62       def _make_gate_repo(tmp_path: Path) -> Path:   (creates tmp_path / "repo")
tests/test_run_test_gate.py:104      def _only_manifest(repo: Path) -> dict[str, object]:
tests/test_run_test_gate.py:274-275  "the wrapper's default of 12 workers" in the profile
tests/test_run_test_gate.py:3115     _RECEIPT_KEYS = {
tests/test_run_test_gate.py:3171     log_text = (repo / str(manifest["log_path"])).read_text(encoding="utf-8")
tests/test_run_test_gate.py:3285-3321 def _stub_gate(...): _running_pytest_processes, _preflight_specs, _build_full_command, _validate_collection_manifests (workers=16)
tests/test_run_test_gate.py:3324     class _Unprintable(Exception):
tests/test_run_test_gate.py:3464-3482 ["--label", "hash", "--workers", "16"] ... gate.main([... "--receipt", ...]) == 0
tests/test_run_test_gate.py:3882-3884 last lines of the file (X-1's anchor)
tests/test_ad1391_s5_standing_orders.py:31-33  SECTION_HEADING, STATUS_MARKER
tests/test_ad1391_s5_standing_orders.py:44-68  RULES (none occurs in P-1's text)
tests/test_ad1391_s5_standing_orders.py:75     (run_test_gate.py, "the AD-1391 nightly passes it", 2)   (W-1 adds no such phrase)
tests/test_ad1391_s5_standing_orders.py:93-104 _live(), _section()
tests/test_ad1391_s5_standing_orders.py:276-284 last test (X-2's anchor)
tests/test_standing_orders_layout.py:45,50     ORCHESTRATOR in GOVERNED
tests/test_standing_orders_layout.py:170       _SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
tests/test_standing_orders_layout.py:244-250   _duplicated_sentences counts repeats within one file too
tests/test_standing_orders_layout.py:388-398   test_no_sentence_is_duplicated_across_instruction_files
tests/test_ad1373_issue_claim.py:499-508       reads the Claims section only
.github/agents/orchestrator.agent.md:175-179   Gate, Batch and Push bullets; :177 the Base move bullet (ASCII only)
.github/agents/orchestrator.agent.md:181       - **Selected gate status (AD-1391 S5):** not in effect.
.github/agents/orchestrator.agent.md:196       - **Gate workers (BF-981, #1815; BF-1006, #1870).** ... the wrapper's default of 12 workers
scripts/gen_ad_ledger.py:126-132     _STATUS_PATTERNS: five status keyword groups (retired, superseded, deferred, shipped, allocated-open); K-1 and K-2 heads hold none of their words
PROGRESS.md:1-3                      # ProbOS Progress / (blank) / **AD-1428 S3b (2026-12-20), #2076 -- ...
DECISIONS.md:13                      ### AD-1428 S3b -- the retraction reading reuses ... (2026-12-20, #2076)
#1968 comment 7420778370             the Captain's ruling: (a) to (e), the fail rule, "Everything else ... unchanged", "Both lanes apply it"
#1968 (gh issue view, comment text)  "A second move while the merged head is prepared: merge the newer main too and gate once. A tracker overlap after a green re-gate means a third gate."  (comment 7388360795's "other cases")
```

Reader facts (from the orchestrator's probe and sampler, read in this call): `toke_leak_probe.py:19-35` (class 22, `0xC0000004` retry, count at 0, entries of 40 from 8, tag at +0, allocations at +4, frees at +8, a plain subtraction); `toke-sampler.ps1:14-33` (the same read in C#; a subtraction of two `uint`s that goes negative after one counter wraps).

## 17. Absence Verified (2026-12-20)

```
A1  CLAIM: nothing reads a manifest or receipt field for the line, and no such field exists before or after S7
    RUN:   Grep "host_token|HOST TOKENS|HOST_TOKEN|\bToke\b|NtQuerySystemInformation" in scripts/, tests/, src/, .github/, docs/development/
    FOUND: no file
    HOLDS: yes; W-1 and W-2 add no field (the only outputs are _write_console and log.write)

A2  CLAIM: no script parses the wrapper's console or gate log except _gate_summary
    RUN:   Grep "PREFLIGHT FAIL|GATE INVALID|_extract_summary|_gate_summary\(" in scripts/, tests/, .github/ (py, ps1, yml)
    FOUND: run_test_gate.py only (definitions and its own writes); tests call _gate_summary/_extract_summary directly
    RUN:   Grep stdout/splitlines/Select-String parsers in nightly_gate.py, nightly_launcher.py, wave-orchestrator.ps1, gate_timing.py, bf_corpus.py, capture_test_map.py, nightly_bisect.py
    FOUND: wave-orchestrator.ps1:712 (a git log search for TODO markers), not a wrapper output parser
    RUN:   Grep '"log_path"' in scripts/
    FOUND: nightly_status.py:90 (a manifest key name; the key is unchanged)
    HOLDS: yes

A3  CLAIM: no test or document outside the profile quotes the bullet or the phrases P-1 replaces
    RUN:   Grep "Base move after a gate|proposed and not in effect|the trackers included|A narrowing that would keep|until he answers" in tests/, docs/, prompts/, scripts/, .claude/, .github/, config/ and *.md
    FOUND: .github/agents/orchestrator.agent.md; prompts/bf-1018-vessel-active-clock.md, prompts/ad-1391-s6-bf-mutation-corpus.md, prompts/ad-1337-s3-render-seam.md, prompts/ad-1378-s0/s1/s2 (past contracts, not edited)
    RUN:   Grep "orchestrator\.agent" in tests/
    FOUND: test_ad1373_issue_claim.py (Claims section), test_ad1391_s5_standing_orders.py (status line, RULES, TITLES), test_run_test_gate.py:274 (Gate workers phrase), test_standing_orders_layout.py (headings, duplicates, pinned paragraphs elsewhere)
    HOLDS: yes; each stays green: none reads the bullet's text, no RULES string or TITLES entry is in it, and P-1's new sentences occur nowhere else (A6)

A4  CLAIM: no existing gate test asserts the whole console or log text of main, so one more line breaks none
    RUN:   Grep 'out == |\.out\.splitlines\(\)\[|log_text ==|read_text\(encoding="utf-8"\) == |\.out\.count\(|lines\[0\]' in test_run_test_gate.py, test_ad1391_*.py, test_bf1006_*.py, test_bf1008_*.py, test_bf1030_*.py, test_gate_timing.py
    FOUND: test_ad1391_nightly_bisect.py:367-368 and test_ad1391_s5_standing_orders.py:112,263-266 (other files' lines); file equalities on non-log files; test_run_test_gate.py:3170-3174 (budget lines filtered by their own text)
    HOLDS: yes

A5  CLAIM: AD-1391 S7 is not taken
    RUN:   Glob prompts/ad-1391* in D:\ProbOS-worktrees\s2; Grep "AD-1391 S[0-9]+[a-z]?" in PROGRESS.md and DECISIONS.md; Grep "AD-1391 S7|ad-1391-s7" in this worktree's prompts/ and docs/
    FOUND: slices p2a, s1, s1b, s1b2, s1c1, s2a, s2b, s3a, s3a2, s3b, s3b-r2, s3b-r3, s4, s4b, s4b1, s4c, s5, s6; trackers name S3b and S6; no S7
    HOLDS: yes for main and this worktree; other lanes' unpushed worktrees were not searched (a recursive search across them timed out)

A6  CLAIM: P-1's new sentences occur in no governed file
    RUN:   Grep "lossless-merge|7420778370|If any one condition fails|moving lane's own canonical receipt" in CLAUDE.md, .github/**/*.md, docs/development/*.md, .claude/agents/*.md
    FOUND: no match
    HOLDS: yes
```

## 18. Prior Art and Blind Spots (date used: 2026-12-20)

- **Internal.** #1968 comments 7876255126 (the paged pool growth), 7884839178 (the leak, the Q&A threads, this line proposed) and the orchestrator's probe and sampler (the read this slice adopts, with the wrap and the bounds added). No study in `docs/research/` covers host kernel state.
- **External.** No search run: this is host tooling with one well-known reader of the same table (the Windows Driver Kit's poolmon), and the mechanism's sources are already cited on #1968. `docs/research/reference-projects.md` was not consulted for the same reason.
- **Blind spots, each decided.** The reading runs in-process, so it adds no token of its own (a PowerShell call would). A 32-bit interpreter has another layout: refused. A returned length of 0 on success: the whole buffer is parsed. Both counters wrap: modulo 2**32. A multi-line exception text could break the one-line rule: collapsed. The line prints in nightly and refused runs too: intended, once per run. The existing tests that run `main` on Windows make the real read: accepted (section 7). The threshold is this host's: a constant, another host's value considered, not in S7. A gate's own pytest children raise the count during the run: the line reads before them, so it measures the host as the gate found it.

## 19. Notes for the orchestrator

- Edits 2 and 4 of P-1 go beyond the three edits named in the request; each makes a sentence agree with the ruling. If the Captain's "three edits" is to stay literal, remove them from P-1's REPLACE before applying and S7-T11 still passes (it does not read them).
- The re-gate procedure sentence ("After it, merge `origin/main` ...") is left unchanged: it reads as the procedure when the move does not meet the five conditions, which the new fail rule states.
