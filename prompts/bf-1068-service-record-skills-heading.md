# BF-1068 -- the Service Record names its cognitive skills list as the crew member's enabled set (#2159)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Status:** ready to build: BF-1064 (#2153) has merged as #2161 (`4d1c73473`), so its tracker entries are on the base. **Base:** `origin/main` `4d1c734730a8abc9c44e27089f4d8d0e832bf2d8`. Anchors were read at `2faf29e23`; `git diff --stat 2faf29e23 4d1c73473 -- ui/src/components/personnel` is empty (checked by the orchestrator on 2026-12-15), so every `ui/` anchor holds at the base. **Dependencies:** none in code. **Tests:** 0 new cases and 6 pin edits. **Numbers:** BF-1068 is taken by #2159's title. No AD.

## 0. Scope

UI only, in three files: `ui/src/components/personnel/ServiceRecord.tsx` and its two test files. Two string literals change. Nothing changes in routes, stores, Python, config or scripts. Rebuild `ui/dist`; no restart is needed.

## 1. Problem

- `ServiceRecord.tsx:384` sets the heading to `'COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT'`, plus ` (n)` when the field is present (`:385`).
- `:566` prints `None visible to this rank and department.` when the list is `[]`.
- The list comes from `/api/crew/{id}/record` (`:315`). That route calls `acm.get_consolidated_profile` (`routers/crew.py:265`), which calls `cognitive_skill_catalog.get_descriptions(department, agent_rank, agent_id=agent_id)` (`acm.py:537-541`). Since #2150 slice 3, `get_descriptions` with an agent id returns `effective_entries_for_agent` (`skill_catalog.py:556-559`): the department and rank defaults, plus each skill the Captain granted (even outside the department), minus each skill the Captain restricted (`:521-534`).
- So the heading claims a rule the list no longer follows. The note under Capabilities (`:591-592`) already says "enabled for this crew member", which means two places on one page disagree.
- The old wording came from AD-1312 S1b wording rule W3 / S1b-D6 ("visible, not enabled or used", `prompts/ad-1312-s1b-the-records-say-what-they-do-not-know.md:139`). Its premise no longer holds. AD-1312 slice 4 recorded this as follow-up F222 (`DECISIONS.md:24`).

## 2. Solution

- Heading: `COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER`. The ` (n)` count stays: `cognitive_skill_count` is the length of the same list (`acm.py:546`).
- Empty line: `None enabled for this crew member.`
- "Not reported." for a missing field is unchanged.
- "Enabled" claims that a skill is available, not that it is used. A listed skill may still not activate on a turn (`skill_catalog.py:549-551`), so S1b's "not used" still holds.
- **Degraded case: no marker.** The profile reports nothing that would show it. When the grant store cannot be read, the record and every turn's skill loaders fall back to the same defaults (`skill_catalog.py:504-519`), so the heading still states what the ship serves.
- Rejected:
  - "…by department and rank defaults and the Captain's switches": no more accurate on the degraded branch, longer, and it repeats the `:591` note.
  - A degrade marker: it needs a backend field the route does not have.
  - "EFFECTIVE SET": the word does not match the note directly below it.

## 3. The change (M1)

`ui/src/components/personnel/ServiceRecord.tsx`:

```
<<<<<<< SEARCH
  const cognitiveSkills = rec.cognitive_skills;
  const cognitiveHeading = 'COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT'
    + (cognitiveSkills === undefined ? '' : ` (${rec.cognitive_skill_count ?? cognitiveSkills.length})`);
=======
  const cognitiveSkills = rec.cognitive_skills;
  // BF-1068 (#2159): the record lists the crew member's effective skill set (defaults plus the Captain's On, minus Off).
  const cognitiveHeading = 'COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER'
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
                None enabled for this crew member.
              </div>
>>>>>>> REPLACE
```

## 4. Pins (M1). Each one keeps its matcher and gets its reason inline.

