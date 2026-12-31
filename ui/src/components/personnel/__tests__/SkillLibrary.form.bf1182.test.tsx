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
