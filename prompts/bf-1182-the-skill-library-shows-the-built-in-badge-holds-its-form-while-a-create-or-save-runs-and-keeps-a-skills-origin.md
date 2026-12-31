# BF-1182 -- the Skill Library shows the built-in badge, holds its form while a Create or Save runs, and keeps a skill's origin

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (eight findings) and round 2, the review of the delta (three P4 wording findings). The Architect wrote the code hunks of SL-3 and TA-1.

**Status:** revision 1b, after round 2 of the contract review
**Issue:** #2034 (F338, F339, and the page's half of F337). It stays open.
**Depends on:** nothing. BF-1181 and BF-1183 may merge before or after it. It shares no production or test file with them, by their requests.
**Tests:** 8 new runs in 1 new file. One fixture changes in each of two existing files. No test is retired.
**Tree of every anchor:** `HEAD:ui` = `0b45f77209c796feab644a191742c146a2b0678a` (read at `448ae93391e61357b2042bf9ad16958c1d56ae6e`). The orchestrator re-anchors on the merged tree.

## 0. Scope

Personnel's Skill Library: its badge, its form while a write runs, and one field of its Save. UI only.

**Short names:** **SL** `ui/src/components/personnel/SkillLibrary.tsx`; **TA** `ui/src/components/personnel/__tests__/SkillLibrary.form.bf1182.test.tsx` (new); **TB** `ui/src/components/personnel/__tests__/PersonnelReadsAndWrites.bf1132.test.tsx`; **TC** `ui/src/components/personnel/SkillLibrary.test.tsx`; **RT** `src/probos/routers/skills.py`; **SF** `src/probos/skill_framework.py`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| SL-1 to SL-10, TA-1, TB-1, TC-1 | 8 | 6 fail, 2 pass | 1 to 12 | 625 files, 7,687 passed |

## 1. Problem

| Row | Premise | Evidence |
|---|---|---|
| F338 | The page compares the origin with `builtin` | SL:238, the badge at SL:264-266 |
| F338 | The vessel's built-in origin is `built_in`: the default of the definition, of the stored column, and of a stored row that has none | SF:664, 1131, 1269 |
| F339 | Submit and Cancel have no pending state, and New Skill and Edit can replace the form at any time | SL:222-229, 267-274, 382-397 |
| F339 | The code after the write acts on whatever form is open then | SL:172-185 |
| F337 | A Save sends no origin, and the route then stores `designed` | SL:158-166; RT:418 |
| F337 | The registry replaces the whole stored row | SF:1286-1302 |

**What goes wrong on the base while a write is in flight**

- A second press of Create or Save sends the write again.
- After Cancel and Edit of another skill, a confirmed first write closes the second form and what was typed in it is lost.
- In the same state, a refused first write shows its words under the second form.

**The origins a list can carry**

| Origin | Written by | Badge after this change |
|---|---|---|
| `built_in` | the nine Professional Core skills, by the default (SF:883-976) | BUILT-IN |
| `role` | the role skills that the vessel registers (SF:980-1101) | none |
| `acquired` | a manifest (`extensions/skill_manifest.py:102`), the violin skill (`skills/violin/skill.py:38`) | none |
| `designed` | the route, for a body without an origin (RT:418) | none |

The route stores any other text that an API caller sends. The page shows no badge for it. A list can carry an origin that is not text: the route takes whatever it gets (RT:418), the registry caches it before the database write (SF:1288), and the list sends it back (RT:392). Such a skill shows no badge, and a Save of it sends no origin (SL-3).

**Reach.** Ordinary for all three. By reading; nothing was measured.

## 2. Solution

### Rules

1. **The badge** shows for the origin `built_in` and for no other.
2. **While a Create or Save is in flight,** Submit, Cancel, New Skill and every row's Edit are pending. They are the only controls that send, close or replace the form (`setMode` stands at SL:122, 136 and 140; `closeForm` is called at SL:184 and 393). So while the view stays open, the answer meets the form it was sent from.
3. **When the answer arrives** the four are released in the same update that closes the form or shows the words.
4. **A Save sends the origin that the page read** with the skill, if it is text. If it is not, the Save sends none, as today. A Create sends none. Without an origin the vessel stores `designed`.

### What the Captain sees

- The nine Professional Core skills carry BUILT-IN, also after he saves one of them with this page. One that was saved with the page before this change, after the vessel's last start, has the origin `designed` in the vessel and shows no badge until the vessel's next start writes its registered definition again (section 9).
- He presses Save. The form stays with his words. Over Save, Cancel, New Skill and Edit the cursor is the wait cursor, and a press does nothing. A screen reader hears them as busy and unavailable. No text changes.
- Retire, the category filter, the form's fields and Personnel's tabs work meanwhile.
- **Confirmed:** the form closes and the list is read again, as today.
- **Not confirmed:** the words show under the form that he sent, his text is there, and all four controls work again.

**Focus.** Submit keeps it while it is pending: the shared `Button` marks itself `aria-disabled` and `aria-busy` and never renders `disabled` for `pending` (`ui/src/components/ui/Button.tsx:50-59, 64-84`).

### F337's half on the page

| | A skill whose origin is not `designed`, saved from the page |
|---|---|
| Today | stored as `designed` |
| After | stored with the origin that the page read, if it is text |

- The route reads the origin from the body (RT:418), and neither the route nor the registry checks it (RT:463-477, SF:1309-1339). Any text is stored. An object fails in the database write, after the registry changed its own list (SF:1286-1302). The page's check of the list does not look at the origin (SL:41-47), so Edit takes it only if it is text.
- Nothing in the vessel decides by a definition's origin. Retire is refused by the skill's id (SF:1359-1362), so the badge stays beside the skills that the vessel protects.
- The list sends no preferred tools, composites or synergy partners (RT:382-393). A Save still empties them. That is the route's half, and it stays with the main lane.

### Limits

- **Leaving the Skill Library** (another Personnel tab, or a reload) while a write is in flight drops the form, and nothing says how the write ended. The view reads the list again when it opens, and that read can come before the write is stored. As today. Closing Personnel is not leaving: the console stays mounted and hidden (`App.tsx:143`, `CrewPersonnelConsole.tsx:239-276, 397`), so the form keeps handling its write while it is hidden, and it is held when Personnel opens again only if the write has not ended by then.
- **The write has no time limit.** If the vessel never answers, the form stays held until the browser gives the request up. Leaving the view is the way out. Today Cancel closes the form at once, but the write goes on.
- **A second activation in the same synchronous run** as the first, before the page has drawn the pending state, is not held. A person's second press is a separate event that comes after the draw; a script that clicks twice in one run would send twice. S-1 presses after the pending state is drawn.
- **What he types after the press** is kept when the write is not confirmed and lost when it is, as today.
- **Between the confirmed answer and the new list** the rows show the old values, and Edit then opens them, as today.
- **After the form closes** the focus is on the page when it was still on a control of the form, because that control leaves with the form, as today (section 9).
- **At the next vessel start** the vessel writes its own registered definitions again, so an edit of one of them is gone (section 9).

