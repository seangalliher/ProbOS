/** BF-1128 (#2034 F171, F174, F299): Personnel's Standing Orders and Skill records say when a read failed and when the vessel
 * did not confirm a write. The real components with fetch stubbed; the answers have the shapes of src/probos/routers/crew.py.
 * A write is held for the page's lifetime, by its row, so each case and each loop step uses its own ids. */
import { useLayoutEffect } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import ServiceRecord from '../ServiceRecord';
import SkillManagement from '../SkillManagement';
import StandingOrders from '../StandingOrders';

type Answer = () => Response | Promise<Response>;
interface Call { at: string; token: string | null; contentType: string | null; body: unknown }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** The vessel: `METHOD url` takes the next answer of its list (the last one repeats). An unscripted request answers 404. */
function vessel(script: Record<string, Answer[]>): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  const answers: Record<string, Answer[]> = { 'GET /api/skills/registry': [() => json({ skills: [] })], ...script };
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const at = `${init?.method ?? 'GET'} ${String(input)}`;
    const headers = new Headers(init?.headers);
    calls.push({
      at, token: headers.get('Authorization'), contentType: headers.get('Content-Type'),
      body: init?.body ? JSON.parse(String(init.body)) : null,
    });
    const list = answers[at];
    if (list === undefined) return json({ detail: 'not stubbed' }, 404);
    const n = served.get(at) ?? 0;
    served.set(at, n + 1);
    return list[Math.min(n, list.length - 1)]();
  }));
  return calls;
}

const sent = (calls: Call[], at: string): Call[] => calls.filter((call) => call.at === at);

/** An answer the case gives by hand. */
function hold(response: Response): { answer: Answer; release: () => Promise<void> } {
  let give: (value: Response) => void = () => {};
  const promise = new Promise<Response>((done) => { give = done; });
  return { answer: () => promise, release: () => act(async () => { give(response); }) };
}

/** Time for an answer to land, before an assertion that it changed nothing. */
const settle = (): Promise<void> => act(async () => { await new Promise((done) => { setTimeout(done, 50); }); });

/** Runs `look` when a new crew member is first committed, before the effects. */
function Frame({ look, children }: { look: () => void; children: React.ReactNode }): React.JSX.Element {
  useLayoutEffect(look);
  return <>{children}</>;
}

const directive = (id: string, over: object = {}): object => ({
  id, directive_type: 'learned_lesson', content: `Order ${id}`, status: 'active', priority: 3, issued_by: 'captain',
  target_department: null, ...over,
});
const PENDING = { status: 'pending_approval' };
const skill = (id: string, over: object = {}): object => ({
  skill_id: id, name: `Skill ${id}`, category: 'acquired', proficiency: 3, proficiency_label: 'apply', suspended: false, ...over,
});
const tier = (text: string): object => ({ tier: 'ship', source_file: 'ship.md', present: true, text });
const directives = (...rows: object[]): Response => json({ directives: rows });

type Panel = 'orders' | 'skills';
interface Write {
  control: string; panel: Panel; before: object; presses: string[]; method: string; path: (id: string) => string; body: object | null;
  ok: object; what: string; done: string; after: object | null; shows: string;
}
const skillPath = (id: string): string => `/api/crew/c1/skills/${id}`;

