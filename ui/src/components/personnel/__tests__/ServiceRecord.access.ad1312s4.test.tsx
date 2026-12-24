/**
 * AD-1312 S4 (S4-D1, S4-D5, S4-D6, S4-D7), section 6.5: the Service Record's ambient-vision draft, its pending capability requests and
 * its trust row. `fetch` is stubbed per exact URL with real `Response` objects, so the reads, the route, the method, the headers and the
 * body are what the ship would receive, in the order it would receive them. Presses and keys go through user-event; a held answer is a
 * promise the case settles inside `act`. A case that mounts a card sets `useStore` (the capability resource and its decision
 * feedback) and `useSettingsStore`, and the `afterEach` restores both, so no case leaves a store behind.
 */
import { Profiler } from 'react';
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import ServiceRecord from '../ServiceRecord';
import { shipDoes, W7B_VISION_UNTYPED, type AccessDraft } from '../../crew/accessDraft';
import { useStore } from '../../../store/useStore';
import { useSettingsStore } from '../../../store/useSettingsStore';
import type { ApprovalPayload, CapabilityApprovalView, CapabilityDecisionFeedback } from '../../../store/types';
import { resourceMessage, type ResourceState } from '../../../utils/resourceState';

const initialSettings = useSettingsStore.getState();

function resetStores(): void {
  useStore.getState().cancelPendingApprovals();
  const initial = useStore.getInitialState();
  useStore.setState({
    approvalResources: initial.approvalResources, approvalPoll: initial.approvalPoll,
    approvalControllers: { capability: null, skill: null }, approvalIssuedSeq: { capability: 0, skill: 0 },
    approvalAppliedSeq: { capability: 0, skill: 0 }, approvalRequestSeq: 0, pendingApprovals: [],
    decidedApprovals: new Set(), capabilityDecidingIds: new Set(), capabilityDecisionFeedback: new Map(),
    capabilityDecisionRevision: 0, capabilityApprovalEpoch: 0, liveRepairEpoch: 0,
  });
  useSettingsStore.setState({ loaded: initialSettings.loaded, loading: initialSettings.loading, snapshot: initialSettings.snapshot });
}

afterEach(() => {
  cleanup();
  resetStores();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

type Reply = () => Response | Promise<Response>;
interface Call { url: string; method: string; headers: unknown; body: string | null }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** The ship: each exact URL answers its scripted replies in order (the last one repeats); a POST answers `write`; an unscripted read answers 404. */
function ship(reads: Record<string, Array<object | Reply>>, write: Reply = () => json({ ok: true })): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const call: Call = {
      url: String(input), method: init?.method ?? 'GET', headers: init?.headers, body: typeof init?.body === 'string' ? init.body : null,
    };
    calls.push(call);
    if (call.method === 'POST') return write();
    const queue = reads[call.url];
    if (queue === undefined) return json({ detail: 'not stubbed' }, 404);
    const at = served.get(call.url) ?? 0;
    served.set(call.url, at + 1);
    const answer = queue[Math.min(at, queue.length - 1)];
    return typeof answer === 'function' ? (answer as Reply)() : json(answer);
  }));
  return calls;
}

const record = (id: string, over: Record<string, unknown> = {}): Record<string, unknown> => ({
  agent_id: id, callsign: id === 'yeo-1' ? 'Yeo' : id, vision_capable: false, ...over,
});

/** Every read the Service Record makes for one crew member; `records` scripts its record reads in order. */
const reads = (id: string, records: Array<object | Reply>): Record<string, Array<object | Reply>> => ({
  [`/api/crew/${id}/record`]: records,
  [`/api/crew/${id}/tools`]: [{ agent_id: id, certifications: [], count: 0 }],
  [`/api/crew/${id}/standing-orders`]: [{ agent_id: id, agent_type: 'yeoman', tiers: [] }],
  [`/api/agent/${id}/capabilities`]: [{ tools: [], skills: [], mesh_intents: [] }],
  [`/api/crew/${id}/skills`]: [{ agent_id: id, skills: [], count: 0 }],
  '/api/skills/registry': [{ skills: [] }],
});

const SUMMARY = { agent_id: 'yeo-1', agent_type: 'yeoman', callsign: 'Yeo', post: 'Yeoman', department: 'ops', rank: 'ensign' };
const recordUrl = '/api/crew/yeo-1/record';
const setUrl = '/api/agent/yeo-1/vision-capability/set';

