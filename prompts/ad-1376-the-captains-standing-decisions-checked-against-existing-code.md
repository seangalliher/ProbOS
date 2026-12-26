# AD-1376 (#1933): the Captain's standing decisions, checked against existing code

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 (v1.1: review round 1 found two rows counted as holding that were not shown to hold; see Revision 1)
**Status:** v1.1, ready for review round 2. Nothing was run by the Architect: every line, count and result comes from reading and searching. **Owning issue:** #1933 (AD-1376). This one slice meets its whole "Done when"; the main session ends the issue by hand after the merge. The authored part of each commit body ends with `Refs #1933.`; only the repository's standing attribution trailer follows it.
**Dependencies:** none.
**Base:** main `0de3187ce0a75d15fdab919a0b01e835b511f213`, read at `G:\tmp\pr-ad1377b`. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** AD-1376, existing. No new AD, BF or issue (ceiling today: AD-1435, from `git log --all`; not used).
**Decision:** consult `queue8` (2026-12-26): one documents-only slice; only decisions that constrain runtime behaviour; every break goes to an existing owner first. The Captain can overrule it.
**Kind:** documents only, three commits (contract, document and checklist line, trackers): one review, one gate, one PR.
**Size:** one new document, one new line in `prompts/review-criteria.md`, two tracker entries, the regenerated ledger pair. No code, configuration or test changes.
**Text:** all new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

On 2026-11-28 the qualification harness, built in April, was found to break three of the four trial rules the Captain set on 2026-10-20. Nothing had compared older code with the new decision. #1933 asks for a sourced list of the decisions that constrain behaviour, a result for each (holds, breaks, untestable today), an issue behind every break, and a line in the review checklist so the next decision reaches old code when it is made.

## 2. Decisions

**D1, where it lives.** `docs/development/standing-decisions-audit.md`, a hand-written document. It states its commit and its limits.

**D2, scope.** 24 decisions that a search and a read of the code can check: 13 hold, 9 break, 2 are untestable today. The rest (14 entries) are listed there as not examined, never as holding.

**D3, owners.** All 9 breaks have an existing owner, so no follow-up issue is filed. Three comments go on owners that do not yet name the exact lines (section 8).

**D4, the checklist line goes in section 8 of `prompts/review-criteria.md`,** right after "Consistency with prior art". That bullet already sends the reviewer to `DECISIONS.md` for precedent, so this is the same look-up one step further. Rejected: section 4, which is about what a prompt changes, not what it must respect; a new section, which is more weight than one question needs; the orchestrator's profile, which a prompt reviewer does not read.

**D5, no test.** Rejected: a test that pins the line numbers or parses the table. The numbers drift with every merge, so it would fail for reasons that say nothing about the decisions. The document tells the reader to search by name.

**D6, no generator and no code repair here.** Each repair belongs to its owner.

## 3. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `docs(audit): contract for the standing-decisions audit (#1933)` |
| C1 | Q-1, Q-2. Subject: `docs(audit): the Captain's standing decisions checked against the code, and a review line that keeps it current` |
| Checks | section 5, then the review |
| C2 | Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `docs(trackers): record the standing-decisions audit of #1933 and regenerate the ledger pair` |
| Gate | merge main first, one gate over the three commits, one PR |

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Each commit body ends with `Refs #1933.` The PR body ends the same way and uses no keyword that would end the issue; **the main session ends #1933 by hand after the merge**, once the comments of section 8 are posted. Put the date of C2 in its two placeholders. The PR paragraph carries 2026-12-26; change it only if C2 is committed on another day.

**If main moves before C1,** the document keeps its commit and date: it says what was checked and when. Do not edit its line numbers to match a later main.

**May not:** edit any product, configuration, standing-order or test file; change a line of the audit document while copying it.

**Hard stops (to the Architect):**
1. A SEARCH does not match exactly once.
2. The copied document's sha256 differs from the reviewed draft's.
3. An existing test needs a change to pass.
4. The review finds a row whose cited line does not do what the row says, and the result of that row would change.

## 4. Consumers

| Consumer | After this slice |
|---|---|
| a prompt reviewer reading `prompts/review-criteria.md` | one more question, with the file to open |
| an Architect recording a new Captain decision | adds a row in the same change |
| tests | none reads either file (section 10) |
| the documentation site | `mkdocs.yml` lists its pages by name and is not changed, so the document is not in the menu |