const WRITES: Write[] = [
  {
    control: 'Approve', panel: 'orders', before: PENDING, presses: ['so-approve'], method: 'POST',
    path: (id) => `/api/crew/directives/${id}/approve`, body: null, ok: { approved: true }, what: 'directive', done: 'approved',
    after: {}, shows: 'ACTIVE',
  },
  {
    control: 'Revoke', panel: 'orders', before: {}, presses: ['so-revoke', 'so-revoke-confirm'], method: 'DELETE',
    path: (id) => `/api/crew/directives/${id}`, body: null, ok: { revoked: true }, what: 'directive', done: 'revoked',
    after: null, shows: 'No active directives.',
  },
  {
    control: 'Level up', panel: 'skills', before: {}, presses: ['skill-up'], method: 'PATCH', path: skillPath,
    body: { proficiency: 4 }, ok: { proficiency: 4 }, what: 'skill', done: 'set to ENABLE', after: { proficiency: 4 }, shows: 'ENABLE',
  },
  {
    control: 'Level down', panel: 'skills', before: {}, presses: ['skill-down', 'skill-down-confirm'], method: 'PATCH', path: skillPath,
    body: { proficiency: 2 }, ok: { proficiency: 2 }, what: 'skill', done: 'set to ASSIST', after: { proficiency: 2 }, shows: 'ASSIST',
  },
  {
    control: 'Suspend', panel: 'skills', before: {}, presses: ['skill-suspend', 'skill-suspend-confirm'], method: 'DELETE', path: skillPath,
    body: null, ok: { suspended: true }, what: 'skill', done: 'suspended', after: { suspended: true }, shows: '(suspended)',
  },
  {
    control: 'Reinstate', panel: 'skills', before: { suspended: true }, presses: ['skill-reinstate'], method: 'PATCH', path: skillPath,
    body: { suspended: false }, ok: { suspended: false }, what: 'skill', done: 'reinstated', after: {}, shows: 'Suspend',
  },
];

const listAt = (write: Write): string => `GET /api/crew/c1/${write.panel === 'orders' ? 'directives' : 'skills'}`;
const listOf = (write: Write, ...rows: object[]): Response => json(write.panel === 'orders' ? { directives: rows } : { skills: rows });
const rowOf = (write: Write, id: string, over: object): object => (write.panel === 'orders' ? directive(id, over) : skill(id, over));
const mount = (write: Write): void => {
  render(write.panel === 'orders' ? <StandingOrders agentId="c1" tiers={[]} /> : <SkillManagement agentId="c1" />);
};
const noteId = (write: Write, id: string): string => `${write.panel === 'orders' ? 'so' : 'skill'}-note-${id}`;
const idOf = (write: Write, step: string): string => `${step}-${write.control.toLowerCase().replace(' ', '-')}`;
async function press(write: Write, id: string): Promise<void> {
  for (const button of write.presses) fireEvent.click(await screen.findByTestId(`${button}-${id}`));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
});