### Rejected

- **`CrewWrites`, as the rows use.** It keeps a write's words after the form is gone, so they would show on the next form for the same skill. A new skill has no id to hold them under until one is typed. Its type has no `PUT` (`crewWrites.ts:15`), and it would hold neither Cancel nor New Skill.
- **Cancel stays free and the late answer is dropped,** by a counter or an abort. A refusal would then be shown nowhere, an abort does not undo a write, and a second form could send while the first write runs.
- **The native `disabled`.** A focused button that becomes disabled drops the focus (`Button.tsx:53-54`).
- **Read-only fields during the write.** Five fields and a select that has no such state, for text that is lost only in the length of one request.
- **Accepting `builtin` too.** No writer of a skill definition uses it. A second spelling would hide the next mismatch.

## 3. The change

All in SL. Each SEARCH occurs once.

**SL-1.** The form knows the origin of the skill that it edits.

```
<<<<<<< SEARCH
  prerequisites: string;
  decay_rate_days: number;
}
=======
  prerequisites: string;
  decay_rate_days: number;
  /** The origin of the skill that is edited, as the list gave it, if that is text. A new skill has none: the vessel gives it one. */
  origin?: string;
}
>>>>>>> REPLACE
```

**SL-2.** The flag.

```
<<<<<<< SEARCH
  const [formError, setFormError] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
=======
  const [formError, setFormError] = useState<string | null>(null);
  // BF-1182 (#2034 F339): a Create or Save is in flight. Each control that sends, closes or replaces the form is pending meanwhile,
  // so the answer meets the form it was sent from.
  const [saving, setSaving] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
>>>>>>> REPLACE
```

**SL-3.** Edit keeps the origin if it is text. `isDefinition` stays as it is: a skill with another origin is still listed, without a badge.

```
<<<<<<< SEARCH
      prerequisites: (d.prerequisites || []).join(', '),
      decay_rate_days: d.decay_rate_days,
    });
=======
      prerequisites: (d.prerequisites || []).join(', '),
      decay_rate_days: d.decay_rate_days,
      // `isDefinition` does not check it, and the route takes whatever it gets.
      origin: typeof d.origin === 'string' ? d.origin : undefined,
    });
>>>>>>> REPLACE
```

**SL-4.** The body carries it. `JSON.stringify` leaves out a field that is `undefined`, so a Create sends none, and neither does a Save when the list gave no text.

```
<<<<<<< SEARCH
      prerequisites,
      decay_rate_days: form.decay_rate_days,
    };
=======
      prerequisites,
      decay_rate_days: form.decay_rate_days,
      origin: form.origin,
    };
>>>>>>> REPLACE
```

**SL-5.** Set and cleared around the write. `sendWrite` never rejects (`bridgeWrites.ts:21-29`), so no `finally` is needed.

```
<<<<<<< SEARCH
    const answer = await sendWrite(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
=======
    setSaving(true);
    const answer = await sendWrite(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    setSaving(false);
>>>>>>> REPLACE
```

**SL-6.** New Skill.

```
<<<<<<< SEARCH
          data-testid="skill-new"
          onClick={openCreate}
=======
          data-testid="skill-new"
          pending={saving} onClick={openCreate}
>>>>>>> REPLACE
```

**SL-7.** The badge.

```
<<<<<<< SEARCH
        definitions.map(d => {
          const builtin = d.origin === 'builtin';
          const write = definitionWrites.get(d.skill_id);
=======
        definitions.map(d => {
          const builtin = d.origin === 'built_in';
          const write = definitionWrites.get(d.skill_id);
>>>>>>> REPLACE
```

**SL-8.** Edit.

```
<<<<<<< SEARCH
                  data-testid={`skill-edit-${d.skill_id}`}
                  onClick={() => openEdit(d)}
=======
                  data-testid={`skill-edit-${d.skill_id}`}
                  pending={saving} onClick={() => openEdit(d)}
>>>>>>> REPLACE
```

**SL-9.** Submit.

```
<<<<<<< SEARCH
              data-testid="skill-form-submit"
              onClick={submitForm}
=======
              data-testid="skill-form-submit"
              pending={saving} onClick={submitForm}
>>>>>>> REPLACE
```

**SL-10.** Cancel.

```
<<<<<<< SEARCH
              data-testid="skill-form-cancel"
              onClick={closeForm}
=======
              data-testid="skill-form-cancel"
              pending={saving} onClick={closeForm}
>>>>>>> REPLACE
```

`pending` stands on the line of its `onClick` so that each mutation row of section 6 is one line that occurs once.

## 4. Tests

**TA-1.** New file `ui/src/components/personnel/__tests__/SkillLibrary.form.bf1182.test.tsx`:

