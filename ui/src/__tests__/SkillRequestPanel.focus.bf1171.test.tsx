/** BF-1171 (#2034 F452): the skill request card keeps the focus while it decides, and, when it leaves while its panel stays
 * and the focus is inside it, hands the focus to the queue's refresh button. The Approvals dialog, the panel and the store are
 * real. `fetch` answers the two queues and holds each decision until the case answers it; a request for anything else fails
 * the case. jsdom keeps the focus on a natively disabled control, so only a browser shows the blur itself: section 12 of the
 * contract
 * `prompts/bf-1171-the-skill-request-card-keeps-the-focus-while-it-decides-and-hands-it-on-when-it-leaves.md`. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { ApprovalsCenterPanel } from '../components/approvals/ApprovalsCenterPanel';
import type { SkillRequestView } from '../store/types';
import { useStore } from '../store/useStore';

interface Held { answer: Promise<Response>; settle: (response: Response) => void }
interface Post { id: string; approve: boolean; reason: string }

const FIRST: SkillRequestView = {
  id: 'sk-1', agent_id: 'science-2', skill_id: 'summarization', skill_label: 'Summarization', source: 'self',
  justification: 'condense long reports', status: 'requested', linked_simulation_id: null, created_at: 10,
  decided_at: null, decided_by: '', decision_reason: '', pre_metric: null, post_metric: null,
};
const SECOND: SkillRequestView = { ...FIRST, id: 'sk-2', skill_id: 'translation', skill_label: 'Translation' };

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function hold(): Held {
  let settle: (response: Response) => void = () => {};
  const answer = new Promise<Response>((resolve) => { settle = resolve; });
  return { answer, settle };
}

/** What the skill queue lists, the answer the next decision waits for, and what was sent. */
let rows: SkillRequestView[] = [];
let held: Held = hold();
let posts: Post[] = [];
let unexpected: string[] = [];

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/capability-requests/actionable') return json({ view: 'actionable', requests: [] });
  if (key === 'GET /api/skill-requests?status=pending') return json({ requests: rows });
  const decision = /^POST \/api\/skill-requests\/([^/]+)\/decide$/.exec(key);
  if (decision) {
    posts.push({ id: decision[1], ...(JSON.parse(String(init?.body)) as { approve: boolean; reason: string }) });
    return held.answer;
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

/** Lets the started requests, their answers and the renders after them run. */
async function settle(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 10; turn += 1) await new Promise<void>((resolve) => { setTimeout(resolve, 0); });
  });
}

/** Answers the decision that is held. The next one is held again. */
async function answer(response: Response): Promise<void> {
  const current = held;
  held = hold();
  current.settle(response);
  await settle();
}

/** The dialog, opened from a button that has the focus. */
async function openDialog(): Promise<HTMLElement> {
  render(<><button type="button">Opener</button><ApprovalsCenterPanel /></>);
  const opener = screen.getByRole('button', { name: 'Opener' });
  opener.focus();
  act(() => { useStore.setState({ approvalsCenterOpen: true }); });
  await settle();
  expect(screen.getAllByTestId('skill-request-card'), 'premise: every request is shown').toHaveLength(rows.length);
  return opener;
}

function controls(label: string): { field: HTMLElement; approve: HTMLElement; deny: HTMLElement } {
  const card = screen.getByText(label).closest<HTMLElement>('[data-testid="skill-request-card"]')!;
  return {
    field: within(card).getByRole('textbox', { name: 'decision reason' }),
    approve: within(card).getByRole('button', { name: 'Approve' }),
    deny: within(card).getByRole('button', { name: 'Deny' }),
  };
}

const refreshButton = (): HTMLElement => screen.getByRole('button', { name: 'Refresh skill requests' });

