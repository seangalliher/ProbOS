# BF-1181 -- an order typed for one crew member, and a skill picked for one, stay with that crew member

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (four wording findings) and round 2, the review of the delta (two wording findings).

**Status:** revision 1b, after round 2 of the contract review
**Issue:** #2034 (F332). It stays open.
**Depends on:** nothing. BF-1182 and BF-1183 may merge before or after it.
**Tests:** 4 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `0b45f77209c796feab644a191742c146a2b0678a` (read at `448ae93391e61357b2042bf9ad16958c1d56ae6e`). The orchestrator re-anchors on the merged tree.

## 0. Scope

In Personnel, the order text, its priority and the picked skill are kept by the crew member they were entered for. UI only.

**Short names:** **SO** `ui/src/components/personnel/StandingOrders.tsx`; **SM** `ui/src/components/personnel/SkillManagement.tsx`; **HK** `ui/src/components/personnel/useMemberState.ts` (new); **SR** `ui/src/components/personnel/ServiceRecord.tsx`; **CP** `ui/src/components/personnel/CrewPersonnelConsole.tsx`; **TA** `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx` (new); **TP** `ui/src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`. **X** and **Y** are two crew members.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| HK-1, SO-1, SO-2, SM-1, SM-2, TA-1 | 4 | 4 fail | 1 to 6 | 625 files, 7,683 passed |

## 1. Problem

| Premise | Evidence |
|---|---|
| A change of crew member gives the mounted panels a new `agentId`. No mount has a `key` | CP:503, SR:597, SR:715 |
| The order text and the priority are plain component state. No effect clears them | SO:102-103, 120-124 |
| So is the pick | SM:123, 146-156 |
| The next write takes the text or the pick, and the **current** `agentId` | SO:142-156, SM:176-189 |
| Already kept apart by member: the armed confirmations and the writes, with their pending state and words | SO:139, 171; SM:124-126, 172-173 |

**What goes wrong today**

1. An order typed for X is in Y's box. Issue Order sends it to Y, with X's priority.
2. A skill picked for X is Y's pick. If Y already holds that skill, the list leaves it out and shows "Select a skill to acquire...", while Acquire is still armed (SM:241, 381-386, 393). A press then replaces Y's record of that skill: level FOLLOW, no exercise count, no assessment history (`src/probos/skill_framework.py:1526-1536, 1945-1957`).
3. X's order is running, Y is selected, and the box holds the same words. X's confirming answer empties the box (SO:154; SM:187 for the pick).

**Reach.** Ordinary: selecting another crew member in the roster with something half-entered, or arriving through "Manage access in Personnel" (CP:157-171).

## 2. Solution

**Rule.** Each of the three values is kept by crew member. What is shown under a member, and what a press sends, is that member's own.

**What the Captain sees**

| He does | Today | Now |
|---|---|---|
| types an order for X, sets the priority to 9, selects Y | X's order and 9 | an empty box and 5 |
| presses Issue Order for Y without typing | sends X's order to Y | nothing: the button is disabled |
| selects X again | the order and 9, if he changed nothing under Y | the order and 9, whatever he did under Y |
| the same with a picked skill | as above | as above |
| issues an order for X, selects Y before the answer, types the same words | X's confirming answer empties Y's box | Y's words stay. If X's answer confirmed the order and he typed nothing more for X after the press, X's box is empty when he returns |

**How.** `useMemberState(agentId, initial)` is `useState` with one value for each member. The value is looked up while rendering, so no commit shows X's text under Y. Its setter belongs to the member of the render that made it, so the `whenDone` of a running write changes the value of the member it was sent for. SO and SM change only where the state is declared: `whenDone` and its comparison stay as they are.

**When he returns to X.** The write's pending mark or its words show at X, as today. After a refused or unanswered order the text is still in X's box, ready to send again, as TP's W-5 requires (TP:262-273).

### Limits

- The values last as long as the Service Record is mounted, as today. Another Personnel tab, a refreshed roster that no longer lists the member who is selected (the Service Record then unmounts), and a reload all drop them. A member who is not selected and leaves the roster keeps his entry until then. Closing Personnel and opening it again keeps them.
- Nothing tells him, while Y is shown, that X has an unsent order.
- Within one member the priority stays as he set it after an order is issued, as today.
- The box is the same element for every member, so a height he dragged stays, as today. What the browser's Undo does in it after a change of member was not measured.

### Rejected

- **`key={agentId}` at the two mounts.** Two lines, but selecting Y throws away what he typed for X, and an armed Revoke, Level down or Suspend. Today they wait for him (W-3, W-5 and W-8 of TP). Those cases render the panels directly and would stay green while the page did something else.
- **An effect that clears the values when `agentId` changes.** X's text would be on screen under Y for one commit, X's text would be lost, W-5 would fail, and case 3 of section 1 would remain.
- **The store, as the Work tab does** (`ui/src/store/workTabForms.ts:1-3`). That tab unmounts when its room closes. These panels stay mounted.
- **`useParticipantState`** (`AgentProfilePanel.tsx:67-85`). It holds one owner's entry, not an entry for each member: once something is entered under Y, returning to X does not recover X's text. It also drops a late update for an inactive owner.

## 3. The change

**HK-1.** New file `ui/src/components/personnel/useMemberState.ts`:

```ts
/* BF-1181 (#2034 F332): Personnel's Standing Orders and Skill records stay mounted when another crew member is selected, so what
 * the Captain enters there is kept by the crew member it is for. */
import { useState, type SetStateAction } from 'react';

/** `useState` with one value for each crew member, kept while the component is mounted. The setter belongs to the crew member of
 *  the render that made it: an answer that arrives after another one was selected changes the value it is for. */
export function useMemberState<T extends string | number>(
  agentId: string, initial: T,
): [T, (next: SetStateAction<T>) => void] {
  const [byMember, setByMember] = useState<ReadonlyMap<string, T>>(() => new Map());
  const set = (next: SetStateAction<T>): void => setByMember((all) => {
    const current = all.get(agentId) ?? initial;
    return new Map(all).set(agentId, typeof next === 'function' ? (next as (previous: T) => T)(current) : next);
  });
  return [byMember.get(agentId) ?? initial, set];
}
```

`T` is text or a number, so `??` never takes a kept value for a missing one.

**SO-1.** In `ui/src/components/personnel/StandingOrders.tsx`. The SEARCH occurs once.

```
<<<<<<< SEARCH
import { directiveWrites, useCrewWrites } from './crewWrites';

interface OrderTier {
  tier: string;
=======
import { directiveWrites, useCrewWrites } from './crewWrites';
import { useMemberState } from './useMemberState';

interface OrderTier {
  tier: string;
>>>>>>> REPLACE
```

**SO-2.** In the same file. The SEARCH occurs once.

```
<<<<<<< SEARCH
  const reading = useRef<AbortController | null>(null);
  const [draft, setDraft] = useState('');
  const [priority, setPriority] = useState(5);
  const [confirmRevokeKey, setConfirmRevokeKey] = useState<string | null>(null);
=======
  const reading = useRef<AbortController | null>(null);
  const [draft, setDraft] = useMemberState<string>(agentId, '');
  const [priority, setPriority] = useMemberState<number>(agentId, 5);
  const [confirmRevokeKey, setConfirmRevokeKey] = useState<string | null>(null);
>>>>>>> REPLACE
```

**SM-1.** In `ui/src/components/personnel/SkillManagement.tsx`. The SEARCH occurs once.

```
<<<<<<< SEARCH
import { skillWrites, useCrewWrites } from './crewWrites';

interface SkillRecord {
  skill_id: string;
=======
import { skillWrites, useCrewWrites } from './crewWrites';
import { useMemberState } from './useMemberState';

interface SkillRecord {
  skill_id: string;
>>>>>>> REPLACE
```

**SM-2.** In the same file. The SEARCH occurs once.

```
<<<<<<< SEARCH
  const live = useRef<{ controller: AbortController; agentId: string } | null>(null);
  const [pick, setPick] = useState('');
  // BF-1128: a confirmation is keyed as its write is, by crew member and skill, so it never shows armed under another member.
=======
  const live = useRef<{ controller: AbortController; agentId: string } | null>(null);
  const [pick, setPick] = useMemberState<string>(agentId, '');
  // BF-1128: a confirmation is keyed as its write is, by crew member and skill, so it never shows armed under another member.
>>>>>>> REPLACE
```

Both files still use `useState`, so no import becomes unused.

## 4. Tests

**TA-1.** New file `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx`:

```tsx
/** BF-1181 (#2034 F332): what the Captain enters for one crew member in Personnel stays with that one. The console, the Service
 * Record and its panels are real and `fetch` is doubled: each answer is a new object with the fields the page reads
 * (src/probos/routers/crew.py), and a request that is not listed fails the case. A write is held for the page's lifetime, by its
 * crew member, so each case has its own crew. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

import { useStore } from '../../../store/useStore';
import CrewPersonnelConsole from '../CrewPersonnelConsole';

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }
type Sent = Record<string, unknown>;
type Route = (sent: Sent) => Promise<Answer>;

const ORDER = 'so-issue-content';
const PRIORITY = 'so-issue-priority';
const ISSUE = 'so-issue-submit';
const PICK = 'skill-acquire-pick';
const ACQUIRE = 'skill-acquire-submit';

let routes = new Map<string, Route>();
let writes: { at: string; sent: Sent }[] = [];
let unexpected: string[] = [];

function network(input: RequestInfo | URL, init?: RequestInit): Promise<Answer> {
  const at = `${init?.method ?? 'GET'} ${String(input)}`;
  const route = routes.get(at);
  if (route === undefined) {
    unexpected.push(at);
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({ detail: 'Not Found' }) });
  }
  const sent = JSON.parse(String(init?.body ?? '{}')) as Sent;
  if (init?.method !== undefined) writes.push({ at, sent });
  return route(sent);
}

/** Lists every request that Personnel makes for a crew of two, and returns their ids. */
function aboard(name: string): [string, string] {
  const crew: [string, string] = [`${name}-x`, `${name}-y`];
  const on = (at: string, body: (sent: Sent) => unknown): void => {
    routes.set(at, (sent) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body(sent)) }));
  };
  on('GET /api/crew/roster', () => ({ crew: crew.map((id) => ({ agent_id: id, callsign: id, department: 'science' })) }));
  on('GET /api/skills/registry', () => ({
    skills: [{ skill_id: 'first-aid', name: 'First Aid' }, { skill_id: 'astrogation', name: 'Astrogation' }],
  }));
  for (const id of crew) {
    on(`GET /api/crew/${id}/record`, () => ({ agent_id: id, callsign: id }));
    on(`GET /api/crew/${id}/tools`, () => ({ certifications: [] }));
    on(`GET /api/crew/${id}/standing-orders`, () => ({ tiers: [] }));
    on(`GET /api/crew/${id}/directives`, () => ({ directives: [] }));
    on(`GET /api/crew/${id}/skills`, () => ({ skills: [] }));
    on(`GET /api/agent/${id}/capabilities`, () => ({ tools: [], skills: [], mesh_intents: [] }));
    on(`POST /api/crew/${id}/directives`, () => ({ id: `order-${id}` }));
    on(`POST /api/crew/${id}/skills`, (sent) => ({ skill_id: sent.skill_id }));
  }
  return crew;
}

const open = (): Promise<void> => act(async () => { render(<CrewPersonnelConsole />); });
const press = (testId: string): Promise<void> => act(async () => { fireEvent.click(screen.getByTestId(testId)); });
const select = (agentId: string): Promise<void> => press(`personnel-roster-row-${agentId}`);
const enter = (testId: string, value: string): void => { fireEvent.change(screen.getByTestId(testId), { target: { value } }); };
const value = (testId: string): string => (screen.getByTestId(testId) as HTMLInputElement).value;
const order = (): string[] => [value(ORDER), value(PRIORITY)];

beforeEach(() => {
  routes = new Map();
  writes = [];
  unexpected = [];
  vi.stubGlobal('fetch', network);
  useStore.setState({ personnelConsoleOpen: true });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ personnelConsoleOpen: useStore.getInitialState().personnelConsoleOpen });
  expect(unexpected).toEqual([]);
});

describe('BF-1181: what is entered for one crew member stays with that one', () => {
  it('T-1 an order and its priority are not under another crew member, and are there when the first is selected again', async () => {
    const [x, y] = aboard('t1');
    await open();
    await select(x);
    enter(ORDER, 'Hold station.');
    enter(PRIORITY, '9');
    expect(order(), 'premise: the order was typed for X').toEqual(['Hold station.', '9']);

    await select(y);
    expect(order()).toEqual(['', '5']);
    await press(ISSUE);
    expect(writes).toEqual([]);

    enter(ORDER, 'Report to sickbay.');
    await press(ISSUE);
    expect(writes).toEqual([{ at: `POST /api/crew/${y}/directives`, sent: { content: 'Report to sickbay.', priority: 5 } }]);

    await select(x);
    expect(order()).toEqual(['Hold station.', '9']);
    await press(ISSUE);
    expect(writes[1]).toEqual({ at: `POST /api/crew/${x}/directives`, sent: { content: 'Hold station.', priority: 9 } });
  });

  it('T-2 a picked skill is not the pick under another crew member, and is there when the first is selected again', async () => {
    const [x, y] = aboard('t2');
    await open();
    await select(x);
    enter(PICK, 'first-aid');
    expect(value(PICK), 'premise: the skill was picked for X').toBe('first-aid');

    await select(y);
    expect(value(PICK)).toBe('');
    await press(ACQUIRE);
    expect(writes).toEqual([]);

    enter(PICK, 'astrogation');
    await press(ACQUIRE);
    expect(writes).toEqual([{ at: `POST /api/crew/${y}/skills`, sent: { skill_id: 'astrogation', proficiency: 1 } }]);

    await select(x);
    expect(value(PICK)).toBe('first-aid');
    await press(ACQUIRE);
    expect(writes[1]).toEqual({ at: `POST /api/crew/${x}/skills`, sent: { skill_id: 'first-aid', proficiency: 1 } });
  });

  it.each([
    { what: 'order', field: ORDER, submit: ISSUE, words: 'Hold station.', route: 'directives' },
    { what: 'skill', field: PICK, submit: ACQUIRE, words: 'first-aid', route: 'skills' },
  ])('T-3 [$what] an answer that arrives under another crew member empties only the box it is for', async ({ what, field, submit, words, route }) => {
    const [x, y] = aboard(`t3-${what}`);
    const at = `POST /api/crew/${x}/${route}`;
    const listed = routes.get(at) as Route;
    let give = (): void => {};
    const held = new Promise<void>((resolve) => { give = resolve; });
    routes.set(at, async (sent) => { await held; return listed(sent); });
    await open();
    await select(x);
    enter(field, words);
    try {
      await press(submit);
      expect(writes.map((write) => write.at), 'premise: one write was sent, for X').toEqual([at]);
      expect(screen.getByTestId(submit), 'premise: it is running').toHaveAttribute('aria-busy', 'true');

      await select(y);
      expect(screen.getByTestId(submit)).not.toHaveAttribute('aria-busy');
      enter(field, words);
    } finally {
      await act(async () => { give(); });
    }
    expect(value(field)).toBe(words);

    await select(x);
    expect(value(field)).toBe('');
    expect(writes).toHaveLength(1);
  });
});
```

| Case | On the base: the first failing assertion |
|---|---|
| T-1 | `order()` under Y: `['Hold station.', '9']`, not `['', '5']` |
| T-2 | the pick under Y: `first-aid`, not empty |
| T-3 ['order'], ['skill'] | the box under Y after X's answer: empty, not the words. On the base Y's box holds X's words already, so entering them again changes nothing, and X's answer clears them |