```tsx
/** BF-1182 (#2034 F338, F339 and the page's half of F337): the badge of the vessel's own skills, the form while its write is in
 * flight, and the origin that a Save sends. The component is real and `fetch` is doubled. The double keeps the definitions and treats
 * a write as the routes do (src/probos/routers/skills.py:396-477): it stores the body, and `designed` when the body has no origin. It
 * holds every write until the case answers it. A request that is not listed fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';

import SkillLibrary from '../SkillLibrary';

interface Definition {
  skill_id: string; name: string; category: string; description: string; domain: string; prerequisites: string[];
  decay_rate_days: number; origin: string;
}
type Sent = Omit<Definition, 'origin'> & { origin?: string };
interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }

const LIST = 'GET /api/skills/definitions';
const CREATE = 'POST /api/skills/definitions';
const save = (id: string): string => `PUT /api/skills/definitions/${id}`;

/** Every origin that the vessel writes. */
const ORIGINS = ['built_in', 'role', 'acquired', 'designed'];
/** The controls that send, close or replace the form, when the list holds a skill `b`. */
const CONTROLS = ['skill-form-submit', 'skill-form-cancel', 'skill-new', 'skill-edit-b'];

const answer = (body: unknown, status = 200): Answer => (
  { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) }
);
const definition = (id: string, origin: string): Definition => ({
  skill_id: id, name: `Skill ${id}`, category: origin === 'built_in' ? 'pcc' : 'role', description: 'About it.', domain: 'science',
  prerequisites: [], decay_rate_days: 30, origin,
});

let stored: Definition[] = [];
let reads = 0;
let writes: { at: string; body: Sent }[] = [];
let held: { body: Sent; resolve: (reply: Answer) => void }[] = [];
let unexpected: string[] = [];

function network(input: RequestInfo | URL, init?: RequestInit): Promise<Answer> {
  const at = `${init?.method ?? 'GET'} ${String(input)}`;
  if (at === LIST) {
    reads += 1;
    return Promise.resolve(answer({ definitions: stored.map((row) => ({ ...row })) }));
  }
  if (at === CREATE || stored.some((row) => at === save(row.skill_id))) {
    const body = JSON.parse(String(init?.body)) as Sent;
    writes.push({ at, body });
    return new Promise<Answer>((resolve) => { held.push({ body, resolve }); });
  }
  unexpected.push(at);
  return Promise.resolve(answer({ detail: 'Not Found' }, 404));
}

/** Answers the oldest write that is held. */
async function settle(reply: (body: Sent) => Answer): Promise<void> {
  const write = held.shift();
  if (write === undefined) throw new Error('premise: a write is held');
  await act(async () => { write.resolve(reply(write.body)); });
}
const confirm = (): Promise<void> => settle((body) => {
  const row: Definition = { ...body, origin: body.origin ?? 'designed' };
  stored = [...stored.filter((other) => other.skill_id !== row.skill_id), row];
  return answer({ ...row });
});

const open = (): Promise<void> => act(async () => { render(<SkillLibrary />); });
const press = (id: string): Promise<void> => act(async () => { fireEvent.click(screen.getByTestId(id)); });
const fill = (id: string, value: string): void => { fireEvent.change(screen.getByTestId(id), { target: { value } }); };
const isHeld = (id: string): boolean => (
  ['aria-busy', 'aria-disabled'].every((mark) => screen.getByTestId(id).getAttribute(mark) === 'true')
);
const badged = (): string[] => stored
  .map((row) => row.skill_id)
  .filter((id) => within(screen.getByTestId(`skill-row-${id}`)).queryByText('BUILT-IN') !== null);

beforeEach(() => {
  stored = [];
  reads = 0;
  writes = [];
  held = [];
  unexpected = [];
  vi.stubGlobal('fetch', network);
});

afterEach(async () => {
  cleanup();
  // A write that the case left open, also after a failed assertion. The page is gone and ignores the answer.
  await act(async () => { for (const write of held) write.resolve(answer({}, 503)); });
  vi.unstubAllGlobals();
  expect(unexpected).toEqual([]);
});

describe('BF-1182: the badge and the origin', () => {
  it("B-1 of the vessel's origins only built_in carries the badge", async () => {
    stored = ORIGINS.map((origin) => definition(`s-${origin}`, origin));
    await open();
    expect(badged()).toEqual(['s-built_in']);
  });

  it.each(['built_in', 'role'])('O-1 a Save sends the stored origin (%s), and the badge is right after it', async (origin) => {
    const before = definition('a', origin);
    stored = [before];
    await open();
    await press('skill-edit-a');
    fill('skill-form-name', 'Typed name');
    await press('skill-form-submit');
    expect(writes).toEqual([{ at: save('a'), body: { ...before, name: 'Typed name' } }]);

    await confirm();
    expect(within(screen.getByTestId('skill-row-a')).getByText('Typed name')).toBeInTheDocument();
    expect(badged()).toEqual(origin === 'built_in' ? ['a'] : []);
  });

  it('O-2 a Create sends no origin, also after an Edit was cancelled', async () => {
    stored = [definition('a', 'built_in')];
    await open();
    await press('skill-edit-a');
    await press('skill-form-cancel');
    await press('skill-new');
    fill('skill-form-id', 'new');
    fill('skill-form-name', 'New skill');
    await press('skill-form-submit');
    expect(writes).toEqual([{
      at: CREATE,
      body: { skill_id: 'new', name: 'New skill', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14 },
    }]);
  });

  it('O-3 a Save sends no origin when the list gave one that is not text', async () => {
    stored = [{ ...definition('a', 'role'), origin: { text: 'role' } as unknown as string }];
    await open();
    await press('skill-edit-a');
    fill('skill-form-name', 'Typed name');
    await press('skill-form-submit');
    expect(writes).toEqual([{
      at: save('a'),
      body: {
        skill_id: 'a', name: 'Typed name', category: 'role', description: 'About it.', domain: 'science', prerequisites: [],
        decay_rate_days: 30,
      },
    }]);
  });
});

describe('BF-1182: the form while its write is in flight', () => {
  it.each(['Create', 'Save'])('S-1 %s: one write, and nothing sends, closes or replaces the form until the answer', async (control) => {
    const id = control === 'Create' ? 'new' : 'a';
    stored = [definition('a', 'role'), definition('b', 'role')];
    await open();
    await press(control === 'Create' ? 'skill-new' : 'skill-edit-a');
    if (control === 'Create') fill('skill-form-id', id);
    fill('skill-form-name', 'Typed name');
    const submit = screen.getByTestId('skill-form-submit');
    submit.focus();
    expect(submit, 'premise: the focus is on the button that is pressed').toHaveFocus();
    await press('skill-form-submit');
    expect(writes, 'premise: the write was sent').toHaveLength(1);

    for (const other of CONTROLS) await press(other);
    expect(writes).toHaveLength(1);
    expect(screen.getByTestId('skill-form-name')).toHaveValue('Typed name');
    expect(submit).toHaveTextContent(control);
    expect(CONTROLS.filter(isHeld)).toEqual(CONTROLS);
    expect(submit).toBeEnabled(); // Not natively disabled: jsdom would keep the focus on it, a browser would not.
    expect(submit).toHaveFocus();
    expect(isHeld('skill-delete-b')).toBe(false);

    await confirm();
    expect(screen.queryByTestId('skill-form')).toBeNull();
    expect(within(screen.getByTestId(`skill-row-${id}`)).getByText('Typed name')).toBeInTheDocument();
    expect(reads).toBe(2);
    expect(['skill-new', 'skill-edit-b'].filter(isHeld)).toEqual([]);
  });

  it('F-1 a refusal shows on the form that was sent, and its controls work again', async () => {
    const reason = "Skill 'a' cannot be its own prerequisite";
    stored = [definition('a', 'role'), definition('b', 'role')];
    await open();
    await press('skill-edit-a');
    fill('skill-form-name', 'Typed name');
    fill('skill-form-prerequisites', 'a');
    await press('skill-form-submit');
    await press('skill-form-cancel');
    await press('skill-edit-b');
    await settle(() => answer({ detail: reason }, 400));
    expect(screen.getByTestId('skill-form-name')).toHaveValue('Typed name');
    expect(screen.getByTestId('skill-form-error').textContent).toBe(`The vessel did not confirm Save (400: ${reason}).`);
    expect(CONTROLS.filter(isHeld)).toEqual([]);

    await press('skill-form-submit');
    expect(writes.map((write) => write.at)).toEqual([save('a'), save('a')]);
    await settle(() => answer(null, 503));
    expect(screen.getByTestId('skill-form-error').textContent)
      .toBe('The vessel did not confirm Save (503). The skill may still have been saved.');
    expect(reads).toBe(1);
    await press('skill-form-cancel');
    expect(screen.queryByTestId('skill-form')).toBeNull();
  });
});
```

