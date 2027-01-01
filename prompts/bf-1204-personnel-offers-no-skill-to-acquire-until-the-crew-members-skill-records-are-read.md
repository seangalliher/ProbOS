# BF-1204 -- Personnel offers no skill to acquire until the crew member's skill records are read

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01: after round 1 of the contract review (six text findings, which the Architect held true against the tree, with two differences of detail and one further writer: the recovery after a read that keeps failing (a press on the selected row starts no read; another crew member and back, another view of Personnel and back to Roster, Retry or a reload do); the residual risk, which now names a Roles Apply that still runs when the records are read and the vessel's own acquisition of a skill besides another window; the focus statements, which name the focused element and are said to be by reading; the scope sentence; the census of the picker's mounts; and the screen-reader reading of the disabled select) and, by the orchestrator, after round 2 (three P4 text findings, each verified against the code: the boundary of the page's reads, the vessel's own acquisition of a skill, and the sentence on the enabled select's focus; no round 3, under the lane's rule for text-only repairs). The production block, the test blocks and the mutation rows are as the Architect first wrote them.

**Status:** revision 2, after round 2 of the contract review
**Issue:** #2034 (F498). It stays open.
**Depends on:** BF-1199 (the pick is the kept choice only while the list offers it; merged).
**Tests:** 3 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The list of skills to acquire in Personnel's Skill records. UI only. This change shares no production or test file with BF-1205 (`ProfileChatTab.tsx`) or BF-1206 (`ClinicalPanel.tsx`), nor with the three changes of batch 12. All of them add entries to `DECISIONS.md` and `PROGRESS.md`.

**Short names:** **SM** `ui/src/components/personnel/SkillManagement.tsx`; **RS** `ui/src/utils/resourceState.ts`; **CW** `ui/src/components/personnel/crewWrites.ts`; **TA** `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx`; **TP** `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`. Only SM and TA change. **X** and **Y** are two crew members.

| Blocks | New runs | On the base | Mutation rows | Whole suite on `main`'s `ui` tree, one test skipped |
|---|---|---|---|---|
| SM-1, TA-1, TA-2 | 3 | 2 fail, 1 passes | 1 to 7 | 629 files, 7,805 passed |

## 1. Problem

The list offers the catalog's skills that the crew member does not hold. Skill records that are not there count as none held (SM:239-242). The select then offers the whole catalog, with the skills that the crew member holds.

**When the records are not there and the catalog is**

1. They are being read, after Personnel opened, after another crew member was selected, or after Retry (SM:147-157), and the catalog answered first.
2. That read failed.
3. A write was confirmed, and the read that follows it failed. That read keeps no earlier records (SM:131, 136).

**What a press then does.** Acquire sends the picked skill at level 1 (SM:177-190). By reading, the vessel writes a new record over a held one, with a 200 for the answer (`src/probos/routers/crew.py:911-918`; `src/probos/skill_framework.py:1526-1536, 1949-1957`). The level, the acquisition time, the exercise count, the assessment history and a suspension are lost.

**Reach.** Ordinary: a failed read of the skill records, or a press before that read is answered, with the catalog read. By reading; not measured in a browser.

## 2. Solution

**Rule.** The page offers a skill only when it knows what the crew member holds.

| Skill records | The list | Acquire | The line above says |
|---|---|---|---|
| being read: first read, another crew member, or Retry | the placeholder only | off | `Skill records: Loading.` |
| the read failed | the placeholder only | off | what failed, with Retry when the failure can be retried |
| read, none held | the whole catalog | on with a pick | `No developmental skills.` |
| read, some held | the catalog without them | on with a pick | nothing |
| being read again after a confirmed write | as the read before it | as before | as before |

The last three rows are today's behaviour. An Acquire that runs keeps its pending mark in every row (SM:392-397).

- **One answer for all three.** BF-1199's `pick` is derived from the list (SM:245). An empty list therefore empties the select's value and turns the button and the handler off.
- **The kept choice stays.** It shows again once the catalog and the records are read, if the list still offers it. A confirmed Acquire empties it only if it is the one that was sent, as before (SM:188).
- **No new text.** The Skill records line stands above the picker and is a `status` region. Only the catalog's own failure line can stand between them.
- **The select stays enabled.** It keeps its name "Skill to acquire", its place in the Tab order and the focus if it has it (by reading; not measured in a browser). The page does the same today while the catalog is read.
  - A natively disabled select leaves the Tab order, and one that has the focus when it becomes disabled drops it in Chromium. By reading; not measured in a browser.
  - It would keep its accessible name and a disabled state, which a screen reader can expose. By reading; not measured in a screen reader. So the choice rests on the keyboard, not on an announcement.

### Limits

- **A read that keeps failing** keeps him from acquiring on this page. He presses Retry. When the failure offers no Retry, he selects another crew member and then this one, or another view of Personnel and then Roster, or reloads the page.
  - A press on the row of the crew member who is already selected starts no read. Closing Personnel and opening it again reads only the roster, because its contents stay mounted. By reading; not measured in a browser.