const mount = (summary: typeof SUMMARY | null = SUMMARY, active = true): ReturnType<typeof render> => (
  render(<ServiceRecord agentId="yeo-1" summary={summary} active={active} />)
);
const visionState = (): Promise<HTMLElement> => screen.findByTestId('sr-vision-state');
const strip = (): HTMLElement => screen.getByTestId('sr-vision-draft');
const applyButton = (): HTMLElement => screen.getByTestId('sr-vision-draft-confirm');
const discardButton = (): HTMLElement => screen.getByTestId('sr-vision-draft-cancel');
const draftTexts = (): Array<string | null> => Array.from(strip().querySelectorAll('dd'), (node) => node.textContent);
const valueOf = (label: string): string | null => screen.getByText(label).nextElementSibling?.textContent ?? null;
const callsTo = (calls: Call[], url: string, method = 'GET'): Call[] => calls.filter((call) => call.url === url && call.method === method);

/** What shipDoes says for a vision draft of one crew type: the sentence W7 names its type in, built by the pure module. */
const visionDoes = (agentType: string): string => shipDoes({
  agentId: 'yeo-1', callsign: 'Yeo', itemId: 'vision', itemName: 'Ambient vision', rowKey: 'vision', from: 'false',
  fromText: 'Off', sourceText: 'Source not reported', kind: 'vision', enabled: true, agentType,
} satisfies AccessDraft);

const requestRow = (id: string, agentId: string, over: Partial<CapabilityApprovalView> = {}): CapabilityApprovalView => ({
  id, agent_id: agentId, kind: 'grant', target: `tool-for-${agentId}`, created_at: 10, rationale: `${agentId} needs it`, work_item_id: null,
  status: 'pending', decided_at: null, decided_by: '', decision_reason: '', payload: null, can_retry_fulfilment: false, ...over,
});
// A decided request kept as feedback only: its row has left the queue, and the entry still names its crew member.
const feedbackFor = (id: string, agentId: string): CapabilityDecisionFeedback => ({
  outcome: { request: requestRow(id, agentId, { status: 'denied', decided_at: 20, decided_by: 'captain', decision_reason: 'no' }), fulfilled: false },
  standingRequested: false,
});
const queueResource = (requests: CapabilityApprovalView[], over: Partial<ResourceState<ApprovalPayload>> = {}): ResourceState<ApprovalPayload> => ({
  identity: 'capability', status: 'ready', data: { view: 'actionable', requests }, refreshing: false, stale: false, observedAt: 1,
  lastSuccess: 'ready', retryable: false, ...over,
});
const seed = (resource: ResourceState<ApprovalPayload>, feedback: Array<[string, CapabilityDecisionFeedback]> = []): void => {
  useStore.setState({
    approvalResources: { ...useStore.getState().approvalResources, capability: resource },
    capabilityDecisionFeedback: new Map(feedback),
  });
};
const KIRK = { agent_id: 'kirk', agent_type: 'captain', callsign: 'Kirk' };
const mountKirk = (): ReturnType<typeof render> => render(<ServiceRecord agentId="kirk" summary={KIRK} />);
const requestsStatus = (): HTMLElement => screen.getByRole('status', { name: 'Pending capability requests status' });
function pendingMarks(button: HTMLElement): void {
  expect(button).not.toBeDisabled();
  expect(button).toHaveAttribute('aria-disabled', 'true');
  expect(button).toHaveAttribute('aria-busy', 'true');
}
function held(): { promise: Promise<Response>; release: (response: Response) => void } {
  let release!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { release = complete; });
  return { promise, release };
}

