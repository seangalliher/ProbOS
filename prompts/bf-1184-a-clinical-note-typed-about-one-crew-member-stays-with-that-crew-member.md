# BF-1184 -- a clinical note typed about one crew member stays with that crew member

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (eight findings: one P3 and seven P4), round 2, the review of the delta (two P4 wording findings), and round 1 of the code review (one P4 wording finding: a 403 swaps the panel only on a read). The Architect wrote the code hunks of T-7, T-9 and the comment of CL-7.

**Status:** revision 1c, after round 1 of the code review
**Issue:** #2034 (the row filed after batch 7's merge: F473). It stays open.
**Depends on:** BF-1181 (its hook `useMemberState.ts`). BF-1185 and BF-1186 may merge before or after it.
**Tests:** 10 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `e7d4c0628dd3e39023d793d59c0674a09efe54e6` (read at `498d4333846242e1acd6e31ed6f91db82e87ba20`). The orchestrator re-anchors on the merged tree.

## 0. Scope

In Personnel's Clinical view, the note's text and its failed save are kept by the crew member they are for, and a late answer changes nothing that is shown for another one, except a refusal (403) of a read, which still replaces the whole panel (section 2, Limits); a refused save shows the failed-save line, as before. UI only.

**Short names:** **CL** `ui/src/components/clinical/ClinicalPanel.tsx`; **CT** `ui/src/components/clinical/ClinicalPanel.test.tsx`; **TA** `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx` (new); **HK** `ui/src/components/personnel/useMemberState.ts`; **CP** `ui/src/components/personnel/CrewPersonnelConsole.tsx`. **X** and **Y** are two crew members.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| CL-1 to CL-7, TA-1 | 10 | 9 fail, 1 passes | 1 to 12 | 628 files, 7,707 passed |

## 1. Problem

CL has 10 `useState` lines (`:271-280`) and 26 calls of their setters. 18 of those calls run after an `await`: 4 in the roster read, 10 in the member's read, 4 in the save.

| State | Whose | A change of member today | A late answer today | Now |
|---|---|---|---|---|
| `roster`, `rosterLoaded` | the ship's | nothing | its own guard (`:286`) | unchanged |
| `selectedId` | the view's | set | none sets it | unchanged |
| `unauthorized` | the caller's | nothing | swaps the panel (`:323-326`) | unchanged |
| `loadingDetail` | the selection's | true | ends the mark of the newer read (`:343`) | only the newest selection's read ends it |
| `streams`, `detailError` | the selection's | cleared | X's replace Y's (`:328-329, 335, 339-340`) | only the newest selection's read sets them |
| `notes` | the member's | cleared | X's list replaces Y's (`:330, 336, 341`); X's saved note tops Y's list (`:385`) | the same rule for a read; a saved note is listed only if its member is shown |
| `noteText` | the member's | **stays** | empties the box shown (`:386`) | kept by member |
| `noteError` | the member's | cleared | shows under Y (`:372, 388`) | kept by member |

**What goes wrong today**

1. A note typed about X is in Y's box. Save Note stores it as Y's (`:359-369`).
2. X's save is answered after Y was selected: X's note stands at the top of Y's list and Y's box is emptied. If the save failed, Y shows "Failed to save note. Try again."
3. X's read is answered after Y's: X's streams and X's confidential notes stand under Y's name. If Y's read still runs, its loading mark ends early.
4. He saves for X, leaves and comes back before the answer: the list read again holds the note, and the answer adds it a second time.
5. He types on after the press: the answer wipes what he added.

**Reach.** Ordinary: selecting another member with a note half-typed, or before a save or a read is answered.

## 2. Solution

**Rule.** The note's text and its failed save belong to a member. An answer changes only what is its own, except a refusal (403) of a read, which is about the caller and still replaces the whole panel (Limits).

**What the Captain sees**

| He does | Today | Now |
|---|---|---|
| types a note about X, selects Y | X's note in Y's box | an empty box |
| selects X again | the note, if he changed nothing under Y | the note, whatever he did under Y |
| saves for X, selects Y before the answer | X's note on Y's list, Y's box emptied | Y's list, box and error stay. At X again: the note is on the list, and the box is empty if he typed nothing more there |
| the same, and the save fails | the error under Y | nothing under Y. At X again: the text and the error |
| selects X, then Y, and X's answer comes last | X's record under Y | Y's record |
| types on while the save runs | the answer wipes it | it stays |

**How**

- `useMemberState` keeps the text and the error. The key is `selectedId ?? ''`. While `selectedId` is `null` the box is not drawn (CL:507-526), so no setter of the text or the error is reachable then: the key `''` only stands in for no selection.
- `selectAgent` no longer clears the error. Its setter would belong to the member he is leaving.
- One ref, `selection`, holds the newest selection as an object with the member's id. A read compares the object, so an older read of the same member is dropped too. A save compares the id, because its note belongs on that member's list whenever that member is shown.
- The save's answer empties the box only if the member's current text equals the text in the box at the press. That is the untrimmed text; the request sends the trimmed one.
- The note is still added to the list at once for the member shown, unless the list already holds its id. For a member who is not shown nothing is added: the list is read again at every selection (CL:318-321), and the vessel lists a member's notes newest first (`src/probos/cognitive/clinical_notes_store.py:179-188`).

### Limits

- The texts and the errors last while the Clinical view is mounted. Another Personnel tab, a reload, and leaving the view after a refusal (403) drop them. Closing Personnel and opening it again keeps them, unless the reopening names a crew member: "Manage access in Personnel" (`ProfileServiceTab.tsx:201`, `useStore.ts:2788-2791`) makes the console show its Roster tab (`CP:160-161`), which unmounts this view. The other opener (`bridge/stations.tsx:130`) names no one and leaves the tab as it was; `openPersonnelConsole\(` over `ui/src` finds those two production callers.
- Nothing tells him, while Y is shown, that X has an unsent note, **or that X's save failed**. He sees both when he selects X again.
- A failed save's line stays at X until the next Save Note for X. Today a new selection clears it.
- If the list of X was read before the vessel stored the note, and the save is answered before that read, the note shows only at the next selection of X. Today too.
- A 403 on a read that comes late still swaps the whole panel, as today. A 403 on a save does not: it shows that crew member's failed-save line, as today (section 8).

