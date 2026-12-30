/** BF-1157 (#2034 F225): the request card's fields hold still only while a decision on the request runs, and a failed read
 * leaves its buttons focusable. The card, its panel and the store are real; `fetch` answers the queue and the decision, and
 * any other request fails the case. jsdom keeps focus on a disabled control, so the blur itself is shown only by
 * `ui/e2e/bf1064-pending-focus.spec.ts` (E5 to E7). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { CapabilityApprovalView } from '../../../store/types';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import CapabilityRequestPanel from '../CapabilityRequestPanel';

type User = ReturnType<typeof userEvent.setup>;
type Reply = () => Response | Promise<Response>;

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

const ID = '9ab01eb5-4a9b-4df6-986d-b479191355d8';
const ROW: CapabilityApprovalView = {
  id: ID, agent_id: 'agent-a', kind: 'action', target: 'browser.click', rationale: 'Review this exact action', created_at: 10,
  work_item_id: null, status: 'pending', decided_at: null, decided_by: '', decision_reason: '', can_retry_fulfilment: false,
  payload: {
    tool_id: 'browser', action: 'click', params: { selector: '#send' }, scope_key: 'example.test', session_id: null, thread_id: 'thread-a',
  },
};
const SENT = { reason: 'seen', standing: true, lifetime: '6' };
const SENT_BODY = { approve: true, reason: 'seen', grant_standing: true, standing_ttl_hours: 6 };

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const queue = (): Response => json({ view: 'actionable', requests: [ROW] });
const refusal = (): Response => json({ detail: 'down' }, 503);
const decided = (status: 'approved' | 'denied') => (): Response => json({
  request: { ...ROW, status, decided_at: 20, decided_by: 'captain' }, fulfilled: false,
});

/** What the next queue reads and decisions are answered with. */
let read: Reply = queue;
let decide: Reply = decided('approved');
let reads = 0;
let posted: unknown[] = [];
let heldReplies: HeldReply[] = [];
let unexpected: string[] = [];

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/capability-requests/actionable') {
    reads += 1;
    return read();
  }
  if (key === `POST /api/capability-requests/${ID}/decide`) {
    posted.push(JSON.parse(String(init?.body)));
    return decide();
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const value = await response;
      held.state = 'answered';
      return value;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

function policy(enabled: boolean): void {
  useSettingsStore.setState({ loaded: true, loading: false, snapshot: {
    config: { approval_inbox: {
      standing_rules_enabled: enabled, standing_rule_max_ttl_hours: 12, standing_rule_default_ttl_hours: 24,
    } },
    secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0, config_path: '', uptime_seconds: 0, csrf_token: '',
  } });
}

const refresh = (): Promise<void> => useStore.getState().refreshPendingApprovals({ queues: ['capability'] });
const reason = (): HTMLInputElement => screen.getByRole<HTMLInputElement>('textbox', { name: 'decision reason' });
const standing = (): HTMLInputElement => screen.getByRole<HTMLInputElement>('checkbox', { name: 'Grant standing approval' });
const lifetime = (): HTMLInputElement => screen.getByRole<HTMLInputElement>('spinbutton', { name: 'Standing lifetime in hours' });
const button = (name: string): HTMLElement => screen.getByRole('button', { name });
const values = (): { reason: string; standing: boolean; lifetime: string | null } => ({
  reason: reason().value, standing: standing().checked,
  lifetime: screen.queryByRole<HTMLInputElement>('spinbutton')?.value ?? null,
});

/** The panel, once or on two surfaces, over a queue that was read and holds the request. */
async function mount(surfaces = 1): Promise<void> {
  await refresh();
  render(<>{Array.from({ length: surfaces }, (_, index) => <CapabilityRequestPanel key={index} hosted />)}</>);
  expect(screen.getAllByTestId('capability-request-card')).toHaveLength(surfaces);
}

function grant(hours: string): void {
  fireEvent.click(standing());
  fireEvent.change(lifetime(), { target: { value: hours } });
}

/** Starts a queue read that is not a decision's, as a poll does. */
function startRead(): Promise<void> {
  let done: Promise<void> = Promise.resolve();
  act(() => { done = refresh(); });
  expect(useStore.getState().approvalResources.capability.refreshing).toBe(true);
  expect(useStore.getState().capabilityDecidingIds.size).toBe(0);
  return done;
}

async function failRead(): Promise<void> {
  read = refusal;
  await act(async () => { await refresh(); });
  expect(useStore.getState().approvalResources.capability.status).toBe('unavailable');
  expect(screen.getByText(/Request state is unknown or stale/)).toBeTruthy();
}

async function goodRead(): Promise<void> {
  read = queue;
  await act(async () => { await refresh(); });
  expect(useStore.getState().approvalResources.capability.status).toBe('ready');
}

/** Focusable and marked disabled, but not busy: a failed read. */
function refused(control: HTMLElement): void {
  expect(control).not.toBeDisabled();
  expect(control).toHaveAttribute('aria-disabled', 'true');
  expect(control).not.toHaveAttribute('aria-busy');
}

beforeEach(() => {
  read = queue;
  decide = decided('approved');
  reads = 0;
  posted = [];
  heldReplies = [];
  unexpected = [];
  useStore.setState(useStore.getInitialState(), true);
  policy(true);
  vi.stubGlobal('fetch', vi.fn(network));
  // The store warns once for each failed queue read, which three cases plan. Every other warning stays visible.
  const warn = console.warn.bind(console);
  vi.spyOn(console, 'warn').mockImplementation((...data: unknown[]) => {
    if (data[0] !== 'Approval capability queue read failed; retaining last-known rows and bounding retries') warn(...data);
  });
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open.
  for (const held of heldReplies) held.settle(refusal());
  try {
    await vi.waitFor(() => {
      expect(heldReplies.map((held) => held.state)).not.toContain('held');
      expect(useStore.getState().capabilityDecidingIds.size).toBe(0);
    });
  } finally {
    useStore.getState().cancelPendingApprovals();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    useStore.setState(useStore.getInitialState(), true);
    useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  }
  expect(unexpected).toEqual([]);
});

describe('BF-1157: a queue read leaves the fields to the Captain', () => {
  it('Q-1 the reason takes typing while a queue read runs', async () => {
    const user = userEvent.setup();
    await mount();
    await user.type(reason(), 'seen');
    const held = hold();
    read = held.reply;
    const done = startRead();
    expect(held.state).toBe('held');

    expect(reason()).not.toBeDisabled();
    expect(reason()).not.toHaveAttribute('readonly');
    expect(reason()).toHaveFocus();
    for (const name of ['Approve', 'Deny']) expect(button(name)).toHaveAttribute('aria-busy', 'true');
    await user.keyboard(' twice');
    expect(reason()).toHaveValue('seen twice');

    await act(async () => { held.settle(queue()); await done; });
    expect(reason()).toHaveValue('seen twice');
    expect(reason()).toHaveFocus();
  });

  it('Q-2 the standing choice and its lifetime can be changed while a queue read runs, and a later press sends them', async () => {
    const user = userEvent.setup();
    await mount();
    const held = hold();
    read = held.reply;
    const done = startRead();

    expect(standing()).not.toBeDisabled();
    expect(standing()).not.toHaveAttribute('aria-disabled');
    standing().focus();
    await user.keyboard(' ');
    expect(standing()).toBeChecked();
    expect(standing()).toHaveFocus();
    expect(lifetime()).not.toBeDisabled();
    expect(lifetime()).not.toHaveAttribute('readonly');
    await user.clear(lifetime());
    await user.type(lifetime(), '3');
    expect(lifetime()).toHaveValue(3);
    expect(posted).toEqual([]);

    read = queue;
    await act(async () => { held.settle(queue()); await done; });
    await user.click(button('Approve'));
    await waitFor(() => expect(posted).toEqual([{ approve: true, reason: '', grant_standing: true, standing_ttl_hours: 3 }]));
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
  });

  it('Q-3 the three fields can be changed after a failed read, and a press after a good one sends them', async () => {
    const user = userEvent.setup();
    await mount();
    grant('6');
    await user.type(reason(), 'seen');
    await failRead();

    expect(values()).toEqual(SENT);
    for (const control of [reason(), standing(), lifetime()]) {
      expect(control).not.toBeDisabled();
      expect(control).not.toHaveAttribute('readonly');
      expect(control).not.toHaveAttribute('aria-disabled');
    }
    expect(reason()).toHaveFocus();
    await user.keyboard(' twice');
    await user.click(standing());
    expect(values()).toEqual({ reason: 'seen twice', standing: false, lifetime: null });
    await user.click(standing());
    expect(values()).toEqual({ reason: 'seen twice', standing: true, lifetime: '6' });
    await user.clear(lifetime());
    await user.type(lifetime(), '3');
    expect(values()).toEqual({ reason: 'seen twice', standing: true, lifetime: '3' });

    await goodRead();
    await user.click(button('Approve'));
    await waitFor(() => expect(posted).toEqual([
      { approve: true, reason: 'seen twice', grant_standing: true, standing_ttl_hours: 3 },
    ]));
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
  });
});

describe('BF-1157: a decision holds the fields', () => {
  it.each<{ name: string; field: () => HTMLInputElement; marks: string[]; change: (user: User) => Promise<void>; changed: object }>([
    {
      name: 'the reason', field: reason, marks: ['readonly'],
      change: (user) => user.type(reason(), '!'), changed: { ...SENT, reason: 'seen!' },
    },
    {
      name: 'the standing choice', field: standing, marks: ['aria-disabled', 'aria-busy'],
      change: (user) => user.click(standing()), changed: { ...SENT, standing: false, lifetime: null },
    },
    {
      name: 'the lifetime', field: lifetime, marks: ['readonly'],
      change: (user) => user.type(lifetime(), '{Backspace}9'), changed: { ...SENT, lifetime: '9' },
    },
  ])('D-1 [$name] can be focused but not changed until the decision ends', async ({ field, marks, change, changed }) => {
    const user = userEvent.setup();
    const held = hold();
    decide = held.reply;
    await mount();
    grant('6');
    await user.type(reason(), 'seen');
    button('Approve').focus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(held.state).toBe('held'));
    expect(posted).toEqual([SENT_BODY]);

    expect(field()).not.toBeDisabled();
    for (const mark of marks) expect(field()).toHaveAttribute(mark);
    await change(user);
    expect(field()).toHaveFocus();
    expect(values()).toEqual(SENT);

    await act(async () => { held.settle(refusal()); });
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('decision failed (503)'));
    expect(values()).toEqual(SENT);
    expect(field()).toHaveFocus();
    for (const mark of marks) expect(field()).not.toHaveAttribute(mark);
    await change(user);
    expect(values()).toEqual(changed);
    expect(posted).toHaveLength(1);
  });

  it('D-2 a second surface holds its fields while the first one decides', async () => {
    const user = userEvent.setup();
    const held = hold();
    decide = held.reply;
    await mount(2);
    const [first, second] = screen.getAllByTestId('capability-request-card').map((card) => within(card));
    await user.click(first.getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(held.state).toBe('held'));

    const otherReason = second.getByRole('textbox', { name: 'decision reason' });
    const otherChoice = second.getByRole('checkbox', { name: 'Grant standing approval' });
    expect(otherReason).not.toBeDisabled();
    expect(otherReason).toHaveAttribute('readonly');
    await user.type(otherReason, 'x');
    expect(otherReason).toHaveValue('');
    expect(otherChoice).not.toBeDisabled();
    expect(otherChoice).toHaveAttribute('aria-disabled', 'true');
    await user.click(otherChoice);
    expect(otherChoice).not.toBeChecked();

    await act(async () => { held.settle(decided('approved')()); });
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
    expect(posted).toHaveLength(1);
  });

  it('R-1 a policy that is off still disables the choice and its lifetime natively, also during a decision', async () => {
    const user = userEvent.setup();
    const held = hold();
    decide = held.reply;
    await mount();
    grant('6');
    await user.type(reason(), 'seen');
    act(() => policy(false));
    const natively = (): void => {
      for (const control of [standing(), lifetime()]) {
        expect(control).toBeDisabled();
        expect(control).not.toHaveAttribute('aria-disabled');
        expect(control).not.toHaveAttribute('aria-busy');
      }
    };
    natively();
    await user.click(button('Deny'));
    await waitFor(() => expect(held.state).toBe('held')); // the teardown answers it
    natively();
    expect(posted).toEqual([{ approve: false, reason: 'seen' }]);
  });
});

