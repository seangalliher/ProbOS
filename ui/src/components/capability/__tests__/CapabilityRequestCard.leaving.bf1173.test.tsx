/** BF-1173 (#2034 F454): when a request is approved and waits for its fulfilment, the reason, the standing choice, its lifetime
 * and Deny leave the card. If one of them had the focus, the card's waiting line takes it. The Approvals dialog, the card and
 * the store are real. `fetch` answers the two queues and holds a decision until the case answers it; a request for anything
 * else fails the case. The browser rows are E8 and E9 of `ui/e2e/bf1064-pending-focus.spec.ts`. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { CapabilityApprovalView } from '../../../store/types';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ApprovalsCenterPanel } from '../../approvals/ApprovalsCenterPanel';

const ID = '5f0d3a52-6c1e-4b7a-9a40-2d8f6f1b7c11';
const PENDING: CapabilityApprovalView = {
  id: ID, agent_id: 'agent-a', kind: 'continue', target: 'Finish the survey', rationale: 'The step limit was reached', created_at: 10,
  work_item_id: 'work-1', status: 'pending', decided_at: null, decided_by: '', decision_reason: '', can_retry_fulfilment: false,
  payload: { tool_id: 'dm_agentic', action: 'continue', params: {}, scope_key: '', session_id: null, thread_id: 'thread-a' },
};
const APPROVED: CapabilityApprovalView = {
  ...PENDING, status: 'approved', decided_at: 20, decided_by: 'captain', can_retry_fulfilment: true,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** What the capability queue lists, how often it was read, and the decisions that were sent. */
let rows: CapabilityApprovalView[] = [];
let reads = 0;
let posts: unknown[] = [];
let unexpected: string[] = [];
/** The answer that a decision waits for. */
let decision: Promise<Response>;
let answer: (response: Response) => void = () => {};

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/capability-requests/actionable') {
    reads += 1;
    return json({ view: 'actionable', requests: rows });
  }
  if (key === 'GET /api/skill-requests?status=pending') return json({ requests: [] });
  if (key === `POST /api/capability-requests/${ID}/decide`) {
    posts.push(JSON.parse(String(init?.body)));
    return decision;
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

/** A queue read that is not a decision's, as a poll or an event starts one. */
async function read(listed: CapabilityApprovalView[]): Promise<void> {
  rows = listed;
  await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); });
}

const button = (name: string): HTMLElement => screen.getByRole('button', { name });
const reason = (): HTMLElement => screen.getByRole('textbox', { name: 'decision reason' });
const waitingLine = (): HTMLElement => screen.getByText('Approved - awaiting fulfilment');

function focusOn(control: HTMLElement): void {
  act(() => { control.focus(); });
  expect(control, 'premise: the control has the focus').toHaveFocus();
}

/** The dialog, opened from a button that has the focus, over one pending request. */
async function openDialog(): Promise<HTMLElement> {
  render(<><button type="button">Opener</button><ApprovalsCenterPanel /></>);
  const opener = button('Opener');
  focusOn(opener);
  act(() => { useStore.setState({ approvalsCenterOpen: true }); });
  await settle();
  expect(button('Approve'), 'premise: the pending request is shown').toBeEnabled();
  return opener;
}