| Case | On the base |
|---|---|
| B-1 | fails: `[]`, not `['s-built_in']` |
| O-1 (built_in), O-1 (role) | both fail at the body: it has no origin |
| O-2 | passes: a control for row 11 |
| O-3 | passes: the base sends no origin. A control for row 12 |
| S-1 Create, S-1 Save | both fail at the count of writes after the four presses: 2, not 1 |
| F-1 | fails at the name: `Skill b`, not `Typed name`. The words of the first write stand on the second form |

- **No hang on the base.** Every answer is a resolved promise or one that the case or the teardown gives. The teardown unmounts, answers what is still held with a 503 inside `act`, and only then takes the double away, also after a failed assertion. The one timer is the time limit of a list read, which is cleared when the read settles (`resourceState.ts:114-117`).
- **The focus.** jsdom keeps the focus on a natively disabled button, so `toBeEnabled` is the assertion that carries the rule.
- **When S-1 presses.** After the page has drawn the pending state, as a person's second press does. Two activations in one synchronous run are not held (section 2, Limits).
- **No case for leaving the view in flight.** It would pass on the base and kill no row.

**TB-1.** In TB. The Save of the token case now carries the origin. Its Create body stays as it is, which holds that a Create sends none. The SEARCH occurs once.

```
<<<<<<< SEARCH
    body: { skill_id: 'w1-save', name: 'Skill w1-save', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14 },
    press: async () => { await click('skill-edit-w1-save'); await click('skill-form-submit'); },
=======
    body: {
      skill_id: 'w1-save', name: 'Skill w1-save', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14,
      origin: 'designed',
    },
    press: async () => { await click('skill-edit-w1-save'); await click('skill-form-submit'); },
>>>>>>> REPLACE
```

**TC-1.** In TC. The fixture takes the vessel's spelling. No case there asserts the badge. The SEARCH occurs once.

```
<<<<<<< SEARCH
    decay_rate_days: 30,
    origin: 'builtin',
=======
    decay_rate_days: 30,
    origin: 'built_in',
>>>>>>> REPLACE
```

## 5. Enumeration

**Where the page decides by an origin.** `\.origin\b` over `ui/src` finds 32 lines in 13 files: 16 lines in 7 production files and 16 in 6 test files and helpers. In production, one compares a skill definition's origin: SL:238. The others are tool and capability labels (`ShipsLockerPanel.tsx`, `CapabilityPanel.tsx`), which already use `built_in`, a session's origin (`threadApi.ts:258`, `useStore.ts:1424`) and window addresses (`CloudPicker.tsx:110`, `roomUrl.ts:114`).

**Tests that mount the Skill Library**

| File | How, and in which state | Its double | What it becomes |
|---|---|---|---|
| TC, 5 cases | directly; at rest, form open, after a Create or a Retire | one shared list, `{}` for a Create | one fixture (TC-1) |
| TB: W-1 Create, Save and Retire, W-4, W-5, R-1 definitions, R-2, R-3, G-1 | directly; W-4 holds a Retire, R-2 holds a Create | a new `Response` for each answer; an unlisted request answers 404 | W-1 Save (TB-1). The others keep their result |
| `CrewPersonnelConsole.preselect.ad1312s1a`, `PersonnelLifecycle.ad1312s4` | through the console's tab; neither opens the form | their own | nothing |

- **R-2** changes the category while a Create is in flight. The filter stays free, so it passes as before.
- **W-5** presses again after each refusal. The words and the release come in one update, so the button is free when the words are there.
- `convertedAreas.guard.test.ts` reads SL as text for raw controls. This change adds none.

**Browser specs** (38 in `ui/e2e`; CI runs none). One answers the definitions route: `ad1312s1b-records.spec.ts:271`, with an empty list, and it opens no form (D4, from `:507`). `ad1312s4-administration.spec.ts:538` names the pane in a list of test ids. Neither needs a run for this change.

## 6. Mutation table

12 rows, all in SL. Each `old` occurs once in the final file. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `d.origin === 'built_in'` | `d.origin === 'builtin'` | B-1, O-1 (built_in) |
| 2 | `d.origin === 'built_in'` | `d.origin !== 'designed'` | B-1, O-1 (role) |
| 3 | `setSaving(true);` | (none) | S-1, F-1 |
| 4 | `setSaving(false);` | (none) | S-1, F-1 |
| 5 | `pending={saving} onClick={submitForm}` | `onClick={submitForm}` | S-1 |
| 6 | `pending={saving} onClick={closeForm}` | `onClick={closeForm}` | S-1, F-1 |
| 7 | `pending={saving} onClick={openCreate}` | `onClick={openCreate}` | S-1 |
| 8 | `pending={saving} onClick={() => openEdit(d)}` | `onClick={() => openEdit(d)}` | S-1, F-1 |
| 9 | `origin: form.origin,` | (none) | O-1 |
| 10 | `origin: typeof d.origin === 'string' ? d.origin : undefined,` | (none) | O-1 |
| 11 | `origin: form.origin,` | `origin: form.origin ?? 'designed',` | O-2 |
| 12 | `origin: typeof d.origin === 'string' ? d.origin : undefined,` | `origin: d.origin,` | O-3, at the body: it holds the object |

Rows 1, 3 and 5 to 10 each put a part of the base back. The base passes O-2 and O-3, because it sends no origin at all. O-2 holds that the page does not choose an origin for a new skill, and O-3 that it sends back only an origin that is text.