Captain boundary: none is met. No control, authority or default changes.

## 5. Focused checks, gate

- **F1 (C1):** `git diff --check`; the sha256 of the copied document equals the draft's; the diff of `prompts/review-criteria.md` is one added line.
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.

No test reads the new document or the checklist, so F2 covers the tracker files and the layout only. The many tests that name `docs/development/` each open other files there by name (`test_ad1184_ad_ledger.py`: the ledger pair, regenerated here; the rest: baselines, seams, `config-reference.md`, `stasis-census.md`, `nightly-gate.md` and the like, none changed here).

**Gate (main session):** `PY scripts/run_test_gate.py --label ad-1376 --receipt logs/gates/ad-1376.receipt.json`, at the count **Gate workers** sets, by the rules of **Selected gate status** in `.github/agents/orchestrator.agent.md`.

## 6. Review brief (GPT Diff Reviewer, round 2, delta)

"#1933 (AD-1376), round 2, a DELTA review of v1.1. Documents only (contract; the audit document and one checklist line; trackers); code read at main `0de3187ce`. Round 1 was NOT READY with three findings: SD-20 counted as holding although the tool loop does not wait for approval at tier 2; SD-25 counted as holding with callers untraced; no date in the PR paragraph. What changed: SD-20 is now a break owned by #2177, with new evidence and its source dated 2026-05-19; SD-25 left the table and is an entry under 'Not examined'; the counts went from 25 decisions (15 hold, 8 break, 2 untestable) and 13 not examined to 24 (13, 9, 2) and 14, in the document, the contract, the `PROGRESS.md` entry and the PR paragraph; the PR paragraph is dated 2026-12-26. Verify these properties. (a) SD-20: each cited line does what the text says; the ruling in `DECISIONS.md` (Wave 178 GATE 1, and AD-745) says what the row says and has that date; the text separates what the ruling names (click, type, drag) from what it does not name (`goto`); #2177 is not finished and covers the subject. (b) The SD-25 entry claims no more than was read, each cited line is right, and no other sentence still counts the decision as holding. (c) The counts agree with the table, the evidence section and the not-examined list, and with each other in all places; every break names an owner. (d) The tracker entries and the PR paragraph carry the commit date and claim no more than the diff does. (e) Nothing outside these changes differs from the round 1 tree. Round 1 verified the other eight breaks, SD-2 and SD-11, the other sources and dates, SD-5, SD-10, SD-18 and SD-19, the negative searches and the checklist line; do not repeat them. For each finding give severity, reach, and a size tag where it applies. Declared limits, not findings: line numbers are for the stated commit and will drift; the not-examined list is incomplete by its own statement. Out of scope: repairing any break, the wording of the decisions, and whether `goto` should need approval, which is the Captain's to say. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 7. Implementation

### Q-1: `docs/development/standing-decisions-audit.md` (new file, copied whole)

Source: `D:\ProbOS-worktrees\draft-main\docs\development\standing-decisions-audit.md`. Copy the file byte for byte. It is not repeated here, so that one text exists; the orchestrator records its sha256, size and line count when it takes the draft, and F1 compares them.

### Q-2: `prompts/review-criteria.md` (base `:72-73`, section 8; one added line)