| Pin | File:line | Change | Inline reason |
|---|---|---|---|
| P1 | `__tests__/ServiceRecord.truth.ad1312s1b.test.tsx:22` | In `RECORD_ONLY`, replace the old heading with `'COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER'` | Add a comment line above `const RECORD_ONLY`: `// BF-1068 (#2159): the cognitive heading names the enabled set (was "VISIBLE TO THIS RANK AND DEPARTMENT").` |
| P2 | same file `:137` | In the false-fact list, `'None visible'` becomes `'None enabled'` | A comment line above the `for`: `// BF-1068 (#2159): the empty skills line now starts "None enabled"; the old prefix would test nothing.` |
| P3 | same file `:223-234` | The test title, `:226`, `:232` (`'None enabled for this crew member.'`), and `:228`, `:234` (`'COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER'` and `… (0)`) | A first line in the case: `// BF-1068 (#2159): both strings name the enabled set since #2150 slice 3.` |
| P4 | same file `:315-316` | `.toBe('COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER (1)')` | A comment line above `:315`, same reason |
| P5 | `ServiceRecord.test.tsx:118-120` | Replace the two-line comment and the string (`toContain('COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER (1)')`) | New comment: `// BF-1068 (#2159), superseding AD-1312 S1b W3: the record lists the crew member's effective skill set (acm.py get_descriptions with agent_id), so the heading says "enabled"; it still claims no use.` |
| P6 | `ServiceRecord.test.tsx:150-157` | In the comment, `(acm.py:514-526)` becomes `(acm.py:535-548)` and "empty visible population" becomes "empty enabled set (BF-1068, #2159)"; `:157` becomes `'None enabled for this crew member.'` | Inline, in the edited comment |

**No new case.** The record items carry only `name`, `description` and `skill_id` (`acm.py:543`), so a UI fixture with a "granted outside the department" skill would render exactly like a default and would prove nothing. The rule is already tested on this route: `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py:232` (grant outside the department) and `:242` (degraded case falls back to the defaults and warns).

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
| R1 | `'COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER'` | `'COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT'` | `without cognitive_skills the cognitive block reads "Not reported."; with [] it reads "None enabled for this crew member."` (P3) |
| R2 | `None enabled for this crew member.` | `None visible to this rank and department.` | the same case (P3) |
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

- The W13 note (`ServiceRecord.tsx:591-592`) and its constant (truth `:16`).
- The Ship's Locker note "access from rank and department is not listed" (`ShipsLockerPanel.tsx:343`, `ShipsLockerPanel.truth.ad1312s1b.test.tsx:15`, `e2e/ad1312s1b-records.spec.ts:141`). It only looks similar.
- The "W3 heading" wording in the truth test title at `:303`. W3 is the identifier of the wording rule, not the string.
- The comments at `acm.py:532-534` and the docstring line at `skill_catalog.py:545`. They are stale the same way, but no Captain sees them and their next lines already describe BF-1062. Python is out of scope.
- Older mentions in `DECISIONS.md`, `PROGRESS.md` and `prompts/ad-1312-*.md`. They are history.

## 8. Review brief (paste this to the Diff Reviewer)

