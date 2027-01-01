/** BF-1181 (#2034 F332): what the Captain enters for one crew member in Personnel stays with that one. The console, the Service
 * Record and its panels are real and `fetch` is doubled: each answer is a new object with the fields the page reads
 * (src/probos/routers/crew.py), and a request that is not listed fails the case. A write is held for the page's lifetime, by its
 * crew member, so each case has its own crew. BF-1199 (the last describe): Acquire sends only a skill that its list shows.
 * BF-1204 (its last three cases): the list offers nothing until the skill records are read. */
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