### Rejected

- **`setNoteText('')` in `selectAgent`.** One line, but what he typed about X is lost, and cases 2 to 5 remain.
- **`key={selectedId}` on the detail.** The state lives in the panel above it, so remounting the detail would not separate or reset the note text.
- **Tagging the list by filtering on `target_agent_id`.** X's note would sit unseen in Y's list state, and the reads would still need a check.
- **A hook that holds lists by member.** HK takes text or numbers and is not changed here. The list is read again at each selection anyway.
- **Aborting the older read.** It adds a controller and still needs the check for an answer that has already arrived.

## 3. The change

All blocks are in `ui/src/components/clinical/ClinicalPanel.tsx`, in this order. Each SEARCH occurs once.

**CL-1.**

```
<<<<<<< SEARCH
  useEffect,
  useCallback,
  type ReactNode,
  type KeyboardEvent,
} from 'react';
import { Sparkline } from './Sparkline';
import { ZoneStrip, zoneColor } from './ZoneStrip';
=======
  useEffect,
  useCallback,
  useRef,
  type ReactNode,
  type KeyboardEvent,
} from 'react';
import { useMemberState } from '../personnel/useMemberState';
import { Sparkline } from './Sparkline';
import { ZoneStrip, zoneColor } from './ZoneStrip';
>>>>>>> REPLACE
```

**CL-2.**

```
<<<<<<< SEARCH
  const [notes, setNotes] = useState<ClinicalNote[]>([]);
  const [noteText, setNoteText] = useState('');
  const [noteError, setNoteError] = useState<string | null>(null);
=======
  const [notes, setNotes] = useState<ClinicalNote[]>([]);
  // BF-1184: a note's text and its failed save are kept by the crew member they are for. The box shows only while one is selected.
  const [noteText, setNoteText] = useMemberState<string>(selectedId ?? '', '');
  const [noteError, setNoteError] = useMemberState<string>(selectedId ?? '', '');
  // BF-1184: the newest selection, so that a late answer can tell whether what it is for is still shown.
  const selection = useRef<{ id: string } | null>(null);
>>>>>>> REPLACE
```

**CL-3.**

```
<<<<<<< SEARCH
      setSelectedId(id);
      setLoadingDetail(true);
      setDetailError(false);
      setStreams(null);
      setNotes([]);
      setNoteError(null);
      try {
=======
      const mine = { id };
      selection.current = mine;
      setSelectedId(id);
      setLoadingDetail(true);
      setDetailError(false);
      setStreams(null);
      setNotes([]);
      try {
>>>>>>> REPLACE
```

**CL-4.** The failed answer did what the `catch` does, so it goes there.

```
<<<<<<< SEARCH
        if (!clinicalResp.ok || !notesResp.ok) {
          setDetailError(true);
          setStreams(EMPTY_STREAMS);
          setNotes([]);
          return;
        }
        const clinicalData = await clinicalResp.json();
        const notesData = await notesResp.json();
        setStreams(mergeStreams(clinicalData?.streams));
=======
        if (!clinicalResp.ok || !notesResp.ok) throw new Error('The clinical record could not be read');
        const clinicalData = await clinicalResp.json();
        const notesData = await notesResp.json();
        if (selection.current !== mine) return;
        setStreams(mergeStreams(clinicalData?.streams));
>>>>>>> REPLACE
```

**CL-5.**

```
<<<<<<< SEARCH
        setDetailError(true);
        setStreams(EMPTY_STREAMS);
        setNotes([]);
      } finally {
        setLoadingDetail(false);
      }
=======
        if (selection.current === mine) {
          setDetailError(true);
          setStreams(EMPTY_STREAMS);
          setNotes([]);
        }
      } finally {
        if (selection.current === mine) setLoadingDetail(false);
      }
>>>>>>> REPLACE
```

**CL-6.**

```
<<<<<<< SEARCH
    if (!body) return;
    setNoteError(null);
    try {
=======
    if (!body) return;
    setNoteError('');
    try {
>>>>>>> REPLACE
```

**CL-7.**

```
<<<<<<< SEARCH
      // Optimistic prepend (newest-first) + clear the box.
      const newNote: ClinicalNote = {
        id: data?.id ?? `local-${Date.now()}`,
        target_agent_id: selectedId,
        author_agent_id: 'captain',
        body,
        disclosure_level: 3,
        created_at: Date.now() / 1000,
      };
      setNotes(prev => [newNote, ...prev]);
      setNoteText('');
=======
      // BF-1184: list the note (newest-first) if its crew member is shown and the list does not hold it yet. The list is read again
      // at each selection. That crew member's text is emptied only if it equals the untrimmed text captured at the press.
      const newNote: ClinicalNote = {
        id: data?.id ?? `local-${Date.now()}`,
        target_agent_id: selectedId,
        author_agent_id: 'captain',
        body,
        disclosure_level: 3,
        created_at: Date.now() / 1000,
      };
      if (selection.current?.id === selectedId) {
        setNotes(prev => (prev.some(note => note.id === newNote.id) ? prev : [newNote, ...prev]));
      }
      setNoteText(current => (current === noteText ? '' : current));
>>>>>>> REPLACE
```

`noteError` is `''` when there is none, so `{noteError && (` (CL:715) draws nothing then. `submitNote` and its dependencies stay: its setters belong to `selectedId`, which is one of them. No import becomes unused.

## 4. Tests

**TA-1.** New file `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx`:

