import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, renderHook, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { BridgePanel } from '../../BridgePanel';
import { useStore } from '../../../store/useStore';
import { useFaultReports, type FaultDetailPayload, type FaultList, type FaultResolutionOutcome, type FaultSummary } from '../../../hooks/useFaultReports';
import fixture from '../../../../e2e/fixtures/ad1207-faults.json';

// BF-1010 slice 2 (#1896): the Bridge closes a fault with a reason. The reads, the order and the focus are the actual
// BridgePanel against a transport that answers like routers/faults.py; the real route is crossed in BridgeFaults.test.tsx.
const BASE = fixture.pending.list as FaultList;
const DETAIL = fixture.pending.detail as FaultDetailPayload;
const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

const TOKEN_REQUIRED = 'Closing a fault is a Captain order: set a crew-scope token first (the same token that stops an agent), then open the HXI with it.';
const DISMISS = 'Dismiss: not a fault';
const REPAIRED = 'Mark repaired';
const LIST_READ = 'GET /api/faults?limit=50&offset=0';

// `0000000000a<n>` and `aaaa...<n>` are exact for n below 10; a longer n is cut to the 12 and 64 hex characters validSummary requires.
const row = (n: number): FaultSummary => ({
  ...BASE.faults[0], id: `0000000000a${n}`.slice(-12), signature: `${'a'.repeat(63)}${n}`.slice(-64), summary: `Behavior failure ${n}`,
});
const detailOf = (fault: FaultSummary): FaultDetailPayload => ({ fault: { ...DETAIL.fault, ...fault } });

function resetBridge(): void {
  useStore.getState().cancelPendingApprovals();
  const initial = useStore.getInitialState();
  useStore.setState({
    approvalResources: initial.approvalResources, approvalPoll: initial.approvalPoll,
    approvalControllers: { capability: null, skill: null },
    approvalIssuedSeq: { capability: 0, skill: 0 }, approvalAppliedSeq: { capability: 0, skill: 0 },
    approvalRequestSeq: 0, capabilityDecisionRevision: 0, capabilityApprovalEpoch: 0, liveRepairEpoch: 0,
    decidedApprovals: new Set<string>(), pendingApprovals: [], approvalsCenterOpen: false,
    agentTasks: [], notifications: [], missionControlTasks: [], wardRoomDmChannels: [], wardRoomUnread: {},
  });
}

type Reply = (url: URL, init?: RequestInit) => Response | Promise<Response>;