describe('Personnel writes show the answer (BF-1128)', () => {
  it.each(WRITES)('W-1 $control: a refusal, an error, no answer, a refused token and an answer that does not say so each show their words under the row', async (write) => {
    const may = `The ${write.what} may still have been ${write.done}.`;
    const steps: Array<[string, Answer, string, number]> = [
      ['refused', () => json({ detail: 'No such record' }, 404), `The vessel did not confirm ${write.control} (404: No such record).`, 1],
      ['error', () => new Response('Internal Server Error', { status: 500 }), `The vessel did not confirm ${write.control} (500). ${may}`, 1],
      ['none', () => { throw new TypeError('Failed to fetch'); }, `${write.control} got no answer from the vessel. ${may}`, 1],
      ['token', () => json({ detail: 'invalid_token' }, 401), "The token in this page's address was refused. Nothing was sent.", 1],
      ['silent', () => json({}), `The vessel's answer does not say that the ${write.what} was ${write.done}.`, 2],
    ];
    for (const [step, answer, words, reads] of steps) {
      const id = idOf(write, step);
      const at = `${write.method} ${write.path(id)}`;
      const calls = vessel({ [listAt(write)]: [() => listOf(write, rowOf(write, id, write.before))], [at]: [answer] });
      mount(write);
      await press(write, id);
      expect(sent(calls, at), step).toHaveLength(1);

      expect((await screen.findByTestId(noteId(write, id))).textContent, step).toBe(words);
      // The confirmation is closed and the row offers its first step again.
      expect(await screen.findByTestId(`${write.presses[0]}-${id}`), step).toBeInTheDocument();
      // Only an OK answer reads the list again.
      await settle();
      expect(sent(calls, listAt(write)), step).toHaveLength(reads);
      cleanup();
    }
  });

  it.each(WRITES)('W-2 $control: while it runs every control of the row is pending and a press sends nothing; then the list is read again and no words show', async (write) => {
    const id = idOf(write, 'held');
    const at = `${write.method} ${write.path(id)}`;
    const held = hold(json(write.ok));
    const after = write.after === null ? [] : [rowOf(write, id, write.after)];
    const calls = vessel({
      [listAt(write)]: [() => listOf(write, rowOf(write, id, write.before)), () => listOf(write, ...after)],
      [at]: [held.answer],
    });
    window.history.replaceState(null, '', '/?token=crew-token');
    mount(write);
    try {
      await press(write, id);
      expect(sent(calls, at)).toHaveLength(1);
      const row = screen.getByTestId(`${write.panel === 'orders' ? 'so-directive' : 'skill-row'}-${id}`);
      const controls = within(row).getAllByRole('button');
      expect(controls.map((control) => control.getAttribute('aria-busy'))).toEqual(controls.map(() => 'true'));
      for (const control of controls) fireEvent.click(control);
      expect(sent(calls, at)).toEqual([{
        at, token: 'Bearer crew-token', contentType: write.body === null ? null : 'application/json', body: write.body,
      }]);
    } finally {
      await held.release();
    }
    expect(await screen.findByText(write.shows)).toBeInTheDocument();
    expect(screen.queryByTestId(noteId(write, id))).toBeNull();
    expect(sent(calls, listAt(write))).toHaveLength(2);
  });

  it('W-3 a skill two crew members hold: an armed confirmation and a late refusal stay with the crew member they are for', async () => {
    const held = hold(json({ detail: 'Skill service not available' }, 503));
    const at = 'DELETE /api/crew/w3-a/skills/shared';
    const calls = vessel({
      'GET /api/crew/w3-a/skills': [() => json({ skills: [skill('shared')] })],
      'GET /api/crew/w3-b/skills': [() => json({ skills: [skill('shared')] })],
      [at]: [held.answer],
    });
    const view = render(<SkillManagement agentId="w3-a" />);
    fireEvent.click(await screen.findByTestId('skill-suspend-shared'));
    expect(screen.getByTestId('skill-suspend-confirm-shared')).toBeInTheDocument();

    view.rerender(<SkillManagement agentId="w3-b" />);
    expect(await screen.findByTestId('skill-suspend-shared')).toBeInTheDocument();
    view.rerender(<SkillManagement agentId="w3-a" />);
    try {
      fireEvent.click(await screen.findByTestId('skill-suspend-confirm-shared'));
      expect(sent(calls, at)).toHaveLength(1);
      view.rerender(<SkillManagement agentId="w3-b" />);
      expect(await screen.findByTestId('skill-suspend-shared')).not.toHaveAttribute('aria-busy');
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.queryByTestId('skill-note-shared')).toBeNull();

    view.rerender(<SkillManagement agentId="w3-a" />);
    expect((await screen.findByTestId('skill-note-shared')).textContent)
      .toBe('The vessel did not confirm Suspend (503: Skill service not available).');
  });

  it('W-4 an Approve that runs while the panel is gone is still pending when it comes back, and its answer reads the list once', async () => {
    const held = hold(json({ approved: true }));
    const list = 'GET /api/crew/w4-a/directives';
    const calls = vessel({
      [list]: [() => directives(directive('w4', PENDING)), () => directives(directive('w4', PENDING)), () => directives(directive('w4'))],
      'POST /api/crew/directives/w4/approve': [held.answer],
    });
    const first = render(<StandingOrders agentId="w4-a" tiers={[]} />);
    try {
      fireEvent.click(await screen.findByTestId('so-approve-w4'));
      expect(sent(calls, 'POST /api/crew/directives/w4/approve')).toHaveLength(1);
      first.unmount();
      render(<StandingOrders agentId="w4-a" tiers={[]} />);
      expect(await screen.findByTestId('so-approve-w4')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect(await screen.findByText('ACTIVE')).toBeInTheDocument();
    await settle();
    expect(sent(calls, list)).toHaveLength(3);
  });

  it('W-5 Issue Order: one order for a press, what is typed meanwhile stays, and the box empties only when the answer says that the order was issued', async () => {
    const held = hold(json(directive('w5')));
    const at = 'POST /api/crew/w5-a/directives';
    const calls = vessel({
      'GET /api/crew/w5-a/directives': [() => directives()],
      'GET /api/crew/w5-b/directives': [() => directives()],
      [at]: [held.answer, () => { throw new TypeError('Failed to fetch'); }, () => json({}), () => json(directive('w5'))],
    });
    const view = render(<StandingOrders agentId="w5-a" tiers={[]} />);
    const box = screen.getByTestId('so-issue-content');
    const submit = screen.getByTestId('so-issue-submit');
    const type = (value: string): void => { fireEvent.change(box, { target: { value } }); };
    type('Hold station.');
    try {
      fireEvent.click(submit);
      expect(sent(calls, at).map((call) => call.body)).toEqual([{ content: 'Hold station.', priority: 5 }]);
      expect(submit).toHaveAttribute('aria-busy', 'true');
      fireEvent.click(submit);
      expect(sent(calls, at)).toHaveLength(1);
      // Emptied while it runs, the button is still not natively disabled, so focus stays on it.
      type('');
      expect(submit).toBeEnabled();
      type('Hold station until relieved.');
    } finally {
      await held.release();
    }
    await settle();
    expect(box).toHaveValue('Hold station until relieved.');
    expect(screen.queryByTestId('so-issue-error')).toBeNull();

    fireEvent.click(submit);
    const none = 'Issue Order got no answer from the vessel. The order may still have been issued.';
    expect((await screen.findByTestId('so-issue-error')).textContent).toBe(none);
    expect(box).toHaveValue('Hold station until relieved.');
    view.rerender(<StandingOrders agentId="w5-b" tiers={[]} />);
    expect(screen.queryByTestId('so-issue-error')).toBeNull();
    view.rerender(<StandingOrders agentId="w5-a" tiers={[]} />);
    expect(screen.getByTestId('so-issue-error').textContent).toBe(none);

    fireEvent.click(submit);
    await waitFor(() => expect(screen.getByTestId('so-issue-error').textContent)
      .toBe("The vessel's answer does not say that the order was issued."));
    expect(box).toHaveValue('Hold station until relieved.');

    fireEvent.click(submit);
    await waitFor(() => expect(box).toHaveValue(''));
    expect(screen.queryByTestId('so-issue-error')).toBeNull();
  });

  it('W-6 Acquire: a late refusal shows only under its own crew member, and the pick empties only when the answer says that the skill was acquired', async () => {
    const held = hold(json({ detail: "Prerequisite 'basic' not met" }, 400));
    const at = 'POST /api/crew/w6-a/skills';
    const calls = vessel({
      'GET /api/skills/registry': [() => json({ skills: [{ skill_id: 'advanced', name: 'Advanced Skill' }] })],
      'GET /api/crew/w6-a/skills': [() => json({ skills: [] })],
      'GET /api/crew/w6-b/skills': [() => json({ skills: [] })],
      [at]: [held.answer, () => json({}), () => json({ skill_id: 'advanced' })],
    });
    const pick = (): HTMLElement => screen.getByTestId('skill-acquire-pick');
    const submit = (): HTMLElement => screen.getByTestId('skill-acquire-submit');
    const choose = async (): Promise<void> => {
      await screen.findByRole('option', { name: 'Advanced Skill' });
      fireEvent.change(pick(), { target: { value: 'advanced' } });
    };
    const view = render(<SkillManagement agentId="w6-a" />);
    await choose();
    try {
      fireEvent.click(submit());
      expect(sent(calls, at)).toHaveLength(1);
      // Emptied while it runs, the button is still not natively disabled, so focus stays on it.
      fireEvent.change(pick(), { target: { value: '' } });
      expect(submit()).toBeEnabled();
      expect(submit()).toHaveAttribute('aria-busy', 'true');
      view.rerender(<SkillManagement agentId="w6-b" />);
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.queryByTestId('skill-acquire-error')).toBeNull();
    view.rerender(<SkillManagement agentId="w6-a" />);
    expect(screen.getByTestId('skill-acquire-error').textContent)
      .toBe("The vessel did not confirm Acquire (400: Prerequisite 'basic' not met).");

    await choose();
    fireEvent.click(submit());
    await waitFor(() => expect(screen.getByTestId('skill-acquire-error').textContent)
      .toBe("The vessel's answer does not say that the skill was acquired."));
    expect(pick()).toHaveValue('advanced');

    fireEvent.click(submit());
    await waitFor(() => expect(pick()).toHaveValue(''));
    expect(screen.queryByTestId('skill-acquire-error')).toBeNull();
  });

  it.each(WRITES.filter((write) => write.presses.length === 2))('W-7 $control: the answer for one row leaves the confirmation of another open', async (write) => {
    const [first, second] = [idOf(write, 'first'), idOf(write, 'second')];
    const held = hold(json({ detail: 'Not now' }, 503));
    vessel({
      [listAt(write)]: [() => listOf(write, rowOf(write, first, write.before), rowOf(write, second, write.before))],
      [`${write.method} ${write.path(first)}`]: [held.answer],
    });
    mount(write);
    try {
      await press(write, first);
      fireEvent.click(screen.getByTestId(`${write.presses[0]}-${second}`));
      expect(screen.getByTestId(`${write.presses[1]}-${second}`)).toBeInTheDocument();
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.getByTestId(`${write.presses[1]}-${second}`)).toBeInTheDocument();
    expect(screen.getByTestId(noteId(write, first)).textContent).toBe(`The vessel did not confirm ${write.control} (503: Not now).`);
    expect(screen.queryByTestId(noteId(write, second))).toBeNull();
  });

  it('W-8 a broadcast directive two crew members list: an armed Revoke stays with the crew member it was armed for, and the running write and its words show under both', async () => {
    const held = hold(json({ detail: 'Directive store unavailable' }, 503));
    const at = 'DELETE /api/crew/directives/w8';
    const calls = vessel({
      'GET /api/crew/w8-a/directives': [() => directives(directive('w8'))],
      'GET /api/crew/w8-b/directives': [() => directives(directive('w8'))],
      [at]: [held.answer],
    });
    const words = 'The vessel did not confirm Revoke (503: Directive store unavailable).';
    const view = render(<StandingOrders agentId="w8-a" tiers={[]} />);
    fireEvent.click(await screen.findByTestId('so-revoke-w8'));
    expect(screen.getByTestId('so-revoke-confirm-w8')).toBeInTheDocument();

    view.rerender(<StandingOrders agentId="w8-b" tiers={[]} />);
    expect(await screen.findByTestId('so-revoke-w8')).toBeInTheDocument();
    view.rerender(<StandingOrders agentId="w8-a" tiers={[]} />);
    try {
      fireEvent.click(await screen.findByTestId('so-revoke-confirm-w8'));
      expect(sent(calls, at)).toHaveLength(1);
      view.rerender(<StandingOrders agentId="w8-b" tiers={[]} />);
      expect(await screen.findByTestId('so-revoke-w8')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('so-note-w8')).textContent).toBe(words);

    view.rerender(<StandingOrders agentId="w8-a" tiers={[]} />);
    expect(await screen.findByTestId('so-revoke-w8')).toBeInTheDocument();
    expect(screen.getByTestId('so-note-w8').textContent).toBe(words);
  });
});

describe('Personnel reads show their failure (BF-1128)', () => {
  it('R-1 a failed standing-orders read says Unavailable, not "No standing orders."; Retry reads again, keeps focus in the section, and the tiers show', async () => {
    const at = 'GET /api/crew/r1/standing-orders';
    const held = hold(json({ tiers: [tier('Maintain readiness.')] }));
    const calls = vessel({ [at]: [() => json({ detail: 'down' }, 503), held.answer] });
    render(<ServiceRecord agentId="r1" summary={null} />);
    expect(await screen.findByText('Standing orders: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByText('No standing orders.')).toBeNull();
    const section = screen.getByTestId('sr-section-orders');
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Retry Standing orders' }));
      expect(section).toHaveFocus();
      expect(await screen.findByText('Standing orders: Loading.')).toBeInTheDocument();
      expect(section).toHaveAttribute('tabindex', '-1');
      expect(screen.queryByText('No standing orders.')).toBeNull();
      expect(sent(calls, at)).toHaveLength(2);
    } finally {
      await held.release();
    }
    expect(await screen.findByText('Maintain readiness.')).toBeInTheDocument();
    expect(section).toHaveFocus();
    expect(section).toHaveAttribute('tabindex', '-1');
  });

  it('R-2 a standing-orders body without tiers, or with a tier that cannot be shown, is a failed read; an empty list says "No standing orders."', async () => {
    const at = 'GET /api/crew/r2/standing-orders';
    for (const body of [{}, { tiers: [null] }, { tiers: [{ tier: 'ship', present: true, text: {} }] }]) {
      vessel({ [at]: [() => json(body)] });
      render(<ServiceRecord agentId="r2" summary={null} />);
      expect(await screen.findByText('Standing orders: Request failed. Retry the request.'), JSON.stringify(body)).toBeInTheDocument();
      expect(screen.queryByText('No standing orders.')).toBeNull();
      cleanup();
    }
    vessel({ [at]: [() => json({ tiers: [] })] });
    render(<ServiceRecord agentId="r2" summary={null} />);
    expect(await screen.findByText('No standing orders.')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Standing orders status' })).toBeNull();
  });

  it('R-3 a failed directives read says Unavailable, not "No active directives."; Retry reads again, keeps focus in the section, and the rows show', async () => {
    const at = 'GET /api/crew/r3/directives';
    const held = hold(directives(directive('r3-row')));
    const calls = vessel({ [at]: [() => json({ detail: 'down' }, 503), held.answer] });
    render(<StandingOrders agentId="r3" tiers={[]} />);
    expect(await screen.findByText('Directives: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByText('No active directives.')).toBeNull();
    const section = screen.getByTestId('so-directives');
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Retry Directives' }));
      expect(section).toHaveFocus();
      expect(await screen.findByText('Directives: Loading.')).toBeInTheDocument();
      expect(section).toHaveAttribute('tabindex', '-1');
      expect(screen.queryByText('No active directives.')).toBeNull();
      expect(sent(calls, at)).toHaveLength(2);
    } finally {
      await held.release();
    }
    expect(await screen.findByTestId('so-directive-r3-row')).toBeInTheDocument();
    expect(section).toHaveFocus();
    expect(section).toHaveAttribute('tabindex', '-1');
  });

  it("R-4 another crew member: the previous one's directives are gone from the first frame, and a late answer for the previous one changes nothing", async () => {
    const heldB = hold(directives(directive('r4-b')));
    const heldA = hold(directives(directive('r4-a')));
    vessel({
      'GET /api/crew/r4-ka/directives': [() => directives(directive('r4-a')), heldA.answer],
      'GET /api/crew/r4-kb/directives': [heldB.answer, () => directives(directive('r4-b'))],
    });
    const frames: boolean[] = [];
    const look = (): void => { frames.push(screen.queryByTestId('so-directive-r4-a') !== null); };
    const page = (crew: string): React.JSX.Element => <Frame look={look}><StandingOrders agentId={crew} tiers={[]} /></Frame>;
    const view = render(page('r4-ka'));
    await screen.findByTestId('so-directive-r4-a');
    frames.length = 0;
    try {
      view.rerender(page('r4-kb'));
      expect(frames).toEqual([false]);
      expect(screen.getByText('Directives: Loading.')).toBeInTheDocument();
      expect(screen.queryByText('No active directives.')).toBeNull();
      await heldB.release();
      expect(await screen.findByTestId('so-directive-r4-b')).toBeInTheDocument();
      view.rerender(page('r4-ka'));
      view.rerender(page('r4-kb'));
      expect(await screen.findByTestId('so-directive-r4-b')).toBeInTheDocument();
    } finally {
      await heldB.release();
      await heldA.release();
    }
    await settle();
    expect(screen.getByTestId('so-directive-r4-b')).toBeInTheDocument();
    expect(screen.queryByTestId('so-directive-r4-a')).toBeNull();
  });

  it('R-5 a directives body without a list, or with a member that cannot be shown, is a failed read; a missing priority shows as P5', async () => {
    const at = 'GET /api/crew/r5/directives';
    for (const body of [{}, { directives: [null] }, { directives: [directive('r5-bad', { content: {} })] }]) {
      vessel({ [at]: [() => json(body)] });
      render(<StandingOrders agentId="r5" tiers={[]} />);
      expect(await screen.findByText('Directives: Request failed. Retry the request.'), JSON.stringify(body)).toBeInTheDocument();
      expect(screen.queryByText('No active directives.')).toBeNull();
      cleanup();
    }
    vessel({ [at]: [() => directives(directive('r5-row', { priority: null, content: 7 }))] });
    render(<StandingOrders agentId="r5" tiers={[]} />);
    expect((await screen.findByTestId('so-directive-r5-row')).textContent).toContain('P5');
  });

  it('R-6 a confirmed Approve whose new read fails says that the read failed, and shows neither the old row nor "No active directives."', async () => {
    const calls = vessel({
      'GET /api/crew/r6/directives': [() => directives(directive('r6-row', PENDING)), () => json({ detail: 'down' }, 503)],
      'POST /api/crew/directives/r6-row/approve': [() => json({ approved: true })],
    });
    render(<StandingOrders agentId="r6" tiers={[]} />);
    fireEvent.click(await screen.findByTestId('so-approve-r6-row'));
    expect(sent(calls, 'POST /api/crew/directives/r6-row/approve')).toHaveLength(1);
    expect(await screen.findByText('Directives: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByTestId('so-directive-r6-row')).toBeNull();
    expect(screen.queryByText('No active directives.')).toBeNull();
  });

  it('R-7 two approvals: the answer of the older read does not replace the newer one', async () => {
    const list = 'GET /api/crew/r7/directives';
    const older = hold(directives(directive('r7-1'), directive('r7-2', PENDING)));
    const calls = vessel({
      [list]: [
        () => directives(directive('r7-1', PENDING), directive('r7-2', PENDING)), older.answer,
        () => directives(directive('r7-1'), directive('r7-2')),
      ],
      'POST /api/crew/directives/r7-1/approve': [() => json({ approved: true })],
      'POST /api/crew/directives/r7-2/approve': [() => json({ approved: true })],
    });
    render(<StandingOrders agentId="r7" tiers={[]} />);
    try {
      fireEvent.click(await screen.findByTestId('so-approve-r7-1'));
      await waitFor(() => expect(sent(calls, list)).toHaveLength(2));
      fireEvent.click(screen.getByTestId('so-approve-r7-2'));
      expect(await screen.findAllByText('ACTIVE')).toHaveLength(2);
    } finally {
      await older.release();
    }
    await settle();
    expect(screen.getAllByText('ACTIVE')).toHaveLength(2);
  });

  it("R-8 another crew member: the previous one's standing orders are gone from the first frame, and the read says Loading", async () => {
    const held = hold(json({ tiers: [tier('Order of b')] }));
    vessel({
      'GET /api/crew/r8-a/standing-orders': [() => json({ tiers: [tier('Order of a')] })],
      'GET /api/crew/r8-b/standing-orders': [held.answer],
    });
    const frames: boolean[] = [];
    const look = (): void => { frames.push(screen.queryByText('Order of a') !== null); };
    const page = (crew: string): React.JSX.Element => <Frame look={look}><ServiceRecord agentId={crew} summary={null} /></Frame>;
    const view = render(page('r8-a'));
    await screen.findByText('Order of a');
    frames.length = 0;
    try {
      view.rerender(page('r8-b'));
      expect(frames).toEqual([false]);
      expect(screen.getByText('Standing orders: Loading.')).toBeInTheDocument();
      expect(screen.queryByText('No standing orders.')).toBeNull();
    } finally {
      await held.release();
    }
    expect(await screen.findByText('Order of b')).toBeInTheDocument();
  });

  it('G-1 at idle nothing is added: no status, busy mark or tabindex in the orders section or in a skill row', async () => {
    vessel({
      'GET /api/crew/g1/standing-orders': [() => json({ tiers: [tier('Maintain readiness.')] })],
      'GET /api/crew/g1/directives': [() => directives(directive('g1-active'), directive('g1-pending', PENDING))],
      'GET /api/crew/g1/skills': [() => json({ skills: [skill('g1-skill')] })],
    });
    render(<ServiceRecord agentId="g1" summary={null} />);
    await screen.findByText('Maintain readiness.');
    await screen.findByTestId('so-directive-g1-pending');
    const row = await screen.findByTestId('skill-row-g1-skill');
    const added = '[role="status"], [aria-busy], [aria-disabled], [tabindex]';
    const section = screen.getByTestId('sr-section-orders');
    expect(section).not.toHaveAttribute('tabindex');
    expect(section.querySelectorAll(added)).toHaveLength(0);
    expect(row.querySelectorAll(added)).toHaveLength(0);
  });
});