SEARCH:
```markdown
Check DECISIONS.md for precedent.
- **Rollback path:**
```
REPLACE:
```markdown
Check DECISIONS.md for precedent.
- **Standing decisions of the Captain:** Does the prompt touch code named in `docs/development/standing-decisions-audit.md`, or record a new Captain decision that constrains what the running ship does? A decision whose code is touched must still hold afterwards. A new decision gets its row in the same change: source and date, the existing code found by a search, and holds, breaks (with the issue that owns it) or untestable today. (#1933)
- **Rollback path:**
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1933 (YYYY-MM-DD), AD-1376 -- the Captain's standing decisions are listed and checked against the code.**
- **Cause.** Older code was never compared with a new decision. The qualification harness, built in April, broke three of the four trial rules of 2026-10-20, and it was noticed five weeks later.
- **Change.** `docs/development/standing-decisions-audit.md` lists 24 decisions that constrain what the running ship does, each with its source and the code read at main `0de3187ce`: 13 hold, 9 break, 2 cannot be tested today. Each break names the existing issue that owns it. What was not examined is listed there too. `prompts/review-criteria.md` section 8 now asks about standing decisions. Contract `prompts/ad-1376-the-captains-standing-decisions-checked-against-existing-code.md`.
- **Unchanged.** Code, configuration, standing orders and tests. No break is repaired here.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1933 -- AD-1376: a decision that constrains behaviour is checked against existing code when it is made (YYYY-MM-DD, #1933)
- **The rule.** A new Captain decision that constrains what the running ship does gets a row in `docs/development/standing-decisions-audit.md` in the change that records it. The row says whether existing code holds, breaks or cannot be tested, and names the issue that owns a break.
- **Three results, and a fourth list.** A decision that was not checked is listed as not examined. It is never counted as holding.
- **The price.** The document is written by hand and its line numbers age. It states the commit it was checked at.
- **Rejected.** A test over the table, which would fail on moved lines and say nothing about the decisions; a new issue for the breaks, since each has an owner.

```

## 8. After the merge (main session; no commit)

1. Post three comments. Two are given in full by the Architect's answer to request `d1933`: on #1929 (the Ward Room probes post in the Captain's name with no notice, SD-1 and SD-4) and on #1750 (the honest-absence cue is off as committed, SD-7). The third is given in full by the answer to request `r1ad1376`: on #2177 (the tool loop runs tier-2 browser actions without approval, SD-20).
2. Then end #1933 by hand, with a comment that names the document and the PR.

## 9. Acceptance criteria

- [ ] Q-1 copied byte for byte; Q-2, Q-K1 and Q-K2 each matched once.
- [ ] The list and the results are in the repository, each decision with its source.
- [ ] Every break names an owning issue; the three comments of section 8 are posted.
- [ ] `prompts/review-criteria.md` section 8 holds the new line and no other change.
- [ ] The diff holds this contract, the document, the checklist and the four tracker files, and nothing else.
- [ ] F1 and F2 green; `--check` passes; the trackers carry the commit date and none of the status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 4 `Q-` headings in document order (Q-1, Q-2, Q-K1, Q-K2): 1 whole-file copy with no block, and 3 SEARCH/REPLACE blocks (`prompts/review-criteria.md` 1, `PROGRESS.md` 1, `DECISIONS.md` 1). Paths per commit: C0 1; C1 2; C2 4. Placeholders: the date in C2 (2). New tests 0; changed tests 0; mutants 0. F2: 2 test files.

**PR paragraph:**

