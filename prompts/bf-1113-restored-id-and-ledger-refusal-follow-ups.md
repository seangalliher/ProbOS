# BF-1113 (#2200, slice S3): a restored held-conflict id must be printable; the ledger refusal offers `--online` only where it rebuilds

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-23 (00:20Z): review round 1, R1-1 (P3): the added prose no longer says UTF-8 text is the only snapshot `--online` rebuilds (a file whose read raises `OSError` is rebuilt when its path can be written); docstring, comment and prose text only, no executable line, SEARCH, mutant, test or count changed.
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. Expected values were derived by reading; the oracle and the mutation campaign run later, and a value that differs is a hard stop to the Architect. **Owning issue:** #2200 (items N6 and N7; S1 is BF-1100, S2 is BF-1101). Commit bodies end with `Refs #2200.`
**Base:** main `1140c4b9fc46cade96e580ce26426e6f3e4065b0`. Every line number, SEARCH anchor and count below was taken with the Grep and Read tools on the clean checkout `G:\tmp\main-read-1140c4b9f`, not in the draft worktree.
**Number:** BF-1113, from the orchestrator's enumeration (2026-12-22 23:32Z: git subjects BF-1112, issue titles BF-1106, `prompts/bf-*.md` BF-1106). This call checked: `git log --all -i --oneline --grep=BF-1113 --grep=BF-1114` returns nothing; `gh issue list --search "BF-1113 OR BF-1114 in:title" --state all` returns no title holding either; `prompts/bf-111*.md` in this worktree: no file. BF-1114 is not used by this contract (one contract, one number, D3). No new AD.
**Kind:** one slice, two items: one source file, one script, rewrites and additions in two test files, one tracker. One review over the whole candidate (it changes `scripts/`), one gate, one PR.
**Text:** every hand-authored addition is ASCII; the test strings spell a surrogate, a line break and undecodable bytes as `chr(0xD800)`, `chr(10)` and `bytes([0xFF, 0xFE])`. Generated output is outside this line: `scripts/gen_ad_ledger.py` writes the BF-1113 row of `docs/development/open-ads-report.md`, and that row is not hand-edited. No added prose line holds the three banned stems.

## 1. Problem

**N6 (P3, injected-only).** `_entry_from_record` (`src/probos/cognitive/open_conflicts.py:229`) checks a restored `conflict_id` for type, blankness and length only (`:234-236`) and keeps `cid.strip()` (`:248`). `list_text`'s block writes the id as it is, `f"[{entry.conflict_id}] ..."` (`src/probos/tools/belief_conflicts_tool.py:245`), while every other text of the block goes through `_cut` or `_quoted` (`:243-248`). A restored id holding a surrogate makes the `list` answer fail to encode in the model request (`UnicodeEncodeError` before anything is sent: review round 1 of BF-1100); a restored id holding a line break splits its list line, against `list_text`'s docstring ("no text breaks a line", `:261`). S1's `_render_line` writes the id raw too (`open_conflicts.py:271`); it masks a surrogate as `?` (`:277`) but not a line break.

**N7 (P3, injected-only).** BF-1101's refusal (`scripts/gen_ad_ledger.py:814-822`) offers `--online` for every snapshot `_snapshot_unreadable` (`:785-793`) reports. `--online` rebuilds UTF-8 text that is not a JSON object (BF-1101's test, `tests/test_bf1101_qualification_and_ledger_follow_ups.py:179-192`) but not undecodable bytes (`_load_snapshot` catches `(json.JSONDecodeError, OSError)` at `:774`, so `UnicodeDecodeError` escapes) or a directory at the path (`_load_snapshot` returns `{}` at `:770-771`, then `_SNAPSHOT.write_text` at `:854` raises).

## 2. Decisions