```tsx
/** BF-1184 (#2034): in the Clinical view, what is typed, saved and read about one crew member stays with that one. The panel is real
 * and its `fetchImpl` is doubled: each answer is a new object with the fields the vessel sends (src/probos/routers/counselor.py),
 * made when the request is made. A request that is not listed fails the case. */
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

import ClinicalPanel from './ClinicalPanel';

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }
interface Note {
  id: string; target_agent_id: string; author_agent_id: string; body: string; disclosure_level: number; created_at: number;
}
type Route = (body: string) => Answer | Promise<Answer>;

const INPUT = 'clinical-note-input';
const SAVE = 'clinical-note-submit';
const ERROR = 'clinical-note-error';
const LOADING = 'clinical-loading';
const X_READ = 'GET /api/counselor/clinical/x';
const Y_READ = 'GET /api/counselor/clinical/y';
const X_SAVE = 'POST /api/counselor/notes/x';
const Y_SAVE = 'POST /api/counselor/notes/y';
const OLD_X = 'An old note about X.';
const OLD_Y = 'An old note about Y.';

let routes = new Map<string, Route>();
let stored: Record<string, Note[]> = {};
let writes: { at: string; sent: unknown }[] = [];
let unexpected: string[] = [];
let releases: (() => void)[] = [];

const answer = (body: unknown, status = 200): Answer => ({ ok: status < 400, status, json: () => Promise.resolve(body) });
const note = (id: string, member: string, body: string): Note => ({
  id, target_agent_id: member, author_agent_id: 'captain', body, disclosure_level: 3, created_at: 1_700_000_000,
});

const network = (async (input: RequestInfo | URL, init?: RequestInit): Promise<Answer> => {
  const at = `${init?.method ?? 'GET'} ${String(input)}`;
  const route = routes.get(at);
  if (route === undefined) {
    unexpected.push(at);
    return answer({ detail: 'Not Found' }, 404);
  }
  const sent = JSON.parse(String(init?.body ?? '{}')) as { body?: string };
  if (init?.method !== undefined) writes.push({ at, sent });
  return route(sent.body ?? '');
}) as unknown as typeof fetch;

/** The next request at `at` is carried out at once, and its answer arrives when the returned function is called. */
function hold(at: string): () => Promise<void> {
  const route = routes.get(at) as Route;
  let give = (): void => {};
  const held = new Promise<void>((resolve) => { give = resolve; });
  releases.push(() => give());
  routes.set(at, async (body) => {
    routes.set(at, route);
    const made = await route(body);
    await held;
    return made;
  });
  return () => act(async () => { give(); });
}

const open = (): Promise<void> => act(async () => { render(<ClinicalPanel fetchImpl={network} />); });
const press = (testId: string): Promise<void> => act(async () => { fireEvent.click(screen.getByTestId(testId)); });
const select = (member: 'x' | 'y'): Promise<void> => press(`clinical-agent-row-${member}`);
const type = (value: string): void => { fireEvent.change(screen.getByTestId(INPUT), { target: { value } }); };
const box = (): string => (screen.getByTestId(INPUT) as HTMLTextAreaElement).value;
const listed = (): (string | null | undefined)[] => (
  Array.from(screen.getByTestId('clinical-notes-list').children, (row) => row.firstElementChild?.textContent)
);
const duties = (): string | null => screen.getByTestId('clinical-stream-duty').textContent;

beforeEach(() => {
  writes = [];
  unexpected = [];
  releases = [];
  stored = { x: [note('x-old', 'x', OLD_X)], y: [note('y-old', 'y', OLD_Y)] };
  routes = new Map<string, Route>();
  routes.set('GET /api/crew/roster', () => answer({
    crew: ['x', 'y'].map((id) => ({ agent_id: id, agent_type: id, callsign: id, department: 'science' })), count: 2,
  }));
  for (const [member, executions] of [['x', 3], ['y', 7]] as const) {
    routes.set(`GET /api/counselor/clinical/${member}`, () => answer({
      agent_id: member,
      streams: {
        trust: { events: [], raw: null },
        zones: [],
        self_similarity: [],
        hebbian_drift: { drift_trend: null, assessments: [] },
        duty: { execution_count: executions, last_executed: 0, success_rate: null },
      },
    }));
    routes.set(`GET /api/counselor/notes/${member}`, () => answer({ notes: [...stored[member]] }));
    routes.set(`POST /api/counselor/notes/${member}`, (body) => {
      const added = note(`${member}-new-${stored[member].length}`, member, body);
      stored[member].unshift(added);
      return answer({ id: added.id });
    });
  }
});

afterEach(async () => {
  await act(async () => { for (const release of releases) release(); });
  cleanup();
  expect(unexpected).toEqual([]);
});

describe('BF-1184: what is entered and read about one crew member stays with that one', () => {
  it('T-1 a note is not under another crew member, and is there when the first is selected again', async () => {
    await open();
    await select('x');
    type('Slept badly.');
    expect(box(), 'premise: the note was typed about X').toBe('Slept badly.');

    await select('y');
    expect(box()).toBe('');
    await press(SAVE);
    expect(writes).toEqual([]);

    type('Fit for duty.');
    await press(SAVE);
    expect(writes).toEqual([{ at: Y_SAVE, sent: { body: 'Fit for duty.' } }]);
    expect([box(), listed()]).toEqual(['', ['Fit for duty.', OLD_Y]]);

    await select('x');
    expect([box(), listed()]).toEqual(['Slept badly.', [OLD_X]]);
    await press(SAVE);
    expect(writes[1]).toEqual({ at: X_SAVE, sent: { body: 'Slept badly.' } });
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it('T-2 a save that is answered under another crew member changes nothing there', async () => {
    const typed = 'Slept badly. ';
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type(typed);
    await press(SAVE);
    expect(writes, 'premise: one save was sent, for X').toEqual([{ at: X_SAVE, sent: { body: 'Slept badly.' } }]);

    await select('y');
    type(typed);
    await give();
    expect(listed()).toEqual([OLD_Y]);
    expect([box(), screen.queryByTestId(ERROR)]).toEqual([typed, null]);

    await select('x');
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
    expect(writes).toHaveLength(1);
  });

  it('T-3 a save that fails under another crew member shows its error and its text at its own', async () => {
    const works = routes.get(X_SAVE) as Route;
    routes.set(X_SAVE, () => answer({ detail: 'clinical_notes_unavailable' }, 503));
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toHaveLength(1);

    await select('y');
    await give();
    expect(screen.queryByTestId(ERROR)).toBeNull();

    await select('x');
    expect([box(), screen.getByTestId(ERROR).textContent]).toEqual(['Slept badly.', 'Failed to save note. Try again.']);
    routes.set(X_SAVE, works);
    await press(SAVE);
    expect(screen.queryByTestId(ERROR)).toBeNull();
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it('T-4 what is typed after the press is kept when the save is answered', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toHaveLength(1);
    type('Slept badly. Ate well.');
    await give();
    expect([box(), listed()]).toEqual(['Slept badly. Ate well.', ['Slept badly.', OLD_X]]);
  });

  it('T-5 a save that is answered after its crew member was selected again lists the note once', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    await select('y');
    await select('x');
    expect(listed(), 'premise: the list that was read again holds the note').toEqual(['Slept badly.', OLD_X]);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
    expect(box()).toBe('');
  });

  it.each([
    { what: 'answered', status: 200 },
    { what: 'failed', status: 500 },
  ])('T-6 [$what] a read that ends after another crew member was read changes nothing there', async ({ status }) => {
    if (status !== 200) routes.set(X_READ, () => answer({ detail: 'Internal Server Error' }, status));
    const give = hold(X_READ);
    await open();
    await select('x');
    expect(screen.queryByTestId(LOADING), 'premise: X is being read').not.toBeNull();
    await select('y');
    expect(duties(), 'premise: Y is shown').toContain('7 executions');

    await give();
    expect(duties()).toContain('7 executions');
    expect(listed()).toEqual([OLD_Y]);
    expect(screen.queryByTestId('clinical-error')).toBeNull();
  });

  it('T-7 a read that ends while another crew member is read does not end the loading mark', async () => {
    const giveX = hold(X_READ);
    const giveY = hold(Y_READ);
    await open();
    await select('x');
    expect(screen.queryByTestId(LOADING), 'premise: X is being read').not.toBeNull();
    await select('y');
    expect(screen.queryByTestId(LOADING), 'premise: Y is being read').not.toBeNull();
    await giveX();
    expect(screen.queryByTestId(LOADING)).not.toBeNull();
    await giveY();
    expect(duties()).toContain('7 executions');
  });

  it('T-8 an older read of the same crew member does not replace what a newer one and a save have shown', async () => {
    const give = hold(X_READ);
    await open();
    await select('x');
    await select('y');
    await select('x');
    expect(duties(), 'premise: the second read of X is shown').toContain('3 executions');
    type('Slept badly.');
    await press(SAVE);
    expect(listed(), 'premise: the saved note is listed').toEqual(['Slept badly.', OLD_X]);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
  });

  it('T-9 a failed read of the crew member who is shown gives the error over an empty record', async () => {
    let failed = 0;
    routes.set(Y_READ, () => {
      failed += 1;
      return answer({ detail: 'Internal Server Error' }, 500);
    });
    await open();
    await select('x');
    expect(duties(), 'premise: X is shown').toContain('3 executions');
    await select('y');
    expect(failed, 'premise: Y was read once, and that read failed').toBe(1);

    expect(screen.queryByTestId('clinical-error')?.textContent).toBe('Could not load clinical streams. Showing an empty record.');
    expect(screen.queryByTestId(LOADING)).toBeNull();
    expect(duties()).toContain('0 executions');
    expect(screen.getByTestId('clinical-notes-empty').textContent).toBe('No notes recorded');
  });
});
```

