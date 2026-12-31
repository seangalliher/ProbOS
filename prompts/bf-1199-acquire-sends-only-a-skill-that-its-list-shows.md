# BF-1199 -- Acquire sends only a skill that its list shows

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31: after round 1 of the contract review (statements, one comment line and the census; no change of behaviour, case or mutation row). The HXI orchestrator then repaired two sentences of the census after round 2 (the voice select's `Default`, and the once-per-mount statement for Clinical).

**Status:** draft, revision 2, after round 2 of the contract review
**Issue:** #2034 (F474). It stays open.
**Depends on:** BF-1181 (the pick is kept by crew member; merged). It shares no production or test file with BF-1197 or BF-1198. All three add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 3 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `ccd6c480ce87a08eb5af35b8899edb3e0600ace6` (read at `2b7e10904bf9c6c1d80829170bee868d0783cbca`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The skill picker and the Acquire button of Personnel's Skill records. UI only.

**Short names:** **SM** `ui/src/components/personnel/SkillManagement.tsx`; **HK** `ui/src/components/personnel/useMemberState.ts`; **CW** `ui/src/components/personnel/crewWrites.ts`; **TA** `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx`; **TP** `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`. **X** and **Y** are two crew members.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| SM-1, SM-2, TA-1, TA-2 | 3 | 2 fail, 1 passes | 1 to 5 | 628 files, 7,788 passed |

## 1. Problem

The list offers the catalog's skills that the crew member does not hold (SM:240-242). The pick is kept apart from it (SM:124). When the list no longer offers the pick, the select shows "Select a skill to acquire...", but Acquire tests only the pick (SM:178, 394) and sends it (SM:183).

**When the list does not offer the pick**

1. **The skill is held by now.** X's Acquire got no answer, but the vessel stored the skill. The pick stays, so that it can be tried again. The list is not read again at that point: only an OK answer does that (CW:43-45). It is read again when another write is confirmed, on Retry, or when X is selected again. X then holds the skill.
2. **The catalog is not there.** It is read again on Retry and when another crew member is selected (SM:147-157). While that read runs, and after it failed, the list offers nothing.
3. **The catalog no longer has the skill.** By reading, the vessel then refuses the request with a 404 (`src/probos/routers/crew.py:901-903`).

**What a press does in case 1.** It sends the skill at level 1. By reading, the vessel writes a new record over the held one, with a 200 for the answer (`src/probos/skill_framework.py:1526-1536, 1949-1957`). The level, the acquisition time, the exercise count, the assessment history and a suspension are lost.

**Reach.** Ordinary: a press of Acquire while the select shows the placeholder, after one of the cases above. By reading; not measured in a browser.

## 2. Solution

**Rule.** The page keeps what the Captain chose for a crew member. That choice is the pick only while the list offers it. The select, the handler and the button all use the pick.

**What the Captain sees**

| The list | Today | Now |
|---|---|---|
| offers his choice | it shows; Acquire sends it | the same |
| does not offer it: the crew member holds it | the placeholder; Acquire is on and sends it | the placeholder; Acquire is off |
| does not offer it: the catalog is being read, or that read failed | the same | the placeholder; Acquire is off. If the list offers it again once the catalog is back, his choice shows again and Acquire is on |

An Acquire that runs keeps its pending mark in every case (SM:392-394).

### Limits

- **While the skill records are not read** (the read runs, or it failed), the page does not know what the crew member holds, and the list offers held skills too, as today (SM:239-242). A choice that is in the list then shows, and a press sends it. Section 9, row 1.
- After an Acquire that got no answer, the list still offers the skill until it is read again. A second press sends it again, as today, so that it can be tried again.
- The line "Acquire got no answer from the vessel. ..." stays until the next Acquire for that crew member, also when the skill is listed as held, as today.
- If Acquire has the focus when the pick goes, the button keeps it while an Acquire is pending: a pending button is not natively disabled (SM:394; `ui/src/components/ui/Button.tsx:66-74`; TP:299-303). When none is pending, a button without a pick is natively disabled. By reading that drops the focus in Chromium, as it does today after a confirmed Acquire. Not measured in a browser. Section 9.

### Rejected

- **Clearing the choice when the list does not offer it.** The list is empty while the catalog is read again, which happens at each selection of another crew member (SM:154), and after that read failed. A choice cleared then would be lost, and T-2 of TA requires it when X is selected again. Cleared only when a read completes with a list (the form of `ui/src/components/workspace/WorkspaceFilesRail.tsx:357-363`), it would stay armed while the read runs and after it failed: case 2 would remain. An effect-based clearing would also arm the old pick for one commit.
- **Clearing it only when the skill is held.** Case 2 would remain.
- **A check in the button alone.** The select, the handler and the button would then hold two answers to one question.
- **An empty list while the skill records are not read.** It changes what a failed read allows, which the row does not name (section 9).
- **A refusal by the vessel.** It is a row of its own (F475).

## 3. The change

Both SEARCH texts occur once in `ui/src/components/personnel/SkillManagement.tsx`.

**SM-1.**

```
<<<<<<< SEARCH
  const [pick, setPick] = useMemberState<string>(agentId, '');
=======
  const [keptPick, setPick] = useMemberState<string>(agentId, '');
>>>>>>> REPLACE
```

**SM-2.**

```
<<<<<<< SEARCH
  const acquirable = catalog.filter(c => !held.has(c.skill_id));
=======
  const acquirable = catalog.filter(c => !held.has(c.skill_id));
  // BF-1199 (#2034 F474): the kept choice is the pick only while the list offers it, so Acquire sends what the select shows.
  // It is kept, and is the pick again when the catalog is back, if the list still offers it.
  const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';
>>>>>>> REPLACE
```

Every other use of `pick` stays as it is (SM:178, 183, 187-188, 369, 394, 397-398). `acquire` stands above the new line and runs only on a press, after the render. The `pick` that `says` and `whenDone` hold is the one that was sent, and `whenDone` compares it with the kept choice, as before.

## 4. Tests

Both blocks are in TA. Its double lists the requests that Personnel makes for a crew of two and fails the case on any other (TA:25-35, 79). Each SEARCH occurs once.

**TA-1.**

```
<<<<<<< SEARCH
 * crew member, so each case has its own crew. */
=======
 * crew member, so each case has its own crew. BF-1199 (the last describe): Acquire sends only a skill that its list shows. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
    await select(x);
    expect(value(field)).toBe('');
    expect(writes).toHaveLength(1);
  });
});
=======
    await select(x);
    expect(value(field)).toBe('');
    expect(writes).toHaveLength(1);
  });
});

describe('BF-1199: Acquire sends only a skill that its list shows', () => {
  const CATALOG = 'GET /api/skills/registry';
  const answer = (body: unknown, status = 200): Promise<Answer> => (
    Promise.resolve({ ok: status === 200, status, json: () => Promise.resolve(body) })
  );
  const holds = (skillId: string): Promise<Answer> => answer({
    skills: [{ skill_id: skillId, name: skillId, category: 'acquired', proficiency: 1, proficiency_label: 'follow', suspended: false }],
  });
  const acquired = (agentId: string): object => ({
    at: `POST /api/crew/${agentId}/skills`, sent: { skill_id: 'first-aid', proficiency: 1 },
  });
  const options = (): string[] => (
    Array.from((screen.getByTestId(PICK) as HTMLSelectElement).options, (option) => option.value)
  );

  it('T-4 a picked skill that the crew member holds by now is not the pick, and Acquire sends nothing', async () => {
    const [x, y] = aboard('t4');
    // The vessel stores the skill, and the page gets no answer.
    routes.set(`POST /api/crew/${x}/skills`, () => {
      routes.set(`GET /api/crew/${x}/skills`, () => holds('first-aid'));
      return Promise.reject(new TypeError('Failed to fetch'));
    });
    await open();
    await select(x);
    enter(PICK, 'first-aid');
    await press(ACQUIRE);
    expect(writes, 'premise: one Acquire was sent').toEqual([acquired(x)]);
    expect(screen.getByTestId('skill-acquire-error').textContent, 'premise: the page heard no answer')
      .toBe('Acquire got no answer from the vessel. The skill may still have been acquired.');
    expect(value(PICK), 'premise: it can be tried again').toBe('first-aid');
    expect(screen.getByTestId(ACQUIRE), 'premise: it can be tried again').toBeEnabled();

    await select(y);
    await select(x);
    expect(screen.getByTestId('skill-row-first-aid'), 'premise: the new read lists it as held').toBeInTheDocument();
    expect(options(), 'premise: the list leaves it out').toEqual(['', 'astrogation']);
    expect(value(PICK)).toBe('');
    expect(screen.getByTestId(ACQUIRE)).toBeDisabled();
    await press(ACQUIRE);
    expect(writes).toHaveLength(1);
  });

  it('T-5 while the catalog is read again, and after that read failed, Acquire sends nothing; with the catalog the pick is back', async () => {
    const [x, y] = aboard('t5');
    const listed = routes.get(CATALOG) as Route;
    let give = (): void => {};
    const held = new Promise<void>((resolve) => { give = resolve; });
    await open();
    await select(x);
    enter(PICK, 'first-aid');
    expect(value(PICK), 'premise: the skill was picked').toBe('first-aid');
    await select(y);
    routes.set(CATALOG, async () => { await held; return answer({ detail: 'down' }, 503); });
    try {
      await select(x);
      expect(options(), 'premise: the catalog is being read').toEqual(['']);
      expect(value(PICK)).toBe('');
      expect(screen.getByTestId(ACQUIRE)).toBeDisabled();
      await press(ACQUIRE);
    } finally {
      await act(async () => { give(); });
    }
    const retry = screen.getByRole('button', { name: 'Retry Skill catalog' });
    expect(screen.getByTestId(ACQUIRE)).toBeDisabled();
    await press(ACQUIRE);
    expect(writes).toEqual([]);

    routes.set(CATALOG, listed);
    await act(async () => { fireEvent.click(retry); });
    expect(value(PICK)).toBe('first-aid');
    expect(screen.getByTestId(ACQUIRE)).toBeEnabled();
    await press(ACQUIRE);
    expect(writes).toEqual([acquired(x)]);
  });

  it('T-6 a pick that the list still offers stays, and is sent, when the new read lists another skill as held', async () => {
    const [x, y] = aboard('t6');
    await open();
    await select(x);
    enter(PICK, 'first-aid');
    expect(value(PICK), 'premise: the skill was picked').toBe('first-aid');
    routes.set(`GET /api/crew/${x}/skills`, () => holds('astrogation'));

    await select(y);
    await select(x);
    expect(options(), 'premise: the list was read again').toEqual(['', 'first-aid']);
    expect(value(PICK)).toBe('first-aid');
    expect(screen.getByTestId(ACQUIRE)).toBeEnabled();
    await press(ACQUIRE);
    expect(writes).toEqual([acquired(x)]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| T-4 | the first `toBeDisabled`: Acquire is enabled under the placeholder. The empty value before it passes there |
| T-5 | the same, while the catalog is being read |
| T-6 | none: it passes on the base and guards today's behaviour |

- **How the list changes.** Selecting Y and then X reads X's skills and the catalog again, both from Loading (SM:147-157). T-5 also presses the catalog's Retry, which reads both.
- **Requests.** `aboard` lists each one, and the new cases only replace answers of listed ones. T-4 sends one Acquire that gets no answer; T-5 and T-6 send one that is confirmed, and the skills are then read once more. The records in the answers hold the fields that the page reads.
- **No hang on the base.** T-5's catalog read is released in the `finally`, also after a failed assertion.
- **Timers.** The one timer that the new cases reach is the 15 s limit of each read (`ui/src/utils/resourceState.ts:102`). The read's `finally` clears it (`:115`) when the answer comes or the console unmounts.

**Existing cases that use the picker** stay green, by reading. In each, the list offers the skill at every press that must send:

- TA T-2 and T-3 ['skill'];
- TP W-6 (TP:280-323);
- `SkillManagement.test.tsx:85-110`;
- 6.7-1 of `SkillManagement.reads.ad1312s4.test.tsx` (`:106-123`).

`convertedAreas.guard.test.ts` reads SM as text for raw controls, and none is added.

**No browser row.** The pick is computed while rendering. Nothing remounts, and no layout or request form changes. React picks the placeholder itself when no option has the select's value (section 15), in jsdom as in a browser.

## 5. Enumeration

**The class:** a control that keeps a choice apart from the options it is drawn from, and can send a choice that the options do not show.

**Search:** `<(Select|select)\b` over the `.tsx` files of `ui/src` that are not tests: 33 lines in 16 files. Two are in the shared `Select.tsx`; the other 31 are controls. I also read the hits of a search for radio, listbox and datalist controls, and the files with a `setSelected`, `setChosen` or template state.

| Where | Verdict |
|---|---|
| SM:366 | **hazard**, repaired here |
| `StandingOrders.tsx:103-104` | none: a text and a number, no list |
| `SkillLibrary.tsx:218, 353` | none: the options are the vessel's three categories, fixed (`:65`; `skill_framework.py:589-593`) |
| `RolePicker.tsx:154`; `ToolCertifications.tsx:369, 425` | none: the roster and the catalog are read once, and Retry shows only after a failed read, when nothing could be picked |
| `ToolCertifications.tsx:454`; `ProfileWorkTab.tsx:375`; `WorkBoard.tsx:626, 725, 729, 733, 738`; `CrewAvatarEditor.tsx` (6); `McpServersPanel.tsx:830`; `BridgeCommunications.tsx:27` | none: fixed options |
| `McpDepartmentLockers.tsx:241, 251, 261`; `McpAgentToolbox.tsx:143` | none: the lists are read once for a mount, and the tool is emptied when its server changes. The toolbox sends no write |
| `BridgeEnvironment.tsx:231` (the microphone); `PerceptionLivePanel.tsx:461` | none: a stored device that is not in the list gets an option of its own (`BridgeEnvironment.tsx:81-83`; `PerceptionLivePanel.tsx:484`), and a choice is applied when it is made |
| `BridgeEnvironment.tsx:201` (the browser's voice) | none: a choice is applied when it is made (`:204-211`), and no other control sends it. A voice name that is not in the list gets an option of its own (`:94-96`), with two exceptions. Without voices the only option is "No browser voices", and the select is disabled (`:88, 202-203`). `Default` gets no option: it is no stored choice but the getter's fallback for a missing voice or an empty voice name (`ui/src/audio/voice.ts:1396-1398`), and the page adds no option for it |
| `ProfileInfoTab.tsx:414` (the crew member's voice) | **shows the default for a stored voice that its list leaves out**: section 9, row 2 |
| `ProfileInfoTab.tsx:381`; `ArtifactViewer.tsx:273` | none: a filter and a view |
| `LessonRecordings.tsx:224-242` | none: what is sent is derived from the list, the form used here |
| `NewChatModal.tsx:52`; `WorkBoard.tsx:273` (a template) | none: the choice is shown by name beside the list |
| `ClinicalPanel.tsx:276, 321` (a crew row, and Save Note) | **of the class, by reading; no row of its own here: F466 owns the trigger.** The pane stays while a crew member is selected (`:525`), and Save posts to that one whatever the roster holds (`:367-376`). On this tree the roster is read without end (`:272, 293-315`), and a later read that fails or is malformed empties it (`:300, 304, 307`): the picker then shows "No crew aboard" (`:473-476`) beside a Save that still has its target. At Personnel's current mount, which passes neither prop (`CrewPersonnelConsole.tsx:421`), F466's repair, which is in this batch (BF-1197), reads the roster once for each mount. A selection can then only follow that read, and nothing changes the roster after it. A caller that passes a changed `fetchImpl` gets a new read, as BF-1197's Limits say |
| `CrewPersonnelConsole.tsx:286`; `WorkspaceFilesRail.tsx:873-877`; `BrowserWorkstation.tsx:286-287` (a selected row) | none: the first two look the selection up in the current list. The third names the chosen session (`:624`), and Hand to crew and End session are off when the list does not hold it (`:633, 893-894, 920`) |

## 6. Mutation table

5 rows, all in SM. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SM | `const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';` | `const pick = keptPick;` | T-4, T-5 |
| 2 | SM | `const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';` | `const pick = catalog.some(c => c.skill_id === keptPick) ? keptPick : '';` | T-4 |
| 3 | SM | `const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';` | `const pick = held.has(keptPick) ? '' : keptPick;` | T-5 |
| 4 | SM | `const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';` | `const pick = held.size === 0 && acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';` | T-6 |
| 5 | SM | `disabled={!pick && !acquiring.busy}` | `disabled={!keptPick && !acquiring.busy}` | T-4, T-5 |

- **Row 1** is the base's code. **Row 2** forgets what the crew member holds. **Row 3** forgets the catalog.
- **No row for the handler.** `if (!keptPick) return;` and `skill_id: keptPick` change nothing that a press can show: without a pick the button is natively disabled or pending, so no press reaches the handler, and with one the two values are equal.
- **No row for the select's value.** With the kept choice there, React still shows the placeholder.
- The dimmed style (SM:397-398) is not asserted by any case.

The campaign runs once, on the reviewed tree. Its baseline is TA (7 runs), and every row runs TA. Record the base tree and the sha256 of SM and TA.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SM, HK, CW or TA since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of SM and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA, of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (10) | TP, `SkillManagement.test`, `SkillManagement.reads.ad1312s4`, `StandingOrders.test`, `ServiceRecord.test`, `ServiceRecord.access.ad1312s4`, `CrewPersonnelConsole.test`, `CrewPersonnelConsole.preselect.ad1312s1a`, `PersonnelLifecycle.ad1312s4`, `convertedAreas.guard` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 7 run, 2 fail and 5 pass, each fail at the assertion of section 4, no hang |
| M2 | SM-1 and SM-2; Runs A and B | A 7 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 5 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The request, its body, its key, its pending mark and its words (CW).
- The choice is kept by crew member, and a confirmed Acquire empties it only if it is still the one that was sent.
- The reads, their Retry, the skill rows and the armed confirmations.
- HK, the Service Record and the vessel. F475 stays as it is.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F474 on #2034.

**New rows for #2034,** after a duplicate search. Both are pre-existing and by reading.

1. **The list of skills to acquire offers held skills while the skill records are not read** (P3, ordinary reach: a failed read of the skill records, or a press before that read is answered; size: small).
   - SM:239-242 takes records that are not there for none held. A press of Acquire then sends a held skill at level 1, with the effect of F475.
   - Cure: offer nothing until the records are read. After a failed read he then has to press Retry before he can acquire.
   - Search terms: `acquirable`, `offers a held skill`, `Skill records Unavailable Acquire`.
2. **The Voice select shows the default for a crew member who has a voice, when its list leaves that voice out** (P4, ordinary reach: a language in the Lang filter that is not the voice's; or, with the browser's own voices, a stored voice that this browser does not list; size: small).
   - `ui/src/components/profile/ProfileInfoTab.tsx:414-458`: only a voice that Kokoro does not know gets an option of its own (`:438-442`). When a slider is released, the page sends the stored voice with it, unchanged (`:139-151, 483`).
   - With Kokoro, the line below the select names the voice.
   - Search terms: `voiceLangFilter`, `Voice selector`, `global default`, `Lang filter`.

**Amendment of F334** (Level up and Level down drop the focus when they become disabled): Acquire does the same when no Acquire is pending and the pick is empty (SM:394). That is so after a confirmed answer, as today, and now also when the list stops offering the pick. While an Acquire is pending, the button is not natively disabled and keeps the focus. By reading, not measured in a browser. Search terms: `Acquire focus`, `F334`.

**For the main lane (vessel):** F475, unchanged.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. A press of Acquire sends a skill only if the select shows it at that moment, and then that skill.
2. The kept choice survives a new read of the catalog and a change of crew member, and shows again when the list offers it.
3. A confirmed Acquire empties the kept choice of the crew member it was sent for, and only if it is still the one that was sent.
4. T-4 and T-5 fail on the base at the assertion of section 4 and T-6 passes there; no case makes a request that is not listed, and none leaves a read or a timer behind.
5. Section 5 names every control of the class that its searches find, and each verdict is right.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1199, claimed on #2173 (`8264780183`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1199 -- Acquire sends only a skill that its list shows (<date>, #2034 F474)
- **The rule.** In Personnel's Skill records the page keeps what the Captain chose for a crew member, and that choice is the pick only while the list offers it. The select, the handler and the Acquire button all use the pick, so a press sends what the select shows.
- **Why it is derived and not cleared.** The list is empty while the catalog is read again, and that happens each time another crew member is selected. A choice that was cleared then would be lost; the kept one shows again when the catalog is back, if the list still offers it.
- **What it prevents.** After an Acquire that the vessel stored and the page did not hear, the skill leaves the list once it is read as held. A press then sent it again at level 1, and by reading the vessel writes a new record over the held one.
- **What it does not cover.** While the skill records are not read, the list offers held skills too. Until the list is read again after an Acquire without an answer, a second press sends the skill again. The vessel still replaces the record of a held skill.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1199 (<date>), #2034 -- Acquire sends only a skill that its list shows.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the rows and the amendment of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: Acquire sends only a skill that its list shows`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1199: Acquire sends only a skill that its list shows (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1199 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Personnel's Skill records, Acquire could send a skill while the list showed only "Select a skill to acquire...". After an Acquire that the vessel stored without the page hearing it, a further press could put the crew member's record of that skill back to level 1.
  - Now Acquire is off unless the list shows the picked skill. A pick that goes while the skill catalog is read again is there when the catalog is back, if the list still offers it.
  - What it does not do: while the crew member's skill records are not read, the list still offers skills that they hold; and the vessel still replaces the record of a held skill when it is asked to.
  - No request body changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,788** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,785 passed, add 3 passed and no file to it.

**The Captain:** no live check. The case needs an answer that is lost on its way, and an Acquire writes a skill record.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 5 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the derived selection of `LessonRecordings.tsx:238-242` ("A selection never holds a recording that has stopped being kept"), and BF-1181's kept choice.

**External.** None searched: this is one derived value in our own form.

**Blind spots that the row does not name**

- On the base, a failed catalog read leaves the pick hidden and armed (T-5).
- An Acquire without an answer does not read the list again, so the case needs a second read first (T-4).
- The list itself offers held skills while the skill records are not read (section 9).

## 15. Verified Against Codebase (2026-12-31, tree `2b7e10904`)

| Claim | Line |
|---|---|
| the kept choice; the reads and what starts them; the write; the held set and the list | SM:124; 129-169; 177-190; 235-242 |
| the select, its options and the button | SM:366-402 |
| the choice is kept by crew member while the component is mounted, and the setter belongs to the member of its render | HK:7-16 |
| an answer that is not OK, or none, reads nothing again; an OK one calls the readers, then `whenDone` if it says so | CW:43-51 |
| the words after no answer | `ui/src/components/bridge/bridgeWrites.ts:87-88`; CW:44 |
| a loading or failed read of this page has no data | `ui/src/utils/resourceState.ts:30-48`; SM:131, 141, 151, 154 |
| a pending button is not natively disabled and swallows the press | `ui/src/components/ui/Button.tsx:57-59, 66-74` |
| a select with a value that no option has shows its first enabled option | `react-dom` 19.2.4 `cjs/react-dom-client.development.js:1785-1797` (read in the main checkout's installed packages) |
| the vessel's route and the new record; `INSERT OR REPLACE` | `src/probos/routers/crew.py:885-918`; `src/probos/skill_framework.py:1526-1536, 1949-1957` |
| the fields of a listed record and of a catalog entry | `crew.py:853-882`; `skill_framework.py:690-697`; `src/probos/routers/skills.py:20-43` |
| the console keeps the Service Record, and it the picker | `CrewPersonnelConsole.tsx:503`; `ServiceRecord.tsx:597` |
| `strict`; the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production mount of the picker | `<(SkillManagement\|ServiceRecord\|CrewPersonnelConsole)\b` over `ui/src` (`\|` stands for the bar) | production: `ServiceRecord.tsx`, `CrewPersonnelConsole.tsx`, `App.tsx`; the other 15 files are tests |
| no browser spec uses the picker | `Skill to acquire\|skill-acquire\|'Acquire'` over `ui/e2e` | 0 |
| no timer in the mounted panels but that of a read | `setTimeout\|setInterval\|requestAnimationFrame` over `personnel`, `components/ui`, `bridgeWrites.ts`, `crewScopeFetch.ts`, `CapabilityPanel.tsx` and `resourceState.ts` | outside tests only `resourceState.ts:97, 102` |
| the new name is free in SM | `keptPick` in SM and TA | 0 |
| the number is free | `BF-1199\|bf1199` over `ui`, `src`, `tests`, `docs`, `DECISIONS.md` and `PROGRESS.md`; `git log --all --grep=BF-1199` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f213` on the branch `fix/bf-1199-acquire-sends-only-a-skill-that-its-list-shows-20261231`, cut from `2b7e10904bf9c6c1d80829170bee868d0783cbca` (the head of batch 10's branch when this contract was written; its `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, which batch 10's pull request carries into `origin/main`), and merged, with the other items of batch 11 (BF-1197, BF-1198 and BF-1199), into the batch branch `fix/bf-1197-bf-1198-bf-1199-the-hxi-batch-11-20261231`, cut from `2dfb5c17777aeb5a22dcb0ba08187771b49a0a43` (batch 10's gated head, which batch 10's pull request #2362 merged into `origin/main` as `9f2a4efc6b64c4e74e06de18347731c15a18e31f` on 2026-12-31 at 23:05:54Z; its `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`) by three merge commits (`ae065a987` for BF-1197, `a8998833a` for BF-1198 and `58e780442` for BF-1199; the batch's `ui` tree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, which differs from `ccd6c480ce87` only by the 9 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F474): **BF-1199**: Acquire sends only a skill that its list shows. UI and documents only; no new AD number. The number BF-1199 was claimed on #2173 (`8264780183`, 20:32:43Z, which names the range BF-1197 to BF-1202), and the main lane confirmed the range (`8266209958` at 21:46:50Z: "BF-1197 to BF-1202 are yours (I used none)"); the orchestrator enumerated the BF numbers on 2026-12-31 at 20:32Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b11-2036z.txt` in the lane's files): BF-1199 stood in no git subject and in no prompt file (the highest in each is BF-1195, batch 10's), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927), and no note of #2173 names it except through that range (the highest named there is BF-1196, the main lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1199-acquire-sends-only-a-skill-that-its-list-shows.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice. Revision 1, by the Architect (12 hunks), after contract review round 1: six P4 text findings, `Size findings` 0, of which five were verified and adopted: the focus limitation left out the pending-write condition (while an Acquire is pending the button keeps the focus); three passages promised that the pick comes back "when the catalog is back", which holds only if the list still offers it; the census left out Clinical's retained send target on the base (the selected id stays after a failed roster read, and Save Note still posts to it; BF-1197's change removes the ordinary trigger); the census's rationale for the Bridge Environment's voice select was broader than its code; and the rejected alternative said that clearing "needs an effect", which is one implementation's ordering cost. The sixth, on the form of the canonical mutation table, was not a defect (the committed prompt is the five-cell copy, and the lane's runner reads a comma-separated killer cell); the reviewer withdrew it in round 2. Revision 2, by the orchestrator, after round 2, a review of the delta: two P4 text findings, both verified and repaired: the new voice explanation said that the voice getter's `Default` arises only when no English voice is listed, although the getter also returns it for an empty name, and the statement that Clinical is read once for each mount holds only at Personnel's current mount, which passes neither prop. `Size findings` was 0 in both rounds; no round 3, under the lane's rule for text-only repairs. The contract was committed before the code, as `77b5ec736` at 22:10:27Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1199: Acquire sends only a skill that its list shows.** In Personnel's Skill records (`SkillManagement.tsx`, SM) the list offers the catalog's skills that the crew member does not hold, and the pick is kept apart from it, by crew member (BF-1181). When the list no longer offered the pick, the select showed "Select a skill to acquire...", but Acquire tested only the pick and sent it (SM:178, 183 and 394 on the base). By reading, that happens in three cases: the crew member holds the skill by now (an earlier Acquire got no answer but the vessel stored the skill, and the list is read again only on another confirmed write, on Retry, or when the crew member is selected again); the catalog is not there (it is read again on Retry and when another crew member is selected, and while that read runs and after it failed the list offers nothing); or the catalog no longer has the skill (the vessel then refuses the request with a 404). A press in the first case sends the skill at level 1, and by reading the vessel writes a new record over the held one (`skill_framework.py:1526-1536, 1949-1957`), so that its level, acquisition time, exercise count, assessment history and a suspension are lost. Now the kept choice is `keptPick`, and `pick` is the kept choice only while the list offers it (`const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : ''`), so that the select, the handler and the button use one answer: with the pick gone the placeholder shows and Acquire is off; an Acquire that runs keeps its pending mark; and the choice itself is kept, so that it shows again, with Acquire on, if the list offers it again once the catalog is back. Reach: ordinary, by reading; not measured in a browser. Limits, as the contract states them: while the skill records are not read, the page does not know what the crew member holds and the list offers held skills too, as before (a row of its own); after an Acquire that got no answer the list still offers the skill until it is read again, and a second press sends it again, as before; the line "Acquire got no answer from the vessel. ..." stays until the next Acquire for that crew member; and if Acquire has the focus when the pick goes, it keeps it while an Acquire is pending, and when none is pending the button is natively disabled, which by reading drops the focus in Chromium, as it does today after a confirmed Acquire (not measured in a browser).
- **The files.** Production (1): `ui/src/components/personnel/SkillManagement.tsx` (416 to 419 lines, +4 and -1; SM-1 and SM-2). Tests: 1 existing file changed, `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx` (TA, 158 to 251 lines, +94 and -1; TA-1 and TA-2): 3 new runs (T-4 to T-6) in a new describe at the end of the file, 7 runs in the file; no existing case changes and none is retired. Two paths in all, 98 insertions and 2 deletions (the commit `85ab975a3` at 22:50:47Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 and TA-2, then SM-1 and SM-2, checked by hash (18 tool calls, 4 of them edits). The orchestrator compared the hashes itself, on the work tree and again after the commit: `SkillManagement.tsx` `D0761029C27D8DB25CE3265D2B227FB1594BA2880B71DD9FA7208D08005B70CD` (the base's is `49EBAFFF7D94BD407F3281FF9A8FF08C8C7412366116FA1F9C851135217894F4`) and TA `661725EB8DD52717C8C07BD27D4CBDC0CC46C3B8F91036C93BBDE232D21FF4EC` (the base's is `F2C83D583B06A077294582F19EF88E2F94DB200D43FF66CBED76DD9CA13BF8CD`). The block checker read revision 2 (the committed one) CLEAN.
- **Not changed,** as the contract's section 8 lists: the request, its body, its key, its pending mark and its words; that the choice is kept by crew member and that a confirmed Acquire empties it only if it is still the one that was sent; the reads, their Retry, the skill rows and the armed confirmations; the member-state hook, the Service Record and the vessel (a refusal by the vessel is a row of its own).

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (7 runs, 3 of them new); **B** = ten neighbouring files that render Personnel's tabs or read the module (`PersonnelPanels.bf1128` 29 runs, `SkillManagement` 7, `SkillManagement.reads.ad1312s4` 2, `StandingOrders` 5, `ServiceRecord` 5, `ServiceRecord.access.ad1312s4` 10, `CrewPersonnelConsole` 8, `CrewPersonnelConsole.preselect.ad1312s1a` 11, `PersonnelLifecycle.ad1312s4` 8 and `convertedAreas.guard` 64: 149 runs), run in one group. **The base** is the tree of `2b7e10904` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree `ccd6c480ce87` equals the contract commit's; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1199` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b11` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (22:41:50Z) | exit 0 (22.1 s, peak 1,478 MB) |
| The red table (TA over the base's code, 22:42:23Z) | **A: 7 runs, 2 failed and 5 passed**, exit 1 (4.3 s, peak 361 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names (`Received element is not disabled` at the first `toBeDisabled`: T-4 at TA:197 and T-5 at TA:217); the 5 runs that pass on the base are the file's 4 earlier runs and T-6, the control |
| Green on the candidate (22:42:42Z) | **A 7 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (5.0 s, peak 353 MB) |
| B on the base (22:43:00Z) | **149 passed** (10 files; 29.4 s, peak 450 MB), 4 `stderr |` headers, 4 `not wrapped in act` lines in 1 file (`CrewPersonnelConsole.test.tsx`) |
| B on the candidate (22:43:44Z) | **149 passed** (10 files; 30.4 s, peak 454 MB), each file's passed, failed and skipped counts equal to the base's, the same 4 headers and the same 4 act lines in the same file |

### Campaign of record

The mutation campaign is the 5 rows of the contract's section 6 over a baseline of 7 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f213`, at the contract's commit `77b5ec736` with the candidate's two files staged, which the commit `85ab975a3` holds exactly; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of `SkillManagement.tsx` (rows 1 to 4 replace the line that derives `pick`; row 5 the button's `disabled` test) that the cases its cell names are to kill. **It ran once, as 6 runs (the baseline and 5 rows) from 22:44:38Z to 22:46:00Z (the campaign's start and exit stamps in the chain's log): the baseline passed 7 of 7, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 346 to 388 MB, 4.3 to 5.4 s each).** The record is `campaign-bf1199.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base's code (`const pick = keptPick;`) and fails T-4 and T-5; row 2 forgets what the crew member holds (the list's source becomes the whole catalog) and fails T-4 only; row 3 forgets the catalog (`held.has(keptPick) ? '' : keptPick`) and fails T-5 only; row 4 drops the pick whenever the crew member holds anything (`held.size === 0 && ...`) and fails T-6 only, the case that passes on the base and guards today's behaviour; and row 5 lets the button's `disabled` test read the kept choice and fails T-4 and T-5.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 7 runs | none (baseline) | none | 7 passed (7) | none |
| 1 | `ui/src/components/personnel/SkillManagement.tsx` | T-4, T-5 | 2 failed, 5 passed (7) | **T-4**, **T-5** |
| 2 | `ui/src/components/personnel/SkillManagement.tsx` | T-4 | 1 failed, 6 passed (7) | **T-4** |
| 3 | `ui/src/components/personnel/SkillManagement.tsx` | T-5 | 1 failed, 6 passed (7) | **T-5** |
| 4 | `ui/src/components/personnel/SkillManagement.tsx` | T-6 | 1 failed, 6 passed (7) | **T-6** |
| 5 | `ui/src/components/personnel/SkillManagement.tsx` | T-4, T-5 | 2 failed, 5 passed (7) | **T-4**, **T-5** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53052380562`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), because the host was closed to this lane: the main lane's pre-start note on the coordination issue (`8267415814`, 22:54:02Z) allows no new Vitest, `tsc` or browser process of this lane from its lead until the END of its broad gate `ad1445`, which started at 23:03:28Z (its START note, `8267605647`), and by the lanes' rule none runs beside a gate. The pull request is a draft (opened 23:01:23Z only for this CI run) whose head is the batch branch `fix/bf-1197-bf-1198-bf-1199-the-hxi-batch-11-20261231` at `58e780442952bc420d424ab1acdbc08108356b57` (its `ui` subtree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`; against batch 10's gated head `2dfb5c177` and its `ui` subtree `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, nine `ui/` paths differ, the nine production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`cdea3e1a0dc3d5a26ad51cc0f434c65913e8c311`, made at 23:01Z over `95c3a5695`). **`npm run test` read 629 test files passed and 7,802 tests passed with 1 skipped (7,803 in all) in 467.79 s (Vitest's `Start at` 23:02:27), and `npm run build` ran its type check and the Vite build to the end (`built in 41.23s`): the job's conclusion is success (23:01:34Z to 23:11:24Z).** The base is batch 10's measured suite on the same base `ui` subtree `ccd6c480ce87`: 628 files, 7,785 passed and 1 skipped; this batch adds 17 runs and one file (BF-1197 4 runs and BF-1199 3 runs, each in an existing file, and BF-1198 10 runs in one new file), and 629 files and 7,785 + 17 passed are the measured 629 and 7,802. No test failed. The retained record is `ci-ui-tests-b11-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's.

**The page.** None: the contract gives no browser row, because the repair adds no remount, layout or network mechanism, and the question it answers (what the list offers and what a press sends) is a derived value that jsdom shows. The placeholder that a select shows when its value is not among its options is React DOM 19.2.4's own behaviour, which the contract's review read in the installed `updateOptions` (it records the first enabled option and selects it when no value matches). The focus after the button becomes disabled is not measured in a browser. The change was tested in jsdom only.

### Review

- **Contract:** round 1 NOT READY (six P4 text findings, `Size findings` 0; five verified and adopted as revision 1, the sixth not a defect), round 2 (a delta review by the same reviewer) NOT READY (two P4 text findings, `Size findings` 0; repaired as revision 2, and the reviewer withdrew the sixth finding of round 1); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 10,884 bytes), run on the staged diff (index tree `d0ac87bdddffeb1634b3d335639e86fd4b0d8dc3`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It read both staged diffs, confirmed the two paths, 98 insertions and 2 deletions, the hashes and no unstaged change, and checked by reading that the select, the handler guard, the request body and the button consume the one derived value (SM:178-188 and 372-397), that the kept choice survives re-reads and a change of crew member (the member-state hook, HK:7-15), and that a confirmed Acquire clears only the choice that was sent (SM:187-188; CW:43-48); it derived the first failing assertion of T-4 and T-5 on the base (TA:197 and TA:217, both `toBeDisabled`) and why the empty-value assertions before them pass (React DOM 19.2.4's `updateOptions`), and that T-6 passes with the fix reverted and rejects mutation row 4; it re-ran the census of selects (33 matching lines in 16 files, 31 of them controls), found each mutation row's `old` exactly once, and found one production timer site in the enumerated path (`resourceState.ts:97, 102`, cleared at `:115`).
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the two rows of the contract's section 9: the list of skills to acquire offers held skills while the skill records are not read, so that a press then sends a held skill at level 1 (P3, ordinary reach: a failed read of the skill records, or a press before that read is answered), and the Voice select shows the default for a crew member who has a voice when its list leaves that voice out (P4); and an amendment of F334 (the focus is dropped when Acquire becomes disabled with no Acquire pending, which now also happens when the list stops offering the pick). The main lane's F475 (the vessel's own refusal) stays as it is. Row F474 is repaired by this change. #2034 stays open.