function transport(faults: Reply) {
  const mock = vi.fn<typeof fetch>().mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://test');
    if (url.pathname.startsWith('/api/faults')) return faults(url, init);
    if (url.pathname.startsWith('/api/capability-requests')) return json({ view: 'actionable', requests: [] });
    if (url.pathname.startsWith('/api/skill-requests')) return json({ requests: [] });
    return json([]);
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

function mount(open = true) {
  return render(<BridgePanel open={open} onClose={() => {}} />);
}

beforeEach(resetBridge);
afterEach(() => {
  cleanup();
  resetBridge();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

type Fetch = ReturnType<typeof transport>;
type User = ReturnType<typeof userEvent.setup>;

interface Vessel {
  rows: FaultSummary[];
  post?: (id: string, init: RequestInit) => Response | Promise<Response>;
  detail?: (fault: FaultSummary) => Response | Promise<Response>;
}

const drop = (vessel: Vessel, id: string): void => { vessel.rows = vessel.rows.filter(candidate => candidate.id !== id); };

// The route's 200: the order's status and `Captain: <reason>`, and the fault leaves the open list.
function accepted(vessel: Vessel, id: string, init: RequestInit): Response {
  const order = JSON.parse(String(init.body)) as { status: string; reason: string };
  drop(vessel, id);
  return json({ id, status: order.status, resolution: `Captain: ${order.reason}`, resolved_at: 1 });
}

// The list is computed from `vessel.rows` at each read, so a row an order removed is absent from the re-read.
function serve(vessel: Vessel): Fetch {
  return transport((url, init) => {
    const id = url.pathname.split('/')[3];
    if (init?.method === 'POST') return vessel.post ? vessel.post(id, init) : accepted(vessel, id, init);
    if (url.pathname === '/api/faults') {
      const offset = Number(url.searchParams.get('offset'));
      return json({ faults: vessel.rows.slice(offset, offset + 50), total: vessel.rows.length, limit: 50, offset });
    }
    const found = vessel.rows.find(candidate => candidate.id === id);
    if (!found) return json({ detail: 'fault_not_found' }, 404);
    return vessel.detail ? vessel.detail(found) : json(detailOf(found));
  });
}

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(settle => { resolve = settle; });
  return { promise, resolve };
}

const faultCalls = (mock: Fetch) => mock.mock.calls
  .filter(([input]) => String(input).startsWith('/api/faults'))
  .map(([input, init]) => ({
    method: init?.method ?? 'GET', url: String(input), headers: new Headers(init?.headers), body: init?.body,
  }));
const trail = (mock: Fetch): string[] => faultCalls(mock).map(call => `${call.method} ${call.url}`);
const posts = (mock: Fetch) => faultCalls(mock).filter(call => call.method === 'POST');
const afterPost = (mock: Fetch): string[] => {
  const all = trail(mock);
  return all.slice(all.findIndex(call => call.startsWith('POST ')) + 1);
};
const reads = (mock: Fetch): string[] => [...new Set(faultCalls(mock)
  .filter(call => call.method === 'GET')
  .map(call => `${call.url} ${call.headers.get('Authorization') ?? 'none'}`))];

const rowButton = (n: number): HTMLElement => screen.getByRole('button', { name: `Behavior failure ${n}` });
const faultsSection = (): HTMLElement => screen.getByRole('button', { name: /^Faults \(/ });
const reasonBox = (): HTMLElement => screen.getByRole('textbox', { name: 'Reason for closing this fault' });
const orderStatus = (): HTMLElement => screen.getByRole('status', { name: 'Fault order status' });
const orderResult = (): HTMLElement => screen.getByRole('status', { name: 'Fault order result' });
const settle = async (): Promise<void> => {
  await act(async () => { await new Promise<void>(resolve => { setTimeout(resolve, 30); }); });
};

async function openFault(user: User, n: number): Promise<void> {
  await user.click(await screen.findByRole('button', { name: `Behavior failure ${n}` }));
  await screen.findByRole('button', { name: DISMISS });
}

async function give(user: User, reason: string, order: string): Promise<void> {
  await user.type(reasonBox(), reason);
  screen.getByRole('button', { name: order }).focus();
  await user.keyboard('{Enter}');
}

describe('BF-1010 slice 2: the Bridge closes a fault with a reason', () => {
  // Kills R1, R2: the list read and the detail read each send the page's token.
  it('T1 the list and detail reads send the page token', async () => {
    const user = userEvent.setup();
    const vessel: Vessel = { rows: [row(1)] };
    window.history.replaceState({}, '', '/?token=page-token-r');
    const withToken = serve(vessel);
    mount();
    await openFault(user, 1);
    expect(reads(withToken)).toEqual([
      '/api/faults?limit=50&offset=0 Bearer page-token-r',
      '/api/faults/0000000000a1 Bearer page-token-r',
    ]);

    cleanup();
    resetBridge();
    window.history.replaceState({}, '', '/');
    const withoutToken = serve(vessel);
    mount();
    await openFault(user, 1);
    expect(reads(withoutToken)).toEqual([
      '/api/faults?limit=50&offset=0 none',
      '/api/faults/0000000000a1 none',
    ]);
  });

  // Kills R4, R5, R10: the reason is sent trimmed, the re-read starts, and focus goes to the next fault.
  it('T2 Dismiss posts the trimmed reason with the bearer token and moves focus to the next fault', async () => {
    const user = userEvent.setup();
    window.history.replaceState({}, '', '/?token=page-token-r');
    const mock = serve({ rows: [row(1), row(2), row(3)] });
    mount();
    await openFault(user, 2);
    await give(user, '  caller input  ', DISMISS);
    await waitFor(() => expect(rowButton(3)).toHaveFocus());
    const sent = posts(mock);
    expect(sent).toHaveLength(1);
    expect(sent[0].url).toBe('/api/faults/0000000000a2/resolution');
    expect(sent[0].headers.get('Content-Type')).toBe('application/json');
    expect(sent[0].headers.get('Authorization')).toBe('Bearer page-token-r');
    expect(JSON.parse(String(sent[0].body))).toEqual({ status: 'dismissed', reason: 'caller input' });
    await waitFor(() => expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 2. Updating the list.'));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 2' })).toBeNull());
    expect(afterPost(mock)).toContain(LIST_READ);
    expect(rowButton(1)).toBeInTheDocument();
    expect(rowButton(3)).toHaveFocus();
  });

  // Kills R7, R15: the only fault leaves the list, so focus goes to the Bridge heading and stays there.
  it('T3 Mark repaired on the only fault focuses the Bridge heading', async () => {
    const user = userEvent.setup();
    const mock = serve({ rows: [row(1)] });
    mount();
    await openFault(user, 1);
    await give(user, 'fixed upstream', REPAIRED);
    const heading = screen.getByRole('heading', { name: 'Bridge' });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(JSON.parse(String(posts(mock)[0].body))).toEqual({ status: 'repaired', reason: 'fixed upstream' });
    await screen.findByText('No activity');
    expect(heading).toHaveFocus();
  });

  // Kills R8: a fault alone on a later page leaves other pages, so focus goes to Refresh, not the heading.
  it('T4 the only row on a later page focuses Refresh', async () => {
    const user = userEvent.setup();
    serve({ rows: Array.from({ length: 51 }, (_, index) => row(index + 1)) });
    mount();
    await screen.findByRole('button', { name: 'Behavior failure 1' });
    await user.click(screen.getByRole('button', { name: 'Next faults' }));
    await openFault(user, 51);
    await give(user, 'duplicate of another fault', DISMISS);
    const refresh = screen.getByRole('button', { name: 'Refresh fault reports' });
    await waitFor(() => expect(refresh).toHaveFocus());
    await screen.findByRole('button', { name: 'Behavior failure 1' });
    expect(refresh).toHaveFocus();
  });

  // Kills R6: the last fault has no next one, so focus goes to the previous.
  it('T5 closing the last row focuses the previous', async () => {
    const user = userEvent.setup();
    serve({ rows: [row(1), row(2)] });
    mount();
    await openFault(user, 2);
    await give(user, 'noise', DISMISS);
    await waitFor(() => expect(rowButton(1)).toHaveFocus());
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 2' })).toBeNull());
    expect(rowButton(1)).toHaveFocus();
  });

  // Kills R9: no reason, no order.
  it('T6 an empty or whitespace reason sends nothing', async () => {
    const user = userEvent.setup();
    const mock = serve({ rows: [row(1)] });
    mount();
    await openFault(user, 1);
    await user.type(reasonBox(), '   ');
    await user.click(screen.getByRole('button', { name: DISMISS }));
    expect(posts(mock)).toHaveLength(0);
    expect(reasonBox()).toHaveFocus();
    expect(reasonBox()).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByText('Enter a reason.')).toBeInTheDocument();
    await user.clear(reasonBox());
    await user.click(screen.getByRole('button', { name: REPAIRED }));
    expect(posts(mock)).toHaveLength(0);
    expect(reasonBox()).toHaveFocus();
    expect(screen.getByText('Enter a reason.')).toBeInTheDocument();
    await user.type(reasonBox(), 'x');
    expect(screen.queryByText('Enter a reason.')).toBeNull();
    expect(reasonBox()).not.toHaveAttribute('aria-invalid');
  });

  // Kills R11, R12: while the order is in flight both buttons are pending and the reason is read-only.
  it('T7 in flight both buttons are pending, focus is kept and the reason is read-only', async () => {
    const user = userEvent.setup();
    const gate = deferred<Response>();
    const held: { id: string; init: RequestInit }[] = [];
    const vessel: Vessel = { rows: [row(1), row(2)], post: (id, init) => { held.push({ id, init }); return gate.promise; } };
    const mock = serve(vessel);
    mount();
    await openFault(user, 1);
    await give(user, 'held order', DISMISS);
    const dismiss = screen.getByRole('button', { name: DISMISS });
    await waitFor(() => expect(dismiss).toHaveAttribute('aria-busy', 'true'));
    expect(dismiss).toHaveAttribute('aria-disabled', 'true');
    expect(dismiss).not.toBeDisabled();
    expect(dismiss).toHaveFocus();
    expect(screen.getByRole('button', { name: REPAIRED })).toHaveAttribute('aria-busy', 'true');
    expect(reasonBox()).toHaveAttribute('readonly');
    await user.click(dismiss);
    expect(posts(mock)).toHaveLength(1);
    gate.resolve(accepted(vessel, held[0].id, held[0].init));
    await waitFor(() => expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 1. Updating the list.'));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 1' })).toBeNull());
  });

  // The route's refusals, each with the words it must reach the Captain in.
  const REFUSALS: ReadonlyArray<{ name: string; reply: () => Response | Promise<Response>; text: string }> = [
    { name: '403 token required', reply: () => json({ detail: 'fault_resolution_requires_crew_scope_token' }, 403), text: TOKEN_REQUIRED },
    {
      name: '403 token unreadable', reply: () => json({ detail: 'crew_scope_token_unavailable' }, 403),
      text: 'The crew-scope token cannot be read on the vessel, so no fault can be closed.',
    },
    {
      name: '403 bearer header', reply: () => json({ detail: 'fault_resolution_requires_bearer_header' }, 403),
      text: 'The vessel refused: fault_resolution_requires_bearer_header.',
    },
    { name: '401 invalid token', reply: () => json({ detail: 'invalid_token' }, 401), text: "The token in this page's address was refused." },
    {
      name: '422 reason refused',
      reply: () => json({ detail: [{ type: 'string_too_short', loc: ['body', 'reason'], msg: 'String should have at least 1 character' }] }, 422),
      text: 'The vessel refused the reason.',
    },
    {
      name: '503 not written', reply: () => json({ detail: 'fault_resolution_not_written' }, 503),
      text: 'The order was not written, so the fault is still open. Try again.',
    },
    {
      name: '503 store unavailable', reply: () => json({ detail: 'fault_store_unavailable' }, 503),
      text: 'The fault store is unavailable. Refresh the list before trying again.',
    },
    {
      name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
      text: 'Could not reach the vessel. Refresh the list to see whether the order took effect.',
    },
    { name: '500 not JSON', reply: () => new Response('Internal Server Error', { status: 500 }), text: 'The vessel refused: 500.' },
  ];
  // Kills R14 (the token row): the refusal reaches the Captain in plain words, focus stays, nothing moves and no read follows.
  it.each(REFUSALS)("T8 a refusal shows the route's reason, keeps focus and changes nothing ($name)", async ({ reply, text }) => {
    const user = userEvent.setup();
    const mock = serve({ rows: [row(1)], post: () => reply() });
    mount();
    await openFault(user, 1);
    await give(user, 'caller input', DISMISS);
    await waitFor(() => expect(orderResult().textContent).toBe(text));
    expect(screen.getByRole('button', { name: DISMISS })).toHaveFocus();
    expect(posts(mock)).toHaveLength(1);
    await settle();
    expect(afterPost(mock)).toEqual([]);
    expect(rowButton(1)).toHaveAttribute('aria-expanded', 'true');
  });

  // The answers that mean another actor already closed the fault.
  const GONE = [
    { name: '404 fault_not_found', status: 404, code: 'fault_not_found' },
    { name: '409 fault_not_open', status: 409, code: 'fault_not_open' },
  ] as const;
  // Kills R16: a fault another actor already closed leaves the list like one this order closed.
  it.each(GONE)('T9 $name reads as already closed', async ({ status, code }) => {
    const user = userEvent.setup();
    const vessel: Vessel = {
      rows: [row(1), row(2), row(3)],
      post: id => { drop(vessel, id); return json({ detail: code }, status); },
    };
    const mock = serve(vessel);
    mount();
    await openFault(user, 2);
    await give(user, 'caller input', DISMISS);
    await waitFor(() => expect(rowButton(3)).toHaveFocus());
    await waitFor(() => expect(orderStatus()).toHaveTextContent('That fault was already closed: Behavior failure 2. Updating the list.'));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 2' })).toBeNull());
    expect(afterPost(mock)).toContain(LIST_READ);
    expect(rowButton(3)).toHaveFocus();
  });

  // No §6 row: the field's own contract (name, description, limit, requirement), which the Field and Textarea give.
  it("T10 the reason field's contract", async () => {
    const user = userEvent.setup();
    serve({ rows: [row(1)] });
    mount();
    await openFault(user, 1);
    const box = reasonBox();
    expect(box).toHaveAccessibleDescription(/up to 500 characters/);
    expect(box).toHaveAttribute('maxlength', '500');
    expect(box).toHaveAttribute('aria-required', 'true');
    const labelId = box.getAttribute('aria-labelledby');
    expect(labelId).toBeTruthy();
    expect(document.getElementById(labelId!)?.textContent).toBe('Reason for closing this fault');
    expect(box).not.toHaveAttribute('aria-label');
  });

  // Kills R13: the actions are offered only for evidence that loaded.
  it('T11 the actions wait for evidence', async () => {
    const user = userEvent.setup();
    const gate = deferred<Response>();
    serve({ rows: [row(1)], detail: () => gate.promise });
    mount();
    await user.click(await screen.findByRole('button', { name: 'Behavior failure 1' }));
    await screen.findByRole('region', { name: 'Fault evidence' });
    expect(screen.queryByRole('button', { name: DISMISS })).toBeNull();
    expect(screen.queryByRole('textbox', { name: 'Reason for closing this fault' })).toBeNull();
    gate.resolve(json(detailOf(row(1))));
    expect(await screen.findByRole('button', { name: DISMISS })).toBeInTheDocument();
    expect(reasonBox()).toBeInTheDocument();
  });

  // Kills R3: a 200 for another fault is not this order's answer, so nothing is reported as closed.
  it("T12 a 200 that is not this order's", async () => {
    const user = userEvent.setup();
    const mock = serve({
      rows: [row(1), row(2)],
      post: () => json({ id: row(2).id, status: 'dismissed', resolution: 'Captain: caller input', resolved_at: 1 }),
    });
    mount();
    await openFault(user, 1);
    await give(user, 'caller input', DISMISS);
    await waitFor(() => expect(orderResult().textContent).toBe("The vessel's answer was not understood. Updating the list."));
    expect(screen.getByRole('button', { name: DISMISS })).toHaveFocus();
    await waitFor(() => expect(afterPost(mock)).toContain(LIST_READ));
    expect(orderStatus().textContent).toBe('');
    expect(rowButton(1)).toHaveAttribute('aria-expanded', 'true');
  });

  // The order in flight, held, for a row the Captain then collapses and reopens.
  async function holdOrder(user: User, rows: FaultSummary[]) {
    const gate = deferred<Response>();
    const held: { id: string; init: RequestInit }[] = [];
    const vessel: Vessel = { rows, post: (id, init) => { held.push({ id, init }); return gate.promise; } };
    const mock = serve(vessel);
    mount();
    await openFault(user, 1);
    await give(user, 'held order', DISMISS);
    await waitFor(() => expect(screen.getByRole('button', { name: DISMISS })).toHaveAttribute('aria-busy', 'true'));
    return { gate, held, vessel, mock };
  }

  // Kills R18, R19: a disclosure that closes and reopens in flight comes back pending with the reason sent, and sends no second order.
  it('T13 a disclosure remount in flight keeps the order pending and sends no second order', async () => {
    const user = userEvent.setup();
    const { gate, held, vessel, mock } = await holdOrder(user, [row(1), row(2)]);
    await user.click(rowButton(1));
    expect(screen.queryByRole('button', { name: DISMISS })).toBeNull();
    await openFault(user, 1);
    const dismiss = screen.getByRole('button', { name: DISMISS });
    expect(dismiss).toHaveAttribute('aria-busy', 'true');
    expect(dismiss).toHaveAttribute('aria-disabled', 'true');
    expect(dismiss).not.toBeDisabled();
    expect(screen.getByRole('button', { name: REPAIRED })).toHaveAttribute('aria-busy', 'true');
    expect(reasonBox()).toHaveAttribute('readonly');
    expect(reasonBox()).toHaveValue('held order');
    await user.click(dismiss);
    await user.click(screen.getByRole('button', { name: REPAIRED }));
    expect(posts(mock)).toHaveLength(1);
    gate.resolve(accepted(vessel, held[0].id, held[0].init));
    await waitFor(() => expect(rowButton(2)).toHaveFocus());
    await waitFor(() => expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 1. Updating the list.'));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 1' })).toBeNull());
    expect(posts(mock)).toHaveLength(1);
    expect(rowButton(2)).toHaveFocus();
  });

  // Kills R24, R25 (and R18, R19): a refusal that lands after the remount is shown in the reopened row, which is released for a retry.
  it('T14 a refusal that lands after a remount shows in the reopened row', async () => {
    const user = userEvent.setup();
    const { gate, mock } = await holdOrder(user, [row(1)]);
    await user.click(rowButton(1));
    await openFault(user, 1);
    gate.resolve(json({ detail: 'fault_resolution_not_written' }, 503));
    await waitFor(() => expect(orderResult().textContent).toBe('The order was not written, so the fault is still open. Try again.'));
    expect(screen.getByRole('button', { name: DISMISS })).not.toHaveAttribute('aria-busy');
    expect(reasonBox()).not.toHaveAttribute('readonly');
    expect(reasonBox()).toHaveValue('held order');
    expect(rowButton(1)).toHaveFocus();
    expect(posts(mock)).toHaveLength(1);
  });

  // Kills R21, R22, R20 (moved-on row) and R22 (lost row): the order's landing moves focus only from its own row or from nowhere.
  it.each([
    { name: 'the Captain moved to another fault' },
    { name: 'focus was lost' },
  ])('T15 the order lands after $name', async ({ name }) => {
    const user = userEvent.setup();
    const { gate, held, vessel } = await holdOrder(user, [row(1), row(2), row(3)]);
    if (name === 'focus was lost') {
      (document.activeElement as HTMLElement).blur();
      expect(document.body).toHaveFocus();
    } else {
      await openFault(user, 3);
      expect(screen.getByRole('button', { name: DISMISS })).not.toHaveAttribute('aria-busy');
      await user.type(reasonBox(), 'next reason');
      expect(reasonBox()).toHaveValue('next reason');
    }
    gate.resolve(accepted(vessel, held[0].id, held[0].init));
    await waitFor(() => expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 1. Updating the list.'));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 1' })).toBeNull());
    if (name === 'focus was lost') expect(rowButton(2)).toHaveFocus();
    else expect(reasonBox()).toHaveFocus();
  });

  // Kills R17: the hook itself refuses a second order for a fault already in flight.
  it('T16 the hook refuses a second order for a fault already in flight', async () => {
    const gate = deferred<Response>();
    const held: { id: string; init: RequestInit }[] = [];
    const vessel: Vessel = { rows: [row(1)], post: (id, init) => { held.push({ id, init }); return gate.promise; } };
    const mock = serve(vessel);
    const { result } = renderHook(() => useFaultReports(true));
    await waitFor(() => expect(result.current.resource.status).toBe('ready'));
    const id = row(1).id;
    let first!: Promise<FaultResolutionOutcome>;
    let second!: Promise<FaultResolutionOutcome>;
    act(() => {
      first = result.current.resolve(id, 'dismissed', 'held order');
      second = result.current.resolve(id, 'repaired', 'another reason');
    });
    expect(posts(mock)).toHaveLength(1);
    expect(await second).toEqual({ kind: 'in_flight' });
    expect(result.current.orders.get(id)).toEqual({ reason: 'held order', outcome: null });
    gate.resolve(accepted(vessel, held[0].id, held[0].init));
    let landed!: FaultResolutionOutcome;
    await act(async () => { landed = await first; });
    expect(landed).toEqual({ kind: 'resolved', status: 'dismissed' });
    expect(result.current.orders.has(id)).toBe(false);
    expect(posts(mock)).toHaveLength(1);
  });

  // Kills R26, R27, R30, R31: a Faults section remount in flight still moves focus to the neighbour and shows the notice.
  it('T17 a section remount in flight keeps the focus move and the notice', async () => {
    const user = userEvent.setup();
    const { gate, held, vessel, mock } = await holdOrder(user, [row(1), row(2)]);
    await user.click(faultsSection());
    expect(screen.queryByRole('button', { name: DISMISS })).toBeNull();
    await user.click(faultsSection());
    const dismiss = await screen.findByRole('button', { name: DISMISS });
    expect(dismiss).toHaveAttribute('aria-busy', 'true');
    dismiss.focus();
    expect(dismiss).toHaveFocus();
    gate.resolve(accepted(vessel, held[0].id, held[0].init));
    await waitFor(() => expect(rowButton(2)).toHaveFocus());
    await waitFor(() => expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 1. Updating the list.'));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Behavior failure 1' })).toBeNull());
    expect(rowButton(2)).toHaveFocus();
    expect(posts(mock)).toHaveLength(1);
    await user.click(faultsSection());
    await user.click(faultsSection());
    expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 1. Updating the list.');
    expect(faultsSection()).toHaveFocus();
  });

  // Kills R27, R28, R31 (and R26 through the dead list): an order that lands while the section is collapsed moves no focus and shows its notice when the section reopens.
  it.each([
    { name: 'focus on the section disclosure', lost: false },
    { name: 'focus lost', lost: true },
  ])('T18 an order that lands while the section is collapsed moves no focus and shows its notice on reopening ($name)', async ({ lost }) => {
    const user = userEvent.setup();
    const { gate, held, vessel, mock } = await holdOrder(user, [row(1), row(2)]);
    await user.click(faultsSection());
    if (lost) (document.activeElement as HTMLElement).blur();
    if (lost) expect(document.body).toHaveFocus();
    gate.resolve(accepted(vessel, held[0].id, held[0].init));
    await waitFor(() => expect(faultsSection()).toHaveAccessibleName('Faults (1)'));
    if (lost) expect(document.body).toHaveFocus(); else expect(faultsSection()).toHaveFocus();
    await user.click(faultsSection());
    expect(orderStatus()).toHaveTextContent('Fault dismissed: Behavior failure 1. Updating the list.');
    expect(screen.queryByRole('button', { name: 'Behavior failure 1' })).toBeNull();
    expect(posts(mock)).toHaveLength(1);
  });

  // Kills R29: a list read with no faults left clears the notice, so it does not reappear over a later, unrelated fault.
  it('T19 a list read with no faults left clears the notice', async () => {
    const user = userEvent.setup();
    const vessel: Vessel = { rows: [row(1)] };
    serve(vessel);
    const view = mount();
    await openFault(user, 1);
    await give(user, 'noise', DISMISS);
    await screen.findByText('No activity');
    vessel.rows = [row(2)];
    view.rerender(<BridgePanel open={false} onClose={() => {}} />);
    view.rerender(<BridgePanel open onClose={() => {}} />);
    await screen.findByRole('button', { name: 'Behavior failure 2' });
    expect(orderStatus().textContent).toBe('');
  });
});