| Case | On the base: the first failing assertion |
|---|---|
| T-1 | the box under Y: `Slept badly.`, not empty |
| T-2 | the list under Y: `Slept badly.` above Y's old note |
| T-3 | the error under Y: present, not null |
| T-4 | the box: empty, not `Slept badly. Ate well.` |
| T-5 | the list after the answer: `Slept badly.` twice |
| T-6 ['answered'] | the duty card under Y: 3 executions |
| T-6 ['failed'] | the duty card under Y: 0 executions |
| T-7 | the loading mark: absent |
| T-8 | the list: X's old note only |
| T-9 | none: it passes on the base. It is a control for row 12 of section 6 |

- **No hang.** `fetchImpl` is one function for every render, so the roster is read once. Every other answer is made of resolved promises. A held answer is released in `afterEach`, also after a failed assertion. No file of `components/clinical/` starts a timer.
- **T-5 on the base** also prints React's warning for two children with one key. It is expected there only.
- **Not covered.** CP mounts the panel without `fetchImpl` (CP:421). That path reads the roster without end (F466), so a case that took it would not finish. This change adds nothing that depends on how often the panel renders.

**The tests that see the Clinical view**

| Test | What it asserts | Result |
|---|---|---|
| CT (`:129-155`) | one member: the save's address, its text, and that the note is listed | stays green |
| CT, the other six cases | one member: the picker, the streams, the notes, a 403, the placeholder. None selects a second member or reads the box after a save | stay green |
| `PersonnelLifecycle.ad1312s4` (`:287, 289`) | whether the Clinical tab is pressed | stays green |
| `singleEntry.guard.ad1308` | reads every production source as text for three navigation names | stays green: none is added |

`convertedAreas.guard` does not read CL. In `ui/e2e` one line names the view (`ad1312s4-administration.spec.ts:539`), and it only measures the pane's width.

**No browser row.** The defect and its repair are which value is shown, and which answer is applied, in a given order of answers. The cases hold that order exactly; a browser could only repeat it with stubs. Nothing depends on focus or layout. The box leaves the page during each read and comes back, as today (CL:523-526).

## 5. Enumeration

**The class:** an answer that changes what is shown without asking whether what it is for is still shown. In CL it is every setter call after an `await`: the table of section 1. Search: `set[A-Z][A-Za-z]+\(` over CL gives 26 lines; I read each one. BF-1181's contract (its section 5) covers the typed values of the four Personnel folders. The late reads of the other folders were not searched here.

## 6. Mutation table