beforeEach(() => {
  rows = [PENDING];
  reads = 0;
  posts = [];
  unexpected = [];
  decision = new Promise<Response>((resolve) => { answer = resolve; });
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState({ loaded: true, loading: false, snapshot: {
    config: { approval_inbox: {
      standing_rules_enabled: true, standing_rule_max_ttl_hours: 12, standing_rule_default_ttl_hours: 24,
    } },
    secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0, config_path: '', uptime_seconds: 0, csrf_token: '',
  } });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  answer(json({ detail: 'down' }, 503)); // also after a failed assertion: no decision stays open
  await settle();
  useStore.getState().cancelPendingApprovals();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

describe('BF-1173: a control that leaves the request card and the focus', () => {
  it.each([
    { name: 'the reason', find: () => screen.queryByRole('textbox', { name: 'decision reason' }) },
    { name: 'the standing choice', find: () => screen.queryByRole('checkbox', { name: 'Grant standing approval' }) },
    { name: 'the lifetime', find: () => screen.queryByRole('spinbutton', { name: 'Standing lifetime in hours' }) },
    { name: 'Deny', find: () => screen.queryByRole('button', { name: 'Deny' }) },
  ])('L-1 [$name] another surface approves: the waiting line takes the focus, and Escape closes the dialog', async ({ find }) => {
    const user = userEvent.setup();
    const opener = await openDialog();
    fireEvent.click(screen.getByRole('checkbox', { name: 'Grant standing approval' })); // shows the lifetime
    focusOn(find()!);
    await read([APPROVED]);

    expect(find(), 'premise: the control has left').toBeNull();
    expect(button('Retry fulfilment'), 'premise: the card has stayed').toBeInTheDocument();
    expect(waitingLine()).toHaveFocus();
    await user.keyboard('{Escape}');
    await settle();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(opener).toHaveFocus();
    expect(posts).toEqual([]);
  });

  it('L-2 a press of Deny that finds the request approved puts the focus on the line, and further keys send nothing', async () => {
    const user = userEvent.setup();
    await openDialog();
    await user.type(reason(), 'not now');
    focusOn(button('Deny'));
    rows = [APPROVED];
    await user.keyboard('{Enter}');
    await settle();

    expect(screen.getByRole('alert')).toHaveTextContent('Capability request changed');
    expect(waitingLine()).toHaveFocus();
    const before = reads;
    await user.keyboard('{Enter}');
    await user.keyboard('[Space]');
    await settle();
    expect(reads).toBe(before);
    expect(posts).toEqual([]);
  });

  it('L-3 the own approval waits while the focus is in the reason: the line takes the focus', async () => {
    const user = userEvent.setup();
    await openDialog();
    await user.type(reason(), 'ok');
    fireEvent.click(button('Approve')); // starts the decision and leaves the focus in the reason
    await settle();
    expect(posts, 'premise: one decision is held').toEqual([{ approve: true, reason: 'ok' }]);
    expect(reason(), 'premise: the reason has the focus').toHaveFocus();
    rows = [APPROVED];
    answer(json({ request: APPROVED, fulfilled: false }));
    await settle();

    expect(screen.getByText('Approval recorded; awaiting fulfilment.')).toBeInTheDocument();
    expect(waitingLine()).toHaveFocus();
    expect(posts).toHaveLength(1);
  });

  it('L-4 the same holds after the window has stopped being the active one', async () => {
    await openDialog();
    focusOn(reason());
    fireEvent.blur(reason()); // the event alone: the element stays the active element of the page
    expect(reason(), 'premise: the reason is still the active element').toHaveFocus();
    await read([APPROVED]);
    expect(waitingLine()).toHaveFocus();
  });

  it('L-5 when the request then leaves, the refresh button takes the focus from the line', async () => {
    await openDialog();
    focusOn(button('Deny'));
    await read([APPROVED]);
    expect(waitingLine()).toHaveFocus();
    await read([]);
    expect(screen.queryByTestId('capability-request-card')).toBeNull();
    expect(button('Refresh capability requests')).toHaveFocus();
  });

  it('O-1 the line takes the focus once: a later read leaves the focus where the Captain put it', async () => {
    await openDialog();
    focusOn(reason());
    await read([APPROVED]);
    expect(waitingLine()).toHaveFocus();
    focusOn(button('Retry fulfilment'));
    await read([APPROVED]);
    expect(button('Retry fulfilment')).toHaveFocus();
  });

  it.each([{ name: 'Approve' }, { name: 'Refresh capability requests' }])(
    'N-1 [$name] a focus on a control that stays is not moved', async ({ name }) => {
      await openDialog();
      const control = button(name);
      focusOn(control);
      await read([APPROVED]);
      expect(waitingLine(), 'premise: the request waits').toBeInTheDocument();
      expect(control).toHaveFocus();
    },
  );
});