The campaign runs once, on the reviewed tree. Its baseline is TA (8 runs) and TC (5), and every row runs both. Record the base tree and the sha256 of SL.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 18. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** Any hunk in SL, TB, TC, `crewWrites.ts`, `Button.tsx` or `bridgeWrites.ts` since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of SL, TA, TB and TC as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (5) | TC, TB, `CrewPersonnelConsole.preselect.ad1312s1a`, `PersonnelLifecycle.ad1312s4`, `convertedAreas.guard` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds: 5, 13, 11, 8, 16.

**Act lines.** Count `not wrapped in act` in **both** streams of every run (the stdout log and the stderr file), for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1, TB-1, TC-1 on the base; Run A, TB and TC | A: 8 run, 6 fail, 2 pass (section 4). TB: only W-1's Save run fails, at its body. TC as before |
| M2 | SL-1 to SL-10; Runs A and B | A 8; B with the base's counts, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 12 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The texts, layout and test ids, the form's fields and their checks, and the badge's look.
- Retire with its confirmation and its words, the filter, the list's read and its Retry.
- `crewWrites.ts`, `crewReads.ts`, `bridgeWrites.ts` and `Button.tsx`.
- The routes, the registry and the vessel.
- The files of the batch before this one, and those of BF-1181 and BF-1183.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F338 and F339 on #2034.

**Amendment to F337** (no new row; its box stays open for the main lane): the page's half is repaired, a Save now sends the origin it read, if that is text. Left for the route: a Save still empties the preferred tools, composites and synergy partners, because the list does not send them and the route builds a new definition from the body (RT:382-419). The row's vessel lines are now SF:664-671 and 1286-1302.

**New row for #2034, for the main lane (vessel):**

- **An edit of a skill that the vessel registers itself is undone at the next vessel start** (P2, ordinary reach: a Save of a Professional Core skill or of a registered role skill, then a restart; pre-existing; by reading; size: no).
  - `startup/communication.py:755` calls `register_builtins` at each start. It writes every registered definition with `INSERT OR REPLACE` (SF:1304-1307, 1286-1302), over the edited row that `start` had just loaded.
  - The page says nothing: the Save is confirmed and the skill shows the new text until the restart.
  - Cure: the vessel's to choose: register only what is missing, or refuse the edit and say why.

**Addition to F341** (after a confirmed Retire the focus falls to the page): the same happens when the form closes with the focus still on one of its controls, after a confirmed Create or Save and after Cancel, because that control leaves with the form (SL:311-405). By reading, not measured.