12 rows. Each `old` occurs once in the final CL. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `setNoteText] = useMemberState<string>(selectedId ?? '', '');` | `setNoteText] = useState('');` | T-1 |
| 2 | `setNoteError] = useMemberState<string>(selectedId ?? '', '');` | `setNoteError] = useState('');` | T-3 |
| 3 | `if (selection.current?.id === selectedId) {` | `if (selectedId) {` | T-2 |
| 4 | `(prev.some(note => note.id === newNote.id) ? prev : [newNote, ...prev])` | `[newNote, ...prev]` | T-5 |
| 5 | `setNoteText(current => (current === noteText ? '' : current));` | `setNoteText('');` | T-4 |
| 6 | `setNoteText(current => (current === noteText ? '' : current));` | `setNoteText(current => (current === body ? '' : current));` | T-2 |
| 7 | `if (selection.current !== mine) return;` | `if (selection.current === null) return;` | T-6 ['answered'] |
| 8 | `if (selection.current === mine) {` | `if (selection.current) {` | T-6 ['failed'] |
| 9 | `if (selection.current === mine) setLoadingDetail(false);` | `setLoadingDetail(false);` | T-7 |
| 10 | `if (selection.current !== mine) return;` | `if (selection.current?.id !== id) return;` | T-8 |
| 11 | `setNoteError('');` | `void noteError;` | T-3 |
| 12 | `if (selection.current === mine) {` | `if (selection.current === null) {` | T-9 |

Rows 1 to 5 and 7 to 9 bring back what the base does. Row 6 compares with the sent text, so a blank at the end keeps the box full. Row 10 lets an older read of the same member through. Row 11 leaves the old error above a saved note. Row 12 takes away the banner that the base shows when the read of the member shown fails; in T-9 it leaves the empty record without it.

The campaign runs once, on the reviewed tree. Its baseline is TA (10 runs) and CT (7), and every row runs both. Record the base tree and the sha256 of CL and HK.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in CL, CT, HK or CP since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of CL and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (4) | CT, `CrewPersonnelConsole.test`, `PersonnelLifecycle.ad1312s4`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** CT 7 and the guard 4, counted by the lines that begin a case (`^\s*(it|test)(\.each)?\(`). The two Personnel files 8 and 8 by BF-1181's record. Run B: 27.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1181's record has 4 lines in `CrewPersonnelConsole.test`. More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 10 run, 9 fail and T-9 passes, each fail at the assertion of section 4, no hang |
| M2 | CL-1 to CL-7; Runs A and B | A 10; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 12 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The routes, the requests and their bodies (`{ body }`), and when each is sent.
- The texts, the layout, the roster read, the rows' keyboard handling, and when Save Note is enabled.
- The access-denied view and what a 403 does. A refused save shows the failed-save line, as today.
- What a failed read shows: the banner over an empty record.
- HK, CT, CP, the other Personnel panels, the vessel, and the files of BF-1185 and BF-1186.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: the row filed after batch 7's merge, F473 on #2034.

**New row for #2034,** after a duplicate search (`Save Note`, `counselor/notes`, `noteText` over the issue's body and comments: 0):

- **A second press of Save Note before the answer saves the note twice** (P3, ordinary reach: a slow answer; pre-existing; by reading; size: small).
  - The button is disabled only while the text is empty (CL:748), and `submitNote` has no pending state (CL:359-390).
  - The vessel stores each request as a new note (`src/probos/cognitive/clinical_notes_store.py:139-163`). No route of `counselor.py` removes one.

**Unchanged rows:** F466 (the roster read, CL:269) and F205 (the raw textarea). This change moves their line numbers.

**For the main lane (vessel):** none.

**Considered, deferred:** a mark in the picker for a member with an unsent note or a failed save.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The text shown and sent under a member is only what was typed about that member, from the first commit after a change.
2. A save's answer changes the list only if its member is shown, never lists a note twice, and changes no other member's box or error.
3. The box is emptied only if the member's current text equals the untrimmed text at the press.
4. A read's answer changes the streams, the notes, the banner and the loading mark only for the newest selection. A 403 on a read still swaps the panel at any time.
5. A failed read of the newest selection shows what it showed before CL-4 and CL-5.
6. Every request that the panel makes in TA is listed, every case ends on the base's code, and no request outlives a case.
7. CL compiles under `strict`, and no import becomes unused.
8. Each `old` of section 6 occurs once in the final file, and each `new` compiles.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1184, claimed on #2173 (`8244291084`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1184 -- a clinical note typed about one crew member stays with that crew member (<date>, #2034)
- **The rule.** In Personnel's Clinical view, the note's text and its failed save are kept by crew member (`useMemberState`). An answer changes only what is its own, except a 403 on a read (below).
- **Late answers.** The panel remembers its newest selection. A read is applied only if its selection is still the newest one; before, a slow read could show one crew member's streams and confidential notes under another's name. A saved note is added to the list only while its crew member is shown, and once; the list is read again at each selection. A 403 on a read still swaps the whole panel, because for the Captain's page it is about the caller and not about the crew member; a 403 on a save shows that crew member's failed-save line, as before.
- **The box.** A save's answer empties it only if the crew member's current text still equals the text in the box at the press (the untrimmed text, not the trimmed one that is sent).
- **What it does not cover.** The texts and errors last while the Clinical view is mounted: another Personnel tab, a reload, or opening Personnel for a named crew member (Manage access in Personnel, which shows the Roster tab) drops them. While another crew member is shown, nothing tells the Captain that a note is unsent or that its save failed; both show when that crew member is selected again. A failed save's line stays at its crew member until the next Save Note for them (before, a new selection cleared it). If the list of a crew member was read before the vessel stored a note, and that note's save is answered before that read is, the note shows only at the next selection of that crew member (as before).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1184 (<date>), #2034 -- a clinical note typed about one crew member stays with that crew member.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the row of section 9, and F466.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a clinical note typed about one crew member is not saved to another`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1184: a clinical note stays with the crew member it was typed about (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1184 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Personnel's Clinical view, a note typed about one crew member stayed in the box when another was selected, and Save Note then stored it for that one. An answer that came late could also show one crew member's notes and health record under another's name.
  - Now each crew member has their own text, and a late answer changes nothing that is shown for another, except a refusal by the vessel (403) of a read, which still replaces the whole panel with the access-denied view; a refused save shows its crew member's failed-save line, as before.
  - What it does not do: it does not keep the text when another Personnel tab is opened, when Personnel is opened for a named crew member from a profile (Manage access in Personnel), or when the page is reloaded. If a save fails while another crew member is shown, the error and the text show when the first is selected again, and not before; the error then stays until the next save for that crew member (before, selecting another crew member cleared it). If the vessel read a crew member's notes before it stored a note, and that read is answered after the answer to that note's save, the list leaves the note out until that crew member is selected again.
  - No request body changes. It was tested in jsdom. No browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **628** files, **7,707** passed, 1 skipped on this tree. If the measured base differs from 627 files and 7,697 passed, add 1 file and 10 passed to it.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. In Personnel's Clinical view, select a crew member and type a note, but do not press Save Note: a saved note is stored and this view cannot remove it. Select another: the box is empty. Select the first again: the note is there. Clear it.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1181 is the model: its hook and its comparison at the press are adopted as they are. Its section 9 names this row and proposes a tagged list; the ref does that and covers the reads too.