beforeEach(() => {
  rows = [FIRST];
  held = hold();
  posts = [];
  unexpected = [];
  useStore.setState(useStore.getInitialState(), true);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  held.settle(json({ detail: 'down' }, 503)); // also after a failed assertion: no decision stays open
  await settle();
  useStore.getState().cancelPendingApprovals();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

describe('BF-1171: the skill request card and the focus', () => {
  it.each([
    { name: 'Approve', reason: '', sent: { approve: true, reason: '' } },
    { name: 'Deny', reason: 'not now', sent: { approve: false, reason: 'not now' } },
  ])('D-1 [$name] while the decision runs the controls can be reached, and no key or press changes anything', async ({ name, reason, sent }) => {
    const user = userEvent.setup();
    await openDialog();
    const { field, approve, deny } = controls('Summarization');
    if (reason) await user.type(field, reason);
    (name === 'Approve' ? approve : deny).focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts, 'premise: one decision is held').toEqual([{ id: 'sk-1', ...sent }]);

    expect(field).toHaveAttribute('readonly');
    for (const control of [field, approve, deny]) expect(control).not.toBeDisabled();
    for (const button of [approve, deny]) {
      expect(button).toHaveAttribute('aria-disabled', 'true');
      expect(button).toHaveAttribute('aria-busy', 'true');
    }

    field.focus();
    await user.keyboard('x');
    for (const next of [approve, deny]) {
      await user.tab();
      expect(next).toHaveFocus();
      await user.keyboard('{Enter}');
      await user.keyboard('[Space]');
    }
    await user.tab();
    expect(screen.getByRole('button', { name: 'Close Approvals' })).toHaveFocus();
    await settle();
    expect(field).toHaveValue(reason);
    expect(posts).toHaveLength(1);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('D-2 a failed decision gives the card back with its text and its focus, and a new press sends again', async () => {
    const user = userEvent.setup();
    await openDialog();
    const { field, approve, deny } = controls('Summarization');
    await user.type(field, 'ok');
    fireEvent.click(approve); // starts the decision and leaves the focus in the reason
    await settle();
    expect(posts, 'premise: one decision is held').toEqual([{ id: 'sk-1', approve: true, reason: 'ok' }]);
    await answer(json({ detail: 'down' }, 503));

    expect(screen.getByRole('alert')).toHaveTextContent('decision failed (503)');
    expect(field).toHaveFocus();
    await user.keyboard('!');
    expect(field).toHaveValue('ok!');
    for (const button of [approve, deny]) {
      expect(button).not.toHaveAttribute('aria-disabled');
      expect(button).not.toHaveAttribute('aria-busy');
    }
    approve.focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts.slice(1)).toEqual([{ id: 'sk-1', approve: true, reason: 'ok!' }]);
  });

  it('L-1 a decided card hands the focus to the refresh button, and Escape closes the dialog', async () => {
    const user = userEvent.setup();
    const opener = await openDialog();
    controls('Summarization').approve.focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    rows = [];
    await answer(json({ request: {} }));

    expect(screen.queryByTestId('skill-request-card')).toBeNull();
    expect(refreshButton()).toHaveFocus();
    await user.keyboard('{Escape}');
    await settle();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(opener).toHaveFocus();
  });

  it('L-2 a card that a read takes away hands the focus to the refresh button too', async () => {
    await openDialog();
    const { field } = controls('Summarization');
    field.focus();
    expect(field, 'premise: the reason has the focus').toHaveFocus();
    rows = [];
    await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['skill'] }); });

    expect(screen.queryByTestId('skill-request-card')).toBeNull();
    expect(refreshButton()).toHaveFocus();
    expect(posts).toEqual([]);
  });

  it('L-3 a card that leaves without the focus takes no focus from another card', async () => {
    const user = userEvent.setup();
    rows = [FIRST, SECOND];
    await openDialog();
    fireEvent.click(controls('Summarization').approve);
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    const other = controls('Translation');
    expect(other.approve).not.toHaveAttribute('aria-disabled');
    await user.type(other.field, 'later');
    expect(other.field, 'premise: the reason of the other card has the focus').toHaveFocus();
    rows = [SECOND];
    await answer(json({ request: {} }));

    expect(screen.getAllByTestId('skill-request-card')).toHaveLength(1);
    expect(other.field).toHaveFocus();
    expect(other.field).toHaveValue('later');
  });

  it('L-5 a card that leaves while no control has the focus takes none', async () => {
    rows = [FIRST, SECOND];
    await openDialog();
    fireEvent.click(controls('Summarization').approve);
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    act(() => { screen.getByRole('dialog').blur(); }); // the dialog took the focus when it opened
    expect(document.body, 'premise: nothing has the focus').toHaveFocus();
    expect(refreshButton(), 'premise: nor has the refresh button').not.toHaveFocus();
    rows = [SECOND];
    await answer(json({ request: {} }));

    expect(screen.getAllByTestId('skill-request-card')).toHaveLength(1);
    expect(refreshButton()).not.toHaveFocus();
    expect(document.body).toHaveFocus();
  });

  it('L-4 Escape closes the dialog while the decision runs, and the decision still counts', async () => {
    const user = userEvent.setup();
    const opener = await openDialog();
    controls('Summarization').approve.focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    await user.keyboard('{Escape}');
    await settle();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(opener).toHaveFocus();

    // The queue still lists the request: only the recorded decision keeps it out.
    await answer(json({ request: {} }));
    expect(useStore.getState().approvalResources.skill.data?.requests).toEqual([]);
    expect(posts).toHaveLength(1);
  });
});