- **Until the list is read again after a confirmed Acquire,** it still offers that skill, for the length of that one read, as today.
- **After an Acquire that got no OK answer,** the vessel may have stored the skill (CW:35-44). The list still offers it until the records are read again, as today.
- **A skill that another writer acquires after this read** is still offered here until the records are read again, as today. By reading, the other writers are:
  - another window;
  - a Roles Apply in this console that still runs when the records are read, after he went from Roles back to Roster. It sends through `roleWrites`. For the refresh after a write this page subscribes only to `skillWrites`, and the readers of that instance run on OK answers only (SM:172; CW:43-51), so an answer of `roleWrites` starts no read. An Apply that stored its skills before this read is harmless;
  - the vessel itself, which can auto-acquire a skill that a crew member has no record of while it records an exercise of that skill (`src/probos/cognitive/skill_bridge.py:209-219`).
- **A vessel without its skill service** answers an empty list with a 200 (`crew.py:871-873`), which reads as none held. By reading, its Acquire then answers 503 (`:895-897`).
- **Focus.** An Acquire that has the focus when it becomes natively disabled drops it in Chromium (F334). By reading; not measured in a browser.
  - This change adds one case: a read after a confirmed write fails while Acquire has the focus, a pick shows and no Acquire is pending. On the base the button stayed enabled there.
  - Retry adds none: it first moves the focus to the Skill records region (SM:166-169).
  - A press on a roster row adds none: by reading, the focus is then on that row.

### Rejected

- **A gate on the status.** Each read starts from an idle state (SM:131), so the records are there exactly when the status is `ready` or `empty` (RS:39-48, 78-84). A status gate would name both states to say the same thing.
- **A refusal on the press,** as Tool Certifications has (`ui/src/components/personnel/ToolCertifications.tsx:206-211`). The list would still show held skills as skills to acquire.
- **A placeholder of its own, or a disabled select.** See above.
- **Keeping the last records of a crew member after a failed read.** It is a larger change, and the row does not ask for it.
- **A refusal by the vessel.** It is a row of its own (F475).

## 3. The change

**SM-1.** The SEARCH text occurs once in `ui/src/components/personnel/SkillManagement.tsx`.

```
<<<<<<< SEARCH
  const acquirable = catalog.filter(c => !held.has(c.skill_id));
  // BF-1199 (#2034 F474): the kept choice is the pick only while the list offers it, so Acquire sends what the select shows.
  // It is kept, and is the pick again when the catalog is back, if the list still offers it.
=======
  // BF-1204 (#2034 F498): without the skill records (a read that runs, or failed) the page cannot tell what is held, so it offers nothing.
  const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));
  // BF-1199 (#2034 F474): the kept choice is the pick only while the list offers it, so Acquire sends what the select shows.
  // It is kept, and is the pick again when the catalog and the skill records are read, if the list still offers it.
>>>>>>> REPLACE
```

## 4. Tests

Both blocks are in TA. It renders the real console and doubles `fetch` only. Its double lists the requests that Personnel makes for a crew of two and fails the case on any other (TA:25-35, 79). The cases go into the describe of BF-1199, whose helpers they use. Each SEARCH occurs once.

**TA-1.**