**External.** [React, "Synchronizing with Effects"](https://react.dev/learn/synchronizing-with-effects) treats the late read: when the person changes, the older answer must be ignored even if it arrives last, and aborting alone is not enough. Adopted as a check against the newest selection, because the read starts in a press and not in an effect. No further search: the problem is settled there.

**Blind spots that the row does not name**

- The late reads, which show one member's confidential notes under another's name.
- The note listed twice after leaving and coming back.
- The text typed after the press.
- The second press (section 9).

## 15. Verified Against Codebase (2026-12-30, tree `498d43338`)

| Claim | Line |
|---|---|
| the state; the selection and its reads; the save; the error, the box and the button | CL:271-280; 308-347; 359-390; 715-765 |
| nothing is selected: the box is not drawn. During a read: neither | CL:507-526 |
| the hook: text or number, one value for each member, a setter that reads the latest value | HK:7-16 |
| the Clinical view is mounted by its tab only, also while Personnel is closed | CP:297, 415-422 |
| the save answers `{id}`; the list answers `{notes}`, newest first, 50 at most by default; a store error is a 503 | `src/probos/routers/counselor.py:278-284, 287-318`; `src/probos/cognitive/clinical_notes_store.py:172-188` |
| the fields of a note, of the streams and of a roster row | `clinical_notes_store.py:70-79`; `counselor.py:585-659`; `src/probos/routers/crew.py:95-112` |
| the page sends no `as_agent_id`, which the vessel reads as the Captain, who is allowed for every member; a locked token store answers 403 to every caller | CL:317-321; `counselor.py:371-372`; `src/probos/cognitive/clinical_access.py:107-108`; `src/probos/routers/auth.py:52-53` |
| React 19.2.4, TypeScript 5.9.3, Vitest 4.1.12, `strict` | `ui/package-lock.json:5476-5486, 6250-6251, 6531-6532`; `ui/tsconfig.json:14` |

### Absence Verified

Each search ran over `ui` without `node_modules`, unless it says otherwise.

- **One production mount.** `[Cc]linical` outside `components/clinical/`: 10 lines in 3 files (CP 7, with the import at `:25` and the mount at `:421`; `PersonnelLifecycle.ad1312s4.test.tsx` 2; `ad1312s4-administration.spec.ts` 1). Tests mount it in CT only, 7 times.
- **No other test reads the notes, the box or the routes.** `ClinicalPanel`, `clinical-` or `counselor/(notes or clinical)`: 5 files (CL, CT, CP, `ZoneStrip.tsx`, and the spec above for the pane's name).
- **One test reads CL as text.** `import.meta.glob`, `?raw` and `readFileSync` over `ui/src`: the glob of `singleEntry.guard.ad1308.test.ts:9-12` is the only one that reaches CL. No `?raw` import names it.
- **No timer in `components/clinical/`.** `setTimeout`, `setInterval`, `requestAnimationFrame`, `setImmediate`: 0.
- **The number is free.** `BF-1184` or `bf1184` over this tree: 0. `git log --all --grep=BF-1184`: 0.
- **The tracker anchors occur once.** `^## Era V ` in `DECISIONS.md`: line 11. `^# ProbOS Progress` in `PROGRESS.md`: line 1.

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f199` on the branch `fix/bf-1184-a-clinical-note-typed-about-one-crew-member-stays-with-that-crew-member-20261231`, cut from `190645ac3` (the head of the HXI batch 7, merged as #2354 on 2026-12-31 at 07:15:43Z by the merge commit `bd997892df5f`; its `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, which `origin/main` has too), and merged, with the other items of batch 8 (BF-1184, BF-1185 and BF-1186), into the batch branch `fix/bf-1184-bf-1185-bf-1186-the-hxi-batch-8-20261231`, cut from `origin/main` `bd997892df5f0cc21c2659dd952ceb0ff0b79aaf` (the merge of batch 7's pull request #2354, merged 2026-12-31 at 07:15:43Z; its `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`) by three merge commits (`6b7770620` for BF-1184, `165190446` for BF-1185 and `c01611218` for BF-1186; the batch's `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`, which differs from `e7d4c0628dd3` only by the 7 `ui/` paths of the three items; no merge conflict arose, and `IntentSurface.tsx`, which BF-1185 and BF-1186 both change, merged automatically), and then `origin/main` `4b16f7bc7de7b78649f10d2b84d9019646b1eeaf` (the main lane's pull request #2355, merged 2026-12-31 at 11:20:10Z: 20 paths, none of them under `ui/`) by a fourth merge commit, `b97ff8425`, also without a conflict (none of its paths is one of this batch's), which leaves the batch's `ui` tree at `10c045679675`. One change for #2034 (the row filed after batch 7's merge, F473): **BF-1184**: a clinical note typed about one crew member stays with that crew member. UI and documents only; no new AD number. The number BF-1184 was claimed on #2173 (`8244291084`, with BF-1185 and BF-1186), and the main lane confirmed it (`8245166788` and `8245552407`); the orchestrator enumerated the BF numbers on 2026-12-31 at 07:43Z (`enum_bf_numbers.py --floor 1170`; the record is `bf-enum-b8-0743z.txt` in the lane's files): in git subjects and in prompt files the highest was BF-1185 (BF-1184 and BF-1185 stood in this batch's own contract commits; BF-1186 was claimed in the notes of #2173 and its contract was committed later, at 08:05Z), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927); the notes of #2173 name BF-1184 to BF-1186 as claimed and BF-1187 and higher as free (the main lane's notes `8245166788` and `8245552407`), so the counter's own "next free" line, BF-1188, counts BF-1187 as named, not as used. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1184-a-clinical-note-typed-about-one-crew-member-stays-with-that-crew-member.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised twice by the orchestrator: revision 1 after contract review round 1 (eight findings, one P3 and seven P4, all verified and adopted; the Architect wrote the code hunks of the new case T-9, of T-7's premises and of the comment of CL-7) and revision 1b after round 2, a review of the delta (two P4 text findings, both adopted). It was committed before the code, as `eecd0cc2c` (revision 1b). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1184: the note's text and its failed save are kept by the crew member they are for, and a late answer changes only what is its own.** In Personnel's Clinical view `ClinicalPanel.tsx` held the note's text (`noteText`) and the error of a failed save (`noteError`) as plain state of the panel, and the panel stays mounted when another crew member is selected. So a note typed about X showed in Y's box and Save Note stored it as Y's; an answer to X's save that came after Y was selected put X's note at the top of Y's list and emptied Y's box, or showed X's error under Y; an answer to X's read that came after Y's replaced Y's streams, notes and banner and ended Y's loading mark; and an older read of the same member could replace what a newer one and a save had shown. Now the text and the error come from the existing hook `useMemberState` (one value for each crew member, looked up while rendering; the hook is not changed), keyed by the selected member; one ref, `selection`, holds the newest selection as an object, a read changes the streams, the notes, the banner and the loading mark only while its own selection is the newest, a failed answer goes through the same `catch` as a failed request, and a save lists its note only if its member is shown and the list does not hold its id, and empties the box only if the member's current text still equals the untrimmed text captured at the press. A 403 on a read still replaces the whole panel at any time; a 403 on a save shows that crew member's failed-save line, as before. Limits, as the contract states them: the texts and the errors last while the Clinical view is mounted (another Personnel tab, a reload, and leaving the view after a refusal drop them; closing Personnel keeps them, unless the reopening names a crew member); nothing tells him, while Y is shown, that X has an unsent note or that X's save failed; a failed save's line stays at X until the next Save Note for X; if the list of X was read before the vessel stored the note and the save is answered before that read, the note shows only at the next selection of X (as today); and no browser was measured.
- **The files.** Production (1): `ui/src/components/clinical/ClinicalPanel.tsx` (+24 and -17; seven SEARCH/REPLACE pairs, CL-1 to CL-7). Tests: 1 new file, `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx` (TA, 264 lines, 10 runs); no existing test changes and none is retired. Two paths in all, 288 insertions and 17 deletions (the commit `c3144e4d1`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1, then CL-1 to CL-7, checked by hash. The orchestrator compared the hashes itself, on the work tree and again on the commit: `ClinicalPanel.tsx` `A0D9BD8E72F87A1897A49ECE8EF458A52787B09544FA2E873C8ED47D09F523D1` (the base's is `DFBCE1F4431FBEB1B3E40F1E9EA26E623C078A7121730711B2642A017E42233C`) and TA `A51D3DC55AD31CB5424B7A56990B94C00531A69EA45BC710E4BEC31085B5C8C4`. The block checker read revision 1b CLEAN (7 production blocks, 1 test block, 1 tracker block, 1 new file, 8 SEARCH/REPLACE pairs, 12 mutation rows).
- **Not changed,** as the contract's section 8 lists: the routes, the requests and their bodies, and when each is sent; the texts, the layout, the roster read, the rows' keyboard handling and when Save Note is enabled; the access-denied view and what a 403 does; what a failed read shows (the banner over an empty record); `useMemberState.ts`, `ClinicalPanel.test.tsx`, `CrewPersonnelConsole.tsx`, the other Personnel panels and the vessel; and the files of BF-1185 and BF-1186.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (10 runs); **B** = four neighbouring files (`ClinicalPanel.test` 7 runs, `CrewPersonnelConsole.test` 8, `PersonnelLifecycle.ad1312s4` 8 and `singleEntry.guard.ad1308` 4). **The base** is the tree of `190645ac3` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch8`; the candidate's TA was added to it as an untracked file for the red table and removed afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-A-cand.txt`, `run-A-red.txt`, `run-B-base.txt` and `run-B-cand.txt` in `bf1184` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (06:59:30Z) | exit 0 (26.0 s, peak 1,504 MB) |
| Green on the candidate (06:59:42Z) | **A 10 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (4.0 s, peak 332 MB) |
| The red table (TA over the base's code, 07:00:08Z) | **A: 10 run, 9 failed and 1 passed**, exit 1 (3.1 s, peak 352 MB), with no hang, each failure at the assertion the contract names: T-1 at the box under Y (`Slept badly.`, not empty), T-2 at the list under Y (the note above Y's old one), T-3 at the error under Y (present), T-4 at the box after the save's answer (empty, not `Slept badly. Ate well.`), T-5 at the list after the answer (the note twice), both runs of T-6 at the duty card under Y (3 and 0 executions, not 7), T-7 at the loading mark (absent) and T-8 at the list (X's old note only); T-9 passes on the base, as the contract says (it is the control of row 12) |
| B on the base (07:00:40Z) | **27 passed** (4 files; 18.1 s, peak 470 MB), 4 `stderr |` headers, 4 `not wrapped in act` lines, all in `CrewPersonnelConsole.test.tsx` |
| B on the candidate (07:01:14Z) | **27 passed** (4 files; 17.8 s, peak 467 MB), each file's passed, failed and skipped counts equal to the base's (7, 8, 8 and 4), the same 4 headers and the same 4 act lines in `CrewPersonnelConsole.test.tsx` |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 over a baseline of 17 runs (TA 10 and `ClinicalPanel.test` 7; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change of `ClinicalPanel.tsx` that the cases its cell names are to kill. **It ran once, as 13 runs (the baseline and 12 rows) from 07:02:31Z to 07:05:19Z: the baseline passed 17 of 17, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 351 to 391 MB, 4.8 to 5.3 s each).** The record is `campaign-bf1184.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `190645ac3`). Rows 1 to 5 and 7 to 9 bring back what the base does. Row 6 compares with the sent text, so a blank at the end keeps the box full; row 10 lets an older read of the same member through; row 11 leaves the old error above a saved note; row 12, which the contract added after its first review, takes away the banner that the base shows when the read of the member shown fails, and only T-9 kills it (T-6 ['failed'] does not, since that branch never runs for the older read in either form). Rows 1 and 7 each fail one case beyond the named killer (T-2 and T-8), as the contract says other cases may.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 10 runs and CT 7 runs | none (baseline) | none | 17 passed (17) | none |
| 1 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-1 | 2 failed, 15 passed (17) | **T-1**, T-2 |
| 2 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-3 | 1 failed, 16 passed (17) | **T-3** |
| 3 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-2 | 1 failed, 16 passed (17) | **T-2** |
| 4 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-5 | 1 failed, 16 passed (17) | **T-5** |
| 5 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-4 | 1 failed, 16 passed (17) | **T-4** |
| 6 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-2 | 1 failed, 16 passed (17) | **T-2** |
| 7 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-6 ['answered'] | 2 failed, 15 passed (17) | **T-6 ['answered']**, T-8 |
| 8 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-6 ['failed'] | 1 failed, 16 passed (17) | **T-6 ['failed']** |
| 9 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-7 | 1 failed, 16 passed (17) | **T-7** |
| 10 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-8 | 1 failed, 16 passed (17) | **T-8** |
| 11 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-3 | 1 failed, 16 passed (17) | **T-3** |
| 12 | `ui/src/components/clinical/ClinicalPanel.tsx` | T-9 | 1 failed, 16 passed (17) | **T-9** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1184-bf-1185-bf-1186-the-hxi-batch-8-20261231` at `b97ff84258ba1b9ef4463eee9abdcbf491c36dec` (its `ui` subtree `10c045679675a34894b19ac6559e9741ec91dc69`; against `origin/main` `4b16f7bc7` (the merge of the main lane's pull request #2355, which holds no `ui/` path), whose `ui` subtree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, seven `ui/` paths differ). `npx tsc -b` there: exit 0 (28.8 s, peak 1,567 MB; the ledger `tsc-guarded.csv`, 12:45:04Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together (the three shards and the type check overlapped, where the shards of the earlier batches ran one after the other; the host had 32 logical processors and no gate of either lane), after the start note on the coordination issue (`8254322306`) and each after a read of that issue (shards at 12:44:38Z, 12:44:38Z and 12:44:37Z; the commit charges read at their starts: 63.8%, 63.8% and 63.6%): **628 files, 7,729 passed and 1 skipped** (shard 1: 210 files and 2,423 passed, 515.3 s, peak 1,370 MB; shard 2: 209 files and 2,796 passed, 547.3 s, peak 1,302 MB; shard 3: 209 files and 2,510 passed and 1 skipped, 496.7 s, peak 1,438 MB). The base is that `ui` subtree `e7d4c0628dd3`, on which the whole-suite run of the previous batch measured **627 files, 7,697 passed and 1 skipped**; this batch adds 1 file and 32 runs (BF-1184 10 runs in its new file, BF-1185 5 runs in an existing file and BF-1186 17 runs in an existing file), and 627 + 1 and 7,697 + 32 are the measured 628 and 7,729. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract's section 4 gives no browser row, because the defects are the order of state and the reading of an answer in one component, the unit cases run the real panel with only the network doubled, and nothing remounts or changes layout, focus or a request. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (eight findings, one P3 and seven P4, `Size findings` 0; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (two P4 text findings, `Size findings` 0: a Limit that said a read "began before" the note was stored where the vessel read the list before it stored it, and a sentence under the mutation table whose claim about row 12 held only for T-9's case; both repaired as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol`, run on the staged diff (no test, build or browser was started by it): **NOT READY, one P4 finding, `Size findings` 0.** The finding is about the contract's wording and not about the code: the scope, the rule, the Limits, the fourth property, the DECISIONS entry and the pull request text said that a 403 replaces the whole panel, which holds for the answer to a read of the record or of the notes (`ClinicalPanel.tsx:329-331`) and not for a refused save, which shows its crew member's failed-save line (`:374-377`; the contract's section 8 said so). The orchestrator read both places, found the same unqualified statement in seven places of the contract and repaired them as revision 1c (commit `a150b95f0`: the code blocks, the test, the mutation table and the oracle files are unchanged, the block checker reads it clean with 7 production blocks, 1 test block, 1 tracker block, 1 new file, 8 pairs and 12 rows, and the two code files hash as before); the code needed no change, and the same sentences of these documents and of the pull request's text were corrected the same way. The reviewer read the properties against the code: the lookup while rendering (1), the list and the text after a save (2), the untrimmed comparison (3), the selection object for success, failure and loading (4), a failed newest read (5) and the test's network, release and cleanup (6) hold; it did not compile anything (7 and 8: the type check of the two files, `npx tsc -b` exit 0, is the orchestrator's measured result above; the 12 mutants were run under Vitest, which does not type-check, and were not type-checked), and 9 (the documents) did not hold for that wording only. It did not repeat the passing results above, and it did not review the pull request's text or these documents as built. The repair of the text was not reviewed again on its own (a documentation-only repair): the documents audit covers it. The report is retained verbatim as `review-code1-report.md` in `bf1184` of the lane's files.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the row of the contract's section 9: a second press of Save Note before the answer saves the note twice (P3, ordinary reach: the button is disabled only while the text is empty, `ClinicalPanel.tsx:748`, `submitNote` has no pending state, `:359-390`; the vessel stores each request as a new note, `clinical_notes_store.py:139-163`). The rows F466 (the roster read) and F205 (the raw textarea) are unchanged, and this change moves their line numbers. Row F473 is repaired by this change. #2034 stays open.
