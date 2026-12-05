# BF-1013 S1 (#1900): the lookup-claim guard passes over a claim inside a clause about another time (`when`, `once`, `after`, `before`, `until`, `till`, `as soon as`)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04
**Status:** ready to build.
**Base:** `origin/main` at `164a9db5`, branch `feat/bf-1013-s1-lookup-claim-20261205`.
**Dependencies:** none. AD-1358 S2's contract (`prompts/ad-1358-s2-lookup-claim-trace.md`) owns the guard; this slice changes one of its regexes.
**Estimated tests:** 18 new parametrized rows across 4 test functions (2 of them new), one file.
**Shape:** two commits (C1 code and tests, C2 trackers and ledger pair), one Diff Reviewer round, one receipted broad gate, one PR with `Refs #1900` (not `Closes`). No new number: S1 is a slice of BF-1013, so `scripts/ad_ceiling.py` was not run.

## 1. Problem and decision (settled in consult b1013; not reopened)

- **Defect.** Ezri's reply on a turn with an empty tool record, "...the prepared answers show how I sound when I've checked my records, and the unscripted ones show how I handle a gap in them.", got `LOOKUP_DISCLOSURE` appended. `_CLAIMS` matches "I've checked my records" (`lookup_claim.py:34-45`); `_NOT_A_CLAIM_BEFORE` (`:162-164`) reads only the word directly before the match and knows `if|whether|unless|have|had|did|not|never|n't`, not `when`.
- **Decision.** Add `whenever`, `when`, `once`, `after`, `before`, `until`, `till` and `as soon as` to `_NOT_A_CLAIM_BEFORE`. The look-back window stays 16. AD-1358 S2's rule stands: the record decides, the wording only selects which turns get a sentence (`lookup_claim.py:3-6`), so a missed match costs a true sentence, never a false one.
- **Recorded limit.** A past-tense lookup inside one of these clauses ("After I've checked the records, I found two entries.") is passed over too. That is the same trade-off `if` already makes. It gets its own named test (section 4, T4) and a DECISIONS bullet, so it is pinned as a choice, not a side effect.
- **Words not added**, so that real claims stay found: `as` ("As I checked the records, I found two entries."), `since`, `while`. Each starts a past-tense claim more often than a conditional one.
- **Window stays 16.** The pattern is anchored at `\s+$` (`:163`), so the window only has to hold the last word or phrase, its trailing whitespace and one character before it for `\b`. Case: "I will tell you as soon as I've searched the logs.". The 16 characters before "I've" are `" you as soon as "`. `\bas\s+soon\s+as\s+$` matches, and `\b` sees the space before "as". "as soon as " is 11 characters, so 5 spare. Widening to 20 would only help when the phrase plus its whitespace runs past 15 characters (for example `as soon as` then a line break and indentation). No reply in the tests or the issue has that shape, and a miss there appends a true sentence. Mutation M3 (section 5) holds the window at least 11.

**Heavier designs rejected:**
- Scope to the end of the clause or sentence (ConText-style, section 10). This would also pass over "When I sound sure, I've checked the records" and other true claims, and it needs clause parsing that the record-decides rule does not need.
- Check earlier turns' tool records. That is S2's pattern (section 9), not this defect.
- The issue's optional second check, which would keep a time clause followed by a finding clause ("...I found..."). Rejected. Under the record-decides rule the limit only loses a true sentence, and a finding-clause check would select habitual and future text again ("when I've checked my records I usually find a gap").

## 2. Roles, preconditions and stops

**Preconditions** (the Builder records each one): `git rev-parse HEAD` is `164a9db5...` or a descendant whose `git diff 164a9db5 HEAD -- src/probos/cognitive/dm/lookup_claim.py tests/test_ad1358_s2_lookup_claim.py` is empty. The orchestrator confirms that no other lane's broad gate is running before the Builder's first pytest.

**The Builder may:** edit `src/probos/cognitive/dm/lookup_claim.py` (section 3 only) and `tests/test_ad1358_s2_lookup_claim.py` (section 4 only); apply P-T1 and P-T2; run the focused command, the mutation rows and the ledger trio; stage named paths.
**The Builder may not:** edit any other file; change `_CLAIMS`, `_MEMORY_AFTER`, `LOOKUP_DISCLOSURE`, the window `16` or `reply_pipeline.py`; edit an existing test row; run the broad gate; commit or push (the orchestrator does that); `git add -A`.

**Hard stops** (keep the files and report): a precondition fails; B1's red set is not exactly the 13 ids in section 4; any existing row turns red after B2; an end-to-end row's `response_text` differs from the reply for any reason other than the disclosure; a ledger diff other than the one section 6 expects.

## 3. C1 source: `src/probos/cognitive/dm/lookup_claim.py`

SEARCH (`:161-164`):
```python
#: A word directly before the match that makes it conditional, a question or a negation.
_NOT_A_CLAIM_BEFORE = re.compile(
    r"(?:\b(?:if|whether|unless|have|had|did|not|never)|n" + _APOS + r"t)\s+$", re.IGNORECASE,
)
```
REPLACE:
```python
#: A word directly before the match that makes it conditional, a question or a negation, or a time word that puts
#: the lookup in a clause about another time ("how I sound when I've checked my records", BF-1013, #1900). A
#: past-tense lookup in such a clause ("After I checked the records, I found two") is passed over too, the
#: trade-off ``if`` already makes: the wording only selects, so a miss costs a true sentence, never a false one.
#: ``as``, ``since`` and ``while`` are left out: they start real claims more often than not.
_NOT_A_CLAIM_BEFORE = re.compile(
    r"(?:\b(?:if|whether|unless|have|had|did|not|never"
    r"|whenever|when|once|after|before|until|till|as\s+soon\s+as)|n" + _APOS + r"t)\s+$",
    re.IGNORECASE,
)
```
Notes: the `n't` branch and `_APOS` (`:31`, `['\u2019]`) do not change. `whenever` comes before `when` only for readability, because the anchored `\s+$` forces the right alternative either way. The leading `\b` covers every new word, so "Still" does not match `till` and "Thereafter" does not match `after` (rows G3 and G4). No docstring changes: neither the module docstring (`:1-14`) nor `find_lookup_claim`'s (`:172`) lists the look-back words.

## 4. C1 tests: `tests/test_ad1358_s2_lookup_claim.py` only

**T1, add to `test_claim_wording_is_found`** (after the `curly-ive` row, `:83`). These are guards: they pass before and after the fix.
| id | text | expected |
|---|---|---|
| G1 `issue-ive-checked` | `"I've checked my records and found two entries."` | `"checked my records"` |
| G2 `issue-checked` | `"I checked the records and found nothing."` | `"checked the records"` |
| G3 `still-is-not-till` | `"Still I checked the records: two entries."` | `"checked the records"` |
| G4 `thereafter-is-not-after` | `"Thereafter I searched the archive."` | `"I searched"` |

**T2, add to `test_wording_that_is_not_a_claim_is_not_found`** (before the `empty` row, `:106`). Every row except N10 fails on the unfixed code:
| id | text |
|---|---|
| N1 `when-ezri` | `"\u2026the prepared answers show how I sound when I've checked my records, and the unscripted ones show how I handle a gap in them."` |
| N2 `whenever` | `"Whenever I've searched the archive, I say so."` |
| N3 `once-issue` | `"Once I have searched the logs I will tell you."` |
| N4 `once-curly` | `"Once I\u2019ve searched the archive, I\u2019ll tell you."` |
| N5 `after` | `"After I've looked it up, I'll tell you."` |
| N6 `before` | `"I can't say before I've searched the records."` |
| N7 `until` | `"I can't say until I've checked the records."` |
| N8 `till` | `"Hold on till I've queried the archive."` |
| N9 `as-soon-as` | `"I will tell you as soon as I've searched the logs."` |
| N10 `if-issue` (guard) | `"If I've checked my records, I will say so."` |

**T3, new end-to-end test** (after `test_a_lookup_claim_on_a_turn_that_called_no_tool_is_disclosed`, `:70`). It uses the same builder as that test, so that test is its control:
```python
#: BF-1013 (#1900): a lookup in a clause about another time. The first is Ezri's reply (2026-11-28).
_ANOTHER_TIME = [
    pytest.param("\u2026the prepared answers show how I sound when I've checked my records, and the unscripted ones "
                 "show how I handle a gap in them.", id="ezri-when"),
    pytest.param("Once I have searched the logs I will tell you.", id="once"),
]