```
<<<<<<< SEARCH
 * crew member, so each case has its own crew. BF-1199 (the last describe): Acquire sends only a skill that its list shows. */
=======
 * crew member, so each case has its own crew. BF-1199 (the last describe): Acquire sends only a skill that its list shows.
 * BF-1204 (its last three cases): the list offers nothing until the skill records are read. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
    expect(options(), 'premise: the list was read again').toEqual(['', 'first-aid']);
    expect(value(PICK)).toBe('first-aid');
    expect(screen.getByTestId(ACQUIRE)).toBeEnabled();
    await press(ACQUIRE);
    expect(writes).toEqual([acquired(x)]);
  });
});
=======
    expect(options(), 'premise: the list was read again').toEqual(['', 'first-aid']);
    expect(value(PICK)).toBe('first-aid');
    expect(screen.getByTestId(ACQUIRE)).toBeEnabled();
    await press(ACQUIRE);
    expect(writes).toEqual([acquired(x)]);
  });

  it('T-7 after a failed read of the skill records nothing is offered or sent; after Retry the list leaves out what is held, and the pick is back', async () => {
    const [x, y] = aboard('t7');
    const records = `GET /api/crew/${x}/skills`;
    routes.set(records, () => holds('astrogation'));
    await open();
    await select(x);
    enter(PICK, 'first-aid');
    expect(options(), 'premise: astrogation is held').toEqual(['', 'first-aid']);
    expect(value(PICK), 'premise: the other skill was picked').toBe('first-aid');

    routes.set(records, () => answer({ detail: 'down' }, 503));
    await select(y);
    await select(x);
    const retry = screen.getByRole('button', { name: 'Retry Skill records' });
    expect(options()).toEqual(['']);
    expect(value(PICK)).toBe('');
    expect(screen.getByTestId(ACQUIRE)).toBeDisabled();
    await press(ACQUIRE);
    expect(writes).toEqual([]);

    routes.set(records, () => holds('astrogation'));
    await act(async () => { fireEvent.click(retry); });
    expect(options()).toEqual(['', 'first-aid']);
    expect(value(PICK)).toBe('first-aid');
    expect(screen.getByTestId(ACQUIRE)).toBeEnabled();
    await press(ACQUIRE);
    expect(writes).toEqual([acquired(x)]);
  });

  it('T-8 while the skill records of the crew member now selected are being read, nothing is offered or sent', async () => {
    const [x, y] = aboard('t8');
    let give = (): void => {};
    const held = new Promise<void>((resolve) => { give = resolve; });
    routes.set(`GET /api/crew/${y}/skills`, async () => { await held; return holds('first-aid'); });
    await open();
    await select(x);
    expect(options(), 'premise: X holds nothing, and the whole catalog is offered').toEqual(['', 'first-aid', 'astrogation']);
    try {
      await select(y);
      expect(screen.getByText('Skill records: Loading.'), 'premise: the read for Y runs').toBeInTheDocument();
      expect(options()).toEqual(['']);
      expect(screen.getByTestId(ACQUIRE)).toBeDisabled();
      await press(ACQUIRE);
      expect(writes).toEqual([]);
    } finally {
      await act(async () => { give(); });
    }
    expect(options()).toEqual(['', 'astrogation']);
  });

  it('T-9 the list stays while the skill records are read again after a confirmed Acquire', async () => {
    const [x] = aboard('t9');
    let rereads = 0;
    let give = (): void => {};
    const held = new Promise<void>((resolve) => { give = resolve; });
    routes.set(`POST /api/crew/${x}/skills`, (sent) => {
      routes.set(`GET /api/crew/${x}/skills`, async () => { rereads += 1; await held; return holds('first-aid'); });
      return answer({ skill_id: sent.skill_id });
    });
    await open();
    await select(x);
    enter(PICK, 'first-aid');
    expect(value(PICK), 'premise: the skill was picked').toBe('first-aid');
    try {
      await press(ACQUIRE);
      expect(writes, 'premise: one Acquire was sent').toEqual([acquired(x)]);
      expect(value(PICK), 'premise: it was confirmed').toBe('');
      expect(rereads, 'premise: the records are being read again').toBe(1);
      expect(options()).toEqual(['', 'first-aid', 'astrogation']);
    } finally {
      await act(async () => { give(); });
    }
    expect(options()).toEqual(['', 'astrogation']);
    expect(writes).toHaveLength(1);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| T-7 | `expect(options()).toEqual([''])` after the failed read. It receives the whole catalog, with the held `astrogation` |
| T-8 | `expect(options()).toEqual([''])` while the read runs. It receives the whole catalog |
| T-9 | none: it passes on the base and guards today's behaviour |

- **That the catalog was read** in T-7 and T-8 shows in what the base receives.
- **Held answers.** T-8 and T-9 each hold one read. It starts inside the `try`, and the `finally` releases it, also after a failed assertion. T-7 holds none.
- **Writes.** T-7 sends one Acquire, after Retry. T-8 sends none. T-9 sends one.
- **Timers.** The one timer that the new cases reach is the 15 s limit of each read (RS:102). The read's `finally` clears it (RS:115) when the answer comes or the console unmounts.

**Existing cases that use the picker** stay green, by reading. At each press that must send, the records are read and the list offers the skill:

- TA T-2 to T-6, and TP W-6 (TP:280-323);
- 6.7-1 and 6.7-2 of `SkillManagement.reads.ad1312s4.test.tsx`, which wait for the option before they use it (`:108, 132`);
- `SkillManagement.test.tsx:85-110`, which changes the select as soon as it exists (`:89-90, 104-105`). It depends today on the catalog being there by then. Its double answers both reads after the same number of steps, and the records are asked for first (SM:152, 155). If one of these two cases fails in M2, stop and report; do not add a wait.

**No browser row.** The list and the button's `disabled` are computed while rendering, and jsdom shows both. Nothing remounts, and no layout, text or request changes. The focus case of the Limits is F334's.

## 5. Enumeration

**The class:** a list to choose from that leaves out what a read says is there already, and takes a missing read for none.

**Searches** over `ui/src`, without `*.test.*` files:

- S1 `<(Select|select)\b`: 33 lines in 16 files.
- S2 `!\w+\.has\(|!\w+(\.\w+)*\.includes\(|!\(?[\w.?]+\.some\(`: 74 lines in 40 files. Two of them build a list that is offered: SM:242 and `AddParticipantPopover.tsx:46`.

| Where | Verdict |
|---|---|
| SM:242 | **the defect**, repaired here |
| `ui/src/components/profile/AddParticipantPopover.tsx:46` | none: it leaves out the picks of New Chat (`ui/src/components/chats/NewChatModal.tsx:187`) or the participants of the thread that the header draws (`ui/src/components/profile/GroupChatHeader.tsx:53, 348`). Neither is a read of its own |
| `ui/src/components/personnel/ToolCertifications.tsx:369, 425` | none: the roster and the whole tool catalog are offered, whatever is held, and nothing is drafted until the certifications are read (`:206-211`) |
| `ui/src/components/personnel/RolePicker.tsx:154, 185` | none: the roster and all roles are offered, and the page does not say which apply |
| `ui/src/components/personnel/SkillLibrary.tsx:218, 353` | none: fixed categories |
| `ui/src/components/personnel/StandingOrders.tsx` | none: it has no list to pick from |
| `ui/src/components/mcp/McpDepartmentLockers.tsx:241-270` | none: the form shows only after the grants are read (`:235`), and it leaves nothing out |
| the other selects of S1 | none leaves out what is held. BF-1199's contract, section 5, lists them; the Voice select is F499 |

No further row comes from this census.

## 6. Mutation table

7 rows, all in SM. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SM | `const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));` | `const acquirable = catalog.filter(c => !held.has(c.skill_id));` | T-7, T-8 |
| 2 | SM | `const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));` | `const acquirable = skillsView.status === 'loading' ? [] : catalog.filter(c => !held.has(c.skill_id));` | T-7 |
| 3 | SM | `const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));` | `const acquirable = isReadIssue(skillsView.status) ? [] : catalog.filter(c => !held.has(c.skill_id));` | T-8 |
| 4 | SM | `const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));` | `const acquirable = skillsView.status !== 'ready' ? [] : catalog.filter(c => !held.has(c.skill_id));` | T-2, T-8 |
| 5 | SM | `await readSkills(live.current.controller.signal);` | `setSkillsState(loadingResource(idleResource<SkillsPayload>(agentId), agentId)); await readSkills(live.current.controller.signal);` | T-9 |
| 6 | SM | `{acquirable.map(c => (` | `{catalog.filter(c => !held.has(c.skill_id)).map(c => (` | T-7, T-8 |
| 7 | SM | `void readSkills(controller.signal);` | `setPick(''); void readSkills(controller.signal);` | T-2, T-7 |

- **Row 1** is the base. **Row 2** forgets a failed read, **row 3** a running one, and **row 4** takes a crew member who holds nothing for one whose records are not read.
- **Row 5** empties the list while the records are read again after a write. **Row 6** shows the list while the button is off. **Row 7** clears the kept choice when a read starts.
- **Bounded.** Every row runs TA only, and no row changes the dependencies of an effect or of a callback.
  - Rows 1 to 4 and 6 change what one render computes.
  - Row 5 sets a state once for each OK answer, and no effect depends on it.
  - Row 7 sets the kept choice once for each run of the read effect. That effect depends on the crew member, the attempt and the two read functions (SM:157), and none of them changes with the choice.
- **No row for `skillsState` in place of `skillsView`.** They differ for one commit only, before the read effect sets Loading, and no case looks there.
- BF-1199's rows for the `pick` line and for the button are not repeated: both lines are unchanged.

The campaign runs once, on the reviewed tree. Its baseline is TA (10 runs). Record the base tree and the sha256 of SM and TA.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 10. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SM, RS, CW or TA since the tree in the header goes to the Architect. Repeat the searches of Absence Verified.
2. **Applies all blocks** in a scratch tree, records the sha256 of SM and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (7 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (10) | TP, `SkillManagement.test`, `SkillManagement.reads.ad1312s4`, `StandingOrders.test`, `ServiceRecord.test`, `ServiceRecord.access.ad1312s4`, `CrewPersonnelConsole.test`, `CrewPersonnelConsole.preselect.ad1312s1a`, `PersonnelLifecycle.ad1312s4`, `convertedAreas.guard` |

BF-1199's record gives 149 passed for Run B on the `ui` tree before it and with it, and 4 act lines, all in `CrewPersonnelConsole.test.tsx`. Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 10 run, 2 fail and 8 pass, each fail at the assertion of section 4, no hang |
| M2 | SM-1; Runs A and B | A 10 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 7 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The reads, what starts them, their status lines and their Retry.
- The Acquire request, its pending mark and its words (CW).
- BF-1199's rule for the pick, and the choice that is kept by crew member.
- The skill rows, their buttons and the armed confirmations.
- The Service Record and the vessel. F475 stays as it is.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F498 on #2034.

**New rows for #2034:** none.

**Amendment of F334** (a control that has the focus drops it when it becomes disabled or leaves; the row already names Acquire): an Acquire that has the focus now also drops it when the read after a confirmed write fails while a pick shows and no Acquire is pending, because it then becomes natively disabled (SM:242-245, 397). By reading; not measured in a browser. Search terms: `F334`, `Acquire in Personnel`.

**For the main lane (vessel):** F475, unchanged. Until the skill records are read again, this page can still send a held skill: after an Acquire that got no OK answer, after a confirmed one, and when another writer acquired the skill after the last read (another window, a Roles Apply in this console, or the vessel itself; see the Limits).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. While the skill records of the crew member on screen are not read, the select holds only its placeholder, Acquire is off unless one runs, and no press sends a request.
2. With the records read, also as an empty list, the select offers the catalog without what is held.
3. A read after a confirmed write does not empty the list while it runs.
4. The kept choice is never cleared by this change, and shows again when the list offers it.
5. T-7 and T-8 fail on the base at the assertion of section 4, and T-9 passes there. No case makes a request that is not listed, and none leaves a held read or a timer behind, also when an assertion fails.
6. Section 5 names every offered list of the class that its searches find, and each verdict is right.
7. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1204, claimed on #2173 (`8271500896`) and confirmed there (`8271534983`). The Architect found no use of it in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1204 -- Personnel offers no skill to acquire until the crew member's skill records are read (<date>, #2034 F498)
- **The rule.** The list of skills to acquire leaves out what the crew member holds, so it offers nothing until the page knows that: not while the skill records are read, and not after that read failed. BF-1199's entry names this as what it did not cover.
- **How.** The list is empty while there are no records, and the pick and the Acquire button follow from the list. The choice is kept, and shows again once the catalog and the records are read, if the list still offers it. While the records are read again after a confirmed write, the list stays as it was.
- **What it prevents.** The page took missing records for none held and offered the whole catalog. A press then sent a held skill at level 1, and by reading the vessel writes a new record over the held one.
- **What it does not cover.** While the read keeps failing, nothing can be acquired on this page. Until the records are read again after an Acquire, the list still offers that skill. It also still offers a skill that another writer acquired after the last read: another window, a Roles Apply in this console, or the vessel itself. The vessel still replaces the record of a held skill.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1204 (<date>), #2034 -- Personnel offers no skill to acquire until the crew member's skill records are read.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the amendment of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: Personnel offers no skill to acquire until the crew member's skill records are read`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1204: Personnel offers no skill to acquire until the skill records are read (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1204 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Personnel's Skill records, the list of skills to acquire also offered skills that the crew member holds while the skill records were being read, or after that read failed. Acquiring one could put the crew member's record of that skill back to level 1.
  - Now the list offers nothing until the records are read. The line above it says Loading, or what failed, with Retry when the failure can be retried. A skill picked before is there again afterwards, if the list still offers it.
  - What it does not do: while that read keeps failing, nothing can be acquired on this page. The list can still offer a skill that was acquired after the last read, here, in another window, by a Roles Apply or by the vessel itself, until the records are read again. The vessel still replaces the record of a held skill when it is asked to.
  - No request changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on `main`'s `ui` tree: **629** files, **7,805** passed, 1 skipped (the measured base: 629 files, 7,802 passed). On batch 12's tree, whose 631 files and 7,837 passed are a prediction, add 3 passed and no file. The orchestrator measures the base again on the batch tree.

**The Captain:** no live check. The case needs a failed or slow read, and an Acquire writes a skill record.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 7 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1199's derived pick, which this gate feeds, and the rule of Tool Certifications that nothing is drafted while its list is not read.

**External.** None searched: this is one condition in our own form.

**Blind spots that the row does not name**

- A failed read after a confirmed write drops the records too, so the page offered the whole catalog again at that point (section 1, case 3).
- While the records are read again after a confirmed Acquire, the list still offers that skill (Limits).
- An empty list with a 200 can mean that the vessel has no skill service (Limits).
- Other writers can acquire a skill after the read, and this page gets no notice: another window, a Roles Apply in this console, and the vessel itself (Limits).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| both reads start from an idle state; what starts them; the read after a write sets no Loading | SM:129-145; 147-157; 159-163 |
| the view of this crew member, the held set, the list and the pick | SM:235-245 |
| the handler, and what a confirmed Acquire empties | SM:177-190 |
| the Skill records line, the catalog's line, the select and the button | SM:254; 363-365; 369-391; 392-405 |
| Retry moves the focus to the region first | SM:165-169, 249 |
| a loading or failed read that starts from an idle state has no data; a good one is `ready` or `empty` with data | RS:30-48, 62-85 |
| the limit of a read, and its end | RS:102-105, 114-117 |
| the status line is a `status` region, and Retry shows only when the failure can be retried | `ui/src/components/ui/ResourceStatus.tsx:20-45` |
| an OK answer reads again, then confirms; any other answer reads nothing | CW:43-51 |
| a pending button is not natively disabled | `ui/src/components/ui/Button.tsx:53-74` |
| the kept choice is one for each crew member | `ui/src/components/personnel/useMemberState.ts:7-16` |
| the vessel's two routes and the new record | `src/probos/routers/crew.py:861-882, 885-918`; `src/probos/skill_framework.py:1526-1536, 1945-1958` |
| a roster row is a button; the console draws the Service Record, and it the picker | `CrewPersonnelConsole.tsx:461-463, 503`; `ServiceRecord.tsx:597` |
| a press on the selected row sets the same id; another view unmounts the picker; the console stays mounted when it is shut, and opening it reads the roster | `CrewPersonnelConsole.tsx:465`; `:390-424`; `:146-155, 288-297`, `ui/src/App.tsx:144` |
| a Roles Apply sends through `roleWrites`; for the refresh after a write this page subscribes only to `skillWrites`, whose readers run on OK answers; the views can be changed while it runs | `RolePicker.tsx:118-142`, CW:59-61; SM:172; `CrewPersonnelConsole.tsx:358-387` |
| the vessel's Apply acquires skills | `src/probos/routers/crew.py:635-642`; `src/probos/acm.py:656-670`; `src/probos/commissioning.py:65-92` |
| the vessel can auto-acquire a skill that has no record while it records an exercise | `src/probos/cognitive/skill_bridge.py:209-219`; `src/probos/cognitive/cognitive_agent.py:8191-8213`; `src/probos/sop/jit_bridge.py:223-233` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production mount of the picker | `SkillManagement` over `ui/src/components`, without `*.test.tsx` | 6 lines in 3 files: `ServiceRecord.tsx:35, 597` (the import and the mount); SM:114 (its declaration); `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts:34, 87, 372` (a `?raw` import of SM's source, its map entry and its entry in the expected list of sources) |
| no other test, and no browser spec, uses the picker | `Skill to acquire\|skill-acquire\|'Acquire'\|Select a skill to acquire` over `ui/e2e` and `ui/src` (`\|` stands for the bar) | SM and 4 test files, all named in section 4; `ui/e2e` 0 |
| the names of the new cases are free in TA | `rereads\|T-7\|T-8\|T-9` in TA | 0 |
| the number is free | `BF-1204\|bf1204` over the `.md`, `.ts`, `.tsx`, `.py` and `.json` files of the tree; `git log --all --grep=BF-1204` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f219` on the branch `fix/bf-1204-personnel-offers-no-skill-to-acquire-until-the-crew-members-skill-records-are-read-20270101`, cut from `4bfa3abe6309fcfb56e6f071f42afbad0858bc42` (batch 12's head when this contract was written; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, which batch 12's pull request carried into `origin/main`), and merged, with the other items of batch 13 (BF-1204, BF-1206 and BF-1209), into the batch branch `fix/bf-1204-bf-1206-bf-1209-the-hxi-batch-13-20270101`, cut from `f2b7d3785aa1552d0c163e0796dc95b37249a0c8` (`origin/main` after my own pull request #2366, merged on 2027-01-01 at 07:34:21Z; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, the tree that batch 12's gate ran on) by three merge commits (`a0ce93ef9` for BF-1204, `522df2ba5` for BF-1206 and `83adde029` for BF-1209; the batch's `ui` tree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`, which differs from `a97e4fa6bd6e` only by the 6 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F498): **BF-1204**: Personnel offers no skill to acquire until the crew member's skill records are read. UI and documents only; no new AD number. The number BF-1204 was claimed on #2173 (`8271500896`, 2027-01-01 02:51:07Z, which names the range BF-1204 to BF-1209), and the main lane confirmed the range (`8271534983` at 02:53:14Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 07:43Z, before the documents (`enum_bf_numbers.py <tree> --floor 1184`; the record is `bf-enum-b13-0743z.txt` in the lane's files, and `bf-enum-b13-0743z-names.txt` lists the commits and the notes that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1204, BF-1206 and BF-1209 only for this batch's own changes (nine commits: the contract commit, the code commit and the merge commit of each slice; and the contract files), and BF-1207, of the next batch, only through its contract commit (the highest in each source is BF-1209); no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers, all as this lane's (the range claim, the main lane's confirmation of it, five later notes of the main lane that repeat that BF-1204 to BF-1209 are this lane's, and two notes of this lane), none giving one to another work item (the highest number named on #2173 is BF-1210, as the first number that nobody has claimed). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1204-personnel-offers-no-skill-to-acquire-until-the-crew-members-skill-records-are-read.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised by the Architect and the orchestrator on 2027-01-01: after round 1 of the contract review (six text findings, which the Architect held true against the tree, with two differences of detail and one further writer: the recovery after a read that keeps failing, the writers of the skill records, the focus statements, the scope sentence, the census of the picker's mounts and the screen-reader reading of a disabled select; the Architect's revision was 13 hunks) and, by the orchestrator, after round 2 (a review of the delta by the same reviewer: three P4 text findings, each verified against the code (the boundary of the page's reads, the vessel's own acquisition of a skill, and the sentence on the enabled select's focus), applied as five hunks, with no round 3 under the lane's rule for text-only repairs). The production block, the test blocks and the mutation rows are as the Architect first wrote them. The contract was committed before the code, as `1157adabc49504e590473663cba2eef4ea1ed6af` at 04:48:21Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1204: Personnel offers no skill to acquire until the crew member's skill records are read.** In Personnel's Skill records (`ui/src/components/personnel/SkillManagement.tsx`, SM) the list of skills to acquire counted skill records that were not there (being read for the first time, after another crew member was selected or after Retry, or a read that failed) as none held, so its select offered the whole catalog, with the skills that the crew member holds, and a press of Acquire sent one of them at level 1; by reading, the vessel then writes a new record over a held one (`src/probos/routers/crew.py:911-918`, `src/probos/skill_framework.py:1526-1536, 1949-1957`), with a 200 for the answer. Now `const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));`: BF-1199's derived pick empties, so the select holds only its placeholder, Acquire is off and the handler sends nothing; the select stays enabled; no new text is added (the Skill records line already says Loading, or the failure with Retry); the kept choice is not cleared and shows again once the catalog and the records are read, if the list still offers it; a read after a confirmed write does not empty the list while it runs (the page does not set Loading for it), and a failed read after one does, because it drops the records. Reach: ordinary (a failed read of the skill records, or a press before that read is answered, with the catalog read); by reading; not measured in a browser. Limits, as the contract states them: a read that keeps failing keeps him from acquiring on this page (Retry, or another crew member and back); until the list is read again after a confirmed Acquire it still offers that skill, as before; a skill that another writer acquires after this read (another window, a Roles Apply in this console that still runs, the vessel itself) is still offered until the records are read again; a vessel without its skill service answers an empty list with a 200, which reads as none held; an Acquire that has the focus when it becomes natively disabled drops it in Chromium (F334; by reading, not measured).
- **The files.** Production (1): `SkillManagement.tsx` (419 to 420 lines, +3 and -2: SM-1, one line of code and two comments). Tests: 1 existing file changed, `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx` (TA, 251 to 328 lines, +78 and -1; TA-1 and TA-2): 3 new runs (T-7 to T-9) at the end of the describe of BF-1199, 10 runs in the file (7 before: five plain cases and a table of two); no existing case changes and none is retired. Two paths in all, 81 insertions and 3 deletions (the commit `9800e15e9` at 05:20:49Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied SM-1, TA-1 and TA-2 by hash (17 tool calls, three of them `edit`, as `builder-records-b13.txt` in the lane's files records from the session log; it reported that every SEARCH matched once and no hash differed). The orchestrator compared the hashes itself, on the work tree and again at the pre-commit check: SM `2ED0A685AD4EE80473D28BF30B5E088BC5E151433D0F7CFAF20C3CFA0B7B2164` (the base's is `D0761029C27D8DB25CE3265D2B227FB1594BA2880B71DD9FA7208D08005B70CD`) and TA `246BD8C9AB937D095A0F03264326260F5C7A92B607635B009F179B0C830A3B1D` (the base's is `661725EB8DD52717C8C07BD27D4CBDC0CC46C3B8F91036C93BBDE232D21FF4EC`). The block checker read the committed contract CLEAN on the batch 12 tree and the oracle's `ui` hashes equal those of the tree of the contract's anchors. The index tree at the pre-commit check was `64aba7dd2f0f414eeea17a666b130678acbe919b`, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the reads, what starts them, their status lines and their Retry; the Acquire request, its pending mark and its words; BF-1199's rule for the pick and the choice that is kept by crew member; the skill rows, their buttons and the armed confirmations; the Service Record and the vessel. F475 (the vessel's refusal of an Acquire for a skill that is held) stays as it is.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA, `PersonnelDrafts.bf1181.test.tsx` (10 runs: the 7 that the file held and T-7 to T-9); **B** = the ten files of the contract's section 7 (`PersonnelPanels.bf1128.test.tsx`, `SkillManagement.test.tsx`, `SkillManagement.reads.ad1312s4.test.tsx`, `StandingOrders.test.tsx`, `ServiceRecord.test.tsx`, `ServiceRecord.access.ad1312s4.test.tsx`, `CrewPersonnelConsole.test.tsx`, `CrewPersonnelConsole.preselect.ad1312s1a.test.tsx`, `PersonnelLifecycle.ad1312s4.test.tsx` and `convertedAreas.guard.test.ts`): 149 runs. **The base** is the tree of `4bfa3abe6` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-base13`, whose `ui` tree `a97e4fa6bd6e` equals the contract commit's; the candidate's TA was copied over its tracked file for the red table, and restored by `git checkout` afterwards). The clock times of the runs are the `rootStart` of the `RESULT` line of each record, the start of the guarded process (the `====` line of a Vitest record, which the slice runner wrote when it called the wrapper, and the first line of the `npx tsc -b` record are a few seconds earlier); the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1204` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b13` of the lane's files). **The figures below are from runs on the final files:** SM and TA equal the oracle's `final` by sha256 (checked by the campaign before its first row and after its last, and again by the orchestrator before the commit), and nothing touched the work tree between those checks and the runs. Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (05:04:11Z) | exit 0 (23.0 s, peak 1,482 MB) |
| The red table (TA over the base's code, 05:04:47Z) | **A: 10 runs, 2 failed and 8 passed**, exit 1 (5.4 s, peak 362 MB), with no hang and no `not wrapped in act` line; T-7 and T-8 fail at the assertions of the contract's section 4 (the select offers a held skill after a failed read and while the records are read); the 8 that pass on the base are the 7 cases that the file held and T-9, the control |
| Green on the candidate (05:05:07Z) | **A 10 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (5.3 s, peak 362 MB) |
| B on the base (05:05:28Z) | **149 passed** (10 files; 30.6 s, peak 450 MB), 4 `stderr |` headers and 4 `not wrapped in act` lines in 1 file (`CrewPersonnelConsole.test.tsx`), as BF-1199's record says |
| B on the candidate (05:06:13Z) | **149 passed** (10 files; 28.6 s, peak 451 MB), each file's passed, failed and skipped counts equal to the base's, the same 4 headers and the same 4 act lines in the same file |

### Campaign of record

The mutation campaign is the 7 rows of the contract's section 6 over a baseline of 10 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a memory cap), each row preceded by a read of the coordination issue, in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f219`, at the contract's commit `1157adabc` with the candidate's two files staged; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of SM that the cases its cell names are to kill. **It ran once, as 8 runs (the baseline and 7 rows) from 05:11:59Z to 05:14:23Z (the campaign's start and exit stamps in the chain's log): the baseline passed 10 of 10, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 355 to 457 MB, 4.8 to 5.7 s each).** The record is `campaign-bf1204.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base (the gate removed) and fails T-7 and T-8; row 2 gates on the status `loading` only and fails T-7 (a failed read); row 3 gates on a read issue only and fails T-8 (a read that runs); row 4 gates on the status not being `ready` and fails T-2 and T-8 (and five more cases that use the picker, because it also empties the list after an empty read); row 5 empties the list while the records are read again after a write and fails T-9; row 6 shows the list while the button is off and fails T-7 and T-8; row 7 clears the kept choice when a read starts and fails T-2 and T-7 (and T-5 and T-6).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 10 runs | none (baseline) | none | 10 passed (10) | none |
| 1 | `ui/src/components/personnel/SkillManagement.tsx` | T-7, T-8 | 2 failed, 8 passed (10) | **T-7**, **T-8** |
| 2 | `ui/src/components/personnel/SkillManagement.tsx` | T-7 | 1 failed, 9 passed (10) | **T-7** |
| 3 | `ui/src/components/personnel/SkillManagement.tsx` | T-8 | 1 failed, 9 passed (10) | **T-8** |
| 4 | `ui/src/components/personnel/SkillManagement.tsx` | T-2, T-8 | 7 failed, 3 passed (10) | **T-2**, T-3, T-4, T-5, T-6, **T-8**, T-9 |
| 5 | `ui/src/components/personnel/SkillManagement.tsx` | T-9 | 1 failed, 9 passed (10) | **T-9** |
| 6 | `ui/src/components/personnel/SkillManagement.tsx` | T-7, T-8 | 2 failed, 8 passed (10) | **T-7**, **T-8** |
| 7 | `ui/src/components/personnel/SkillManagement.tsx` | T-2, T-7 | 4 failed, 6 passed (10) | **T-2**, T-5, T-6, **T-7** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53108476969`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2367 (opened at 07:42:58Z only for this CI run, so that the whole suite does not occupy the shared host, which the other lane's gate holds) whose head is the batch branch `fix/bf-1204-bf-1206-bf-1209-the-hxi-batch-13-20270101` at `83adde029ba0f0d5cc9b19ef8e9f0f217a46ab21` (its `ui` subtree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`; against `origin/main` `f2b7d3785aa1552d0c163e0796dc95b37249a0c8` and its `ui` subtree `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, six `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`6880295e0093a7031518de8548cc748e43237268`, made at 07:43Z over `f2b7d3785`). **`npm run test` read 631 test files passed and 7,855 tests passed with 1 skipped (7,856 in all) in 562.87 s (Vitest's `Start at` 07:43:59), and `npm run build` ran its type check and the Vite build to the end (`built in 41.12s`): the job's conclusion is success (07:43:04Z to 07:54:34Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`a97e4fa6bd6e`, the CI run of pull request #2366: 631 files, 7,837 passed and 1 skipped); this batch adds 18 runs (BF-1204 3 runs, BF-1206 9 runs and BF-1209 6 runs, each in an existing file) and no file, and 631 files and 7,837 + 18 passed are the measured 631 and 7,855. No test failed. The retained record is `ci-ui-tests-b13-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's; the final head's CI runs the whole UI suite again on its merge ref.

**The page.** None: the contract gives no browser row, because the list and the button's `disabled` are computed while rendering, and jsdom shows both; nothing remounts, and no layout, text or request changes. The change was tested in jsdom only; the focus case of the Limits (F334) was not measured in a browser.

### Review

- **Contract:** round 1 (six findings, all held true and adopted as revision 1) and round 2 (a delta review by the same reviewer: three P4 text findings, applied by the orchestrator as five hunks, with no round 3); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 5,932 bytes), run on the staged diff (index tree `64aba7dd2f0f414eeea17a666b130678acbe919b`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It verified the candidate's identity (both hashes, HEAD, the index against the tree, 2 staged paths and no unstaged difference), and held the eight properties of the contract by reading: the select holds only its placeholder and Acquire is off while the records are not read (the real `Select` forwards native props and a pending `Button` blocks activation without disabling it natively); a validated `{ skills: [] }` carries non-null data and so offers the catalog; a refresh keeps the list while it runs (`readSkills` does not set Loading); the kept choice is retained by `useMemberState` and shows again when the list offers it; T-7 should first fail at its assertion after the failed read and T-8 at the same assertion while the records are read, T-9 passing with the fix reverted by design; and every offered list of the class that the contract's searches find has its stated verdict. It enumerated 6 matches for `SkillManagement` in 3 files and 3 production mount sites in 3 files (`App.tsx:144` to `CrewPersonnelConsole.tsx:503` to `ServiceRecord.tsx:597`, in the Roster branch), 33 `select` matches in 16 files, the picker-use search of the contract (29 matches in 5 files: SM and four test files, and none under `ui/e2e`), no timer in SM or TA and one timer call in the shared reader (cleared in a `finally`), and 7 runs before and 10 after in TA (five plain cases and two table rows, then eight and two), so that 7 + 3 = 10 and 7,802 + 3 = 7,805; it also found that the waits at `SkillManagement.test.tsx:89, 104` are for the picker's existence and not for an option, which the contract acknowledges. The Builder's remark that the file has 5 lines that open `it('` while the contract says 7 runs is the same count (two table rows).
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge): no new row; an amendment of F334 (a control that has the focus drops it when it becomes disabled or leaves; the row already names Acquire): an Acquire that has the focus now also drops it when the read after a confirmed write fails while a pick shows and no Acquire is pending, because it then becomes natively disabled (search terms `F334` and `Acquire in Personnel`); and for the main lane F475, unchanged: until the skill records are read again this page can still send a held skill after an Acquire that got no OK answer, after a confirmed one, and when another writer acquired the skill after the last read. Row F498 is repaired by this change. #2034 stays open.