describe('BF-1157: a failed read leaves the buttons focusable', () => {
  it.each([
    { name: 'Approve', status: 'approved', body: { approve: true, reason: 'seen' } },
    { name: 'Deny', status: 'denied', body: { approve: false, reason: 'seen' } },
  ] as const)('B-1 [$name] keeps its focus and refuses the press until a read succeeds', async ({ name, status, body }) => {
    const user = userEvent.setup();
    decide = decided(status);
    await mount();
    await user.type(reason(), 'seen');
    button(name).focus();
    await failRead();

    refused(button(name));
    expect(button(name)).toHaveFocus();
    const before = reads;
    await user.keyboard('{Enter}');
    await user.click(button(name));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(reads).toBe(before);
    expect(posted).toEqual([]);

    await goodRead();
    expect(button(name)).not.toHaveAttribute('aria-disabled');
    expect(button(name)).toHaveFocus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(posted).toEqual([body]));
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
  });

  it('B-2 the read that a decision makes first fails: nothing is sent and Approve keeps its focus', async () => {
    const user = userEvent.setup();
    await mount();
    await user.type(reason(), 'seen');
    button('Approve').focus();
    read = refusal;
    await user.keyboard('{Enter}');
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('not confirmed by a fresh read'));

    expect(posted).toEqual([]);
    refused(button('Approve'));
    expect(button('Approve')).toHaveFocus();
    await user.type(reason(), '!');
    expect(reason()).toHaveValue('seen!');
  });
});
