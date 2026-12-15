# BF-1068 -- the Service Record names its cognitive skills list as the list on record (#2159)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15, in a read-only call after the Diff Reviewer's round 1 (NOT READY: "enabled" over-claims because the record filters by the profile store's rank, F-S4-3): the wording is now "on record" and sections 1 to 5 and 7 to 12 are amended in place; the orchestrator applied the hunks. The first wording and the first campaign are in the Build notes.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15, read-only call after BF-1070 merged first: wording kept; comments, pin reasons and documents now state F-S4-3 as resolved.
**Status:** ready to build: BF-1064 (#2153) has merged as #2161 (`4d1c73473`), so its tracker entries are on the base. **Base:** `origin/main` `4d1c734730a8abc9c44e27089f4d8d0e832bf2d8`. Anchors were read at `2faf29e23`; `git diff --stat 2faf29e23 4d1c73473 -- ui/src/components/personnel` is empty (checked by the orchestrator on 2026-12-15), so every `ui/` anchor holds at the base. **Dependencies:** none in code. **Tests:** 0 new cases and 6 pin edits. **Numbers:** BF-1068 is taken by #2159's title. No AD.

## 0. Scope

UI only, in three files: `ui/src/components/personnel/ServiceRecord.tsx` and its two test files. Two string literals change. Nothing changes in routes, stores, Python, config or scripts. Rebuild `ui/dist`; no restart is needed.

## 1. Problem

- `ServiceRecord.tsx:384` sets the heading to `'COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT'`, plus ` (n)` when the field is present (`:385`).
- `:566` prints `None visible to this rank and department.` when the list is `[]`.
- The list comes from `/api/crew/{id}/record` (`:315`). That route calls `acm.get_consolidated_profile` (`routers/crew.py:269`), which calls `cognitive_skill_catalog.get_descriptions(department, agent_rank, agent_id=agent_id)` (`acm.py:589-593`). Since #2150 slice 3, `get_descriptions` with an agent id returns `effective_entries_for_agent` (`skill_catalog.py:557-560`): the department and rank defaults, plus each skill the Captain granted (even outside the department), minus each skill the Captain restricted (`_admit_for_agent`, `:522-535`).
- So the heading claims a rule the list no longer follows. (The note under Capabilities, `:591-592`, describes the live panel: "enabled for this crew member".)
- The old wording came from AD-1312 S1b wording rule W3 / S1b-D6 ("visible, not enabled or used", `prompts/ad-1312-s1b-the-records-say-what-they-do-not-know.md:139`). Its premise no longer holds. AD-1312 slice 4 recorded this as follow-up F222 (`DECISIONS.md:24`).
- (as of base 4d1c73473) **Found by review round 1 (2026-12-15): the record's rank is not the live rank.** Block 7 filters by the crew profile store's department and rank (`acm.py:466-473`, `:532-547`; no code updates that rank), while the Capabilities panel and every turn's loaders use the live trust rank and the ontology's department (`routers/agents.py:1226-1237`). A skill can be On in the panel and absent from the record, or the reverse (reproduced in-process by the reviewer: stored rank `ensign`, trust 0.5, a lieutenant-minimum skill). Read, not run: with no profile-store entry the record passes no department or rank and lists the unfiltered catalog (`skill_catalog.py:456-467`). This is F-S4-3 of `prompts/bf-1062-s4-department-and-rank-for-the-skill-loaders.md` (lines 85 and 1635), owned by that contract. "Enabled" would over-claim, so the wording below names only what the record reports. **Resolved by BF-1070** (`prompts/bf-1070-service-record-live-rank-and-active-skills.md`, merged before this branch): block 7 now filters by the ontology's department and the live rank, each falling back to the profile store's value, and the record's Rank row shows the live rank.

## 2. Solution

- Heading: `COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER`. The ` (n)` count stays: `cognitive_skill_count` is the length of the same list (`acm.py:598`).
- Empty line: `None on record for this crew member.`. "Not reported." for a missing field is unchanged.
- Why "on record": the list is what `acm.py` block 7 reports: the department and rank defaults plus the Captain's switches. Since BF-1070 it is filtered by the same standing the panel and the loaders read, except when a standing read falls back. There the record uses the profile store's value while the panel and the loaders apply no filter, so the record can list fewer. "On record" is true on every branch and matches the page's "on record for ..." lines (`ServiceRecord.tsx:629` "No failed qualification on record for ...", `:638` "Failed qualifications on record for ...").
- **Degraded case (the grant store cannot be read): no marker.** The profile reports nothing that would show it. The record and the loaders both fall back to the department and rank defaults (the grant-store degrade in `_admit_for_agent`, `skill_catalog.py`), so "on record" stays true.
- Rejected:
  - "ENABLED FOR THIS CREW MEMBER" (round 1: false before BF-1070; after it, the count and the empty line can be false in BF-1070's fallbacks);
  - "ENABLED AT THE RANK AND DEPARTMENT ON THIS RECORD" (false when the record carries neither field and lists the unfiltered catalog, and long);
  - a neutral "FOR THIS CREW MEMBER" (it still implies the set applies to them);
  - aligning block 7 with the live rank: done by BF-1070 (#2143 J4) in the other lane, together with the Rank row;
  - a degrade marker (it needs a backend field the route does not have).

## 3. The change (M1)

`ui/src/components/personnel/ServiceRecord.tsx`:

```
<<<<<<< SEARCH
  const cognitiveSkills = rec.cognitive_skills;
  const cognitiveHeading = 'COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT'
    + (cognitiveSkills === undefined ? '' : ` (${rec.cognitive_skill_count ?? cognitiveSkills.length})`);
=======
  const cognitiveSkills = rec.cognitive_skills;
  // BF-1068 (#2159): the heading claims only what the record reports (acm.py block 7), true whichever standing the record filters by.
  const cognitiveHeading = 'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER'
    + (cognitiveSkills === undefined ? '' : ` (${rec.cognitive_skill_count ?? cognitiveSkills.length})`);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
              <div style={{ fontSize: 11, color: '#666680', padding: '4px 0' }}>
                None visible to this rank and department.
              </div>
=======
              <div style={{ fontSize: 11, color: '#666680', padding: '4px 0' }}>
                None on record for this crew member.
              </div>
>>>>>>> REPLACE
```

## 4. Pins (M1). Each one keeps its matcher and gets its reason inline.

| Pin | File:line | Change | Inline reason |
|---|---|---|---|
| P1 | `__tests__/ServiceRecord.truth.ad1312s1b.test.tsx:22` | In `RECORD_ONLY`, replace the old heading with `'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER'` | Add a comment line above `const RECORD_ONLY`: `// BF-1068 (#2159): the cognitive heading names the record's own list, "ON RECORD" (it was the rank-and-department visibility heading).` |
| P2 | same file `:137` | In the false-fact list, `'None visible'` becomes `'None on record'` | A comment line above the `for`: `// BF-1068 (#2159): the empty skills line now starts "None on record"; the old prefix would test nothing.` |
| P3 | same file `:223-234` | The test title (`'without cognitive_skills the cognitive block reads "Not reported."; with [] it reads "None on record for this crew member."'`), `:226` and `:232` (`'None on record for this crew member.'`), and `:228`, `:234` (`'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER'` and `… (0)`) | A first line in the case: `// BF-1068 (#2159): both strings name the record's own list and claim no more than the record reports.` |
| P4 | same file `:315-316` | `.toBe('COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER (1)')` | A comment line above `:315`: `// BF-1068 (#2159): the cognitive heading names the record's own list; the W13 note names the panel's.` |
| P5 | `ServiceRecord.test.tsx:118-120` | Replace the two-line comment and the string (`toContain('COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER (1)')`) | New comment: `// BF-1068 (#2159), superseding AD-1312 S1b W3: the heading names the record's own list (acm.py block 7: get_descriptions with agent_id, at the standing the record reads); it claims neither enabled nor used.` |
| P6 | `ServiceRecord.test.tsx:150-157` | In the comment, `(acm.py:514-526)` becomes `(acm.py:587-600)` (block 7 on the merged tree; `:535-548` at the base `4d1c73473`) and "empty visible population" becomes "empty list on record (BF-1068, #2159)"; `:157` becomes `'None on record for this crew member.'` | Inline, in the edited comment |

**No new case.** The record items carry only `name`, `description` and `skill_id` (`acm.py:595`), so a UI fixture with a "granted outside the department" skill would render exactly like a default and would prove nothing. The rule is already tested on this route: `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py:232` (grant outside the department) and `:242` (degraded case falls back to the defaults and warns).

## 5. Mutation table (M2; one file, `ServiceRecord.tsx`)

**Rules.** These are the same lane rules as BF-1064 §6:
- Each `old` must print 1 with `grep -c -F`.
- The baseline passes first.
- Compare the file with its original after every row.
- A kill is confirmed by the name of the failing test.
- Record the base tree and the file's sha256.

**Command:** `npx vitest run src/components/personnel`.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| R1 | `'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER'` | `'COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER'` | `without cognitive_skills the cognitive block reads "Not reported."; with [] it reads "None on record for this crew member."` (P3) |
| R2 | `None on record for this crew member.` | `None enabled for this crew member.` | the same case (P3) |
| R3 | `cognitiveSkills === undefined ? '' :` | `true ? '' :` | `the populations are named: the W3 heading with its count, and W13 above the Capabilities panel` (P4) |
| R4 | `cognitiveSkills.length === 0 ?` | `false ?` | the P3 case |

Expected survivors: none.

## 6. Milestones

All commands run from `ui/`. No browser run is needed: no `ui/e2e` file names these strings or the header test id (§13).

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `components/personnel/ServiceRecord.tsx`, `components/personnel/ServiceRecord.test.tsx`, `components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx` | `npx tsc -b`; `npx vitest run src/components/personnel` | the test count before and after (equal), and P1–P6 |
| M2 | this prompt's build notes, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` | §5 | the campaign of record |

**Leftovers.** None are expected.

## 7. What does not change

- The W13 note (`ServiceRecord.tsx:591-592`, base lines) and its constant (truth `:16`), and `accessDraft.ts:140`: both describe the live panel or the live switch and legitimately say "enabled".
- The Ship's Locker note "access from rank and department is not listed" (`ShipsLockerPanel.tsx:343`, `ShipsLockerPanel.truth.ad1312s1b.test.tsx:15`, `e2e/ad1312s1b-records.spec.ts:141`). It only looks similar.
- The "W3 heading" wording in the truth test title at `:303`. W3 is the identifier of the wording rule, not the string.
- The docstring line of `get_descriptions` (`skill_catalog.py:546`: "Only skills the agent is allowed to see (department + rank filtering)."). It is incomplete the same way, but no Captain sees it and the paragraph after it already describes BF-1062. Python is out of scope. (BF-1070 rewrote the block 7 comment in `acm.py` that this bullet named at the base.)
- Older mentions in `DECISIONS.md`, `PROGRESS.md` and `prompts/ad-1312-*.md`. They are history.

## 8. Review brief (paste this to the Diff Reviewer)

> **Change.** BF-1068 (#2159), UI only. The Service Record's cognitive skills heading becomes `COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER (n)` and its empty line `None on record for this crew member.`: the list is what `acm.py` block 7 reports (`get_descriptions(agent_id=…)`: the department and rank defaults plus the Captain's switches). Since BF-1070 (merged into this branch from `origin/main`), block 7 filters by the live standing, falling back to the profile store's values. In those fallbacks the record can list fewer skills than the Capabilities panel, so the heading claims what the record holds, not "enabled". Round 3 reviews the delta since `3fa775d3d`: the comment, pin-reason and document repair, and the merge. Contract: `prompts/bf-1068-service-record-skills-heading.md`.
>
> **Properties.**
> 1. In `ServiceRecord.tsx`, only the two literals and one comment line change. The count expression and the three render branches are byte-identical.
> 2. No other production file changes, and nothing under `src/` (Python), `config/` or `scripts/` changes.
> 3. `visible to this rank` and `None visible` no longer appear anywhere in `ui/src` or `ui/e2e`, and neither do the round-1 strings `SKILLS ENABLED FOR THIS CREW` and `None enabled for this crew` (case-sensitive). The Locker's "rank and department" sentence and its pins are unchanged.
> 4. Each edited assertion keeps its matcher (`toBe` stays `toBe`, `toContain` stays `toContain`) and carries a BF-1068 reason inline. The W13 constant is unchanged. No comment, pin reason or document claims that the record and the panel always list the same skills, or that the record filters by the profile store's rank in normal operation. Any statement that they agree names BF-1070 and its fallbacks.
> 5. The 503 case's false-fact list still checks the empty line's prefix as it now reads, and `'None on record'` matches no text on an unread page (not "No failed qualification on record for ...").
> 6. The documents commit changes only the build notes, `PROGRESS.md`, `DECISIONS.md` (one new BF-1068 entry) and the regenerated ledger pair.
> 7. Each mutation row's `old` occurs exactly once, and each kill names the row's case.
> 8. "On record" stays true on every branch of block 7 on the merged tree: the live standing; each fallback to the profile store's value (the runtime has no `trust_network` attribute, a numeric score whose type is not exactly `int` or `float`, no ontology, no non-empty `str` answer from it, an ontology read that raises, an id the registry does not hold); and no value at all (the unfiltered catalog, `list_entries`).
> 9. Every code location cited outside the Build notes' history, §1's dated paragraph and §13's dated verification (2026-12-14, `2faf29e23`) exists on the merged tree. None cites `_rank_dept_for_agent` / `routers/agents.py:1226-1237` (BF-1069 removed it) or `acm.py:466-473` / `:532-547` as block 7's current lines.
>
> **Tags.** For each finding give: severity, reach (ordinary or injected-only), regression (yes/no), and size where it applies.
>
> **Consumers.** Personnel's Service Record overlay; the Vitest files under `src/components/personnel`.
>
> **Live probes.** None.

## 9. PR text rules

- **Subject:** no `AD-` or `BF-`, and none of the words close, fix or resolve. Example: `HXI: the Service Record names its cognitive skills as the list on record`.
- **Body:**
  - UI only; rebuild `ui/dist`, no restart.
  - The Architect decided the wording and that the degraded case gets no marker, which overrules AD-1312 S1b W3. Overruling this costs P1–P6 and R1–R2.
  - BF-1070 (merged first) makes the record read the live standing, so in normal operation this list matches the Capabilities panel's On skills; when a standing read falls back, the record may list fewer. "On record" is true in both cases.
  - The review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1068`, with its kind and worker count as the receipt records them.
  - It ends with `Closes #2159.`, then `Refs #2150.` and `Refs #1366.`
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 10. Tracking (M2, in this order)

1. **This prompt:** append `## Build notes` with any departure (with evidence) and the campaign of record.
2. **`PROGRESS.md`:** a new top entry directly under `# ProbOS Progress`, above BF-1064's:
   `**BF-1068 (2026-12-14), #2159 -- the Service Record's cognitive skills heading and its empty line say "on record for this crew member": the list is what the record reports, which since #2150 slice 3 is no longer the rank-and-department visibility rule.**` with these bullets:
   - **Cause:** `:384` and `:566` against `acm.py` block 7 (`:537-546` at the base, `:587-600` on the merged tree); the old words named a rule the list no longer follows. "Enabled" over-claimed at the base, where the record filtered by the profile store's rank while the Capabilities panel and the loaders used the live one (F-S4-3), and would still over-claim in BF-1070's fallbacks.
   - **Change:** the two strings; the count is kept; rebuild `ui/dist`. The Architect decided the wording, which overrules W3, and kept it after BF-1070 because it holds on every branch of block 7.
   - **Tests:** 0 new cases, pins P1–P6 (repaired in round 1), the test count unchanged; mutation 4 of 4 rows killed.
   - **Recorded, not done:** no degrade marker (it needs a backend field); one incomplete docstring line, `get_descriptions` in `skill_catalog.py` (Python is out of scope). It closes AD-1312 slice 4's follow-up F222 (the heading misdescribes the list after slice 3). F-S4-3 (the record's rank) was never part of F222 and is resolved by BF-1070.
   - **Contract:** the path to this prompt.
3. **`DECISIONS.md`:** a new entry directly under `## Era V — Civilization (Phases 31-36)`, above BF-1064's. ASCII:

   ### BF-1068 -- the Service Record's cognitive skills list is named as the list on record (2026-12-14, #2159)

   - **The rule.** The heading reads `COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER (n)` and the empty line reads `None on record for this crew member.`; the count and "Not reported." are unchanged.
   - **Why.** AD-1312 S1b named the list "visible to this rank and department" (W3, S1b-D6: "visible, not enabled or used") when it held only the department and rank defaults. Since #2150 slice 3 the record route adds the Captain's switches (`get_descriptions` with `agent_id`), so W3's rule no longer describes the list. "On record" claims only what the record reports, on every branch of `acm.py` block 7, and matches the page's other "on record for ..." lines.
   - **History (F-S4-3, resolved).** Review round 1 rejected "enabled": the record then filtered by the profile store's department and rank, which no code updates, while the Capabilities panel and the turn loaders read the ontology's department and the live trust rank, so the lists could differ both ways (F-S4-3 of `prompts/bf-1062-s4-department-and-rank-for-the-skill-loaders.md`; #2143 J4). BF-1070 (`prompts/bf-1070-service-record-live-rank-and-active-skills.md`) resolved it: the record's rank and filters now come from the same standing reads, so in normal operation the record lists the panel's On skills.
   - **Degraded case.** No marker. When a standing read falls back (the runtime has no `trust_network` attribute, a numeric score whose type is not exactly `int` or `float`, no ontology, no non-empty text answer from it, or an ontology read that raises), the record filters by the profile store's value while the panel and the loaders apply no filter on that half, so the record can list fewer skills than the panel, never one the panel does not. For an id the registry does not hold there is no panel (the route answers 404). On a grant-store read failure all of them fall back to the department and rank defaults. "On record" stays true on each branch; "enabled" would not, for the count and the empty line.
   - **Rejected.** "...ENABLED FOR THIS CREW MEMBER" (false before BF-1070; after it, false for the count and the empty line in the fallbacks); "...ENABLED AT THE RANK AND DEPARTMENT ON THIS RECORD" (false when the record lists the unfiltered catalog, and long); "...FOR THIS CREW MEMBER" (it implies the set applies); a degrade marker (it needs a backend field).
4. **`docs/development/roadmap.md`:** no row. The Bug Tracker lists only open bugs that were deliberately not fixed.
5. **Ledger pair:** run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online`, once the two files are final. It runs offline and rewrites `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
6. **One documents commit.** Stage by path; never `git add -A`.
7. **Check:** `gen_ad_ledger.py --check` exits 0 on the committed tree.

## 11. Acceptance criteria

1. `grep -rn -i -E "visible to this rank|None visible" ui/src ui/e2e` prints nothing. `grep -rn -i "rank and department" ui/src ui/e2e` prints exactly the 3 Locker lines (§7). `grep -rn -F -e "SKILLS ENABLED FOR THIS CREW" -e "None enabled for this crew" ui/src ui/e2e` prints nothing (case-sensitive: the W13 note and `accessDraft.ts:140` legitimately say "enabled for this crew member").
2. In `ServiceRecord.tsx`, `grep -c -F "'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER'"` prints 1 and `grep -c -F "None on record for this crew member."` prints 1.
3. `git diff --name-only origin/main...HEAD` lists exactly 8 files: the 3 of M1, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
4. `npx tsc -b` and `npx vitest run src/components/personnel` exit 0, with the same test count as the base.
5. The campaign of record shows R1–R4 each killed by its named case.
6. `gen_ad_ledger.py --check` exits 0 at the final HEAD, and `grep -c -F "### BF-1068 -- " DECISIONS.md` prints 1.
7. The broad gate is green and has a receipt: `scripts/run_test_gate.py --label bf-1068 --receipt logs/gates/bf-1068.receipt.json`.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 12. Prior Art and Blind Spots

- This is a label fix, so I skipped the reference-project review and the overdue-project check (date used: 2026-12-14).
- **Blind spot, absorbed:** the issue said `SkillBridge.get_profile` produces the list. The Service Record actually reads `acm.py` block 7 (`:587-600` on the merged tree); the cause is the same.
- **Blind spot, absorbed:** the false-fact entry at truth `:137` would quietly stop testing anything.
- **Blind spot, found by review round 1 and absorbed (2026-12-15):** the first draft called the list "enabled" and said the record and the loaders fall back to "the same defaults". Both are false when the stored rank differs from the live one (F-S4-3): the record filters by the profile store's rank and the panel and the loaders by the live trust rank. The wording is now "on record". Resolved by BF-1070 for the normal case; in its fallbacks the record can list fewer skills than the panel, and "on record" stays true.
- **Blind spot, considered and deferred:** a "switches not applied" signal on the profile. It needs a backend field. The degrade is already logged at warning (`skill_catalog.py:515-519`), and only a local grant-store read failure can trigger it.

## 13. Verified Against Codebase (2026-12-14, `2faf29e231cd1c0a6a1183438c0329555f660712`)

```
grep -n "VISIBLE TO THIS RANK\|None visible" ui/src/components/personnel/ServiceRecord.tsx
  384: const cognitiveHeading = 'COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT'
  566: None visible to this rank and department.
grep -n "readResource\|/record" ui/src/components/personnel/ServiceRecord.tsx
  315: `/api/crew/${encodeURIComponent(agentId)}/record`, ...
grep -n "get_consolidated_profile" src/probos/routers/crew.py
  265: profile = await acm.get_consolidated_profile(agent_id, runtime)
src/probos/acm.py:537-546  get_descriptions(department=..., agent_rank=..., agent_id=agent_id); cognitive_skill_count = len(descriptions)
src/probos/acm.py:543      {"name": ..., "description": ..., "skill_id": ...}   (no source field)
src/probos/cognitive/skill_catalog.py:556-559  agent_id given -> effective_entries_for_agent
src/probos/cognitive/skill_catalog.py:504-519  grant read failure -> defaults, logger.warning
ServiceRecord.tsx:591-592  "SKILLS below lists the cognitive skills enabled for this crew member by department and rank defaults or explicit grants (On) ..."
ui/src/components/crew/accessDraft.ts:140  'Enabled for this crew member'
tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py:232  test_service_record_grant_outside_department_lists_the_skill
tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py:242  test_a_grant_store_read_failure_leaves_the_service_record_on_the_defaults_and_warns
prompts/ad-1312-s1b-the-records-say-what-they-do-not-know.md:139  W3 | ... | visible, not enabled or used
DECISIONS.md:24  "... the new follow-up F222 is the Service Record heading after #2150 slice 3."
```

### Absence Verified (2026-12-14)

```
CLAIM: no other ui/ site uses the old strings, and no e2e spec pins them
RUN:   Grep -i "visible to this rank|rank and department|None visible" in ui/
FOUND: ServiceRecord.tsx:384,566; ServiceRecord.test.tsx:118,120,157;
       ServiceRecord.truth.ad1312s1b.test.tsx:22,137,223,226,228,232,234,316;
       ShipsLockerPanel.tsx:343, ShipsLockerPanel.truth.ad1312s1b.test.tsx:15, e2e/ad1312s1b-records.spec.ts:141 (Locker note, left)
RUN:   Grep -i "COGNITIVE SKILLS|sr-cognitive-skills" in ui/
FOUND: only ServiceRecord.tsx:384,557 and the two test files; e2e hits are comments (bf1064-pending-focus.spec.ts:166, ad1312s4-administration.spec.ts:174)
HOLDS: yes
CLAIM: no user doc carries the old string
RUN:   Grep -i "visible to this rank" across the repo
FOUND: DECISIONS.md, PROGRESS.md, prompts/ad-1312-*.md (history) and the three ui files
HOLDS: yes
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. **BF-1064 is on the base.** `grep -c -F "### BF-1064 -- " DECISIONS.md` and `grep -c -F "**BF-1064 (2026-12-14), #2153" PROGRESS.md` each print 1. If either prints 0, BF-1064 has not merged: **stop and report to the orchestrator; do not build.** Do not place the entries any other way, and do not build on BF-1064's branch.
2. Each SEARCH block in §3 and each line in §4 matches exactly. Each §5 `old` prints 1 with `grep -c -F` after the edit.
3. `git diff --stat origin/main -- ui/src/components/personnel/ServiceRecord.tsx ui/src/components/personnel/ServiceRecord.test.tsx ui/src/components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx` prints nothing before you edit.

## Build notes

**Built 2026-12-15 (UTC) by Builders on `claude-sonnet-5.5`, from `origin/main` `4d1c734730a8abc9c44e27089f4d8d0e832bf2d8` (BF-1064 merged as #2161).** Commits on the branch: this prompt `7894a92a5`, M1 `c023b3caa` (tree `a134080863814900901fcc3e9e99c37b2373fbb1`, the first wording "enabled"), M2 `d34cf9c2e` (the first documents and campaign), the round-1 repair `03a256b3b` (tree `167d3ad67bfaf8fc246830e15d6a1339c536d42f`, the wording "on record") and the documents commit of the repair. The Architect's first decisions are recorded on #2159 (`issuecomment-7725004168`); its round-1 decision is below. Leftovers (AD-1359): none.

**M1 as first built (§3 and §4 as drafted on 2026-12-14, the wording "enabled"; superseded by the round-1 repair below).** Built as written, with the one departure below. Checks: `npx tsc -b` exit 0; `npx vitest run --maxWorkers=2 --cache=false src/components/personnel`: 18 files and 123 tests before and after (0 new cases); with `src/components/ui/__tests__/convertedAreas.guard.test.ts` (it reads `ServiceRecord.tsx` as `?raw`): 19 files, 187 tests passed. On the committed M1: `git grep -n -i -E "visible to this rank|None visible" -- ui/src ui/e2e` prints nothing; `git grep -n -i "rank and department" -- ui/src ui/e2e` prints exactly the three Locker lines (`ui/e2e/ad1312s1b-records.spec.ts:141`, `ShipsLockerPanel.tsx:343`, `ShipsLockerPanel.truth.ad1312s1b.test.tsx:15`); §11 criterion 2's two counts are 1 and 1; each of §5's four `old` strings occurs once.

**Departure: §4 P1's comment against §11 criterion 1.** P1's mandated comment quoted the old heading, so criterion 1 (and §8 property 3) could not hold with it. The Builder built P1 as written, stopped and returned the finding. The orchestrator took criterion 1 over the comment text (the intent of both is that the old strings occur nowhere in `ui/src` and `ui/e2e`) and had the comment reworded to "(it was the rank-and-department visibility heading)". Section 4's P1 text was later amended by the Architect's round-1 repair and no longer quotes the old heading, so the departure is closed.

**Readings** the Builder took where the prompt is silent are in M1's commit body (`git show -s c023b3caa`): where the P1 and P2 comments sit, that P3's comment is the first line of its case, P4's comment wording (P3's wording has no referent there) and P5's one-line comment. The W13 note now sits at `ServiceRecord.tsx:592-593`, one line below the base anchor of §7 (`:591-592`), because M1 added one comment line above it.

**P2 has no §5 row.** It is a maintenance pin: it keeps the false-fact entry testing something once the old prefix is gone. R1 to R4 mutate the read state and the pin guards the unavailable state, so no row is expected to kill it alone.

**The first campaign (§5 as first drafted; the wording "enabled", on M1).** Base: the M1 commit `c023b3caa`, tree `a134080863814900901fcc3e9e99c37b2373fbb1`; `ServiceRecord.tsx` sha256 `2c9bdcedeb99b952f38cbc4e431b8590059fac5e1b6ad9baf3bfb27f526b6fef`. Run on 2026-12-15 (UTC) in an export of that commit (`ui` only, `node_modules` by junction). Each `old` occurs once, the harness restores the file and compares it by hash after every row (0 restore failures in 4 row runs), and the command is `npx vitest run --maxWorkers=2 --cache=false src/components/personnel`. Baseline `Tests  123 passed (123)`.

| Row | Result | Named case among the failures |
|---|---|---|
| R1 | KILLED | P3 (`without cognitive_skills the cognitive block reads ...`) among 6 failed (also P4 and P5, and the 503, malformed-member and thrown-read cases, which open with the read-record premise) |
| R2 | KILLED | P3 among 2 failed (also P6, `2. empty facets degrade gracefully`) |
| R3 | KILLED | P4 (`the populations are named: ...`) among 3 failed (also P3 and P5) |
| R4 | KILLED | P3 among 2 failed (also P6) |

No row survived, so criterion 5 holds for the first wording.

**Review round 1 and the repair (2026-12-15).** A `gpt-6.1-sol` Diff Reviewer read the candidate `d34cf9c2e` and returned NOT READY with `Size findings: 0`; its properties 1 to 5 and 8 held. One P2 finding, of ordinary reach and a regression: the record can say "None enabled for this crew member." while the same page lists an enabled skill. The record filters by the crew profile store's rank (`acm.py:466-473`, `:532-547`), the Capabilities panel and the turn loaders by the live trust rank (`routers/agents.py:1226-1237`). The reviewer reproduced it in-process (stored rank `ensign`, trust 0.5, a lieutenant-minimum skill: the record returned `cognitive_skills: []`, the capabilities route `granted: true`) and showed that the first draft's sentence "the record and the loaders fall back to the same defaults" was false too. The orchestrator checked the three code locations and that the discrepancy is already recorded as F-S4-3 in `prompts/bf-1062-s4-department-and-rank-for-the-skill-loaders.md` (lines 85 and 1635). The Architect decided (a read-only bridge call, session `2dd5cced-f728-4f94-9185-0a8053dccff9`, 2026-12-15 06:30Z): the wording "on record" (option B; ranked above "enabled at the rank and department on this record", a neutral "for this crew member" and live rank in `acm.py`), with the hunks, pins, rows and document text that amended §§1 to 5 and 7 to 12 of this prompt in place. The repair `03a256b3b` (3 files, +19/-19) changes only the strings and the pin texts; no matcher changed and the suite is still 123 tests (with the `?raw` guard, 19 files and 187 tests passed: the Builder's run and the orchestrator's on the frozen files). The Builder returned one finding about the brief and no finding about the code: an enumeration for the phrase "enabled set" matches the Architect's own P4 comment ("not an enabled set"), which stays as decided. Read and not run (inputs for F-S4-3, recorded in the comment on #2150): the department also comes from different sources (the profile store, `acm.py:472`; the ontology, `routers/agents.py:1229`), and with no profile-store entry the record passes no department or rank and lists the unfiltered catalog (`skill_catalog.py:448-467`).

**The campaign of record (§5, amended rows R1 and R2).** Base: the repair commit `03a256b3b`, tree `167d3ad67bfaf8fc246830e15d6a1339c536d42f`; `ServiceRecord.tsx` sha256 `32defdacef8608a0f4f01b179c92a76a0e2755020010e7764087e063a374cd40`. Run on 2026-12-15 (UTC) in an export of that commit (`ui` only, `node_modules` by junction); each `old` occurs once; 0 restore failures in 4 row runs; baseline `Tests  123 passed (123)`.

| Row | Result | Named case among the failures |
|---|---|---|
| R1 | KILLED | P3 (`without cognitive_skills the cognitive block reads ...`) among 6 failed (also P4, P5 and the 503, malformed-member and thrown-read cases) |
| R2 | KILLED | P3 among 2 failed (also P6) |
| R3 | KILLED | P4 (`the populations are named: ...`) among 3 failed (also P3 and P5) |
| R4 | KILLED | P3 among 2 failed (also P6) |

No row survived, so criterion 5 holds. §11 on the repair: criterion 1's first and third greps print nothing and its second prints exactly the three Locker lines (the round-1 strings `SKILLS ENABLED FOR THIS CREW` and `None enabled for this crew` appear nowhere in `ui/src` and `ui/e2e`); criterion 2's two counts are 1 and 1.

**After BF-1070 (2026-12-15).** The other lane's BF-1070 (`prompts/bf-1070-service-record-live-rank-and-active-skills.md`) merged first, in PR #2162 with BF-1069 and BF-1071 (`origin/main` `798d32bf70c4274bd36d471e46ffced894f0829a`, 2026-12-15T07:28:08Z; its head `2e918f7ba` is the one fetched at 07:12Z, and the merge tree equals it). `acm.get_consolidated_profile` now takes the record's rank from the live trust score (`_live_rank`) and filters block 7 by the ontology's department (`_live_department`) and that rank, each falling back to the profile store's value. F-S4-3 is resolved except in those fallbacks. The Architect kept "on record" (read-only bridge call, 2026-12-15): it is true on every branch before and after BF-1070. "Enabled" would make the count and the empty line false in the fallbacks, where the record filters and the panel and the loaders do not (`read_runtime_skill_standing` gives `None` for a missing half). The branch took the merge as `55e8e04c8` (conflicts only in `PROGRESS.md`, `DECISIONS.md` and the ledger pair: the two trackers are the union with the BF-1068 entry first, checked by the tracker-merge verifier against the base `4d1c73473`; the ledger pair was regenerated and `--check` passes; the merged tree differs from `origin/main` in exactly this branch's 8 files) and the repair as `7123ac7bf`. Changed: one comment line in `ServiceRecord.tsx`, the reasons of P3 to P5, P6's line cite, and the text of §§1, 2, 3, 4, 7, 8, 9, 10 and 12 (cites into `acm.py`, `skill_catalog.py` and `routers/crew.py` moved to the merged tree; §13 stays as dated at `2faf29e23`); no string and no matcher. Readings: §7's bullet on the stale `acm.py` comment now names only the `skill_catalog.py` docstring line, because BF-1070 rewrote that comment; the degraded-case bullet of §2 drops "each at its own rank", as the Architect's `DECISIONS.md` text does. Campaign of record not repeated: `ServiceRecord.tsx` differs from `03a256b3b` only in that comment line (`git diff 03a256b3b -- ui/src/components/personnel/ServiceRecord.tsx`), no row's `old` is in it, and each R1 to R4 `old` still occurs once.

**Review round 3 and its repair (2026-12-15).** A `gpt-6.1-sol` Diff Reviewer read the candidate `9ceb93d60` (the delta: the merge `55e8e04c8`, the comment repair `7123ac7bf` and the documents) and returned NOT READY with `Size findings: 0`: three documentation findings, each a new claim this delta wrote, none touching a string, a matcher or code (its properties 1, 2, 4, 5 and 7 held). F1 (P2, injected-only, regression): the text listed, among the fallbacks the record takes, a non-numeric trust score and the absence of a trust network; the record route reads and rounds the trust score before `_live_rank` runs (`acm.py:531-533`), so a non-numeric score, or a `trust_network` that is `None`, is not a fallback of the record. The fallbacks that are: the runtime has no `trust_network` attribute, a numeric score whose type is not exactly `int` or `float`, no ontology, no non-empty text answer from it, an ontology read that raises. F2 (P3, injected-only, regression): the text said an id the registry does not hold has neither a panel nor a loader; a retained agent object still reads its standing from itself (`cognitive_agent.py:402-418`), and the panel's 404 stands. F3 (P3, ordinary, regression): the merge time of #2162 is GitHub's `merged_at`, not the time of the poll. The orchestrator confirmed the three by reading the code and by `gh api`. The Architect decided the round-three brake (read-only bridge call, session `c4b51a53-a244-41ef-acef-297709165b1c`, 2026-12-15 08:06Z): one round four, limited to this repair; the wording approved with "or the read raises" added; if round four finds a new claim of the same kind, the fallback list is deleted entirely. The repair is the commit that carries this paragraph: `DECISIONS.md` and this prompt only (the fallback lists of the entry's degraded case, §8 property 8 and §10's copy; the loader clause deleted; the merge time). Reading: the antecedent of "the read raises" is made explicit ("an ontology read that raises").