**D1 (N6): predicate (a), `not cid.strip().isprintable()`, in `_entry_from_record`, after the existing check.**
- (a) over (b), the encodability test: (b) admits a line-break id, which breaks the list line and S1's render line; and an id the tool's own guard refuses could never be listed alone or settled. `_conflict_id_given` (`belief_conflicts_tool.py:183-190`, BF-1100) refuses an id that is not printable, so after (a) the restored domain equals the domain `list` and `settle` can address. A held entry is restored at any age (module docstring, "Leaving", `:22-24`), so an unaddressable restored entry would hold one of the 20 slots for good. NBSP is rejected too: no writer makes it (below), so nothing real is lost.
- (c), the 12-hex-digit form, rejected: the one id writer is `conflict_id()` (`:159`, `hexdigest()[:12]`, its only form since the file's first commit `e8c1cf81b`, the one hit of `git log -S "hexdigest()[:12]"`), but the restore tests use other printable ids (`"good"` `test_ad1427_s1_held_conflicts.py:330`, `"a"` `:346`, `f"c{i}"` `:350`, `"h-old"`/`"s-stasis"` `:290-292`), so (c) changes a tested contract for no reader's gain.
- The other text fields of a restored record today (the domain): `topic` and `settles_by` go through `_text` (`:249`, `:252`: whitespace runs collapsed, so a line break becomes a space; no encoding or printability check); a claim's `value` through `_text`, its `source_label` through `_label`, its `source_ids` through `_source_ids` (`:171-173`: stripped, no printability check); `divergence_key` through `_optional_key` (`:254`); `settled_source_ids` through `_source_ids` (`:258`). `list` shows topic, claims, `settles_by` and source ids through `_cut`/`_quoted` (`belief_conflicts_tool.py:218-239`), which escape every character that is not printable, so a surrogate there encodes; it shows neither `divergence_key` nor settled sources. The id is the one text `list` writes raw.
- Effect: such a record returns None and is counted "unreadable" in `from_records`' one warning (`:418-435`); the rest restore. `list_text`, `_quoted`, `_render_line` and the request text are not edited.
- Test place: `tests/test_ad1427_s2b2_hold_and_list_actions.py`, which holds the tool, the reference reader `_parsed` (`:143`) and the HTTPX request pattern (`:756-786`).

**D2 (N7): reword only; `_load_snapshot` and `--online` are not edited.** The issue's own reasons hold: the message is shared tooling text, restoring from git applies to every case, and widening `_load_snapshot` would change `--online` for its callers. A rebuild over undecodable bytes or a directory would also mean `--online` deleting or overwriting what a person put there; restoring from git is the safer advice. `_snapshot_unreadable() -> bool` becomes `_snapshot_refusal() -> str | None` (its one caller is `main`, A3), and `main` prints `REFUSED: <text>` and returns 1. Three texts (exit 1 for each, nothing written):

| Case | Text after `REFUSED: ` |
|---|---|
| UTF-8 text that is not a JSON object (conflict markers, a list) | `ad-ledger-snapshot.json exists and is not a readable JSON object (merge conflict markers?); nothing was written. Restore it from git, or rebuild both pinned layers with `` `python scripts/gen_ad_ledger.py --online` ``.` (BF-1101's text, same characters) |
| bytes that are not UTF-8 | `ad-ledger-snapshot.json is not UTF-8 text; nothing was written. Restore it from git.` |
| a path that cannot be read as a file (a directory; a read that raises `OSError`) | `ad-ledger-snapshot.json exists and cannot be read as a file; nothing was written. Restore the file from git.` |

A file whose read raises `OSError` for another reason (permissions) gets the third text: whether `--online` rebuilds it depends on whether it can be written, so `--online` is not offered.

**D3 (shape): one contract, one number (BF-1113), one PR.** Two small items of one parent issue with disjoint files; one gate. Commits C0 (contract), C1 (code and tests), C2 (trackers), section 3. No DECISIONS entry: each choice is stated in the docstring or comment that owns it, as BF-1101 did.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2200.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches.

0. **C0, the contract.** Subject: `Build prompt for the restored id and ledger refusal follow-ups of #2200, slice 3`. Path: `prompts/bf-1113-restored-id-and-ledger-refusal-follow-ups.md`.
1. **C1, the change and its tests.** Apply Q-1 to Q-8. Run F1 and F2 (section 7). Subject: `Restored held-conflict ids must be printable; ledger refusal offers --online only for UTF-8 text (#2200)`. Body: a restored held-conflict record whose id is not printable is skipped and counted with the unreadable records; the ledger write refusal names three cases and offers --online only for UTF-8 text that is not a JSON object; two new test functions (3 cases) and one helper; one assertion of the refusal test rewritten. Paths: `src/probos/cognitive/open_conflicts.py`, `scripts/gen_ad_ledger.py`, `tests/test_ad1427_s2b2_hold_and_list_actions.py`, `tests/test_bf1101_qualification_and_ledger_follow_ups.py`.
2. **C2, the trackers.** Apply Q-K1 (`YYYY-MM-DD` is the commit date) at the top of `PROGRESS.md`, regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: restored id and ledger refusal follow-ups, slice 3 (#2200)`. Paths: `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **One Diff Reviewer round over the whole candidate** (C1 and C2), then the gate, then the PR.

**May not:** edit `belief_conflicts_tool.py`, `agent_working_memory.py`, `_load_snapshot`, the `--check` or `--online` paths of `main`, or any existing test line other than Q-6's.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a new or rewritten test whose result differs from section 5; a mutant marked killed in section 6 that survives; any F1 test red outside the two edited test files.

## 4. Check: the consumer census (Grep tool on `G:\tmp\main-read-1140c4b9f`)

1. **N6 restore path.** `OpenConflict\(|_entry_from_record|from_records\(|HeldConflicts\.from_records` over `src/`: `agent_working_memory.py:1113` (the AD-573 restore, `from_dict`), `open_conflicts.py:229`, `:247`, `:337` (`hold`, id from `conflict_id()`), `:398`, `:418`. So a restored record is the one source of an id not made by `conflict_id()`.
2. **N6 test readers.** `open_conflicts|belief_conflicts_tool` over `tests/`, `src/`, `scripts/` (`*.py`): 10 test files (`test_bf1100_belief_conflict_follow_ups`, `test_ad1427_s3_alert_hold`, `test_ad1427_s4_support_reader`, `test_ad1427_s2b3_episode_citations`, `test_ad1427_s2b2_hold_and_list_actions`, `test_ad1427_s2b1_settle_and_retraction_rule`, `test_ad1427_s1_held_conflicts`, `test_ad1427_s2a_divergence_conflicts`, `test_ad1270e1_config_facade`, `test_ad1152_agentic_correlation`). `held_conflicts|from_records` over `tests/` (count mode): 8 files, all inside that set. Stored ids in tests (`"conflict_id": |conflict_id=["']` over `tests/`, and `conflict_id[^\n]*\\` for an escaped id): every restored id is printable (`_record(cid, ...)` callers in s1, `_broken(conflict_id="")`, `"x" * 65`); no line matches the escape pattern (A2).
3. **N7 callers.** `_snapshot_unreadable|gen_ad_ledger` over `src/`, `tests/`, `scripts/`, `.github/` (`*.py`, `*.yml`, `*.yaml`, `*.md`, `*.ps1`): `_snapshot_unreadable` at `gen_ad_ledger.py:785` (def) and `:814` (its one call); `run_test_gate.py:1339` runs `--check` only; `tests/test_ad1184_ad_ledger.py` imports the script and runs `--check` paths; `tests/test_bf1101_*` imports it (`:142-148`) and calls `main`; `tests/test_run_test_gate.py:304`, `:2068-2075` read the gate's command list and write a stand-in script; `.github/agents/orchestrator.agent.md:177` names regeneration. The refusal text (`exists and is not a readable JSON object`, whole checkout): `scripts/gen_ad_ledger.py` and `prompts/bf-1101-*.md` only (A4). Outside the repository: `readable JSON object` over the orchestrator's session-state `files\` directory, `*.ps1`, `*.py`, `*.psm1`: no file (A5); its merge scripts read the exit code (BF-1101 contract, section 2, G9), which stays 1.
4. **Run where.** F1: the 10 files of item 2 and `tests/test_bf1101_*`, `tests/test_ad1184_ad_ledger.py`: 12 files. Gate only: `tests/test_run_test_gate.py`.

## 5. Check: what each new or rewritten test proves

| Test | Proves |
|---|---|
| U1 (s2b2, 1 case) | N6 across the seam: a hold's frozen state with two extra copies of its record, ids `a<U+D800>b` and `a<line break>b`, restores through the real `AgentWorkingMemory.from_dict`; the restored store holds the control id alone and neither bad id; the warning counts 2 unreadable; `list` through the real tool reads back by `_parsed` as one block with the control id; that answer goes through the real `OpenAICompatibleClient` and HTTPX client and is the request's last message; a premise shows a surrogate in a prompt raises `UnicodeEncodeError` before sending |
| U2 (bf1101, 2 cases) | N7: for undecodable bytes and for a directory at the snapshot path, `--online` raises (`UnicodeDecodeError`; `OSError`) and writes no report, and the plain write then exits 1 with the exact text of section 2 (no `--online`) and leaves the path as it was |
| T4 rewritten (Q-6, 3 cases) | in each of its 3 cases (a file it reads), the refusal holds `--online` exactly when the content decodes as UTF-8 (conflict markers and a JSON list: yes; undecodable: no) |

2 new functions, 3 collected cases, 1 new helper (`_is_utf8`); T4 keeps its 3 cases. **Campaign of record:** record the C1 tree id and the sha256 of the four C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 6.

## 6. Mutation table (on the C1 tree; each mutant alone, then reverted; each old text occurs once in its C1 file)

| Label | Path | Old text | New text | Killed by |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/open_conflicts.py` | `        if not cid.strip().isprintable():  # BF-1113 (#2200): a line break or a surrogate; list_text writes the id as is` | `        if False:` | U1 (the surrogate id is restored; the request raises) |
| M2 | `src/probos/cognitive/open_conflicts.py` | `        if not cid.strip().isprintable():  # BF-1113 (#2200): a line break or a surrogate; list_text writes the id as is` | `        if not cid.strip().isascii() and not cid.strip().isprintable():` | U1 (the line-break id, ASCII, is restored: the held list is not `[good]`) |
| M3 | `scripts/gen_ad_ledger.py` | `    refusal = None if args.check or args.online else _snapshot_refusal()` | `    refusal = None` | T4 (3 cases), U2 (2 cases) |
| M4 | `scripts/gen_ad_ledger.py` | `    refusal = None if args.check or args.online else _snapshot_refusal()` | `    refusal = None if args.check else _snapshot_refusal()` | T5 (`--online` returns 1); U2 (no raise) |
| M5 | `scripts/gen_ad_ledger.py` | `        return f"{name} is not UTF-8 text; nothing was written. Restore it from git."` | `        return f"{name} is not UTF-8 text; nothing was written. Restore it from git, or run --online."` | T4 `undecodable`, U2 `undecodable` |
| M6 | `scripts/gen_ad_ledger.py` | `        return f"{name} exists and cannot be read as a file; nothing was written. Restore the file from git."` | `        return f"{name} exists and cannot be read as a file; nothing was written. Restore the file from git, or run --online."` | U2 `directory` |
| M7 | `scripts/gen_ad_ledger.py` | `    if isinstance(loaded, dict):` | `    if loaded is not None:` | T4 `not-an-object` (the write goes on; `_no_layer` raises) |
| M8 | `scripts/gen_ad_ledger.py` | ``        "Restore it from git, or rebuild both pinned layers with `python scripts/gen_ad_ledger.py --online`."`` | `        "Restore it from git."` | T4 `conflict-markers`, `not-an-object` |
| M9 | `scripts/gen_ad_ledger.py` | `    if not _SNAPSHOT.exists():` | `    if False:` | T6 (a missing path reads as `OSError`: exit 1, not 0) |

9 mutants, 9 expected killed, no accepted survivor. Uniqueness on the C1 text: M7's text differs from `_load_snapshot`'s `    return loaded if isinstance(loaded, dict) else {}` (`:782`); M9's line is the one `_SNAPSHOT.exists` of the base file (`:788`), kept by Q-3; M8's line is new (the base's `--online` lines are `:778` and `:819`, both replaced or different). The docstring block (Q-2) carries no behaviour and has no mutant.

## 7. Focused commands, gate

From the worktree root, single process:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s1_held_conflicts.py tests/test_ad1427_s2a_divergence_conflicts.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1427_s3_alert_hold.py tests/test_ad1427_s4_support_reader.py tests/test_bf1100_belief_conflict_follow_ups.py tests/test_ad1270e1_config_facade.py tests/test_ad1152_agentic_correlation.py tests/test_bf1101_qualification_and_ledger_follow_ups.py tests/test_ad1184_ad_ledger.py -q -n 0` (12 files, census item 4).
- **F2 (C1):** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check`.
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1113 --receipt logs/gates/bf-1113.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (one round over the whole candidate)

"#2200 slice S3, items N6 and N7. N6: `_entry_from_record` returns None for a restored `conflict_id` that is not printable after stripping; `from_records` counts it unreadable in its one warning. N7: `gen_ad_ledger.py`'s write refusal (no `--check`, no `--online`) is now `_snapshot_refusal() -> str | None` with three texts; only the UTF-8-text case offers `--online`, with BF-1101's characters. Verify: a restored record with a printable id restores as on the base; `list_text`, `_render_line` and the request text are not edited; the exit code is 1 for each refused case and 0 or the base's result otherwise; `--check`, `--online` and `_load_snapshot` behave as on the base; each docstring and comment sentence is true of the code; the only existing test line rewritten is Q-6's; tracker and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:** the AD-573 restore (`from_dict`) and the `list` reader of a restored memory; the orchestrator's merge scripts, which read the exit code; a person reading the refusal.

## 9. Implementation

### Q-1: `src/probos/cognitive/open_conflicts.py` (base `:234-237`, `_entry_from_record`'s id check; commit C1)

SEARCH:
```python
        cid = raw["conflict_id"]
        if not isinstance(cid, str) or not cid.strip() or len(cid) > MAX_CONFLICT_ID_CHARS:
            return None
        state = ConflictState(raw["state"])
```
REPLACE:
```python
        cid = raw["conflict_id"]
        if not isinstance(cid, str) or not cid.strip() or len(cid) > MAX_CONFLICT_ID_CHARS:
            return None
        if not cid.strip().isprintable():  # BF-1113 (#2200): a line break or a surrogate; list_text writes the id as is
            return None
        state = ConflictState(raw["state"])
```

### Q-2: `scripts/gen_ad_ledger.py` (base `:34-38`, the module docstring; commit C1)

SEARCH:
```python
A write (no ``--check``) refuses, exits 1 and writes nothing when the snapshot
path exists and is not a JSON object (it cannot be read, does not decode or
parse, as with merge conflict markers left in it, or holds another type), unless
``--online`` is given (BF-1101, #2200): the write keeps only the layers it
collects, and without ``--online`` it collects no issue layer.
```
REPLACE:
```python
A write (no ``--check``) refuses, exits 1 and writes nothing when the snapshot
path exists and is not a JSON object (it cannot be read, does not decode or
parse, as with merge conflict markers left in it, or holds another type), unless
``--online`` is given (BF-1101, #2200): the write keeps only the layers it
collects, and without ``--online`` it collects no issue layer. Each refusal
offers restoring the file from git; only the refusal for UTF-8 text that is not
a JSON object also offers ``--online``. Over bytes that do not decode
``--online`` raises, and over a directory its write raises; for a file whose
read raises ``OSError``, whether it rebuilds depends on whether the path can be
written, so it is not offered (BF-1113, #2200).
```

### Q-3: `scripts/gen_ad_ledger.py` (base `:785-793`, `_snapshot_unreadable`; commit C1)

SEARCH:
```python
def _snapshot_unreadable() -> bool:
    """BF-1101 (#2200): whether the snapshot path exists and is not a JSON object (it cannot be read, does not decode
    or parse, or holds another type). A missing snapshot is a first run, not an unreadable one."""
    if not _SNAPSHOT.exists():
        return False
    try:
        return not isinstance(json.loads(_SNAPSHOT.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        return True
```
REPLACE:
```python
def _snapshot_refusal() -> str | None:
    """BF-1101 (#2200): why a write (no ``--check``, no ``--online``) over the snapshot is refused, or None when the
    path holds a JSON object or nothing (a missing snapshot is a first run). BF-1113 (#2200): only the UTF-8 text
    case offers ``--online``. Over other bytes ``--online`` raises (``_load_snapshot`` lets ``UnicodeDecodeError``
    out); over a directory its write raises; for a file whose read raises ``OSError``, whether it rebuilds depends on
    whether the path can be written, so it is not offered. Each text offers restoring from git."""
    if not _SNAPSHOT.exists():
        return None
    name = _SNAPSHOT.name
    try:
        text = _SNAPSHOT.read_text(encoding="utf-8")
    except OSError:
        return f"{name} exists and cannot be read as a file; nothing was written. Restore the file from git."
    except UnicodeDecodeError:
        return f"{name} is not UTF-8 text; nothing was written. Restore it from git."
    try:
        loaded = json.loads(text)
    except ValueError:
        loaded = None
    if isinstance(loaded, dict):
        return None
    return (
        f"{name} exists and is not a readable JSON object (merge conflict markers?); nothing was written. "
        "Restore it from git, or rebuild both pinned layers with `python scripts/gen_ad_ledger.py --online`."
    )
```

### Q-4: `scripts/gen_ad_ledger.py` (base `:814-822`, `main`'s refusal; commit C1)

SEARCH:
```python
    if not args.check and not args.online and _snapshot_unreadable():
        # BF-1101 (#2200): writing over it would drop the pinned issue layer
        print(
            f"REFUSED: {_SNAPSHOT.name} exists and is not a readable JSON object "
            "(merge conflict markers?); nothing was written. Restore it from git, "
            "or rebuild both pinned layers with `python scripts/gen_ad_ledger.py --online`.",
            file=sys.stderr,
        )
        return 1
```
REPLACE:
```python
    refusal = None if args.check or args.online else _snapshot_refusal()
    if refusal is not None:
        # BF-1101 (#2200): writing over it would drop the pinned issue layer
        print(f"REFUSED: {refusal}", file=sys.stderr)
        return 1
```

### Q-5: `tests/test_bf1101_qualification_and_ledger_follow_ups.py` (base `:151-152`, after `_no_layer`; commit C1)

SEARCH:
```python
def _no_layer() -> dict[str, object]:
    raise AssertionError("a layer was collected that this run must not collect")
```
REPLACE:
```python
def _no_layer() -> dict[str, object]:
    raise AssertionError("a layer was collected that this run must not collect")


def _is_utf8(content: bytes) -> bool:
    """Whether ``content`` decodes as UTF-8, the case in which the refusal offers ``--online`` (BF-1113)."""
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True
```

### Q-6: `tests/test_bf1101_qualification_and_ledger_follow_ups.py` (base `:173-176`, T4's assertions; commit C1)

SEARCH:
```python
    assert ledger.main([]) == 1
    err = capsys.readouterr().err
    assert "REFUSED" in err and "--online" in err
    assert snapshot.read_bytes() == content and not report.exists()
```
REPLACE:
```python
    assert ledger.main([]) == 1
    err = capsys.readouterr().err
    # BF-1113 (#2200): --online is offered only for UTF-8 text (the base offered it for undecodable bytes too)
    assert "REFUSED" in err and ("--online" in err) is _is_utf8(content)
    assert snapshot.read_bytes() == content and not report.exists()
```

### Q-7: `tests/test_bf1101_qualification_and_ledger_follow_ups.py` (base `:204-206`, the end of T6 and of the file; commit C1)

SEARCH:
```python
    monkeypatch.setattr(ledger, "collect_issue_layer", _no_layer)
    assert ledger.main([]) == 0
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"git": {"tokens": {}}} and report.is_file()
```
REPLACE:
```python
    monkeypatch.setattr(ledger, "collect_issue_layer", _no_layer)
    assert ledger.main([]) == 0
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"git": {"tokens": {}}} and report.is_file()


# --- U2, N7 (BF-1113): the refusal offers --online only where --online rebuilds the snapshot ---------------------

_UNDECODABLE = bytes([0xFF, 0xFE]) + b"{}"
_NOT_UTF8 = "REFUSED: ad-ledger-snapshot.json is not UTF-8 text; nothing was written. Restore it from git.\n"
_NOT_A_FILE = (
    "REFUSED: ad-ledger-snapshot.json exists and cannot be read as a file; nothing was written. "
    "Restore the file from git.\n"
)


@pytest.mark.parametrize(
    ("kind", "refusal"),
    [pytest.param("undecodable", _NOT_UTF8, id="undecodable"), pytest.param("directory", _NOT_A_FILE, id="directory")],
)
def test_the_refusal_offers_online_only_where_online_rebuilds_the_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any, kind: str, refusal: str,
) -> None:
    ledger = _ledger()
    snapshot, report = tmp_path / "ad-ledger-snapshot.json", tmp_path / "open-ads-report.md"
    if kind == "directory":
        snapshot.mkdir()
    else:
        snapshot.write_bytes(_UNDECODABLE)
    monkeypatch.setattr(ledger, "_SNAPSHOT", snapshot)
    monkeypatch.setattr(ledger, "_OUTPUT", report)
    monkeypatch.setattr(ledger, "_REPO_ROOT", tmp_path)  # as in the --online test
    monkeypatch.setattr(ledger, "collect_git_layer", lambda: {"tokens": {}})
    monkeypatch.setattr(ledger, "collect_issue_layer", lambda: {"issues": {}})
    assert snapshot.exists() and not report.exists()  # premise: the path is taken and no report is written yet
    with pytest.raises(UnicodeDecodeError if kind == "undecodable" else OSError):  # premise: --online cannot rebuild it
        ledger.main(["--online"])
    capsys.readouterr()
    assert ledger.main([]) == 1
    assert capsys.readouterr().err == refusal
    assert (snapshot.is_dir() if kind == "directory" else snapshot.read_bytes() == _UNDECODABLE) and not report.exists()
```

### Q-8: `tests/test_ad1427_s2b2_hold_and_list_actions.py` (base `:786-789`, after the model-request test; commit C1)

SEARCH:
```python
    assert [json.loads(body)["messages"][-1]["content"] for body in bodies] == prompts  # each prompt sent as built


# --- the surface an LLM agent reads --------------------------------------------------------------------------------
```
REPLACE:
```python
    assert [json.loads(body)["messages"][-1]["content"] for body in bodies] == prompts  # each prompt sent as built


async def test_a_restored_id_that_is_not_printable_is_skipped_and_the_list_reaches_the_model_request(caplog: Any) -> None:
    """U1, N6 (BF-1113, #2200): restore, list, request body, with a surrogate id and a line-break id beside a good one."""
    tool, memory, agents = _tool(_bare("off"))
    held = await tool.invoke(_hold(other_sources=[f"record:{MANUAL}"]), CTX)
    good = held.metadata["conflict_id"]
    surrogate, line_break = "a" + chr(0xD800) + "b", "a" + chr(10) + "b"
    state = memory.to_dict()
    record = state["held_conflicts"][0]  # premise: the hold is in the frozen state
    state["held_conflicts"] = [{**record, "conflict_id": surrogate}, {**record, "conflict_id": line_break}, record]
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.open_conflicts"):
        restored = AgentWorkingMemory.from_dict(state)
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=restored)
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    bodies: list[bytes] = []

    def model(request: httpx.Request) -> httpx.Response:  # the model's side of the real HTTPX client
        bodies.append(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = OpenAICompatibleClient()
    async with httpx.AsyncClient(transport=httpx.MockTransport(model), base_url="http://llm.test/v1/") as http:
        with pytest.raises(UnicodeEncodeError):  # premise: a surrogate id in a list line would never be sent
            await client._call_openai(LLMRequest(prompt=f"[{surrogate}]"), "m", http, timeout=1.0)
        answer = (await client._call_openai(LLMRequest(prompt=listed.output), "m", http, timeout=1.0)).content
    assert held.error is None and len(good) == 12  # premise: the hold ran and made the store's own id
    assert [entry.conflict_id for entry in restored.held_conflicts.held()] == [good]  # the control id is restored
    assert restored.held_conflicts.get(surrogate) is None and restored.held_conflicts.get(line_break) is None
    assert "2 unreadable, 0 repeated and 0 over-limit" in caplog.text
    assert listed.error is None and listed.metadata["held"] == 1
    assert [block["id"] for block in _parsed(listed.output)[0]] == [good]
    assert answer == "ok" and len(bodies) == 1 and json.loads(bodies[0])["messages"][-1]["content"] == listed.output


# --- the surface an LLM agent reads --------------------------------------------------------------------------------
```

### Q-K1: `PROGRESS.md` (top insertion; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1113 (YYYY-MM-DD), #2200 -- a restored held-conflict id that is not printable is skipped, and the ledger write refusal offers `--online` only for a snapshot of UTF-8 text.**
- **Cause.** Items N6 and N7 of #2200, from review round 1 of BF-1100 and BF-1101: `_entry_from_record` checked a restored `conflict_id` for type, blankness and length only, and `list_text` writes the id as it is, so an id holding a surrogate (a hand-edited stasis file) made the `list` answer fail to encode in the model request, and an id holding a line break would split its list line; the refusal BF-1101 added to `scripts/gen_ad_ledger.py` offered `--online` also for undecodable bytes and for a directory at the snapshot path, which `--online` does not rebuild.
- **Change.** A restored id that is not printable after stripping is skipped and counted with the unreadable records in the restore's one warning. The refusal now names three cases: UTF-8 text that is not a JSON object (BF-1101's text, with `--online`), bytes that are not UTF-8, and a path that cannot be read as a file; the last two offer restoring the file from git alone. Each refusal still exits 1 and writes nothing; `_load_snapshot` and the `--check` and `--online` paths are not edited. One new test in `tests/test_ad1427_s2b2_hold_and_list_actions.py` (restore, `list`, request body); in `tests/test_bf1101_qualification_and_ledger_follow_ups.py` one new test (2 cases), one helper and one rewritten assertion of the refusal test. Contract `prompts/bf-1113-restored-id-and-ledger-refusal-follow-ups.md`.

```

## 10. PR body paragraph

> **BF-1113 (#2200, slice S3): restored held-conflict ids and the ledger refusal text.** N6 (P3, injected-only): a restored held-conflict record whose id is not printable after stripping (a surrogate, a line break) is skipped and counted with the unreadable records, so a restored id in a hand-edited stasis file can no longer make the `list` answer fail to encode in the model request or split its list line. N7 (P3, injected-only): the write refusal of `scripts/gen_ad_ledger.py` names three cases and offers `--online` only for UTF-8 text that is not a JSON object (over undecodable bytes or a directory `--online` raises); undecodable bytes and a path that cannot be read as a file are offered restoring from git alone. Exit 1 and nothing written for each refused case; `_load_snapshot`, `--check` and `--online` are not edited. Two new test functions (3 cases), one helper, one rewritten assertion. Refs #2200.

## 11. What this does not change

- `belief_conflicts_tool.py` (`list_text`, `_quoted`, `_conflict_id_given`), `_render_line`, `agent_working_memory.py`, the request text; a restored record with a printable id.
- `from_records`' counting and its one warning (a rejected id adds to "unreadable").
- `_load_snapshot`, `main`'s `--check` and `--online` paths, the render, the exit codes; the UTF-8-text refusal keeps BF-1101's characters.
- #2200's items held for a trigger (S4b, S4c, N2); S1 and S2's items.
- **Shared files:** `PROGRESS.md` and the ledger pair: top insertion; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No DECISIONS entry (D3). No roadmap row. No new AD.

## 13. Acceptance criteria

- [ ] A restored record whose id holds a surrogate or a line break is not restored and is counted unreadable; the control record restores; `list` reads back with the control id alone and reaches the request body (U1).
- [ ] The refusal offers `--online` for UTF-8 text that is not a JSON object and not for undecodable bytes or a directory; undecodable bytes and a directory get their exact texts, exit 1, nothing written, and `--online` still raises over each (U2, T4); T5 and T6 pass unchanged.
- [ ] M1 to M9 killed as section 6 states; results recorded with the C1 tree id and the four files' sha256.
- [ ] F1, F2, F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] Only the four C1 paths and the three C2 paths staged.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** The restore skip is log-and-degrade (counted in the existing warning); the refusal fails loud (exit 1, stderr); one helper replaces one helper (`_snapshot_refusal` for `_snapshot_unreadable`, one caller); no private access across modules beyond the tests' existing `_call_openai` and module-attribute patches; tests are order-independent (each builds its own memory, tool, module copy and tmp path); boundaries: two bad ids beside a good one, three refused snapshot kinds plus `--online` and a missing snapshot.

**Counts for the build script:** 9 `Q-` headings (Q-1 to Q-8, Q-K1): 9 SEARCH/REPLACE blocks, 0 new files. Staged paths: C1 4, C2 3. Tests: 2 new functions, 3 collected cases (U1 1, U2 2), 1 new helper; 1 assertion line of T4 rewritten (T4 keeps 3 cases). Collected count: `test_ad1427_s2b2_*` +1, `test_bf1101_*` +2. Mutants: 9, 9 expected killed.

## 14. Verified Against Codebase (2026-12-22; Grep and Read tools on `G:\tmp\main-read-1140c4b9f`, main `1140c4b9f`)

```
grep "MAX_CONFLICT_ID_CHARS = 64" src/probos/cognitive/open_conflicts.py
  61: MAX_CONFLICT_ID_CHARS = 64
grep "hexdigest()[:12]" src/probos/cognitive/open_conflicts.py
  159: return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
grep "def _entry_from_record|cid = raw|len(cid) > MAX|conflict_id=cid.strip()|state = ConflictState(raw" open_conflicts.py
  229: def _entry_from_record(raw: object) -> OpenConflict | None:
  234: cid = raw["conflict_id"]
  235: if not isinstance(cid, str) or not cid.strip() or len(cid) > MAX_CONFLICT_ID_CHARS:
  237: state = ConflictState(raw["state"])
  248: conflict_id=cid.strip(),
grep "_text(raw|from_record(raw|_optional_key(raw|_source_ids(settled" open_conflicts.py
  249: topic=_text(raw["topic"], ...)   250-251: ConflictClaim.from_record   252: settles_by=_text(...)
  254: divergence_key=_optional_key(...)   258: settled_source_ids=_source_ids(...)
grep "f\"  - \[{entry.conflict_id}\]|encode(\"utf-8\", \"replace\")" open_conflicts.py
  271: f"  - [{entry.conflict_id}] ..."   277: return line[:MAX_LINE_CHARS].encode("utf-8", "replace").decode("utf-8")
grep "unreadable" open_conflicts.py
  416: unreadable = repeated = over = 0   420: unreadable += 1   433: "... skipped %d unreadable, %d repeated and %d over-limit ..."
grep "f\"\[{entry.conflict_id}\]|def _quoted|def _cut|def _conflict_id_given|text.isprintable()|def list_text|no text breaks" src/probos/tools/belief_conflicts_tool.py
  183: def _conflict_id_given   190: return text if text and len(text) <= MAX_CONFLICT_ID_CHARS and text.isprintable() else None
  218: def _quoted   229: def _cut   245: f"[{entry.conflict_id}] {_cut(entry.topic, _LIST_TOPIC)}: ..."   256: def list_text
  261: character that is not printable is escaped, so no text breaks a line or reads as structure.
grep "held = memory.held_conflicts.held()|metadata={\"held\"" belief_conflicts_tool.py
  449: held = memory.held_conflicts.held()   455: ... metadata={"held": len(held)})
grep "wm._held_conflicts = HeldConflicts.from_records|def from_dict|def to_dict" src/probos/cognitive/agent_working_memory.py
  946: def to_dict   1026: def from_dict   1113: wm._held_conflicts = HeldConflicts.from_records(
grep "def _tool|def _parsed|READ_CTX =|import logging|from probos.cognitive.agent_working_memory import|OpenAICompatibleClient|LLMRequest" tests/test_ad1427_s2b2_hold_and_list_actions.py
  15: import logging   29: from probos.cognitive.agent_working_memory import AgentWorkingMemory   30: ...OpenAICompatibleClient
  71: from probos.types import LLMRequest, LLMResponse   75: READ_CTX = {"agent_id": BONES, "permission": "read"}
  84: def _tool(rule)   143: def _parsed(text)
grep "held.metadata\['conflict_id'\]|each prompt sent as built|^# --- the surface" test_ad1427_s2b2_hold_and_list_actions.py
  784: ... f"[{held.metadata['conflict_id']}]" in prompts[0]   786: ... # each prompt sent as built   789: # --- the surface an LLM agent reads ---
grep "^BONES|^CTX|^MANUAL|def _bare" tests/test_ad1427_s2b1_settle_and_retraction_rule.py
  78: BONES, BONES_UUID, REYES = "bones-0", ...   79: CTX = {"agent_id": BONES, "permission": "write"}   82: MANUAL = ...   126: def _bare
grep "def _load_snapshot|is_file()|except (json.JSONDecodeError, OSError)|def _snapshot_unreadable|_SNAPSHOT.exists|except (OSError, ValueError)" scripts/gen_ad_ledger.py
  769: def _load_snapshot   770: if not _SNAPSHOT.is_file():   774: except (json.JSONDecodeError, OSError) as exc:
  785: def _snapshot_unreadable() -> bool:   788: if not _SNAPSHOT.exists():   792: except (OSError, ValueError):
grep "if not args.check and not args.online|REFUSED|_SNAPSHOT.write_text" scripts/gen_ad_ledger.py
  814: if not args.check and not args.online and _snapshot_unreadable():   817: f"REFUSED: {_SNAPSHOT.name} exists ...   854: _SNAPSHOT.write_text(
grep "A write (no ``--check``) refuses|it collects no issue layer." scripts/gen_ad_ledger.py
  34: A write (no ``--check``) refuses, ...   38: collects, and without ``--online`` it collects no issue layer.
grep "_STATUS_PATTERNS" scripts/gen_ad_ledger.py
  132-138: five patterns, the status-word list of the request (read at :133-137)
grep "def _no_layer|assert \"REFUSED\" in err|== {\"git\": {\"tokens\": {}}} and report.is_file()|def _ledger" tests/test_bf1101_qualification_and_ledger_follow_ups.py
  142: def _ledger   151: def _no_layer   175: assert "REFUSED" in err and "--online" in err   206: assert json.loads(...) == {"git": {"tokens": {}}} and report.is_file()
grep "^# ProbOS Progress$" PROGRESS.md (count)
  1
```

SEARCH anchors, each found once on the base: Q-1 (`:234-237`), Q-2 (`:34-38`), Q-3 (`:785-793`), Q-4 (`:814-822`), Q-5 (`:151-152`), Q-6 (`:173-176`; its line `:175` once), Q-7 (`:204-206`; its last line `:206` once and the file's end), Q-8 (`:786-789`), Q-K1 (`PROGRESS.md:1-2`).

## 15. Absence Verified (2026-12-22, Grep tool on `G:\tmp\main-read-1140c4b9f` unless stated)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | No id writer besides `conflict_id()` and the restore | `OpenConflict\(\|_entry_from_record\|from_records\(\|HeldConflicts\.from_records` over `src/` | `agent_working_memory.py:1113`; `open_conflicts.py:229`, `:247`, `:337`, `:398`, `:418` | yes: `:337` takes `cid` from `conflict_id()` (`:323`) |
| A2 | No existing test restores a record whose id is not printable | `conflict_id[^\n]*\\` over `tests/`; `"conflict_id": \|conflict_id=["']` over `tests/` | 0; 42 lines in 7 files, every literal id printable (`""`, `"x" * 65`, `"abc"`, `"a" * 64`, `"c" * 12`, `"c1"`...), restored ids only via s1's `_record`/`_broken` | yes |
| A3 | `_snapshot_unreadable` has one caller | `_snapshot_unreadable\|gen_ad_ledger` over `src/`, `tests/`, `scripts/`, `.github/` | def `:785`, call `:814`; no test names it | yes |
| A4 | No test or doc pins the refusal text | `exists and is not a readable JSON object` over the whole checkout | `scripts/gen_ad_ledger.py`, `prompts/bf-1101-*.md` | yes (T4 asserts `REFUSED` and `--online` only) |
| A5 | No orchestrator script outside the repository matches the text | `readable JSON object` over `C:\Users\seang\.copilot\session-state\c0314129-70e0-4bd8-886d-13c44f6c0396\files`, glob `*.{ps1,py,psm1}` | no file | yes, for those types (a wider unfiltered search hit the tool's time limit: not complete for other types) |
| A6 | `list` does not read `show_held_conflicts` | `show_held_conflicts` over `belief_conflicts_tool.py` | 0 | yes: a restored memory (`from_dict` builds `cls(clock=clock)`, `:1042`) lists its entries |
| A7 | The id form never changed | `git log --oneline -S "hexdigest()[:12]" -- src/probos/cognitive/open_conflicts.py` (draft worktree) | `e8c1cf81b` only (S1) | yes |

## 16. Prior Art and Blind Spots

- A defect slice with no outside analogue; no external search. Internal precedent: BF-1100's `_conflict_id_given` uses the same predicate (`isprintable` after `strip`), adopted so the restored domain equals the addressable one.
- Blind spot 1: a restored id with trailing control characters (`"abc\n"`) strips to a printable id and restores as `"abc"`, as on the base.
- Blind spot 2: `--check` over undecodable bytes still lets `UnicodeDecodeError` out of `_load_snapshot` (a traceback, nonzero); not edited here, as `--check` is outside N7.
- Blind spot 3: on POSIX a directory read raises `IsADirectoryError`, on Windows `PermissionError`; both are `OSError`, which U2 expects.