> **AD-1376 (#1933, 2026-12-26): the Captain's standing decisions, checked against the code.** Older code was never compared with a new decision, which is how the April qualification harness came to break the trial rules of 2026-10-20 unnoticed. `docs/development/standing-decisions-audit.md` now lists 24 decisions that constrain what the running ship does, with sources and the code read at main `0de3187ce`: 13 hold, 9 break and 2 cannot be tested today. Every break names the existing issue that owns it, and what was not examined is listed. The prompt review checklist asks about standing decisions from now on. Documents only: no code, configuration or test changed, and no break is repaired here. Refs #1933.

**Not changed:** any product code, setting, standing order or test; the owner issues' scope and order; `mkdocs.yml`; `docs/development/roadmap.md`.

## 10. Verified Against Codebase (2026-12-26; main `0de3187ce`, read at `G:\tmp\pr-ad1377b`)

The evidence for each decision is in the audit document. For the blocks here:

```
git rev-parse origin/main                               0de3187ce0a75d15fdab919a0b01e835b511f213
grep "Check DECISIONS\.md for precedent|\*\*Rollback path:\*\*" prompts/review-criteria.md
  72 (ends with the first text), 73 (starts with the second)     (the anchor of Q-2, once)
grep "Phases 31-36\)" DECISIONS.md                      11          (the anchor of Q-K2, once)
Read PROGRESS.md:1-6                                    1: # ProbOS Progress, 2: empty   (the anchor of Q-K1)
grep "_STATUS_PATTERNS" scripts/gen_ad_ledger.py        137, 191
grep "development/" mkdocs.yml                          a hand-written menu, 89 and after
```

**Absence Verified**

```
CLAIM: no test and no code reads prompts/review-criteria.md or names the new document
RUN:   Grep "review-criteria|review_criteria|standing-decisions" over tests, scripts, src, .github, ui/src
FOUND: scripts/wave-orchestrator.ps1:518, text of a printed instruction
HOLDS: yes, for those directories

CLAIM: no test walks docs/development for every markdown file
RUN:   Grep for glob, rglob and iterdir calls with .md or docs in tests (first 40 lines of output)
FOUND: temporary record stores, .claude/agents and the agent profiles; none on docs/development
HOLDS: yes, for calls written on one line

CLAIM: the committed configuration sets none of the settings the document calls defaults
RUN:   Grep "recall_confidence_gating_enabled|session_notice_enabled|eviction_disposition|cross_agent_recall_enabled|shadow_enabled" config/
FOUND: nothing
HOLDS: yes

CLAIM: no document like this exists already
RUN:   Glob "prompts/ad-1376*", "docs/development/standing-decisions*", "docs/development/*audit*"; GitHub search "standing decisions audit"
FOUND: docs/development/commercial-boundary-audit-guide.md, another subject; no issue
HOLDS: yes
```

**Owner searches for the breaks** (GitHub, both states):

```
"_send_chain_probe", "communication_benchmarks", "Hull Integrity Scan"   no issue. The rules' owner is #1929; the S1
                                                                         contract of #1929 leaves this path to a later slice
                                                                         (prompts/ad-1374-s1-session-notice.md:2060)
"recall_confidence_gating_enabled"                                       #1750, and #988 and #987, both finished
"user_input[:200]", "content_preview"                                    #2116, items X1 and X2
free time, reaction ceiling                                              #1974, #1975 (epic #1972)
the stop's two missing parts                                             #1595, #1601
trial episodes labelled                                                  #1123, comment 7904618212
"browser" in titles; "goto browser approval tier"; "AD-1153 OR AD-745";  #2177 (Amendment 2 changes this ruling for desktop
  "tier-2 browser ACK Captain click type"                                jobs and has a section on the browser). Not #1722: it
                                                                         covers agent-work calls, not a conversation. #1080
                                                                         (AD-1153, the loop's browser offer) is finished
```

## 11. Prior Art and Blind Spots

**Internal:** `docs/development/stasis-census.md` (AD-1375) is a hand-written census kept by a test; its test counts lines a search finds, which fits a census of code and not a table of decisions (D5). The Constitution lint proposed in #2079 would make SD-11 testable. **External:** no search; this compares one repository with its own decisions.

**Blind spots considered.** A default is not the Captain's vessel: the document says "as committed", and SD-7 may differ there. A decision nobody wrote on GitHub or in the repository is not in the list. Considered and left out: checking the live vessel's configuration, which is a live read and not this slice.

## Revision 1 (v1.1, 2026-12-26, after review round 1)

Round 1 was NOT READY with three findings. Each was checked on the code at `0de3187ce`, and each holds.

| Finding | Result |
|---|---|
| 1, SD-20 | **Now a break, owner #2177.** The gate admits everything below tier 3 (`agentic_dispatch.py:1286-1289`) and `BrowserTool` asks only at tier 3 (`tool.py:863-866`). The review named `goto`. The stronger case is an agent with a grant of the browser, which clicks and types at tier 2 with no approval; the ruling names those actions. The way that does wait is off as committed (`config/system.yaml:1549`), which v1 did not say. The source also has a date, 2026-05-19, in its wave heading. |
| 2, SD-25 | **Moved to "not examined".** The Oracle callers were listed, but whether a crew tool can reach `GET /api/oracle` was not established, and episodic memory has ship-wide readers outside the Oracle. Settling it needs a census of those readers, which is more than this slice. |
| 3, PR paragraph | Dated 2026-12-26. |

**Counts:** 25 decisions (15 hold, 8 break, 2 untestable) and 13 not examined became 24 (13, 9, 2) and 14.

**Why v1 was wrong.** Both rows stated a limit that decided the result and still counted as holding. A limit that could change the result is now either checked or moves the decision to "not examined".

**Unchanged:** Q-2, Q-K2, the commit order, the focused checks, the gate, and every other row of the document.