- **The path.** The cases press rows of the real roster, so the panels get their new `agentId` as on the page: the console re-renders the Service Record at SR's own mounts.
- **No hang.** Every answer is made of resolved promises, and `act` returns when no work is left. The one held answer is released in `finally`, also after a failed assertion. No file of `personnel/` or `components/ui/`, nor `CapabilityPanel.tsx`, starts a timer. The time limit of a read is cleared when it settles (`resourceState.ts:114-117`).
- **What is not doubled.** The cases do not make Y hold the skill picked for X. That is the row of section 9, and with a pick of Y's own it can no longer start from X.

**Existing cases that change the member after using a box**

| Case | What it asserts about the box | Result |
|---|---|---|
| TP W-5 (`:239-277`) | the text of a is there after a, b, a. The box under b is not asserted | stays green |
| TP W-6 (`:295-322`) | the pick is emptied before the change and chosen again after it | stays green |
| `SkillManagement.reads.ad1312s4` 6.7-1 (`:106-123`) | nothing. It counts reads | stays green |

The other cases that change the member (W-3, W-8, R-4, R-8, and those of `ServiceRecord.identity`, `ServiceRecord.truth`, `CrewPersonnelConsole.preselect` and `PersonnelLifecycle`) use neither box. `convertedAreas.guard` reads the sources of SO and SM for raw controls, and none is added. No file in `ui/e2e` names either box or button, so no browser spec is run for this change.

**No browser row.** Nothing remounts, and no focus, layout or request changes: the same elements get another value while rendering. React does the same in jsdom.

## 5. Enumeration

**The class:** text the Captain typed, a choice he made or an armed confirmation, held in component state, that a later write uses with the current crew member. Search: `useState[<(]|useRef[<(]` over the files that are not `*.test.tsx`. I read the `useState` lines. The refs of `ProfileChatTab.tsx` and of the drawing components (`CrewVRM`, `MemoryGraph3D`, `ParametricAvatar`) were not read one by one.

| Folder of `ui/src/components` | Lines, files |
|---|---|
| `personnel` | 63, 9 |
| `profile` | 270, 28 |
| `clinical` | 10, 1 |
| `crew` | 14, 2 |