@pytest.mark.parametrize("reply", _ANOTHER_TIME)
def test_a_lookup_in_a_clause_about_another_time_leaves_the_reply_unchanged(reply, caplog) -> None:
    caplog.set_level(logging.WARNING, logger=_LOGGER)
    episodic = _CapturingEpisodicMemory()
    ctx = _ctx_for_turn(_agentic_result([]), reply, runtime=_runtime(episodic=episodic))
    assert ctx.tool_invocations == ToolInvocations(), "premise: the route rebuilt an empty record, not None"

    asyncio.run(DmReplyPipeline(ctx).run())

    assert ctx.response_text == reply
    assert DmReplyPipeline(ctx).build_response()["response"] == reply
    assert episodic.stored[0].outcomes[0]["response"] == reply
    assert not any("lookup-claim check" in r.getMessage() for r in caplog.records)
```

**T4, new test for the recorded limit** (after `test_wording_that_is_not_a_claim_is_not_found`, `:109`):
```python
@pytest.mark.parametrize("text", [
    pytest.param("After I've checked the records, I found two entries.", id="after-past"),
    pytest.param("When I checked the records, I found two entries.", id="when-past"),
])
def test_a_past_lookup_in_a_time_clause_is_passed_over(text) -> None:
    """BF-1013's recorded limit (DECISIONS.md, #1900): the look-back cannot tell a past-tense time clause from a
    conditional one, so it passes over both, the trade-off ``if`` already makes. The record still decides; a miss
    costs a true sentence, never a false one."""
    assert find_lookup_claim(text) is None