**Considered, no row:** text typed after the press is lost when the write is confirmed (Limits).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The badge shows for `built_in` and for no other origin that the vessel writes, and section 1 names every writer.
2. While a Create or Save is in flight and the view stays open, no control sends it again, closes the form or replaces it, once the page has drawn the pending state.
3. Each end of a write releases the four controls: confirmed, refused, no answer, and a body that is `null`.
4. Submit never becomes natively disabled.
5. A Save's body differs from the base's only by the origin, which it holds only when the list gave it as text, and a Create's not at all.
6. TA lists every request that a mounted SL makes, and no request and no timer outlives a case, also after a failed assertion.
7. Each `old` of section 6 occurs once in the final SL, and each `new` is valid under `strict`.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1182, claimed on #2173 (`8239401366`). The Architect found no other use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1182 -- the Skill Library shows the built-in badge, holds its form while a Create or Save runs, and keeps a skill's origin (<date>, #2034 F338, F339, F337)
- **The badge** shows for the origin `built_in`, the vessel's own spelling, and for no other. The page does not accept a second spelling, because no writer of a skill definition uses one.
- **The form's write.** While a Create or Save is in flight, Submit, Cancel, New Skill and each Edit are pending. They are all the controls that send, close or replace the form, so while the view stays open the answer meets the form it was sent from. Cancel is held too: it cannot take the write back, and a refusal after it would be shown nowhere.
- **Not the shared writes object that Retire uses.** That one keeps a write's words after its form is gone, and a new skill has no key.
- **The origin.** A Save sends the origin that the page read, if it is text. If it is not, the Save sends none, and a Create never does; the vessel then stores `designed`.
- **What it does not cover.** A Save still empties a skill's preferred tools, composites and synergy partners: the list does not send them (F337, the route's half). The write has no time limit; leaving the view drops the form, and then nothing says how the write ended. The vessel writes its registered definitions again at each start, so an edit of one of them does not outlive a restart.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1182 (<date>), #2034 -- the Skill Library shows the built-in badge, holds its form while a Create or Save runs, and keeps a skill's origin.**`
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
  - It keeps the qualifications of the DECISIONS entry, and it says that no browser was measured.
  - Remaining: F337's half on the route, and the new row and the addition of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the Skill Library shows its built-in badge and holds its form while a write runs`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1182: the Skill Library shows the built-in badge, holds its form while a write runs and keeps a skill's origin (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1182 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - The vessel's Professional Core skills now carry the BUILT-IN badge. The page looked for another spelling. One that was saved with the page before this change, after the vessel's last start, has the origin designed in the vessel and shows no badge until the vessel's next start.
  - While a Create or Save runs, Create or Save, Cancel, New Skill and Edit wait for the answer. Before, a second press sent the write again, and a late answer could close another form or show its words there.
  - A Save keeps the skill's origin. Before, the vessel stored it as designed.
  - What it does not do: a Save still empties a skill's preferred tools, composites and synergy partners. An edit of a skill that the vessel registers itself is undone at the next start. If the vessel never answers, the form waits until the browser gives up; leaving the Skill Library for another Personnel tab drops it, and closing Personnel does not (the form stays, held until its write ends).
  - Tested in jsdom only. No browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **625** files, **7,687** passed, 1 skipped, for this change alone. If the measured base differs from 624 files and 7,679 passed, add 1 file and 8 passed to it.

**No browser row.** The badge is a comparison of two strings. That a pending button keeps the focus and refuses click, Enter and Space is the shared `Button`'s own contract, with its own tests (`Button.test.tsx:116-153`). Chromium was measured to take the focus from a natively disabled button (BF-1064, Chromium 148.0.7778.96), and S-1 asserts that Submit is not one. Nothing here depends on layout, a remount or the real network.

**The Captain,** optional, after rebuilding `ui/dist`: open Personnel, Skill Library, and choose Professional Core. Each skill there says BUILT-IN, except one that was saved with the page before this change and since the vessel last started: it says so after the next start.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-1202 slice 1b made the shared pending button. BF-1064 and BF-1157 measured why the native `disabled` is not used. BF-1128 and BF-1132 keep a row's write outside the panel, because the row can be shown again; a form that closes has no such row.

**External.** One search. [Go Make Things](https://gomakethings.com/dont-disable-buttons/) says that a focused button loses the focus when it becomes `disabled` while a form submits, and guards the handler with a flag on the form instead. [CSS-Tricks](https://css-tricks.com/?p=339960) says the same of `disabled`, and recommends `aria-disabled`, which keeps the focus while the handler refuses the press. [Adrian Roselli](https://adrianroselli.com/dont-disable-form-controls) argues against disabling form fields. Adopted: the pending marks, and fields that stay usable. Considered, deferred: a visible "Saving" text, as [Wix's guidance](https://dev.wix.com/docs/wix-design-system/guidelines/interaction-behavior/disabled-states) suggests; Retire has none either, so it would be a change for all the page's writes. The search found nothing on an answer that comes after its form was closed.

**Blind spots that the rows do not name**

- New Skill and Edit replace the form as well as Cancel closes it. Holding only Submit and Cancel would leave the defect.
- With the badge repaired and the origin not sent, a saved built-in skill would lose its badge although Retire still refuses it.
- The vessel's start undoes an edit of its own skills (section 9).

## 15. Verified Against Codebase (2026-12-30, tree `448ae9339`)

| Claim | Line |
|---|---|
| the form's state, its three openers and closers, the write and what follows it | SL:114-116, 119-142, 144-186 |
| the badge; the rows' pending Retire; the form's buttons | SL:238, 264-266; 279, 289; 382-397 |
| no `form` element, so Enter in a field sends nothing | SL:311-405 |
| the view leaves the page when another Personnel tab is chosen | `CrewPersonnelConsole.tsx:390-425` |
| `sendWrite` never rejects and has no time limit; the words for each refusal | `bridgeWrites.ts:19-29, 85-95`; `crewScopeFetch.ts:20-25` |
| a list read ends after its time limit and clears its timer | `resourceState.ts:102-105, 114-117` |
| what the list sends; what a PUT builds, refuses and stores | RT:382-393; 396-419, 463-477 |
| nine Professional Core skills, none with an origin of its own | SF:883-976 |
| a Retire of one is refused by its id | SF:1359-1362 |
| the registered definitions are written at each start | `startup/communication.py:752-755` |
| tests are type-checked with `strict` | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no writer of a skill definition uses `builtin` | lines of `src/probos/**/*.py` that hold `origin` with `built_in`, `builtin` or `designed`, or the quoted word `builtin` | one `origin="builtin"`, `codebase_skill.py:80`, on the mesh `Skill` (its import at `:7`, `types.py:1059`); the others are defaults, `designed`, tools and shell words |
| definitions are built in four places | `SkillDefinition(` over `src/probos`, without SF | `skill_manifest.py:94`, RT:410, `violin/skill.py:34`; and SF itself |
| nothing decides by a definition's origin | `.origin` over `src/probos` | of a definition: RT:40 and RT:392 send it, SF:1298 stores it. The other hits belong to other classes |
| one comparison in the page | `\.origin\b` over `ui/src` | section 5 |
| only TC and TB use the form | `skill-(form,new,edit-,filter)` as alternatives over `ui/src` and `ui/e2e` | SL, TC and TB: 3 files |
| one production mount | `<SkillLibrary` over `ui/src` | `CrewPersonnelConsole.tsx:397`; else TC and TB |
| the new row is not filed | `register_skill`, `builtin_skill_definitions`, `INSERT OR REPLACE` over #2034's body and comments; `register_builtins` over #2034 and over the repository's issues | #2034: F337 only. Issues: #1623 and #1625, both closed, about templates |
| the new names are free | `BF-1182`, `bf1182` over this tree; `git log --all --grep=BF-1182` | 0; 0 |
| the anchors of the two trackers occur once | the Era V heading in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f195` on the branch `fix/bf-1182-the-skill-library-shows-the-built-in-badge-holds-its-form-while-a-create-or-save-runs-and-keeps-a-skills-origin-20261231`, cut from `448ae9339` (the head of the HXI batch 6, merged as #2351 on 2026-12-31 at 01:52:30Z by the merge commit `8f7ffc92226b`; its `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`), and merged, with the other items of batch 7 (BF-1181, BF-1182 and BF-1183), into the batch branch `fix/bf-1181-bf-1182-bf-1183-the-hxi-batch-7-20261231`, cut from `origin/main` `47bbe55d43ec197d9cb499667dc6104c9a7ec9a3` (the merge of the main lane's pull request #2352, merged 2026-12-31 03:11:04Z; its `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`) by three merge commits (`92378f372` for BF-1181, `84bcd3928` for BF-1182 and `498d43338` for BF-1183; the batch's `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, which differs from `0b45f77209c7` only by the 10 `ui/` paths of the three items). One change for #2034 (F338, F339 and the page's half of F337): **BF-1182**: the Skill Library shows the built-in badge, holds its form while a Create or Save runs, and keeps a skill's origin. UI and documents only; no new AD number. The number BF-1182 was claimed on #2173 (`8239401366`, with BF-1181 and BF-1183) and the main lane took BF-1184 and higher (`8239971218`); the orchestrator enumerated the BF numbers on 2026-12-31 at 00:31Z (`enum_bf_numbers.py --floor 1170`; the record is `bf-enum-b7-claim.txt` in the lane's files): the highest number in use is BF-1180, which the main lane holds with BF-1175 and BF-1179, and BF-1182 stands in this slice's own commits and contract and in the claim note, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1182-the-skill-library-shows-the-built-in-badge-holds-its-form-while-a-create-or-save-runs-and-keeps-a-skills-origin.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised twice by the orchestrator: revision 1 after contract review round 1 (eight findings: one P2, two P3 and five P4, one of them a size finding, all verified and adopted; the Architect wrote the code hunks of the two code findings, the guard on an origin that is not text with its test and mutation row, and the unused property of the test's double) and revision 1b after round 2, a review of the delta (three P4 wording findings, all of the repair's own new wording, all adopted). It was committed before the code, as `7d07add45` (revision 1b). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1182: the badge, the form's write and the origin.** In Personnel's Skill Library (`SkillLibrary.tsx`): (1) the BUILT-IN badge compared a skill's origin with `builtin`, while the vessel's own origin is `built_in` (`skill_framework.py:664`), so the nine Professional Core skills never showed it (F338); it now compares with `built_in` and with no second spelling, because no writer of a skill definition uses one. (2) Submit, Cancel, New Skill and every row's Edit had no pending state, so a second press of Create or Save sent the write again, and after Cancel and an Edit of another skill the late answer of the first write closed the second form or showed its refusal there (F339). A local flag `saving`, set before a Create or Save and cleared after its answer, now makes those four controls pending, with the shared `Button`'s marks (`aria-busy` and `aria-disabled`; the control stays focusable and the click is swallowed; none is natively disabled, which drops the focus in Chromium), so while the view stays open the answer meets the form it was sent from. (3) A Save sent no origin, so the route stored `designed` over a skill's own origin (the page's half of F337): an Edit now keeps the origin that the list gave, if it is text, and the Save sends it; a Create sends none, and so does a Save for an origin that is not text (the route takes whatever it gets: `routers/skills.py:418`, and the registry caches it before the database write). Limits, as the contract states them: leaving the Skill Library by another Personnel tab or a reload drops the form, and closing Personnel does not (the console stays mounted and the form keeps handling its write); the write has no time limit; what he types after the press is kept when the write is not confirmed and lost when it is, as before; a second activation in the same synchronous run, before the page has drawn the pending state, is not held; after the form closes the focus is on the page if it was on a control of the form (as before); a skill that the old page saved after the vessel's last start keeps `designed` and shows no badge until the vessel's next start; the vessel writes its registered definitions again at each start, so an edit of one of them is undone then (a row for the main lane); a Save still empties a skill's preferred tools, composites and synergy partners, because the list does not send them (the route's half of F337, which stays open); and no browser was measured.
- **The files.** Production (1): `ui/src/components/personnel/SkillLibrary.tsx` (+15 and -5). Tests: 1 new file, `ui/src/components/personnel/__tests__/SkillLibrary.form.bf1182.test.tsx` (TA, 200 lines, 8 runs), and two edits of existing files, `PersonnelReadsAndWrites.bf1132.test.tsx` (TB: +4 and -1; W-1's Save body now carries `origin: 'designed'`, which is what that test's fixture holds) and `SkillLibrary.test.tsx` (TC: +1 and -1; a fixture takes the vessel's spelling); no test is retired. Four paths in all, 220 insertions and 7 deletions (the commit `217b88c27`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `7d07add45`; commit 1, the code, `217b88c27` (the four `ui/` paths; its tree is `b2a1e631fb675ac28bf8646d41ca8da1509a2c91`, its `ui` tree `e6ee54f3a0fe1e705948e47351e257606148286a`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1, TB-1 and TC-1 and then SL-1 to SL-10, checked by hash. The orchestrator compared the hashes itself, on the work tree, again after the mutation campaign and on the staged tree: `SkillLibrary.tsx` `D907CE2D21BE19894033A8F2F0DC7AE4E3D18562C3B48DAFACD0650435FF802B`, TA `4AC5A4F15A10AB0075F2C7B1FE56A03EFA852A0DFA33E6CCA21998FDFC04AD91`, TB `8A854366FF4B55F4E82F74B51F62540853E769D5A295FBFCF93F6668A74EE2CF` and TC `05F110E37C2A704A25C96B778BD309825507B104AA3C35711967629665CFF87B`. The block checker read revision 1b CLEAN (10 production blocks, 3 test blocks, 1 tracker block, 1 new file, 13 SEARCH/REPLACE pairs, 12 mutation rows). One error of the orchestrator's brief, which the Builder reported: the plain word `builtin` stays in `SkillLibrary.tsx` as a variable name (`const builtin`); only the quoted literal goes.
- **Not changed,** as the contract's section 8 lists: the texts, the layout and the test ids, the form's fields and their checks, and the badge's look; Retire with its confirmation and its words, the filter, the list's read and its Retry; `crewWrites.ts`, `crewReads.ts`, `bridgeWrites.ts` and `Button.tsx`; the routes, the registry and the vessel; and the files of BF-1181 and BF-1183 and those of batch 6.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step, after the main lane's END note of 02:45Z). Run definitions: **A** = TA (8 runs); **B** = five neighbouring files (`SkillLibrary.test` 5 runs, `PersonnelReadsAndWrites.bf1132` 27, `CrewPersonnelConsole.preselect.ad1312s1a` 11, `PersonnelLifecycle.ad1312s4` 8 and `convertedAreas.guard` 64). **The base** is the tree of `448ae9339` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch7`; the candidate's TA was added to it as an untracked file for the red table and removed afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is 5 or 6 seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-A-cand.txt`, `run-A-red.txt`, `run-B-base.txt` and `run-B-cand.txt` in `bf1182` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (02:52:17Z) | exit 0 (23.6 s, peak 1,490 MB) |
| Green on the candidate (02:52:28Z) | **A 8 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (3.8 s, peak 339 MB) |
| The red table (TA over the base's code, 02:52:50Z) | **A: 8 run, 6 failed and 2 passed**, exit 1 (3.1 s, peak 362 MB), with no hang, each at the assertion the contract names: B-1 `expected [] to deeply equal [ 's-built_in' ]`; both O-1 runs at the sent body, which has no origin; both S-1 runs `expected [...] to have a length of 1 but got 2`; F-1 at the form's name (`Skill b`, where `Typed name` is expected); O-2 and O-3 pass, as the controls of rows 11 and 12 |
| B on the base (02:53:16Z) | **115 passed** (5 files; 19.1 s, peak 463 MB), 0 `stderr` headers, 0 `not wrapped in act` lines |
| B on the candidate (02:53:54Z) | **115 passed** (5 files; 19.2 s, peak 455 MB), each file's passed, failed and skipped counts equal to the base's, 0 headers, 0 act lines |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 over a baseline of 13 runs (TA 8 and `SkillLibrary.test` 5; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change in `SkillLibrary.tsx` that the cases its cell names are to kill. The runner reads the killer cells in the form `ID` or `ID [label]`, so it read a copy of the contract in which the cells of rows 1, 2 and 12 were written that way (`O-1 [built_in]`, `O-1 [role]` and `O-3`, where the committed contract has `O-1 (built_in)`, `O-1 (role)` and `O-3, at the body: it holds the object`); nothing else differs. **It ran once, as 13 runs (the baseline and 12 rows): the baseline passed 13 of 13, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 350 to 393 MB, 4.5 to 5.5 s each; 02:55:09Z to 02:57:58Z).** The record is `campaign-bf1182.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `448ae9339`, and the sha256 of `SkillLibrary.tsx` is the one above). Rows 1, 3 and 5 to 10 put a part of the base back; row 11 (`origin: form.origin ?? 'designed'`, the page choosing an origin for a new skill) is killed by O-2 and also fails O-3, which the contract does not claim; row 12 (the unguarded replay of an origin that is not text) is killed by O-3 alone.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 8 runs and TC 5 runs | none (baseline) | none | 13 passed (13) | none |
| 1 | `ui/src/components/personnel/SkillLibrary.tsx` | B-1, O-1 [built_in] | 2 failed, 11 passed (13) | **B-1**, **O-1 [built_in]** |
| 2 | `ui/src/components/personnel/SkillLibrary.tsx` | B-1, O-1 [role] | 2 failed, 11 passed (13) | **B-1**, **O-1 [role]** |
| 3 | `ui/src/components/personnel/SkillLibrary.tsx` | S-1, F-1 | 3 failed, 10 passed (13) | **S-1** (both runs), **F-1** |
| 4 | `ui/src/components/personnel/SkillLibrary.tsx` | S-1, F-1 | 3 failed, 10 passed (13) | **S-1** (both runs), **F-1** |
| 5 | `ui/src/components/personnel/SkillLibrary.tsx` | S-1 | 2 failed, 11 passed (13) | **S-1** (both runs) |
| 6 | `ui/src/components/personnel/SkillLibrary.tsx` | S-1, F-1 | 3 failed, 10 passed (13) | **S-1** (both runs), **F-1** |
| 7 | `ui/src/components/personnel/SkillLibrary.tsx` | S-1 | 2 failed, 11 passed (13) | **S-1** (both runs) |
| 8 | `ui/src/components/personnel/SkillLibrary.tsx` | S-1, F-1 | 3 failed, 10 passed (13) | **S-1** (both runs), **F-1** |
| 9 | `ui/src/components/personnel/SkillLibrary.tsx` | O-1 | 2 failed, 11 passed (13) | **O-1** (both runs) |
| 10 | `ui/src/components/personnel/SkillLibrary.tsx` | O-1 | 2 failed, 11 passed (13) | **O-1** (both runs) |
| 11 | `ui/src/components/personnel/SkillLibrary.tsx` | O-2 | 2 failed, 11 passed (13) | **O-2**, O-3 |
| 12 | `ui/src/components/personnel/SkillLibrary.tsx` | O-3 | 1 failed, 12 passed (13) | **O-3** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1181-bf-1182-bf-1183-the-hxi-batch-7-20261231` at `498d4333846242e1acd6e31ed6f91db82e87ba20` (its `ui` subtree `e7d4c0628dd3e39023d793d59c0674a09efe54e6`; against `origin/main` `47bbe55d4`, whose `ui` subtree is `0b45f77209c796feab644a191742c146a2b0678a`, ten `ui/` paths differ). `npx tsc -b` there: exit 0 (22.7 s, peak 1,472 MB; the ledger `tsc-guarded.csv`, 03:25:59Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, after the start note on the coordination issue (`8242964985`) and each after a read of that issue (shards at 03:26:12Z, 03:34:20Z and 03:42:27Z; the commit charges read at their starts: 56.1%, 59.5% and 57.6%): **627 files, 7,697 passed and 1 skipped** (shard 1: 209 files and 2,413 passed, 480.0 s, peak 1,383 MB; shard 2: 209 files and 2,779 passed, 478.0 s, peak 575 MB; shard 3: 209 files and 2,505 passed and 1 skipped, 456.4 s, peak 1,445 MB). The base is that `ui` subtree `0b45f77209c7`, on which the whole-suite run of the previous batch measured **624 files, 7,679 passed and 1 skipped**; this batch adds 3 files and 18 runs (BF-1181 4 runs in its new file, BF-1182 8 and BF-1183 6; the fixtures that BF-1182 changes in two existing files add no run), and 624 + 3 and 7,679 + 18 are the measured 627 and 7,697. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row. The badge is a comparison of two strings; that a pending button keeps the focus and refuses click, Enter and Space is the shared `Button`'s own contract with its own tests (`Button.test.tsx`); Chromium was measured to take the focus from a natively disabled button (BF-1064), and S-1 asserts that Submit is not one; nothing here depends on layout, a remount or the real network. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (eight findings: one P2, two P3 and five P4, one a size finding; `Size findings` 1; all verified by the orchestrator against the tree and the cited web pages and adopted as revision 1: the P2, an injected-only regression, was that an origin that is not text would have been replayed to the vessel, which cannot bind an object), round 2 (a delta review by the same reviewer) NOT READY (three P4 wording findings, `Size findings` 0, every code and test property held by reading; all repaired as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, which ran read-only checks of its own, including a probe of the route builder and SQLite's binder, and started no Node or test process. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, run on the staged diff; no test, build or browser was started by it): **READY, no finding, `Size findings` 0.** It checked the four files against the contract's eight properties by reading and by enumerations of its own (the writers of a skill definition's origin by constructor: four source files, with the nine Professional Core definitions on the default, 74 definitions that choose `role`, `acquired` from the manifest loader and the violin skill, and the route's body origin or `designed`; the three `setMode` transitions and the four pending control sites; the one added field of the payload; each of the 12 mutation anchors, which occurs once), traced the form through `sendWrite` and the route to the registry, and inspected the retained base and campaign records (the baseline of 13 passed and all 12 rows with completed failures). It did not repeat the passing results above (those are the orchestrator's), did not invoke the compiler, and did not review the pull request's text or these documents. The report is retained verbatim as `review-code1-report.md` in `bf1182` of the lane's files.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the entries of the contract's section 9: an edit of a skill that the vessel registers itself is undone at the vessel's next start (P2, for the main lane: `startup/communication.py:755` calls `register_builtins` at each start, which writes every registered definition with `INSERT OR REPLACE`: `skill_framework.py:1286-1307`); an addition to F341 (the focus after the form closes with the focus still on one of its controls); an amendment to F337 (the page's half is repaired; a Save still empties the preferred tools, composites and synergy partners, which is the route's half); and one more row, which sections 1 and 2 of the contract describe and its section 9 does not list: the vessel keeps an origin that is not text which an API caller sends (the route takes whatever it gets, and the registry caches it before the write: a P3 for the main lane, pre-existing and injected-only). Rows F338 and F339 are repaired by this change. #2034 stays open.
