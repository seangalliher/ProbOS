# BF-1031 (#1970): the log-trim status is read after every merge and stated in each progress comment, and no overlapped work starts while a trim is due (in-repo part; one slice)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Adapted by the orchestrator, 2026-11-30 (no design change):** the build base is now the batch branch (main `53fb5cfd`, the merge of #1983, plus the S1b commits of #1967), not `528a7064`. #1983 and S1b moved `PROGRESS.md`, `DECISIONS.md` and the ledger pair, but not the lines this prompt anchors on: the oracle re-ran every SEARCH at the new base and each still occurs once. `DATE` is replaced by `2026-11-30` (the landing day, UTC) in P-1 and P-2. The Architect's text is otherwise unchanged.
**File in the repository:** `prompts/bf-1031-session-log-trim-rules.md`.
**Status:** ready to build on `main` after BF-1030 (#1967) merges (the placement decision on #1970). Drafted against `main` `528a70648346fbdb33a06d4de7dcb752f10f522d`, a clean read-only checkout. **Oracle:** the Architect ran no pytest, no generator and no script that writes (a read-only consult). Every count below is **expected, not measured**. The orchestrator's oracle applies every SEARCH/REPLACE to the build base and checks that each SEARCH occurs exactly once.
**Base blobs (`528a7064`):** `.github/agents/orchestrator.agent.md` `64efbc3b655c0cf1d4d026fae8b9a25b9f5a613f`, `tests/test_standing_orders_layout.py` `edd12f9185c596bab6cdc2e1369e2b86f998e67e`, `PROGRESS.md` `e53631711b972a1267fde40e4fa8403eb3ac5f42`, `DECISIONS.md` `011b5a34d1c0c70889b02edcef42d9ae5b06e90d`. Read, not edited: `.github/copilot-instructions.md` `e0abb1bca5dbdc4d344ab6976fee48047e89d2ac`. BF-1030 may move `PROGRESS.md`, `DECISIONS.md` and the ledger pair before this is built. If it moves either of the first two, the orchestrator re-runs the occurrence check of every SEARCH below, and any SEARCH that no longer occurs exactly once is a hard stop for the Architect.
**Tier:** STANDARD. The change is instruction text and one test file: it changes what the orchestrator does, not what any code does.
**Estimated tests (expected):** `tests/test_standing_orders_layout.py` goes from 34 collected cases to 44: 2 new functions, one of them parametrized over 9 planted cases. No new file, no config, no event type, no Python source.
**Numbers:** none is allocated. BF-1031 was allocated by the title of issue #1970 (open). `scripts/ad_ceiling.py` was not run, because nothing is minted.

**Tracker anchors.**
- `PROGRESS.md`: the title line `# ProbOS Progress` and the blank line after it. It occurs once, at line 1, so entries land at the top in landing order.
- `DECISIONS.md`: the heading `## Era V — Civilization (Phases 31-36)` and the blank line after it. It occurs once, at line 11. It contains an em dash; the SEARCH keeps it and the REPLACE repeats it byte for byte. The newest entry sits directly under it (BF-1009 at line 13), so this entry lands on top.
- The AD ledger pair is regenerated, not edited (section 4, step 3).

## 1. Problem

Issue #1970 reports that the orchestrator's last read of `d:/ProbOS/logs/session-log-status.json` was on 2026-11-27. The log then grew past its 400 MiB threshold for about two and a half days, across about 20 merges, and no trim request was written. Re-derived on `528a7064`:

| Issue claim | Re-derived | Verdict |
|---|---|---|
| The check runs only at a safe point, which needs nothing running | `orchestrator.agent.md:177`: "Read it at each **safe point**: a merge has just landed or the batch is parked, and no Builder, Reviewer, Architect consult, gate or CI watch is running." | **Confirmed** |
| An overlapped consult is often still running at the merge, so even a diligent check finds no safe point | `orchestrator.agent.md:24`: the next item's `--read-only` consult starts as an async shell before the current item's foreground wait, and is collected after the closure steps if it is still running | **Confirmed.** Nothing in the profile tells the orchestrator to withhold the consult when a trim is due |
| Progress comments do not report the log | The template at `orchestrator.agent.md:79-84` has four lines (`Progress`, `Phase`, `Left`, `Blocker`), and `:77` says "At most five lines" | **Confirmed.** The template has room for one more line |
| Nothing pins the post-merge check or the no-new-consult rule | `PROCEDURE` (`tests/test_standing_orders_layout.py:101-129`) pins the marker, both file paths and "Stopped for log trim"; no test pins when the file is read (section 11) | **Confirmed** |

The status file's fields, read live on the Captain's machine (`d:/ProbOS/logs/session-log-status.json`): `session_id`, `size_mib`, `threshold_mib`, `trim_due`, `checked_at`, `how_to_request`, `extra[]`.

## 2. Solution

One slice and one Builder milestone. Three edits to `.github/agents/orchestrator.agent.md`, then the guard in `tests/test_standing_orders_layout.py`:

1. **Session Log Trim** (the paragraph at `:177` and its step 1 at `:178`) owns all three rules:
   - (a) Read the file after every merge, even while an overlapped consult is still running, and also when the batch is parked, before each progress comment, and before starting a background consult or overlapped preparation.
   - (b) Each progress comment's `Log:` line states the file's `size_mib` and `trim_due`, or `unread` when the rule is skipped.
   - (c) While `trim_due` is `true`, start no new background consult or overlapped preparation; the current item or batch goes on to its merge or park.

   Step 1 now defines the safe point: after a merge or park with `trim_due` true, start nothing new, let whatever is running finish, and take steps 2 to 4 at the first moment nothing runs.
2. **Progress comments:** the template gains a fifth line, `Log: <size_mib> MiB, trim_due <true | false> (or: unread)`. The sentence "At most five lines" stays true and unedited.
3. **Overlap waiting with read-only preparation:** one pointer sentence, `Prepare nothing while a log trim is due (**Session Log Trim**).`, placed directly after the sentence that grants the preparation.
4. **The guard:**
   - The three rule texts join `PROCEDURE`, so the constitution must not repeat them.
   - A new checker, `_log_trim_problems(text) -> list[str]`, returns the labels of the rules a profile text breaks. Its live case asserts `[]`.
   - Its 9 planted cases each apply one or two edits to the live profile and must each be refused by exactly one rule.

**Rejected heavier designs:**
- **A new `**Trim check (BF-1031)**` paragraph beside the old one.** It would leave the old safe-point sentence contradicting the new rule.
- **Cancelling a running consult when the trim is due.** The answer would be lost, and the consult is read-only and bounded by the bridge timeout.
- **Stopping mid-item when the trim is due.** A trim between a build and its review leaves an unreviewed candidate to resume after a host restart. The old rule also trimmed only at a merge or park.
- **Restating the rule in `CLAUDE.md` or the constitution.** `CLAUDE.md` already points to **Delegation and Waiting** by name, and the duplicate-sentence detector forbids a copy.
- **A separate test file.** It would duplicate `_text`, `ORCHESTRATOR` and `PROCEDURE`, which the layout file already owns.

## 3. Decisions

None of these meets a "Still requires the Captain" condition. They weaken no control, are backward compatible and roll back with one revert.

**D1. Rule (a), when the file is read.**

| # | Option | Judgement |
|---|---|---|
| 1 | **Read after every merge (even while a consult runs), on a park, before each progress comment and before an overlapped consult; the trim steps wait for the first moment nothing runs** | A merge always produces a read, and the read before a consult lets rule (c) act before the next merge. A due trim then waits only for work started before it was seen |
| 2 | Keep the read at safe points only and rely on rule (c) | Rule (c) cannot act on a `trim_due` nobody has read. This is the failure the issue measured |
| 3 | Read before every delegation | Several reads per item for no gain over option 1; the file is rewritten only every 10 minutes |

**D2. Rule (c), what is withheld.**

| # | Option | Judgement |
|---|---|---|
| 1 | **No new background consult or overlapped preparation; the current item or batch goes on to its merge or park** | The only thing that can still be running at a merge is the overlapped consult: the WIP limit (`:24`) means no other item's Builder runs. Withholding it makes the next merge a safe point |
| 2 | Also stop the current item at once | Leaves a half-reviewed candidate across a host restart (section 2) |

**D3. Rule (b), the progress line.**

| # | Option | Judgement |
|---|---|---|
| 1 | **A fifth template line, `Log: <size_mib> MiB, trim_due <true | false> (or: unread)`. The rule that fills it lives in Session Log Trim, and the template carries only the line** | Keeps "At most five lines" true without editing it; the field names match the status file. Omissions become visible to the Captain on every issue |
| 2 | Add the log to the `Blocker:` line | Mixes two facts and hides a due trim behind "none" |
| 3 | Also report the HXI lane's `extra[]` | Out of this slice's scope: the watcher already toasts for it (#1970, comment of 2026-11-30 03:57Z) |

**D4. The guard.**

| # | Option | Judgement |
|---|---|---|
| 1 | **The three rule texts go in `PROCEDURE`, and one label-returning checker covers location, template and pointer, with planted cases from the live profile, each refused by exactly one rule** | `PROCEDURE` checks presence and absence from the constitution only: a rule moved to another section, or copied twice, passes it. The checker catches both and names the broken rule; the planted cases prove it refuses |
| 2 | `PROCEDURE` only | Misses a moved or copied rule, a missing template line and a missing pointer |
| 3 | Pin the whole Session Log Trim paragraph verbatim | Fails on any benign reword and pins sentences that are not controls |

**D5. Trackers.** One `PROGRESS.md` entry, one `DECISIONS.md` entry and the regenerated ledger pair. No `docs/development/roadmap.md` row: recent BFs (BF-1006, BF-1009, BF-1012) have none, so this follows the current practice. No crew name, thread id or live figure appears in any tracker line.

## 4. Milestone and gates

`PY` = `d:/ProbOS/.venv/Scripts/python.exe`. Run all commands from the repository root.
- **The Builder runs:** the focused commands below and the ledger commands.
- **The orchestrator runs:** the Diff Reviewer, the mutation rows (section 9) and the broad gate.

**M0.** Run `PY -m pytest tests/test_standing_orders_layout.py --collect-only -q -n 0` and record the count (expected 34).

**M1 (one milestone, three ordered steps).**
1. **Step 1, the guard first:** apply T-1 and T-2, then run `PY -m pytest tests/test_standing_orders_layout.py -q -n 0 -p no:randomly`.
   - **Expected:** `11 failed, 33 passed` (44 collected). The failures are `test_orchestrator_profile_carries_the_procedure` (missing needles), `test_log_trim_rules_hold_in_the_profile` (five labels: every label except `five-lines`) and all 9 `test_log_trim_checker_refuses_each_planted_case_by_one_rule[...]`, each at its first premise assert.
   - Every failure is an `AssertionError`, never an import error or an index error. Any other result is a hard stop for the Architect.
2. **Step 2, the profile:** apply O-1, O-2 and O-3 in that order, then run the focused command `PY -m pytest tests/test_standing_orders_layout.py "tests/test_run_test_gate.py::test_the_default_worker_count_is_the_measured_twelve" -q -n 0 -p no:randomly`.
   - **Expected:** `45 passed`. The second node is the only other test that reads the profile; it pins "the wrapper's default of 12 workers", which this slice does not touch.
3. **Step 3, the trackers:** apply P-1 and P-2 (`DATE` is already replaced by `2026-11-30` in them). Then run `PY -P scripts/gen_ad_ledger.py`, then `PY -P scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py -q -n 0`.
   - **Expected ledger movement, relative to the build base:** BF-1031 becomes `shipped`; the BF row of Ceilings, the BF `shipped` count and list, the BF Unaccounted list (the gap between the previous BF ceiling and BF-1031), the snapshot's `captured_at`, `head` and `subject_count`, and the line numbers in "Unparseable lines" that the `PROGRESS.md` entry shifts.
   - **Any changed row of another number is a hard stop for the Architect.**

**Final gate (the orchestrator's, once).** After the Diff Reviewer's findings are repaired and the reviewed tree is committed locally, run the mutation rows of section 9, then `PY scripts/run_test_gate.py --label bf1031 --receipt logs/gates/bf1031.receipt.json`.

**Harness rule.** No skip and no loosened assertion. A planted case that fails after step 2 goes back to the Architect, not to an edit of the checker.

**The Builder must not touch:**
- `.github/copilot-instructions.md`, `CLAUDE.md`, `.claude/agents/*`, `docs/development/roadmap.md`;
- any `src/`, `config/` or `scripts/` file, or any other test file;
- any `logs/` file;
- anything on the Captain's machine outside the repository (`trim-watch.ps1`, `ahp-continue.mjs`, `extra-sessions.json`);
- any other paragraph or section of the profile.

No vessel restart is needed. The orchestrator writes all commit and PR text.

## 5. Tests

All in `tests/test_standing_orders_layout.py`. Each reads the working copy through `_text` (LF, whatever the checkout's EOL).

| Case | Asserts |
|---|---|
| `test_orchestrator_profile_carries_the_procedure` (existing; three new needles) | The three rule texts are in the profile and not in the constitution |
| `test_log_trim_rules_hold_in_the_profile` (new) | Premise: each rule text is in `PROCEDURE`. Then `_log_trim_problems(live profile) == []` |
| `test_log_trim_checker_refuses_each_planted_case_by_one_rule[read-rule-reverted]` | The read sentence is replaced by the old wording, and only `post-merge-read` refuses it |
| `[read-rule-copied-elsewhere]` | A second copy of the read sentence before the section heading (in Stopping): only `post-merge-read` |
| `[read-rule-moved-out]` | The read sentence is removed from the section and placed before its heading (count 1, section count 0): only `post-merge-read`. `PROCEDURE` alone would pass this case |
| `[progress-rule-dropped]` | Only `progress-log-rule` |
| `[no-consult-rule-dropped]` | Only `no-new-consult` |
| `[template-line-reworded]` | The template keeps five lines but none starts with `Log: <size_mib> MiB, trim_due <true | false>`: only `template-log-line` |
| `[template-sixth-line]` | A sixth template line: only `five-lines` |
| `[five-lines-cap-raised]` | "At most five lines" becomes "At most six lines": only `five-lines` |
| `[overlap-pointer-dropped]` | Only `overlap-pointer` |

Each planted case first asserts that the live profile gives `[]`, and that each edit's old text occurs exactly once at the moment it is applied, so a planted case can never pass by editing nothing.

## 6. What this does NOT change

- **The rest of the trim procedure:** steps 2 to 4 of Session Log Trim (the addendum, `trim-request.json`, "Stopped for log trim"), the 30-minute staleness rule, and the paragraph "Within about 15 minutes ...".
- **The rest of Progress comments:** the clock, the two-hour cadence and the skip-when-unchanged rule.
- **The rest of the Overlap paragraph:** the async shell, the collection order and the WIP rule.
- **The Stopping section,** including its `**Session Log Trim**` pointer at `:169`.
- **The watcher on the Captain's machine,** and the HXI lane's log (`extra[]`).
- **The constitution, `CLAUDE.md`, the agent profiles, any runtime code or config.**

## 7. The contract

SEARCH text is LF. Every SEARCH occurs exactly once in its file on `528a7064` and starts at a line start (section 11). No SEARCH overlaps another, so the blocks of one file apply in label order. All SEARCH and REPLACE text is ASCII, except P-2, whose em dash is copied from the file. A label line names one file and sits directly above its `SEARCH:`.

### Step 1: the guard

**T-1** (`tests/test_standing_orders_layout.py`: three needles at the end of `PROCEDURE`; adds 3 lines).
SEARCH:
```
    "d:/ProbOS/logs/trim-request.json",
    "Stopped for log trim",
)
```
REPLACE:
```
    "d:/ProbOS/logs/trim-request.json",
    "Stopped for log trim",
    "Read it after every merge, even while an overlapped consult is still running",
    "Each progress comment's `Log:` line (**Progress comments**) states the file's `size_mib` and `trim_due`",
    "While `trim_due` is `true`, start no new background consult or overlapped preparation",
)
```

**T-2** (`tests/test_standing_orders_layout.py`: the checker and its cases, after `test_review_summaries_state_the_size_findings_count`. The SEARCH is that test's last line, and the REPLACE keeps it byte-identical).
SEARCH:
```
    assert "Size findings: <n>" not in _size_findings_paragraph(), "the count sentence is inside the pinned paragraph"
```
REPLACE:
```
    assert "Size findings: <n>" not in _size_findings_paragraph(), "the count sentence is inside the pinned paragraph"


# --- the log trim: read after every merge, stated in each progress comment, no overlap while due (BF-1031) -------

TRIM_SECTION_HEADING = "\n## Session Log Trim (Standing Order)\n"
TRIM_READ_RULE = "Read it after every merge, even while an overlapped consult is still running"
TRIM_PROGRESS_RULE = (
    "Each progress comment's `Log:` line (**Progress comments**) states the file's `size_mib` and `trim_due`"
)
TRIM_NO_CONSULT_RULE = "While `trim_due` is `true`, start no new background consult or overlapped preparation"
TRIM_RULES = (
    ("post-merge-read", TRIM_READ_RULE),
    ("progress-log-rule", TRIM_PROGRESS_RULE),
    ("no-new-consult", TRIM_NO_CONSULT_RULE),
)
PROGRESS_MARKER = "**Progress comments (Captain, 2026-10-15).**"
PROGRESS_LINE_CAP = "At most five lines"
PROGRESS_TEMPLATE_LINES = 5  # the number PROGRESS_LINE_CAP states
PROGRESS_LOG_LINE = "Log: <size_mib> MiB, trim_due <true | false>"
OVERLAP_MARKER = "\n**Overlap waiting with read-only preparation (Captain, 2026-10-14).**"
OVERLAP_POINTER = "Prepare nothing while a log trim is due (**Session Log Trim**)."
_FENCE = "`" * 3  # the Markdown code fence around the progress template
_PROGRESS_TEMPLATE = re.compile(r"[^\n]*\n\n" + _FENCE + r"text\n(.*?)\n" + _FENCE + r"\n", re.DOTALL)


def _paragraph_after(text: str, marker: str) -> str | None:
    """The text after ``marker`` up to the next blank line, or None unless the marker occurs exactly once."""
    if text.count(marker) != 1:
        return None
    return text.split(marker, 1)[1].split("\n\n", 1)[0]


def _log_trim_problems(text: str) -> list[str]:
    """The labels of the log-trim rules an orchestrator profile ``text`` breaks, in a fixed order.

    Session Log Trim owns three rules: each occurs once in the profile, inside that section. The progress
    template carries the Log line within the cap its paragraph states, and the Overlap paragraph points to the owner.
    """
    problems: list[str] = []
    section = ""
    if text.count(TRIM_SECTION_HEADING) == 1:
        start = text.index(TRIM_SECTION_HEADING) + len(TRIM_SECTION_HEADING)
        end = text.find("\n## ", start)
        section = text[start:] if end == -1 else text[start:end]
    for label, rule in TRIM_RULES:
        if text.count(rule) != 1 or section.count(rule) != 1:
            problems.append(label)
    lines: list[str] | None = None
    if text.count(PROGRESS_MARKER) == 1:
        template = _PROGRESS_TEMPLATE.match(text.split(PROGRESS_MARKER, 1)[1])
        if template is not None:
            lines = template.group(1).split("\n")
    if lines is None or not any(line.startswith(PROGRESS_LOG_LINE) for line in lines):
        problems.append("template-log-line")
    paragraph = _paragraph_after(text, PROGRESS_MARKER)
    over_cap = lines is None or len(lines) > PROGRESS_TEMPLATE_LINES
    if over_cap or paragraph is None or PROGRESS_LINE_CAP not in paragraph:
        problems.append("five-lines")
    overlap = _paragraph_after(text, OVERLAP_MARKER)
    if overlap is None or OVERLAP_POINTER not in overlap:
        problems.append("overlap-pointer")
    return problems


# Each planted case is the live profile after its edits (each old text occurs once when its edit is made), and
# exactly one rule refuses it: a checker that refused nothing would pass a broken profile, and one that refused
# for two reasons would name the wrong rule.
TRIM_PLANTED: tuple[tuple[str, tuple[tuple[str, str], ...], str], ...] = (
    ("read-rule-reverted", ((TRIM_READ_RULE, "Read it at each safe point"),), "post-merge-read"),
    (
        "read-rule-copied-elsewhere",
        ((TRIM_SECTION_HEADING, "\n" + TRIM_READ_RULE + ".\n" + TRIM_SECTION_HEADING),),
        "post-merge-read",
    ),
    (
        "read-rule-moved-out",
        (
            (TRIM_READ_RULE, "Read it at each safe point"),
            (TRIM_SECTION_HEADING, "\n" + TRIM_READ_RULE + ".\n" + TRIM_SECTION_HEADING),
        ),
        "post-merge-read",
    ),
    ("progress-rule-dropped", ((TRIM_PROGRESS_RULE, "Each progress comment states the log"),), "progress-log-rule"),
    (
        "no-consult-rule-dropped",
        ((TRIM_NO_CONSULT_RULE, "While `trim_due` is `true`, prepare as usual"),),
        "no-new-consult",
    ),
    ("template-line-reworded", ((PROGRESS_LOG_LINE, "Status: <size_mib> MiB"),), "template-log-line"),
    (
        "template-sixth-line",
        (("\nBlocker: <none, or one line>\n", "\nBlocker: <none, or one line>\nNext: <one line>\n"),),
        "five-lines",
    ),
    ("five-lines-cap-raised", ((PROGRESS_LINE_CAP, "At most six lines"),), "five-lines"),
    ("overlap-pointer-dropped", ((" " + OVERLAP_POINTER, ""),), "overlap-pointer"),
)


def test_log_trim_rules_hold_in_the_profile() -> None:
    """BF-1031 (#1970): the trim check ran only at a safe point, which needs nothing running, and an overlapped
    consult was often still running at a merge, so the check stopped for days. The profile reads the status file
    after every merge, states it in each progress comment and starts no overlapped work while a trim is due."""
    assert all(rule in PROCEDURE for _, rule in TRIM_RULES), "premise: the constitution check covers the trim rules"
    assert _log_trim_problems(_text(ORCHESTRATOR)) == []


@pytest.mark.parametrize(
    ("label", "edits", "refused_by"), TRIM_PLANTED, ids=[label for label, _, _ in TRIM_PLANTED],
)
def test_log_trim_checker_refuses_each_planted_case_by_one_rule(
    label: str, edits: tuple[tuple[str, str], ...], refused_by: str,
) -> None:
    planted = _text(ORCHESTRATOR)
    assert _log_trim_problems(planted) == [], "premise: the live profile keeps every log-trim rule"
    for old, new in edits:
        assert planted.count(old) == 1, f"premise of {label}: {old[:60]!r} does not occur exactly once"
        planted = planted.replace(old, new, 1)
    assert _log_trim_problems(planted) == [refused_by], f"{label} must be refused by {refused_by} alone"
```

### Step 2: the profile

**O-1** (`.github/agents/orchestrator.agent.md`: the pointer in Overlap waiting. The SEARCH is the first two sentences of the line at `:24`; the REPLACE keeps them and appends one sentence, so the rest of the line is untouched).
SEARCH:
```
**Overlap waiting with read-only preparation (Captain, 2026-10-14).** While the current item's Diff Reviewer or CI runs, you may prepare the next queue item read-only: its `--read-only` Architect consult and its Builder brief.
```
REPLACE:
```
**Overlap waiting with read-only preparation (Captain, 2026-10-14).** While the current item's Diff Reviewer or CI runs, you may prepare the next queue item read-only: its `--read-only` Architect consult and its Builder brief. Prepare nothing while a log trim is due (**Session Log Trim**).
```

**O-2** (`.github/agents/orchestrator.agent.md`: the fifth template line, after `:83`; adds 1 line inside the fence).
SEARCH:
```
Blocker: <none, or one line>
```
REPLACE:
```
Blocker: <none, or one line>
Log: <size_mib> MiB, trim_due <true | false> (or: unread)
```

**O-3** (`.github/agents/orchestrator.agent.md`: the Session Log Trim paragraph and its step 1, `:177-178`. Steps 2 to 4 and the paragraph after them are unchanged).
SEARCH:
```
**Session log trim (Captain, 2026-11-04).** On the Captain's machine a scheduled task writes `d:/ProbOS/logs/session-log-status.json` (in the main checkout, never a worktree's `logs/`) every 10 minutes with this session's log size. Read it at each **safe point**: a merge has just landed or the batch is parked, and no Builder, Reviewer, Architect consult, gate or CI watch is running. If the file is missing, or its `checked_at` is more than 30 minutes old, skip this rule. If its `trim_due` is `true`:
1. Start nothing new.
```
REPLACE:
```
**Session log trim (Captain, 2026-11-04).** On the Captain's machine a scheduled task writes `d:/ProbOS/logs/session-log-status.json` (in the main checkout, never a worktree's `logs/`) every 10 minutes with this session's log size. Read it after every merge, even while an overlapped consult is still running, and also when the batch is parked, before each progress comment and before starting a background consult or overlapped preparation. If the file is missing, or its `checked_at` is more than 30 minutes old, skip this rule. Each progress comment's `Log:` line (**Progress comments**) states the file's `size_mib` and `trim_due`, or `unread` when this rule is skipped. While `trim_due` is `true`, start no new background consult or overlapped preparation (**Overlap waiting with read-only preparation**); the current item or batch goes on to its merge or park. If `trim_due` is `true` after a merge or a park:
1. Start nothing new, and let what is still running finish (such as a consult started before the read): the first moment no Builder, Reviewer, Architect consult, gate or CI watch is running is the **safe point**, where steps 2 to 4 follow.
```

### Step 3: tracking

**P-1** (`PROGRESS.md`. `DATE` is replaced by 2026-11-30 in this text. The entry is 4 lines: head, two bullets, blank).
SEARCH:
```
# ProbOS Progress

```
REPLACE:
```
# ProbOS Progress

**BF-1031 (2026-11-30), #1970 -- the orchestrator reads the log-trim status after every merge, states it in each progress comment, and starts no overlapped work while a trim is due.**
- **Base.** Session Log Trim read `logs/session-log-status.json` only at a safe point, which needs nothing running, and an overlapped read-only consult was often still running at a merge; the check stopped, and the session log stayed past its threshold for days with no trim request.
- **Change.** `.github/agents/orchestrator.agent.md`: the file is read after every merge (even while a consult runs), on a park, before each progress comment and before an overlapped consult; while `trim_due` is true no background consult or overlapped preparation starts, and the safe point is the first moment nothing runs after the merge or park. The progress template gains a fifth line, `Log:`, and the Overlap paragraph points to the owner. `tests/test_standing_orders_layout.py` pins the three rules inside their section, the template line within the five-line cap and the pointer, with nine planted cases each refused by one rule. Text and tests only; the trim watcher on the Captain's machine is outside the repository. Contract `prompts/bf-1031-session-log-trim-rules.md`.

```

**P-2** (`DECISIONS.md`. `DATE` is replaced by 2026-11-30 in this text. The entry is 8 lines: heading, blank, five bullets, blank).
SEARCH:
```
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1031 -- the log-trim status is read after every merge and stated in each progress comment; no overlapped work starts while a trim is due (2026-11-30, #1970)

- *Scope.* `.github/agents/orchestrator.agent.md` (the Session Log Trim paragraph and its step 1, one line of the progress template, one sentence of Overlap waiting) and `tests/test_standing_orders_layout.py`. Contract `prompts/bf-1031-session-log-trim-rules.md`. The trim watcher on the Captain's machine is not in this repository.
- *D1, read after every merge.* Reading the status file is decoupled from the safe point, because a read is harmless while a consult runs. A due trim then holds new work, lets what runs finish, and takes the trim steps at the first moment nothing runs. Rejected: cancelling a running consult (its answer would be lost to the restart).
- *D2, no overlapped work while due.* The read before an overlapped consult lets the rule act before the merge, so the next merge is a safe point. The current item still goes on to its merge or park; stopping mid-item was rejected (a trim between a build and its review leaves an unreviewed candidate to resume).
- *D3, the progress comment and the guard.* A fifth template line, `Log: <size_mib> MiB, trim_due <true | false> (or: unread)`, keeps "At most five lines" true; Session Log Trim owns the rule and Overlap waiting holds a pointer. The three rule texts join `PROCEDURE`, and one checker asserts each occurs once and inside its section, the template line within the cap, and the pointer; nine planted edits of the live profile are each refused by exactly one rule.
- *Reversal.* Revert the commit. The watcher's escalation, on the Captain's machine, still nudges a session that misses the check.

```

**Ledger.** Section 4, step 3. The roadmap Bug Tracker is not edited.

## 8. Recorded limits

- **L1.** Text pins catch a rule that is dropped, moved, copied or reworded, not one that is ignored. Compliance becomes visible in the `Log:` line of every progress comment, and the watcher's escalation is the backstop.
- **L2.** The HXI lane's `extra[]` entry is not reported in progress comments (D3, option 3).
- **L3.** A progress comment skipped because nothing changed carries no `Log:` line; the after-merge read still runs.
- **L4.** A consult started before `trim_due` turned true delays the safe point by up to its remaining run, which the bridge timeout bounds.
- **L5.** The watcher's behaviour is verified on the Captain's machine (#1970, comment of 2026-11-30 03:57Z), not here.

## 9. Mutation rows (one edit each, on the built head; the orchestrator runs them as one campaign)

Profile rows. Every profile row also fails all 9 planted cases at their first premise. Only the primary failure is named.

| # | Edit (`.github/agents/orchestrator.agent.md`) | Must fail |
|---|---|---|
| P1 | `Read it after every merge, even while an overlapped consult is still running` becomes `Read it after every merge` | `test_orchestrator_profile_carries_the_procedure` (missing) and `test_log_trim_rules_hold_in_the_profile` (`['post-merge-read']`) |
| P2 | Move the sentence beginning `Read it after every merge` out of the paragraph into its own paragraph just before `## Session Log Trim (Standing Order)` | `test_log_trim_rules_hold_in_the_profile` (`['post-merge-read']`); `PROCEDURE` passes, which is why the checker exists |
| P3 | Delete the sentence beginning ``Each progress comment's `Log:` line`` | `test_orchestrator_profile_carries_the_procedure` and the live case (`['progress-log-rule']`) |
| P4 | Delete the sentence beginning ``While `trim_due` is `true`, start no new`` | `test_orchestrator_profile_carries_the_procedure` and the live case (`['no-new-consult']`) |
| P5 | Delete the template line `Log: <size_mib> MiB, trim_due <true | false> (or: unread)` | The live case (`['template-log-line']`) |
| P6 | Add a template line `Next: <one line>` after the `Log:` line | The live case (`['five-lines']`) |
| P7 | Delete ` Prepare nothing while a log trim is due (**Session Log Trim**).` | The live case (`['overlap-pointer']`) |
| P8 | Append the sentence beginning ``While `trim_due` is `true`, start no new`` to any paragraph of `.github/copilot-instructions.md` | `test_orchestrator_profile_carries_the_procedure` (repeated) and `test_no_sentence_is_duplicated_across_instruction_files` |

Test rows (`tests/test_standing_orders_layout.py`):

| # | Line | Edit | Must fail |
|---|---|---|---|
| T1 | `        if text.count(rule) != 1 or section.count(rule) != 1:` | becomes `        if section.count(rule) != 1:` | `test_log_trim_checker_refuses_each_planted_case_by_one_rule[read-rule-copied-elsewhere]` |
| T2 | the same line | becomes `        if text.count(rule) != 1:` | `[read-rule-moved-out]` |
| T3 | `    over_cap = lines is None or len(lines) > PROGRESS_TEMPLATE_LINES` | `> PROGRESS_TEMPLATE_LINES + 1` | `[template-sixth-line]` |
| T4 | `    if over_cap or paragraph is None or PROGRESS_LINE_CAP not in paragraph:` | becomes `    if over_cap or paragraph is None:` | `[five-lines-cap-raised]` |
| T5 | `    "Read it after every merge, even while an overlapped consult is still running",` (in `PROCEDURE`) | delete the line | `test_log_trim_rules_hold_in_the_profile` (its premise) |

## 10. Diff Reviewer: properties to verify

The consumer that must accept this change is the next orchestrator session, which reads the profile.

1. Each of the three rule texts occurs once in the profile, inside Session Log Trim. The only other profile changes are O-1's sentence and O-2's line, and no other paragraph's text changed.
2. No reading of the new text lets steps 2 to 4 run while a Builder, Reviewer, consult, gate or CI watch is running. No reading blocks the current item's own review, gate or CI because a trim is due.
3. The progress template has five lines, and "At most five lines" is unchanged.
4. On the base profile, `_log_trim_problems` returns five labels. Each planted case is refused by exactly the one label it names.
5. None of the three `PROCEDURE` needles is in `.github/copilot-instructions.md`.
6. The changed lines are ASCII (P-2's em dash is copied, not new). The only files changed are the four named files and the ledger pair.

## 11. Verified Against Codebase (2026-11-29; checkout at `528a7064`, read only)

```
git rev-parse HEAD HEAD:.github/agents/orchestrator.agent.md HEAD:tests/test_standing_orders_layout.py HEAD:PROGRESS.md HEAD:DECISIONS.md HEAD:.github/copilot-instructions.md
  528a7064... 64efbc3b... edd12f91... e5363171... 011b5a34... e0abb1bc...
wc -l .github/agents/orchestrator.agent.md tests/test_standing_orders_layout.py
  183, 681
grep -n "Overlap waiting with read-only preparation (Captain" .github/agents/orchestrator.agent.md
  24: **Overlap waiting with read-only preparation (Captain, 2026-10-14).** While the current item's Diff Reviewer or CI runs, you may prepare the next queue item read-only: its `--read-only` Architect consult and its Builder brief. ...
grep -n "Progress comments (Captain, 2026-10-15)\|At most five lines" .github/agents/orchestrator.agent.md
  77 (both; once each)
grep -n '^```\|^Blocker: ' .github/agents/orchestrator.agent.md
  79: ```text   83: Blocker: <none, or one line>   84: ```   (the profile's only fenced block)
grep -n "Session log trim\|safe point\|Start nothing new" .github/agents/orchestrator.agent.md
  177: **Session log trim (Captain, 2026-11-04).** ... Read it at each **safe point**: ...   178: 1. Start nothing new.
grep -n "## Session Log Trim (Standing Order)" .github/agents/orchestrator.agent.md
  175 (the last section; the file ends at 183)
grep -o "[^\x00-\x7F]" (line numbers) .github/agents/orchestrator.agent.md
  16, 34, 36, 88, 95, 102, 112, 118, 122, 156, 157 only: lines 24, 77-84 and 177-181 are ASCII
grep -n "PROCEDURE = (\|Stopped for log trim\|trim-request.json" tests/test_standing_orders_layout.py
  101, 127, 128
grep -n "the count sentence is inside the pinned paragraph" tests/test_standing_orders_layout.py
  646 (once)
grep -c "^def test_" tests/test_standing_orders_layout.py
  24 (two parametrized: 10 and 2 cases, so 34 collected, expected)
grep -n "^import re\|^import pytest\|^from __future__" tests/test_standing_orders_layout.py
  24, 27, 31
grep -n "^# ProbOS Progress" PROGRESS.md            -> 1 (count 1)
grep -n "^## Era V — Civilization" DECISIONS.md     -> 11 (count 1); 13: ### BF-1009 ... (newest entry first)
grep -n "add_argument\|--check" scripts/gen_ad_ledger.py   -> 781-782 (--check)
Glob tests/test_ad1184_ad_ledger.py                 -> exists
Read d:/ProbOS/logs/session-log-status.json         -> keys session_id, size_mib, threshold_mib, trim_due, checked_at, how_to_request, extra[]
gh issue view 1970                                  -> BF-1031, open; placement comment "in-repo part ... own PR straight after BF-1030 merges, gated full"
gh issue view 1967                                  -> BF-1030, OPEN
```

### Absence Verified (2026-11-29)

```
CLAIM: no test other than tests/test_standing_orders_layout.py pins Session Log Trim text
RUN:   rg -n "session-log-status|Session log trim|Session Log Trim|trim_due|safe point|trim-request" tests/
FOUND: test_standing_orders_layout.py:76, :125, :126, :127
HOLDS: yes

CLAIM: nothing in .github, docs, scripts, src, config, CLAUDE.md or the tracked agent files restates the safe-point rule
RUN:   rg -n "safe point|session-log-status|trim_due|Session Log Trim|log trim" over .github/**, docs/**, scripts/**, src/**, config/**, CLAUDE.md, .claude/agents/claude-*.md
FOUND: .github/agents/orchestrator.agent.md:169, :175, :177, :181 only
RUN:   the same pattern on .claude/agents/ directly (ripgrep skips the gitignored .claude/)
FOUND: nothing
HOLDS: yes

CLAIM: only two tests read the profile, and the other one pins no text this slice changes
RUN:   rg -l "orchestrator.agent" tests/ scripts/ src/
FOUND: tests/test_standing_orders_layout.py; tests/test_run_test_gate.py:269 (asserts "the wrapper's default of 12 workers"); scripts/run_test_gate.py:113 (a comment)
HOLDS: yes

CLAIM: the new rule texts and names do not exist yet
RUN:   rg -n "Read it after every merge|Prepare nothing while|start no new background consult" .github/ CLAUDE.md docs/development/ tests/
FOUND: nothing
RUN:   rg -n "Log: |MiB" .github/agents/orchestrator.agent.md
FOUND: nothing
RUN:   names _paragraph_after, _log_trim_problems, TRIM_, PROGRESS_MARKER, OVERLAP_, _FENCE in tests/test_standing_orders_layout.py (file read whole)
FOUND: none
HOLDS: yes

CLAIM: the prompt and a BF-1031 test file do not exist
RUN:   Glob prompts/bf-1031*, tests/test_bf1031*
FOUND: nothing
HOLDS: yes

CLAIM: recent BFs have no roadmap row (D5)
RUN:   rg -c "BF-1009|BF-1006|BF-1012" docs/development/roadmap.md
FOUND: 0
HOLDS: yes
```

## 12. Prior Art and Blind Spots

- **External prior art:** skipped. This is ProbOS-specific orchestration text (when a Copilot session reads a status file its own watcher writes), with no outside analogue worth a search. `docs/research/reference-projects.md` was not consulted for the same reason.
- **Internal:**
  - The 2026-11-04 Session Log Trim order and the 2026-11-26 Stopping order: kept, and only step 1 is redefined.
  - The AD-1359 follow-up's layout-pin idiom (marker, then the paragraph up to the next blank line): adopted.
  - The duplicate-sentence detector: the new sentences are unique, and the pointer is a short pointer.
- **Blind spots, decided:**
  - **A consult started before the trim fell due** delays the safe point: accepted and bounded (L4).
  - **A stale or missing file** gives `unread` and skips the rule, as before.
  - **What discards a correct `trim_due: true`:**
    - reading a worktree's `logs/` instead of the main checkout's: the existing text already forbids it;
    - the 30-minute staleness rule against a 10-minute writer: unchanged;
    - a progress comment skipped as unchanged (L3): the after-merge read still runs.
  - **`CLAUDE.md`'s "Overlap with read-only preparation" paragraph** points to **Delegation and Waiting** by name and inherits the pointer: considered, not edited.
  - **The HXI lane** (L2): considered, deferred to the watcher.

## 13. Acceptance criteria

1. Step 1 gives `11 failed, 33 passed`, and every failure is an `AssertionError`. Step 2 gives `45 passed` on the focused command.
2. Every mutation row of section 9 fails the named test.
3. The ledger check and `tests/test_ad1184_ad_ledger.py` pass, with no number's row changed except BF-1031's (section 4, step 3).
4. The orchestrator's broad gate passes with a receipt.
5. No file outside section 4's list changed. No other section or paragraph of the profile changed.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