| Where | Survives a change of member | Verdict |
|---|---|---|
| SO:102-103, SM:123 | yes | **hazard**, repaired here |
| `clinical/ClinicalPanel.tsx:279` (the note's text) | yes | **hazard** (section 9) |
| SO:104, SM:125-126 (armed confirmations) | yes, keyed by member | none |
| `ToolCertifications.tsx:145` (the grant form) | yes | none: the write needs a confirmation strip that names the member, and the strip ends when the member changes |
| `RolePicker.tsx:114-117` | the crew member is a field of the form. Result and error are cleared on a change (`:158`) | none |
| the drafts of `CapabilityPanel`, `ProfileHealthTab`, `ToolCertifications` and SR's vision row (`useAccessDraft`) | no: ended while rendering (`AccessDraftStrip.tsx:31`) | none |
| `ProfileInfoTab`, `ProfileMemoryTab`, `ProfileLessonsTab`, `CrewAvatarPopout` with its editor | no: keyed by member (`AgentProfilePanel.tsx:890, 893, 898`; `CrewAvatarPopout.tsx:77`) | none |
| the Work tab's forms, the chat composer's draft | kept by agent, or by conversation, in the store (`ProfileWorkTab.tsx:70`; `ProfileChatTab.tsx:473-481`) | none |
| `GroupChatHeader.tsx:38` (a chat's title) | no: keyed by conversation (`ProfileChatTab.tsx:2839`) | none |
| the screen and microphone modes of the chat | read again for each agent (`ProfileChatTab.tsx:774, 784`) | view state |
| open sections, hover, sizes, tabs, read counters | some | view state |

## 6. Mutation table

6 rows. Each `old` occurs once in its final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SO | `useMemberState<string>(agentId, '');` | `useState('');` | T-1, T-3 ['order'] |
| 2 | SO | `useMemberState<number>(agentId, 5);` | `useState(5);` | T-1 |
| 3 | SM | `useMemberState<string>(agentId, '');` | `useState('');` | T-2, T-3 ['skill'] |
| 4 | HK | `return new Map(all).set(` | `return new Map<string, T>().set(` | T-1, T-2 |
| 5 | HK | `const current = all.get(agentId) ?? initial;` | `const current = byMember.get(agentId) ?? initial;` | W-5 |
| 6 | SO | `setDraft((current) => (current === draft ? '' : current))` | `setDraft('')` | W-5 |

Rows 1 to 3 are the base's code. Row 4 forgets X when something is entered for Y. Rows 5 and 6 empty the box although he typed on after the press. The base passes W-5; that case holds the rule that this change must not break. The same comparison for the pick (SM:187) has no killer in the existing tests and is not changed here, so it has no row.

The campaign runs once, on the reviewed tree. Its baseline is TA (4 runs) and TP (29), and every row runs both. Record the base tree and the sha256 of SO, SM and HK.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SO, SM, SR, CP, TP or `crewWrites.ts` since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of SO, SM, HK and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (9) | TP, `StandingOrders.test`, `SkillManagement.test`, `SkillManagement.reads.ad1312s4`, `ServiceRecord.test`, `CrewPersonnelConsole.test`, `CrewPersonnelConsole.preselect.ad1312s1a`, `PersonnelLifecycle.ad1312s4`, `convertedAreas.guard` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** TP has 29 runs by BF-1128's Build notes. For the next seven files of Run B, in the order above, I counted the lines that match `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds: 5, 7, 2, 5, 8, 11, 8. The guard was not counted.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 4 run, 4 fail, each at the assertion of section 4 |
| M2 | HK-1, SO-1, SO-2, SM-1, SM-2; Runs A and B | A 4; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 6 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The texts, the layout, the default priority (5), and when each button is enabled.
- The requests and their bodies, the write keys, the pending marks and the words of an unconfirmed write (`crewWrites.ts`).
- The reads, their abort and their Retry, and the armed confirmations.
- SR, CP, `ClinicalPanel.tsx`, `useStore.ts` and the vessel.
- The files of BF-1182 and BF-1183, and those of batch 6.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F332 on #2034.

**New rows for #2034,** after a duplicate search (the issue's comments name `ClinicalPanel` for F205, its unconverted textarea, and for the roster read found by BF-1176; neither is this):

1. **A clinical note typed about one crew member is saved to another** (P2, ordinary reach: typing a note in Personnel's Clinical view, then selecting another crew member; pre-existing; by reading; size: small).
   - `ui/src/components/clinical/ClinicalPanel.tsx:279` holds the text. `selectAgent` clears the streams, the notes and the error, not the text (`:308-347`). `submitNote` posts it to the current `selectedId` (`:359-369`).
   - A save that is answered after another member was selected puts the note at the top of that member's list and empties the box (`:385-386`).
   - Cure: `useMemberState` for the text, and the list tagged with its member.
2. **Acquire can send a skill that the list does not show** (P3, reach: a skill that was acquired although the page got no answer keeps its pick, by design; the next read lists it as held; pre-existing; by reading; size: small).
   - The list leaves out a held skill, and every skill while the catalog is read again (SM:239-241, 382), and then shows the placeholder. Acquire tests only the pick (SM:393).
   - A press sends the skill again at level 1, and the vessel replaces the held record: level, exercise count and assessment history (`skill_framework.py:1526-1536, 1945-1957`).

**For the main lane (vessel):** `POST /api/crew/{id}/skills` replaces the record of a skill the crew member already holds, without saying so (the same lines). It could refuse, or keep the record.

**Considered, deferred:** a mark in the roster for a member with an unsent order.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The order text, the priority and the pick shown and sent under a member are only those entered for that member, from the first commit after a change.
2. A `whenDone` that runs after a change of member changes only the value of the member the write was sent for, and still keeps what was typed after the press.
3. Returning to a member shows what was entered for that member, also after something was entered or sent for another.
4. Every request that Personnel makes in TA is listed, every case ends on the base's code, and no request outlives a case, also after a failed assertion.
5. Section 5 names every value of the class in the four folders, and each verdict is right.
6. HK compiles under `strict`, and no import becomes unused.
7. Each `old` of section 6 occurs once in its final file, and each `new` compiles.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1181, claimed on #2173 (`8239401366`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1181 -- an order typed for one crew member, and a skill picked for one, stay with that crew member (<date>, #2034 F332)
- **The rule.** In Personnel's Standing Orders and Skill records, the order text, its priority and the picked skill are kept by crew member (`useMemberState`). What shows under a crew member, and what a press sends, is that one's own.
- **Why it is kept and not cleared.** The panels stay mounted when another crew member is selected, and what was typed was already there on return. A `key` at the mounts would lose it, with any armed confirmation; an effect that clears would show it under the wrong name for one commit.
- **A late answer.** The setter belongs to the crew member it was made for, so a confirming answer that arrives after another one was selected can empty only the box it is for, and only if its current value still equals the value captured at the press.
- **What it does not cover.** The values last while the Service Record is mounted: another Personnel tab or a reload drops them. The note of Personnel's Clinical view has the same defect and is a row of its own on #2034.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1181 (<date>), #2034 -- an order typed for one crew member, and a skill picked for one, stay with that crew member.**`
  - It keeps the last bullet of the DECISIONS entry. Remaining: the rows of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: an order typed for one crew member is not sent to another`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1181: an order and a skill pick stay with the crew member they were entered for (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1181 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Personnel, an order typed for one crew member stayed in the box when another was selected, and Issue Order then sent it to that one. The priority and the picked skill behaved the same.
  - Now each crew member has their own. What was typed is there when that crew member is selected again.
  - What it does not do: it does not keep them when another Personnel tab is opened or the page is reloaded, and it does not change the Clinical view, whose note has the same defect.
  - It was tested in jsdom. No browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **625** files, **7,683** passed, 1 skipped on this tree. If the measured base differs from 624 files and 7,679 passed, add 1 file and 4 passed to it.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. In Personnel, select a crew member and type an order, but do not press Issue Order. Select another: the box is empty and the priority is 5. Select the first again: the order is there. Clear it.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 6 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1120 keeps the Work tab's forms by agent, for the same reason; adopted, without its store. BF-1128 keyed the confirmations and the writes of these two panels by member and left this row (its section 9, row 5). `useParticipantState` in `AgentProfilePanel.tsx` is the nearest hook; rejected in section 2.

**External.** [React, "Preserving and Resetting State"](https://react.dev/learn/preserving-and-resetting-state) treats this very case, a message box whose recipient changes. A `key` resets it. To bring the draft back when the first recipient is selected again, it names holding the pending message for each recipient in a component that stays as the most common solution. Adopted: these panels are the component that stays. No further search: the problem is settled there.

**Blind spots that the row does not name**

- The priority goes to the other member too.
- A pick that the other member already holds is armed but not shown, and a press replaces that record.
- The same words typed for Y while X's order runs are cleared by X's confirming answer.
- The Clinical view's note (section 9).

## 15. Verified Against Codebase (2026-12-30, tree `448ae9339`)

| Claim | Line |
|---|---|
| the state, the write and its `whenDone`, the box, the priority and the button | SO:102-104, 142-156, 299-354 |
| the state, the write and its `whenDone`, the list and the button | SM:123-126, 176-189, 239-241, 365-402 |
| the writes live outside the panels, by key; an OK answer calls the readers, then `whenDone` | `crewWrites.ts:37-59` |
| a write reads `ok`, `status` and `json()` of its answer; so does a read | `bridgeWrites.ts:21-29`, `crewScopeFetch.ts:36-42`; `resourceState.ts:62-85` |
| the console keeps the Service Record mounted while members change, and unmounts it for another tab | CP:390-503 |
| the console is mounted once and stays mounted when closed | `ui/src/App.tsx:143`; CP:297 |
| an order's answer carries `id`; an acquired skill's answer its record | `src/probos/routers/crew.py:659-671, 773, 911-918` |
| the vessel replaces the record of a held skill | `src/probos/skill_framework.py:1526-1536, 1945-1957` |
| React 19.2.4, TypeScript 5.9.3, `strict` | `ui/package-lock.json:5476-5486, 6250-6251`; `ui/tsconfig.json:14` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production mount of each panel | `<(StandingOrders\|SkillManagement)\b` and their imports over `ui` without `node_modules` (`\|` stands for the bar) | production: SR:34-35, 597, 715; else four component-test files and the two raw imports of `convertedAreas.guard.test.ts` (`:34`, `:36`) |
| one production mount of the Service Record | `CrewPersonnelConsole'\|ServiceRecord'` over `ui/src` | CP:20 (mounted at `:503`); `ToolCertifications.tsx:37` imports a function of it |
| no browser spec uses the boxes | `so-issue-\|skill-acquire-\|Issue Order\|'Acquire'\|Issue a Captain\|Skill to acquire` over `ui` without `node_modules` | 48 lines in 7 files, none in `ui/e2e` |
| no timer in the mounted panels | `setTimeout\|setInterval\|requestAnimationFrame` over the files of `personnel` and `components/ui` that are not tests, and `CapabilityPanel.tsx` | 0 |
| the new names are free | `BF-1181\|bf1181\|useMemberState` over this tree; `git log --all --grep=BF-1181` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f194` on the branch `fix/bf-1181-an-order-typed-for-one-crew-member-and-a-skill-picked-for-one-stay-with-that-crew-member-20261231`, cut from `448ae9339` (the head of the HXI batch 6, merged as #2351 on 2026-12-31 at 01:52:30Z by the merge commit `8f7ffc92226b`; its `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`), and merged, with the other items of batch 7 (BF-1181, BF-1182 and BF-1183), into the batch branch `fix/bf-1181-bf-1182-bf-1183-the-hxi-batch-7-20261231`, cut from `origin/main` `47bbe55d43ec197d9cb499667dc6104c9a7ec9a3` (the merge of the main lane's pull request #2352, merged 2026-12-31 03:11:04Z; its `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`) by three merge commits (`92378f372` for BF-1181, `84bcd3928` for BF-1182 and `498d43338` for BF-1183; the batch's `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, which differs from `0b45f77209c7` only by the 10 `ui/` paths of the three items). One change for #2034 (F332): **BF-1181**: an order typed for one crew member, and a skill picked for one, stay with that crew member. UI and documents only; no new AD number. The number BF-1181 was claimed on #2173 (`8239401366`, with BF-1182 and BF-1183) and the main lane took BF-1184 and higher (`8239971218`); the orchestrator enumerated the BF numbers on 2026-12-31 at 00:31Z (`enum_bf_numbers.py --floor 1170`; the record is `bf-enum-b7-claim.txt` in the lane's files): the highest number in use is BF-1180, which the main lane holds with BF-1175 and BF-1179, and BF-1181 stands in this slice's own commits and contract and in the claim note, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1181-an-order-typed-for-one-crew-member-and-a-skill-picked-for-one-stay-with-that-crew-member.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised twice by the orchestrator: revision 1 after contract review round 1 (four P4 wording findings, all adopted) and revision 1b after round 2, a review of the delta (two P4 wording findings, both adopted; one of them was the orchestrator's own new wording in the repair). It was committed before the code, as `12cbb0aec` (revision 1b). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1181: an order and a skill pick stay with the crew member they were entered for.** In Personnel's Service Record the Standing Orders box (its text and its priority) and the Skill records' pick were plain component state, and both panels stay mounted when another crew member is selected (no mount has a `key`: `CrewPersonnelConsole.tsx:503`, `ServiceRecord.tsx:597, 715`). So an order typed for X showed under Y and Issue Order sent it to Y with X's priority; a skill picked for X was Y's pick, and Acquire, still armed, could replace a skill record that Y already holds when the list no longer showed that skill; and X's confirming answer emptied Y's box when it held the same words. Now a new hook, `useMemberState(agentId, initial)`, is `useState` with one value for each crew member: it looks the value up while rendering, so no commit shows X's text under Y, and its setter belongs to the member of the render that made it, so the `whenDone` of a running write changes the value of the member it was sent for. `StandingOrders` keeps the order text and its priority in it, and `SkillManagement` its pick; the completion comparisons, the write keys and the requests are unchanged. Limits, as the contract states them: the values last as long as the Service Record is mounted (another Personnel tab, a refreshed roster that no longer lists the selected member, and a reload drop them; closing Personnel keeps them); nothing tells him, while Y is shown, that X has an unsent order; the priority stays as he set it after an order is issued, as before; the box is the same element for every member, so a height he dragged stays, and what the browser's Undo does in it after a change of member was not measured; and no browser was measured.
- **The files.** Production (3): `ui/src/components/personnel/useMemberState.ts` (new, 16 lines), `StandingOrders.tsx` (+3 and -2) and `SkillManagement.tsx` (+2 and -1). Tests: 1 new file, `ui/src/components/personnel/__tests__/PersonnelDrafts.bf1181.test.tsx` (TA, 158 lines, 4 runs); no existing test changes and none is retired. Four paths in all, 179 insertions and 3 deletions (the commit `d028cf2c1`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `12cbb0aec`; commit 1, the code, `d028cf2c1` (the four `ui/` paths; its tree is `4b3267cbff55a849c344899af887b123a604e2dd`, its `ui` tree `97447bef4cb35cd64896f047f9c83c07747ad096`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1, then HK-1, SO-1, SO-2, SM-1 and SM-2, checked by hash. The orchestrator compared the hashes itself, on the work tree and again on the commit: `useMemberState.ts` `6B616867EC24E0E4ED922ED942322A22BC87065B6D71F38AC6A5EC3DAE550949`, `StandingOrders.tsx` `9C462D0EA2F500BF213E19FD3A3D20F594DB6DBB248AFC66AD01F03E016E508F`, `SkillManagement.tsx` `49EBAFFF7D94BD407F3281FF9A8FF08C8C7412366116FA1F9C851135217894F4` and TA `F2C83D583B06A077294582F19EF88E2F94DB200D43FF66CBED76DD9CA13BF8CD`. The block checker read revision 1b CLEAN (5 production blocks, 1 test block, 1 tracker block, 2 new files, 6 mutation rows).
- **Not changed,** as the contract's section 8 lists: the texts, the layout, the default priority (5) and when each button is enabled; the requests and their bodies, the write keys, the pending marks and the words of an unconfirmed write (`crewWrites.ts`); the reads, their abort and their Retry, and the armed confirmations; `ServiceRecord.tsx`, `CrewPersonnelConsole.tsx`, `ClinicalPanel.tsx`, `useStore.ts` and the vessel; and the files of BF-1182 and BF-1183.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (4 runs); **B** = nine neighbouring files (`PersonnelPanels.bf1128` 29 runs, `StandingOrders.test` 5, `SkillManagement.test` 7, `SkillManagement.reads.ad1312s4` 2, `ServiceRecord.test` 5, `CrewPersonnelConsole.test` 8, `CrewPersonnelConsole.preselect.ad1312s1a` 11, `PersonnelLifecycle.ad1312s4` 8 and `convertedAreas.guard` 64). **The base** is the tree of `448ae9339` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch7`; the candidate's TA was added to it as an untracked file for the red table and removed afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is 5 or 6 seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-A-cand.txt`, `run-A-red.txt`, `run-B-base.txt` and `run-B-cand.txt` in `bf1181` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (01:34:42Z) | exit 0 (26.4 s, peak 1,542 MB) |
| Green on the candidate (01:34:53Z) | **A 4 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (5.1 s, peak 424 MB) |
| The red table (TA over the base's code, 01:35:20Z) | **A: 4 run, 4 failed**, exit 1 (4.1 s, peak 359 MB), with no hang, each at the assertion the contract names: T-1 at the order and priority under Y (`['Hold station.', '9']`, not `['', '5']`), T-2 at the pick under Y (`first-aid`, not empty), and both runs of T-3 at the box under Y after X's answer (empty, not the words) |
| B on the base (01:35:55Z) | **139 passed** (9 files; 27.7 s, peak 445 MB), 4 `stderr |` headers, 4 `not wrapped in act` lines, all in `CrewPersonnelConsole.test.tsx` |
| B on the candidate (01:36:42Z) | **139 passed** (9 files; 28.6 s, peak 446 MB), each file's passed, failed and skipped counts equal to the base's, the same 4 headers and the same 4 act lines in `CrewPersonnelConsole.test.tsx` |

### Campaign of record

The mutation campaign is the 6 rows of the contract's section 6 over a baseline of 33 runs (TA 4 and `PersonnelPanels.bf1128` 29; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. **It ran once, as 7 runs (the baseline and 6 rows): the baseline passed 33 of 33, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 437 to 449 MB, 10.7 to 11.5 s each).** The record is `campaign-bf1181.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `448ae9339`, and the sha256 of `StandingOrders.tsx`, `SkillManagement.tsx` and `useMemberState.ts` are the ones above). Rows 1 to 3 put the base's own code back, which T-1, T-2 and both runs of T-3 kill. Row 4 (the setter that forgets the other members' entries) fails all four runs of TA, two of them beyond its named killers T-1 and T-2. Row 5 (the setter reads the value of its render and not the latest one) and row 6 (an answer empties the box although he typed on after the press) are killed by W-5 of `PersonnelPanels.bf1128`, the existing case that holds the rule this change must not break; the base passes W-5.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 4 runs and TP 29 runs | none (baseline) | none | 33 passed (33) | none |
| 1 | `ui/src/components/personnel/StandingOrders.tsx` | T-1, T-3 ['order'] | 2 failed, 31 passed (33) | **T-1**, **T-3 ['order']** |
| 2 | `ui/src/components/personnel/StandingOrders.tsx` | T-1 | 1 failed, 32 passed (33) | **T-1** |
| 3 | `ui/src/components/personnel/SkillManagement.tsx` | T-2, T-3 ['skill'] | 2 failed, 31 passed (33) | **T-2**, **T-3 ['skill']** |
| 4 | `ui/src/components/personnel/useMemberState.ts` | T-1, T-2 | 4 failed, 29 passed (33) | **T-1**, **T-2**, T-3 ['order'], T-3 ['skill'] |
| 5 | `ui/src/components/personnel/useMemberState.ts` | W-5 | 1 failed, 32 passed (33) | **W-5** |
| 6 | `ui/src/components/personnel/StandingOrders.tsx` | W-5 | 1 failed, 32 passed (33) | **W-5** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1181-bf-1182-bf-1183-the-hxi-batch-7-20261231` at `498d4333846242e1acd6e31ed6f91db82e87ba20` (its `ui` subtree `e7d4c0628dd3e39023d793d59c0674a09efe54e6`; against `origin/main` `47bbe55d4`, whose `ui` subtree is `0b45f77209c796feab644a191742c146a2b0678a`, ten `ui/` paths differ). `npx tsc -b` there: exit 0 (22.7 s, peak 1,472 MB; the ledger `tsc-guarded.csv`, 03:25:59Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, after the start note on the coordination issue (`8242964985`) and each after a read of that issue (shards at 03:26:12Z, 03:34:20Z and 03:42:27Z; the commit charges read at their starts: 56.1%, 59.5% and 57.6%): **627 files, 7,697 passed and 1 skipped** (shard 1: 209 files and 2,413 passed, 480.0 s, peak 1,383 MB; shard 2: 209 files and 2,779 passed, 478.0 s, peak 575 MB; shard 3: 209 files and 2,505 passed and 1 skipped, 456.4 s, peak 1,445 MB). The base is that `ui` subtree `0b45f77209c7`, on which the whole-suite run of the previous batch measured **624 files, 7,679 passed and 1 skipped**; this batch adds 3 files and 18 runs (BF-1181 4 runs in its new file, BF-1182 8 and BF-1183 6; the fixtures that BF-1182 changes in two existing files add no run), and 624 + 3 and 7,679 + 18 are the measured 627 and 7,697. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract's section 4 gives no browser row, because nothing remounts and no focus, layout or request changes (the same elements get another value while rendering), and no file of `ui/e2e` names either box or button. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (four findings, all P4 wording, `Size findings` 0; all adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (two P4 wording findings, `Size findings` 0; one was the orchestrator's own new wording in the repair, "still holds what was sent", which is false because the code compares the untrimmed draft captured at the press; both repaired as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, run on the staged diff; no test, build or browser was started by it): **READY, no finding, `Size findings` 0.** It reproduced the four files by applying the contract's blocks in memory (all four hashes equal), re-ran the contract's enumeration of the state and refs in the four folders against HEAD, which is the contract's commit and holds the base's `ui/` tree (personnel 63 lines in 9 files, profile 270 in 28, clinical 10 in 1, crew 14 in 2; the orchestrator counted the same search on the candidate `d028cf2c1`: personnel 61 lines in 10 files, as three declarations are replaced and the hook's is added) and read each property against the code: the lookup while rendering, the setter's read of the latest map inside its updater, the unkeyed mounts, the controlled values, and the completion comparisons that keep what was typed after the press. It did not repeat the passing results above (those are the orchestrator's), and it did not review the pull request's text or these documents. The report is retained verbatim as `review-code1-report.md` in `bf1181` of the lane's files.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the rows of the contract's section 9: a clinical note typed about one crew member is saved to another (P2, ordinary reach: `ClinicalPanel.tsx:279`, `selectAgent` at `:308-347`, `submitNote` at `:359-369`, the late save at `:385-386`); and Acquire can send a skill that the list does not show (P3: SM:239-241, 382, 393; the vessel's `skill_framework.py:1526-1536, 1945-1957`). For the main lane (vessel): `POST /api/crew/{id}/skills` replaces the record of a skill that the crew member already holds, without saying so. Row F332 is repaired by this change. #2034 stays open.