> **Change.** BF-1068 (#2159), UI only. The Service Record's cognitive skills heading becomes `COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER (n)`, and its empty line becomes `None enabled for this crew member.`, because the record route lists the crew member's effective skill set (`acm.py:537-546` calls `get_descriptions(agent_id=…)`, which calls `effective_entries_for_agent`). Contract: `prompts/bf-1068-service-record-skills-heading.md`.
>
> **Properties.**
> 1. In `ServiceRecord.tsx`, only the two literals and one comment line change. The count expression and the three render branches are byte-identical.
> 2. No other production file changes, and nothing under `src/` (Python), `config/` or `scripts/` changes.
> 3. `visible to this rank` and `None visible` no longer appear anywhere in `ui/src` or `ui/e2e`. The Locker's "rank and department" sentence and its pins are unchanged.
> 4. Each edited assertion keeps its matcher (`toBe` stays `toBe`, `toContain` stays `toContain`) and carries a BF-1068 reason inline. The W13 constant is unchanged.
> 5. The 503 case's false-fact list still checks the empty line's prefix as it now reads.
> 6. The documents commit changes only the build notes, `PROGRESS.md`, `DECISIONS.md` (one new BF-1068 entry) and the regenerated ledger pair.
> 7. Each mutation row's `old` occurs exactly once, and each kill names the row's case.
>
> **Tags.** For each finding give: severity, reach (ordinary or injected-only), regression (yes/no), and size where it applies.
>
> **Consumers.** Personnel's Service Record overlay; the Vitest files under `src/components/personnel`.
>
> **Live probes.** None.

## 9. PR text rules

- **Subject:** no `AD-` or `BF-`, and none of the words close, fix or resolve. Example: `HXI: the Service Record names its cognitive skills as the crew member's enabled set`.
- **Body:**
  - UI only; rebuild `ui/dist`, no restart.
  - The Architect decided the wording and that the degraded case gets no marker, which overrules AD-1312 S1b W3. Overruling this costs P1–P6 and R1–R2.
  - The review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1068`, with its kind and worker count as the receipt records them.
  - It ends with `Closes #2159.`, then `Refs #2150.` and `Refs #1366.`
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 10. Tracking (M2, in this order)

1. **This prompt:** append `## Build notes` with any departure (with evidence) and the campaign of record.
2. **`PROGRESS.md`:** a new top entry directly under `# ProbOS Progress`, above BF-1064's:
   `**BF-1068 (2026-12-14), #2159 -- the Service Record's cognitive skills heading and its empty line say "enabled for this crew member", which is what the list has been since #2150 slice 3.**` with these bullets:
   - **Cause:** `:384` and `:566` against `acm.py:537-546`.
   - **Change:** the two strings; the count is kept; rebuild `ui/dist`.
   - **Tests:** 0 new cases, pins P1–P6, the test count unchanged; mutation 4 of 4 rows killed.
   - **Recorded, not done:** no degrade marker, because the profile reports none and the record and the loaders fall back to the same defaults.
   - **Closes:** AD-1312 slice 4's follow-up F222.
   - **Contract:** the path to this prompt.
3. **`DECISIONS.md`:** a new entry directly under `## Era V — Civilization (Phases 31-36)`, above BF-1064's. ASCII:

   ### BF-1068 -- the Service Record's cognitive skills list is named as the crew member's enabled set (2026-12-14, #2159)

   - **The rule.** The heading reads `COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER (n)` and the empty line reads `None enabled for this crew member.`; the count and "Not reported." are unchanged.
   - **Why.** AD-1312 S1b named the list "visible to this rank and department" (W3, S1b-D6: "visible, not enabled or used") when it held the department and rank defaults. Since #2150 slice 3 the record route lists the effective set (`get_descriptions` with `agent_id`, so `effective_entries_for_agent`), so W3's premise no longer holds; "not used" still does. The words match the Capabilities note on the same page.
   - **Degraded case.** No marker: the profile reports none, and on a grant-store read failure the record and every turn's skill loaders fall back to the same defaults, so the heading still states what the ship serves.
   - **Rejected.** "...by department and rank defaults and the Captain's switches" (no more accurate on the degraded branch, and it repeats the note); a degrade marker (it needs a backend field).
4. **`docs/development/roadmap.md`:** no row. The Bug Tracker lists only open bugs that were deliberately not fixed.
5. **Ledger pair:** run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online`, once the two files are final. It runs offline and rewrites `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
6. **One documents commit.** Stage by path; never `git add -A`.
7. **Check:** `gen_ad_ledger.py --check` exits 0 on the committed tree.

## 11. Acceptance criteria

1. `grep -rn -i -E "visible to this rank|None visible" ui/src ui/e2e` prints nothing. `grep -rn -i "rank and department" ui/src ui/e2e` prints exactly the 3 Locker lines (§7).
2. In `ServiceRecord.tsx`, `grep -c -F "'COGNITIVE SKILLS ENABLED FOR THIS CREW MEMBER'"` prints 1 and `grep -c -F "None enabled for this crew member."` prints 1.
3. `git diff --name-only origin/main...HEAD` lists exactly 8 files: the 3 of M1, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
4. `npx tsc -b` and `npx vitest run src/components/personnel` exit 0, with the same test count as the base.
5. The campaign of record shows R1–R4 each killed by its named case.
6. `gen_ad_ledger.py --check` exits 0 at the final HEAD, and `grep -c -F "### BF-1068 -- " DECISIONS.md` prints 1.
7. The broad gate is green and has a receipt: `scripts/run_test_gate.py --label bf-1068 --receipt logs/gates/bf-1068.receipt.json`.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 12. Prior Art and Blind Spots

- This is a label fix, so I skipped the reference-project review and the overdue-project check (date used: 2026-12-14).
- **Blind spot, absorbed:** the issue said `SkillBridge.get_profile` produces the list. The Service Record actually reads `acm.py:537-546`; the cause is the same.
- **Blind spot, absorbed:** the false-fact entry at truth `:137` would quietly stop testing anything.
- **Blind spot, considered and deferred:** a "switches not applied" signal on the profile. It needs a backend field. The degrade is already logged at warning (`skill_catalog.py:514-518`), and only a local grant-store read failure can trigger it.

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

**Built 2026-12-15 (UTC) by Builders on `claude-sonnet-5.5`, from `origin/main` `4d1c734730a8abc9c44e27089f4d8d0e832bf2d8` (BF-1064 merged as #2161).** Commits on the branch: this prompt `7894a92a5`, M1 `c023b3caa` (tree `a134080863814900901fcc3e9e99c37b2373fbb1`) and the documents commit. The Architect's decisions are recorded on #2159 (`issuecomment-7725004168`). Leftovers (AD-1359): none.

**M1 (§3, §4).** Built as written, with the one departure below. Checks: `npx tsc -b` exit 0; `npx vitest run --maxWorkers=2 --cache=false src/components/personnel`: 18 files and 123 tests before and after (0 new cases); with `src/components/ui/__tests__/convertedAreas.guard.test.ts` (it reads `ServiceRecord.tsx` as `?raw`): 19 files, 187 tests passed. On the committed M1: `git grep -n -i -E "visible to this rank|None visible" -- ui/src ui/e2e` prints nothing; `git grep -n -i "rank and department" -- ui/src ui/e2e` prints exactly the three Locker lines (`ui/e2e/ad1312s1b-records.spec.ts:141`, `ShipsLockerPanel.tsx:343`, `ShipsLockerPanel.truth.ad1312s1b.test.tsx:15`); §11 criterion 2's two counts are 1 and 1; each of §5's four `old` strings occurs once.

**Departure: §4 P1's comment against §11 criterion 1.** P1's mandated comment quoted the old heading, so criterion 1 (and §8 property 3) could not hold with it. The Builder built P1 as written, stopped and returned the finding. The orchestrator took criterion 1 over the comment text (the intent of both is that the old strings occur nowhere in `ui/src` and `ui/e2e`) and had the comment reworded to "(it was the rank-and-department visibility heading)". The wording of P1 in §4 above is unchanged; this note is the annotation.

**Readings** the Builder took where the prompt is silent are in M1's commit body (`git show -s c023b3caa`): where the P1 and P2 comments sit, that P3's comment is the first line of its case, P4's comment wording (P3's wording has no referent there) and P5's one-line comment. The W13 note now sits at `ServiceRecord.tsx:592-593`, one line below the base anchor of §7 (`:591-592`), because M1 added one comment line above it.

**P2 has no §5 row.** It is a maintenance pin: it keeps the false-fact entry testing something once the old prefix is gone. R1 to R4 mutate the read state and the pin guards the unavailable state, so no row is expected to kill it alone.

**The campaign of record (§5).** Base: the M1 commit `c023b3caa`, tree `a134080863814900901fcc3e9e99c37b2373fbb1`; `ServiceRecord.tsx` sha256 `2c9bdcedeb99b952f38cbc4e431b8590059fac5e1b6ad9baf3bfb27f526b6fef`. Run on 2026-12-15 (UTC) in an export of that commit (`ui` only, `node_modules` by junction). Each `old` occurs once, the harness restores the file and compares it by hash after every row (0 restore failures in 4 row runs), and the command is `npx vitest run --maxWorkers=2 --cache=false src/components/personnel`. Baseline `Tests  123 passed (123)`.

| Row | Result | Named case among the failures |
|---|---|---|
| R1 | KILLED | P3 (`without cognitive_skills the cognitive block reads ...`) among 6 failed (also P4 and P5, and the 503, malformed-member and thrown-read cases, which open with the read-record premise) |
| R2 | KILLED | P3 among 2 failed (also P6, `2. empty facets degrade gracefully`) |
| R3 | KILLED | P4 (`the populations are named: ...`) among 3 failed (also P3 and P5) |
| R4 | KILLED | P3 among 2 failed (also P6) |

No row survived, so criterion 5 holds.