```

**The 13 ids that must be red on the unfixed code (B1):** N1 to N9; `ezri-when` and `once` of T3; `after-past` and `when-past` of T4.
**Existing rows stay as they are.** The new words appear in existing rows only after a claim: `checked-logs` (`:78`, "...the logs before answering.") and `block-after-stray-opener` (`test_ad1358_s2_a2_repairs.py:275`). The look-back reads only `masked[start-16:start]` (`:177`), so neither changes. `:221` ("Ready when you are.") holds no claim.

## 5. Builder milestones (paste every summary line)

All from the worktree root, using `P = d:/ProbOS/.venv/Scripts/pytest.exe`.
| # | Step | Command | Expect |
|---|---|---|---|
| B1 | Section 4 only (source untouched) | `$P tests/test_ad1358_s2_lookup_claim.py -q -n 0 -rf` | exactly the 13 ids of section 4 fail; every other test passes |
| B2 | Section 3 | `$P tests/test_ad1358_s2_lookup_claim.py tests/test_ad1358_s2_a2_repairs.py tests/test_ad1285_write_claim_guard.py -q -n 0` | all green; record the summary line |
| B3 | Mutations, each applied alone, run, then reverted (`git diff --stat` afterwards shows only C1's two files) | M1: delete `\|as\s+soon\s+as`. M2: delete the `\b` before `(?:if\|`. M3: change `- 16` to `- 10` at `:177`. Run `$P tests/test_ad1358_s2_lookup_claim.py -q -n 0 -rf` each time | M1: `as-soon-as` red. M2: `still-is-not-till` and `thereafter-is-not-after` red. M3: `as-soon-as` red. Each mutant red, or **stop** |
| B4 | After revert | B2's command again | green, same counts as B2 |
| L1-L4 | After P-T1 and P-T2 | section 6 | as stated |

B3 is the campaign of record. Base tree `164a9db5`; the Builder records `sha256` of `lookup_claim.py` and of the test file at B4. A reviewer whose files have the same hashes does not run it again. If `lookup_claim.py` differs, rerun M1 to M3; if only the test file differs, rerun the mutant whose rows changed.

## 6. C2 trackers: `PROGRESS.md`, `DECISIONS.md` and the ledger pair

**Heading and subject rule.** BF-1013 must not read as shipped until S2. A `DECISIONS.md` heading whose first token is `BF-1013` is recorded as shipped (`gen_ad_ledger.py:207-220`; markup, including `#`, is stripped first, `:122`). A commit subject whose head is `BF-1013` counts as shipped too (`:331-335`, `classify` rule 3 at `:452`, `:472`). So:
- the DECISIONS heading starts `### #1900 S1 --`;
- commit subjects and the PR title start `#1900 S1:`;
- the PROGRESS head starts `**BF-1013 S1` and puts `open` inside its first 120 characters (`_HEAD_WINDOW`, `:139`; the `OPEN` pattern, `:131`), with none of `closed|shipped|staged|landed|deferred|retired|superseded`. BF-1013 then resolves `allocated-open` from a tracker head marked open.

Fill `<date>` with the commit date. There are no other placeholders.

**P-T1** (`PROGRESS.md`). SEARCH is `:1-3` at the base. If main has moved, use the newest entry's first line and repeat it in REPLACE.
SEARCH:
```
# ProbOS Progress

**BF-1037 S4 (2026-12-04), #2029 -- uv.lock moves filelock 4.2.1 -> 4.3.0 for Dependabot alerts 524 to 553 (25 low, 5 medium); a lock-only slice; #2029 stays open for tar and dompurify.**
```
REPLACE:
```
# ProbOS Progress

**BF-1013 S1 (<date>), #1900 -- open, slice 1 of 2: the lookup-claim guard passes over a claim inside a clause about another time.**
- **The change.** `_NOT_A_CLAIM_BEFORE` (`cognitive/dm/lookup_claim.py`) gains `when`, `whenever`, `once`, `after`, `before`, `until`, `till` and `as soon as`; the look-back stays 16 characters. Ezri's "how I sound when I've checked my records" no longer gets the empty-record sentence. AD-1358 S2's rule is unchanged: the record decides, the wording only selects.
- **Recorded limit.** A past-tense lookup in such a clause ("After I've checked the records, I found two entries.") is passed over too, as `if` already does; a named test holds it.
- **Next.** S2: a reply that reports an earlier turn's lookup. #1900 stays open. Contract `prompts/bf-1013-s1-lookup-claim-conditionals.md`.

**BF-1037 S4 (2026-12-04), #2029 -- uv.lock moves filelock 4.2.1 -> 4.3.0 for Dependabot alerts 524 to 553 (25 low, 5 medium); a lock-only slice; #2029 stays open for tar and dompurify.**
```

**P-T2** (`DECISIONS.md`). SEARCH is `:11-13` at the base, with the same rule if main has moved.
SEARCH:
```
## Era V — Civilization (Phases 31-36)

### #2029 S4 -- BF-1037: filelock 4.3.0 in uv.lock, a lock-only slice (2026-12-04, #2029)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### #1900 S1 -- BF-1013: time words before a lookup claim select no disclosure (<date>, #1900)

- *Scope.* `_NOT_A_CLAIM_BEFORE` in `cognitive/dm/lookup_claim.py` gains `when`, `whenever`, `once`, `after`, `before`, `until`, `till` and `as soon as`. Contract `prompts/bf-1013-s1-lookup-claim-conditionals.md`.
- *Rule kept.* AD-1358 S2: the turn's tool record decides; the wording only selects which turns get the sentence, so the sentence stays true of every turn it is appended to.
- *Recorded limit.* A past-tense lookup in a time clause ("After I've checked the records, I found two entries.") goes undisclosed, the trade-off `if` already makes. A miss costs a true sentence, never a false one. `as`, `since` and `while` are not added because they start real claims.
- *Window.* Kept at 16 characters. The pattern is anchored at the end, so only the last word or phrase must fit, and "as soon as " is 11.
- *Next.* S2 (a reply reporting an earlier turn's lookup) closes #1900.

### #2029 S4 -- BF-1037: filelock 4.3.0 in uv.lock, a lock-only slice (2026-12-04, #2029)
```

**Ledger pair** (in C2):
1. L1: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py` (not `--online`); stage `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` as written.
2. L2: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check` exits 0.
3. L3: `$P tests/test_ad1184_ad_ledger.py -q -n 0` is green.
4. L4: `git diff -- docs/development/open-ads-report.md` shows only:
   - a new `BF-1013` row in "Allocated and open", labelled from the tracker head marked open;
   - BF `allocated-open` 12 to 13 (`:49`) and "60 numbers" to 61 (`:57`);
   - the `git log` provenance line (`:38`);
   - the BF free-number line (`:160`, "**BF** (377): ..."), which loses 1013 once an authority mentions it (`(376)`, `1013-1029` becomes `1014-1029`); found when the Builder ran the generator, which the bridge could not;
   - line shifts.
   BF `shipped` stays 649 (`:53`), and no `BF-1013` line reads `shipped`. Anything else is a **stop**. BF-1013 is absent from the report at the base: the pinned issue snapshot predates #1900 (`:41`).

**Commits** (orchestrator; run `git diff --cached --stat` before each and stop on an unexpected file with more than 200 deletions):
- C1: `lookup_claim.py` and `tests/test_ad1358_s2_lookup_claim.py`. Subject: `#1900 S1: the lookup-claim guard passes over time words before a claim (Refs #1900)`.
- C2: `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Subject: `#1900 S1: the trackers and the ledger pair (Refs #1900)`.

## 7. Review, gate and PR (orchestrator)

**Diff Reviewer, one round on C1 and C2.** The consumers are `step_4m_write_claim_guard` (`reply_pipeline.py:2485-2500`) and the AD ledger test. Properties to verify:
1. The C1 source diff is confined to `lookup_claim.py:161-164`. `_CLAIMS`, `_MEMORY_AFTER`, `_mask_quoted`, `LOOKUP_DISCLOSURE` and the `- 16` window at `:177` are byte-identical to the base.
2. Every claim shape in the existing rows of `test_claim_wording_is_found`, `test_an_unquoted_claim_beside_a_fence_or_quote_is_found`, `test_a_fence_ends_only_on_its_own_kind_and_length`, `test_a_claim_quoted_over_several_lines_leaves_the_reply_unchanged` (`unquoted-control`) and the `_LIVE` end-to-end rows is still found. No existing row was edited or removed.
3. Each new word has at least one row in T2 that fails without it. `\b` and the window are each held by a row (B3's record).
4. No phrase of `decomposer._CAPABILITY_GAP_RE` (`decomposer.py:52`) is affected: `LOOKUP_DISCLOSURE` is unchanged, and `test_ad1358_s2_lookup_claim.py:229-231` (`is_capability_gap(LOOKUP_DISCLOSURE)` is false) stays green.
5. T3 runs through `DmReplyPipeline.run()` on an empty record, with the premise asserted, and checks the reply, `build_response()`, the stored episode and the absence of the AD-1358 warning.
6. The new comment states the recorded limit, and T4 pins it.
7. No DECISIONS heading or commit subject has `BF-1013` as its head token. `gen_ad_ledger.py --check` exits 0 and BF-1013 resolves `allocated-open`.

**Gate.** Merge the base into the branch first. Then run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1013-s1 --receipt logs/gates/bf-1013-s1.receipt.json`. The worker count follows **Gate workers**; add `--select` only if **Selected gate status** reads in effect.
**Window:** do not start the gate between 07:15Z on 2026-12-05 and the end of the nightly run (scheduled 08:00Z). Start it before 07:15Z only if the time left exceeds the last canonical receipt's duration plus 20 minutes. Run only one lane's frozen broad gate at a time: the other lane starts no pytest while it runs.

**PR.** Title `#1900 S1: the lookup-claim guard passes over time words before a claim`. Body: `Refs #1900`, B1's 13 red ids, B2's summary, B3's mutant record and the receipt. Merge on green CI and `scripts/nightly_status.py --check-merge`. Afterwards, post one comment on #1900 with the PR link; the issue stays open for S2.

## 8. Acceptance criteria

- [ ] Preconditions recorded. B1 red set is exactly the 13 ids. B2 and B4 are green. B3 shows every mutant red.
- [ ] L1 to L4 as stated; BF-1013 resolves `allocated-open`, not `shipped`.
- [ ] The Diff Reviewer round leaves no unresolved Critical or High finding.
- [ ] One canonical receipt for the batch head; PR CI green; #1900 still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**What this does not change:** `_CLAIMS`, `_MEMORY_AFTER`, masking, `LOOKUP_DISCLOSURE`, `assess_lookup_claim`, `reply_pipeline.py`, the write-claim guard's write side (AD-1285), `test_ad1358_s2_a2_repairs.py`, S2's earlier-turn pattern, and S3's memory recall.
**Tracking:** `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2) and the ledger pair. `roadmap.md` gets no row: its Bug Tracker has no BF-9xx or BF-10xx rows (Absence Verified).

## 9. S2, recorded and not designed

S2 handles the second comment's pattern: a reply that reports a lookup an earlier turn ran, on a turn that ran none. What consult b1013 recorded: before disclosing, check the `tool_trace_ref` of the agent's last three turns in the thread, and abstain if any of them ran a lookup. The seam to grep first is `routers/agents.py`, where the route copies `tool_trace_ref` into the reply metadata (`:2864-2868`). S2 owns BF-1013's closure: its DECISIONS heading and PROGRESS head may then carry `BF-1013` as shipped or closed.

## 10. Prior Art and Blind Spots

This is a bug fix. One bounded search was run; `docs/research/reference-projects.md` was not examined because no design is in question.
- **ConText / NegEx** (Harkema et al. 2009, [PMC2757457](https://pmc.ncbi.nlm.nih.gov/articles/PMC2757457)) uses trigger terms, including hypothetical triggers, with a scope. Its Table 7 reports hypothetical F 0.51 with a six-token window against 0.96 with end-of-sentence scope. **Adapted:** the trigger list is the same idea. **Rejected:** sentence scope. Here a wider scope only increases misses of true claims, and the record already guards against false disclosures. Considered, deferred: pseudo-triggers (for example "even when") are not needed until a live case shows one.
- **Blind spots:**
  - A time word separated from the claim by more than whitespace ("when, as I said, I've checked") is still read as a claim, and the sentence appended is true.
  - "once" in "Once I checked the records, I found..." is past tense and is passed over, as recorded.
  - Capitalised `WHEN` is covered by `IGNORECASE`.

## 11. Verified Against Codebase (2026-12-04, worktree at `164a9db5`)

```
git log --oneline -1                                   -> 164a9db5 Merge pull request #2057 ...
Read src/probos/cognitive/dm/lookup_claim.py:1-45      -> 3-6 record decides / wording selects; 26-28 LOOKUP_DISCLOSURE; 31 _APOS = "['\u2019]"; 34-45 _CLAIMS
Read src/probos/cognitive/dm/lookup_claim.py:160-194   -> 161 comment; 162-164 _NOT_A_CLAIM_BEFORE (if|whether|unless|have|had|did|not|never | n't) \s+$ IGNORECASE;
                                                          172 find_lookup_claim docstring; 177 masked[max(0, match.start() - 16):match.start()]
Grep 'find_lookup_claim|assess_lookup_claim|LOOKUP_DISCLOSURE|_NOT_A_CLAIM_BEFORE|lookup_claim' (repo, prompts/ excluded)
                                                       -> reply_pipeline.py:31-33, 2447-2449, 2487, 2500; lookup_claim.py; tests/test_ad1358_s2_lookup_claim.py;
                                                          tests/test_ad1358_s2_a2_repairs.py; DECISIONS.md:2170, PROGRESS.md:296 (prose)
Read src/probos/cognitive/dm/reply_pipeline.py:2482-2503 -> assess_lookup_claim(pre_write_disclosure_body, tool_invocations, record_incomplete=...);
                                                          warning "AD-1358: lookup-claim check ..."; suffix += LOOKUP_DISCLOSURE
Read tests/test_ad1358_s2_lookup_claim.py:1-130        -> 37-40 _LIVE; 43-55 _ctx_for_turn; 58-70 disclosed e2e test; 73-87 found rows (78 checked-logs, 83 curly-ive);
                                                          90-109 not-found rows (106 empty); 124 test_the_record_decides
Grep '\b(when|...|as soon as)\b' -i tests/test_ad1358_s2_lookup_claim.py -> 78, 221 only
Grep same tests/test_ad1358_s2_a2_repairs.py           -> 245 (an id), 275 ("...the logs before answering.") only
Read tests/test_ad1358_s2_a2_repairs.py:256-291        -> 268 caplog "lookup-claim check"; 272-291 fence rows
Grep '_CAPABILITY_GAP_RE = |def is_capability_gap' decomposer.py -> 52, 62
Grep 'tool_trace_ref' src/probos/routers/agents.py     -> 2864, 2868
Grep 'step_4m_write_claim_guard|is_capability_gap(' tests -> includes tests/test_ad1285_write_claim_guard.py
Read scripts/gen_ad_ledger.py:113-139,150-224,326-336,437-481 -> 122 _LEADING_MARKUP_RE strips '#'; 126-132 status patterns (131 OPEN);
                                                          139 _HEAD_WINDOW = 120; 207-220 heading -> shipped; 331-335 subject tokens; 452, 472 rule 3
Read PROGRESS.md:1-4, DECISIONS.md:9-13                -> P-T1 and P-T2 SEARCH text
Read docs/development/open-ads-report.md:25-59         -> 38 git provenance; 41 issues pinned 2026-10-12; 49 BF allocated-open 12; 53 shipped 649; 57 "60 numbers"
gh issue view 1900                                     -> OPEN; title "BF-1013: the lookup-claim disclosure fires on a conditional ..."
```

**Not verified:**
- #1900's comments (only the body was read: `:9` Ezri's sentence, with a leading U+2026 ellipsis, so N1 and T3 start with the escape `\u2026`, because the test file is ASCII-only; `:25-28` the table; `:37` the deliberate limit and the optional second check).
- The exact ledger diff, because the generator cannot be run under the bridge. L4 checks it.
- That `episodic.stored[0]` exists for a reply with no disclosure. The existing e2e test shows it for disclosed replies. B1/B2 show it, and a missing episode is a stop.
- No test was run, so all red and green claims are predictions for B1 to B4.

## 12. Absence Verified (2026-12-04)

```
CLAIM: only reply_pipeline.py and the two AD-1358 S2 test files consume the module
RUN:   Grep 'find_lookup_claim|assess_lookup_claim|LOOKUP_DISCLOSURE|_NOT_A_CLAIM_BEFORE|lookup_claim' over the worktree, prompts/ excluded
FOUND: reply_pipeline.py:31-33, 2447-2500; the two test files; DECISIONS.md:2170 and PROGRESS.md:296 (prose)
HOLDS: yes

CLAIM: no existing test row puts a new word directly before a claim
RUN:   Grep -i '\b(when|whenever|once|after|before|until|till|as soon as)\b' in both test files
FOUND: test_ad1358_s2_lookup_claim.py:78 (after the claim), :221 (no claim); test_ad1358_s2_a2_repairs.py:245 (an id), :275 (after the claim)
HOLDS: yes

CLAIM: BF-1013 has no ledger evidence today, so S1's entries are its first
RUN:   Grep 'BF-1013' docs/development; git log --all --oneline --grep=BF-1013
FOUND: nothing; nothing
HOLDS: yes

CLAIM: roadmap.md's Bug Tracker has no BF-9xx/BF-10xx rows
RUN:   Grep '\| *BF-(9\d\d|10\d\d)' docs/development/roadmap.md
FOUND: 0
HOLDS: yes
```