describe('Service Record access (AD-1312 S4, 6.5)', () => {
  it('6.5-1 Grant… opens sr-vision-draft with W7 naming yeoman; Apply reads the record, POSTs today\'s body, reads it again; the state reads the re-read and focus is on the opener', async () => {
    const user = userEvent.setup();
    const calls = ship(reads('yeo-1', [record('yeo-1'), record('yeo-1'), record('yeo-1', { vision_capable: true })]));
    mount();
    // Premise: the record read on mount settled, so the row says Off and its opener offers Grant….
    expect((await visionState()).textContent).toBe('Off');
    const opener = screen.getByTestId('sr-vision-toggle');
    expect(opener.textContent).toBe('Grant…');
    expect(screen.queryByTestId('sr-vision-draft')).toBeNull();

    await user.click(opener);
    expect(opener.getAttribute('aria-expanded')).toBe('true');
    expect(Array.from(strip().querySelectorAll('dt'), (node) => node.textContent))
      .toEqual(['Crew member', 'Item', 'Now', 'Change', 'Source', 'What the ship does']);
    const does = visionDoes('yeoman');
    expect(does).toContain('yeoman');
    expect(draftTexts()).toEqual(['Yeo', 'Ambient vision (camera and screen access)', 'Off', 'Granted', 'Source not reported', does]);
    expect(document.activeElement).toBe(discardButton());

    const before = calls.length;
    await user.click(applyButton());
    await waitFor(() => expect(screen.getByTestId('sr-vision-state').textContent).toBe('Granted'));
    const sent = calls.slice(before);
    expect(sent.map((call) => `${call.method} ${call.url}`)).toEqual([`GET ${recordUrl}`, `POST ${setUrl}`, `GET ${recordUrl}`]);
    expect(Object.fromEntries(new Headers(sent[1].headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
    expect(sent[1].body).toBe('{"enabled":true,"reason":"Captain granted ambient vision"}');
    expect(screen.getByTestId('sr-vision-draft-outcome').textContent).toBe('Applied. The ship now reports: Granted.');
    expect(screen.queryByTestId('sr-vision-draft')).toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('sr-vision-toggle'));
  });

  it('6.5-2 a summary whose agent_type is empty gives W7B', async () => {
    const user = userEvent.setup();
    ship(reads('yeo-1', [record('yeo-1')]));
    mount({ ...SUMMARY, agent_type: '' });
    await visionState();

    await user.click(screen.getByTestId('sr-vision-toggle'));
    expect(draftTexts()[5]).toBe(W7B_VISION_UNTYPED);
    // Premise: with a type the same line names it, so the empty type is what changed the sentence.
    expect(visionDoes('yeoman')).not.toBe(W7B_VISION_UNTYPED);
  });

  it('6.5-3 a fresh record with a different vision_capable sends no POST: the draft is stale, Apply is aria-disabled and Discard has focus', async () => {
    const user = userEvent.setup();
    const calls = ship(reads('yeo-1', [record('yeo-1'), record('yeo-1', { vision_capable: true })]));
    mount();
    await visionState();
    await user.click(screen.getByTestId('sr-vision-toggle'));
    // Premise: while the draft matches what the ship reports, nothing says stale and Apply is available.
    expect(screen.queryByTestId('sr-vision-draft-stale')).toBeNull();
    expect(applyButton().hasAttribute('aria-disabled')).toBe(false);

    await user.click(applyButton());
    await waitFor(() => expect(screen.getByTestId('sr-vision-draft-stale')).toBeInTheDocument());
    expect(callsTo(calls, setUrl, 'POST')).toHaveLength(0);
    expect(screen.getByTestId('sr-vision-draft-stale').textContent).toBe('Now Granted; this draft was made from Off.');
    expect(applyButton().getAttribute('aria-disabled')).toBe('true');
    expect(document.activeElement).toBe(discardButton());
    expect(screen.getByTestId('sr-vision-state').textContent).toBe('Granted');
  });

  it("6.5-4 the section lists exactly Kirk's requests, his queue row and his feedback-only id, under the R4 header; another member's, the system's and another member's feedback-only id are not listed", async () => {
    ship(reads('kirk', [record('kirk')]));
    seed(
      queueResource([requestRow('r-kirk', 'kirk'), requestRow('r-spock', 'spock'), requestRow('r-system', 'system')]),
      [['f-kirk', feedbackFor('f-kirk', 'kirk')], ['f-spock', feedbackFor('f-spock', 'spock')]],
    );
    // Premise: the store holds all five ids, Spock's feedback-only id among them, so the filter is what leaves them out.
    expect(useStore.getState().approvalResources.capability.data?.requests.map((row) => row.id)).toEqual(['r-kirk', 'r-spock', 'r-system']);
    expect(useStore.getState().capabilityDecisionFeedback.has('f-spock')).toBe(true);

    mountKirk();
    const section = await screen.findByTestId('sr-section-requests');
    expect(screen.getByRole('region', { name: 'Pending capability requests' })).toBe(section);
    expect(within(section).getByText('Pending Capability Requests')).toBeInTheDocument();
    expect(within(section).getByLabelText('Capability request r-kirk')).toBeInTheDocument();
    expect(within(section).getByLabelText('Request f-kirk status')).toBeInTheDocument();
    expect(section.querySelectorAll('[data-testid="capability-request-card"], [data-testid="capability-decision-feedback"]')).toHaveLength(2);
    for (const other of ['Capability request r-spock', 'Capability request r-system', 'Request f-spock status']) {
      expect(within(section).queryByLabelText(other), other).toBeNull();
    }
    expect(section.textContent).not.toContain('r-spock');
    expect(section.textContent).not.toContain('f-spock');
    expect(section.textContent).not.toContain('r-system');
  });

  it('6.5-5 no row for Kirk on a ready resource says R1; a failed resource says its status; a stale or refreshing one appends R2; R3 is present in each', async () => {
    ship(reads('kirk', [record('kirk')]));
    seed(queueResource([requestRow('r-spock', 'spock')]));
    mountKirk();
    const R1 = 'No pending capability requests for this crew member.';
    const R2 = ' Showing last-known requests; current count unknown.';
    const R3 = 'Requests filed by the system or under another name are not listed here.';
    await screen.findByTestId('sr-section-requests');
    expect(requestsStatus().textContent).toBe(R1);
    expect(screen.getByTestId('sr-requests-note').textContent).toBe(R3);

    act(() => { seed(queueResource([requestRow('r-spock', 'spock')], { status: 'failed', retryable: true })); });
    expect(requestsStatus().textContent).toBe(resourceMessage('failed'));
    expect(screen.getByTestId('sr-requests-note').textContent).toBe(R3);

    act(() => { seed(queueResource([requestRow('r-spock', 'spock')], { status: 'unavailable', stale: true, retryable: true })); });
    expect(requestsStatus().textContent).toBe(`${resourceMessage('unavailable')}${R2}`);
    expect(screen.getByTestId('sr-requests-note').textContent).toBe(R3);

    act(() => { seed(queueResource([requestRow('r-spock', 'spock')], { refreshing: true })); });
    expect(requestsStatus().textContent).toBe(`${R1}${R2}`);
    expect(screen.getByTestId('sr-requests-note').textContent).toBe(R3);
  });

  it('6.5-6 a card that retires while focus is in it moves focus to the Pending capability requests region', async () => {
    // Leg 1: the Captain's decision goes through the real card and store. The ship answers the decision 404, because the request has
    // left the queue; the store reads the queue again, finds no such request and no feedback, and the card retires with focus in it.
    let decided = false;
    const calls = ship({
      ...reads('kirk', [record('kirk')]),
      '/api/capability-requests/actionable': [() => json({ view: 'actionable', requests: decided ? [] : [requestRow('r-kirk', 'kirk')] })],
    }, () => {
      decided = true;
      return json({ detail: 'gone' }, 404);
    });
    await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); });
    expect(useStore.getState().approvalResources.capability.status).toBe('ready');

    mountKirk();
    const user = userEvent.setup();
    const section = await screen.findByTestId('sr-section-requests');
    await user.click(within(section).getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(within(section).queryByTestId('capability-request-card')).toBeNull());
    expect(callsTo(calls, '/api/capability-requests/r-kirk/decide', 'POST')).toHaveLength(1);
    expect(useStore.getState().capabilityDecisionFeedback.has('r-kirk')).toBe(false);
    expect(screen.queryByLabelText('Request r-kirk status')).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Pending capability requests' }));
    cleanup();
    resetStores();

    // Leg 2: the queue drops the request with no feedback (a refresh from outside), so the card unmounts with focus in it.
    let absent = false;
    ship({
      ...reads('kirk', [record('kirk')]),
      '/api/capability-requests/actionable': [() => json({ view: 'actionable', requests: absent ? [] : [requestRow('r-kirk', 'kirk')] })],
    });
    await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); });
    expect(useStore.getState().approvalResources.capability.status).toBe('ready');

    mountKirk();
    const section2 = await screen.findByTestId('sr-section-requests');
    const approve = within(section2).getByRole('button', { name: 'Approve' });
    act(() => { approve.focus(); });
    // Premise: focus is in the card before it retires.
    expect(document.activeElement).toBe(approve);

    absent = true;
    await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); });
    expect(within(section2).queryByTestId('capability-request-card')).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Pending capability requests' }));
  });

  it('6.5-7 a record with trust 0 reads 0% under the P1 caption; a record without trust reads Not reported', async () => {
    ship(reads('yeo-1', [record('yeo-1', { trust: 0 })]));
    mount();
    await screen.findByText('Episodes');
    expect(valueOf('Trust score (reported)')).toBe('0%');
    expect(screen.getByTestId('sr-trust-caption').textContent).toBe('The ship sends a number whether or not trust was measured.');
    cleanup();

    ship(reads('yeo-1', [record('yeo-1')]));
    mount();
    await screen.findByText('Episodes');
    expect(valueOf('Trust score (reported)')).toBe('Not reported');
    expect(screen.getByTestId('sr-trust-caption').textContent).toBe('The ship sends a number whether or not trust was measured.');
  });

  it('6.5-8 rerendering with active={false} removes an open vision draft during render, and active again shows none', async () => {
    const user = userEvent.setup();
    ship(reads('yeo-1', [record('yeo-1')]));
    const log: boolean[] = [];
    const element = (active: boolean): React.JSX.Element => (
      <Profiler id="service-record" onRender={() => { log.push(document.querySelector('[data-testid="sr-vision-draft"]') !== null); }}>
        <ServiceRecord agentId="yeo-1" summary={SUMMARY} active={active} />
      </Profiler>
    );
    const view = render(element(true));
    await visionState();
    await user.click(screen.getByTestId('sr-vision-toggle'));
    // Premise: the strip was on screen in the last committed render.
    expect(log[log.length - 1]).toBe(true);
    const committed = log.length;

    view.rerender(element(false));
    expect(log.length).toBeGreaterThan(committed);
    expect(log.slice(committed).every((present) => !present)).toBe(true);
    expect(screen.queryByTestId('sr-vision-draft')).toBeNull();

    view.rerender(element(true));
    expect(screen.queryByTestId('sr-vision-draft')).toBeNull();
    // The opener still works after the close and reopen.
    await user.click(screen.getByTestId('sr-vision-toggle'));
    expect(strip()).toBeInTheDocument();
  });

  it.each([
    { leg: '404', answer: () => json({ detail: 'gone' }, 404), target: (): HTMLElement => screen.getByRole('region', { name: 'Pending capability requests' }) },
    {
      leg: 'success',
      answer: () => json({ request: { ...requestRow('r-kirk', 'kirk'), status: 'fulfilled', decided_at: 20, decided_by: 'captain' }, fulfilled: true }),
      target: (): HTMLElement => screen.getByLabelText('Request r-kirk status'),
    },
  ])('S1 a card whose decision is held keeps focus on Approve with Approve and Deny busy, then focus lands on its target ($leg)', async ({ answer, target }) => {
    // The ship answers the decision only when the case releases it, so the card is observed with its decision in flight.
    const post = held();
    let decided = false;
    const calls = ship({
      ...reads('kirk', [record('kirk')]),
      '/api/capability-requests/actionable': [() => json({ view: 'actionable', requests: decided ? [] : [requestRow('r-kirk', 'kirk')] })],
    }, () => post.promise);
    await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); });
    expect(useStore.getState().approvalResources.capability.status).toBe('ready');

    mountKirk();
    const user = userEvent.setup();
    const section = await screen.findByTestId('sr-section-requests');
    const approve = within(section).getByRole('button', { name: 'Approve' });
    act(() => { approve.focus(); });
    await user.keyboard('{Enter}');
    await waitFor(() => expect(callsTo(calls, '/api/capability-requests/r-kirk/decide', 'POST')).toHaveLength(1));
    expect(document.activeElement).toBe(approve);
    pendingMarks(approve);
    pendingMarks(within(section).getByRole('button', { name: 'Deny' }));

    decided = true;
    await act(async () => { post.release(answer()); });
    await waitFor(() => expect(document.activeElement).toBe(target()));
  });
});
