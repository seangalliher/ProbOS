import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { BridgePanel } from '../../BridgePanel';
import { useStore } from '../../../store/useStore';
import type { FaultDetailPayload, FaultList } from '../../../hooks/useFaultReports';
import fixture from '../../../../e2e/fixtures/ad1207-faults.json';

const BASE = fixture.pending.list as FaultList;
const DETAIL = fixture.pending.detail as FaultDetailPayload;
const HEADLINE = BASE.faults[0].summary;
const FAULT_ID = BASE.faults[0].id;
const THREAD = {
  id: 'thread-1', title: 'Hull integrity review', author_callsign: 'LaForge',
  locked: false, reply_count: 3, channel_name: 'engineering',
};
const SETTINGS = { dm_min_rank: 'ensign', recreation_min_rank: 'lieutenant' };
const SERVICES = { services: [{ name: 'Ward Room', status: 'online' }] };

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

type User = ReturnType<typeof userEvent.setup>;
type Reply = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined;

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
    communicationsSettings: initial.communicationsSettings,
    communicationsReadNote: initial.communicationsReadNote,
    communicationsRankChanges: initial.communicationsRankChanges,
  });
}

/** The Bridge's reads, answered. `taken` may answer a request itself (a promise holds it). */
function transport(taken: Reply = () => undefined) {
  const mock = vi.fn<typeof fetch>().mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://test');
    const reply = taken(url, init);
    if (reply) return reply;
    if (url.pathname === '/api/faults') return json(BASE);
    if (url.pathname.startsWith('/api/faults/')) return json(DETAIL);
    if (url.pathname.startsWith('/api/capability-requests')) return json({ view: 'actionable', requests: [] });
    if (url.pathname.startsWith('/api/skill-requests')) return json({ requests: [] });
    if (url.pathname === '/api/wardroom/activity') return json({ threads: [THREAD] });
    if (url.pathname === '/api/system/communications/settings') return json(SETTINGS);
    if (url.pathname === '/api/system/services') return json(SERVICES);
    return json([]);
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

/** A request to `pathname` that stays in flight until `release` is called. */
function hold(pathname: string, body: unknown = {}) {
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  const taken: Reply = url => (url.pathname === pathname ? gate.then(() => json(body)) : undefined);
  return { taken, release };
}

const requestsTo = (mock: ReturnType<typeof transport>, pathname: string) =>
  mock.mock.calls.filter(([input]) => new URL(String(input), 'http://test').pathname === pathname);

function mount(onClose: () => void = () => {}) {
  return render(<BridgePanel open onClose={onClose} />);
}

/** Opens a station through its disclosure and returns the body it controls. */
async function openStation(user: User, name: RegExp): Promise<HTMLElement> {
  const disclosure = await screen.findByRole('button', { name });
  await user.click(disclosure);
  return document.getElementById(disclosure.getAttribute('aria-controls')!)!;
}

beforeEach(resetBridge);
afterEach(() => {
  cleanup();
  resetBridge();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('AD-1202 1b the System, Communications and Faults stations', () => {
  it('Shutdown sits in a group named Shutdown; its reason is named Reason (optional) by a visible label; the placeholder stays', async () => {
    transport();
    mount();

    const group = await screen.findByRole('group', { name: 'Shutdown' });
    const reason = within(group).getByRole('textbox', { name: 'Reason (optional)' });
    const label = within(group).getByText('Reason (optional)');
    expect(label.tagName).toBe('LABEL');
    expect(label).toHaveAttribute('for', reason.id);
    expect(label).toBeVisible();
    expect(reason).toHaveAttribute('placeholder', 'Shutdown reason...');
    expect(within(group).getByRole('button', { name: 'SHUTDOWN' })).toBeVisible();
  });

  it('the first activation arms without a request; blur disarms', async () => {
    const user = userEvent.setup();
    const mock = transport();
    mount();

    const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    expect(shutdown).toHaveTextContent('CONFIRM');
    expect(shutdown).toHaveFocus();
    expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(0);

    // No timer: the confirm is gone as soon as focus leaves.
    act(() => shutdown.blur());
    expect(shutdown).not.toHaveFocus();
    expect(shutdown).toHaveTextContent('SHUTDOWN');
    expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(0);
  });

  it('Escape while armed disarms and leaves the Bridge open; Escape while unarmed closes it', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    transport();
    mount(onClose);

    const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    expect(shutdown).toHaveTextContent('CONFIRM');

    // `fireEvent` reports false for a cancelled event: the Bridge's lifecycle ignores a handled Escape.
    expect(fireEvent.keyDown(shutdown, { key: 'Escape' })).toBe(false);
    expect(shutdown).toHaveTextContent('SHUTDOWN');
    expect(shutdown).toHaveFocus();
    expect(onClose).not.toHaveBeenCalled();

    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("the second activation posts once in today's shape; while pending the button keeps focus, is busy and ignores a third activation", async () => {
    const user = userEvent.setup();
    const request = hold('/api/system/shutdown');
    const mock = transport(request.taken);
    mount();

    await user.type(await screen.findByRole('textbox', { name: 'Reason (optional)' }), 'Scheduled maintenance');
    const shutdown = screen.getByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    try {
      await user.click(shutdown);

      await waitFor(() => expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1));
      const [url, init] = requestsTo(mock, '/api/system/shutdown')[0];
      expect(String(url)).toBe('/api/system/shutdown');
      expect(init).toEqual(expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ reason: 'Scheduled maintenance' }),
      }));

      expect(shutdown).toHaveAttribute('aria-busy', 'true');
      expect(shutdown).toHaveAttribute('aria-disabled', 'true');
      expect(shutdown).not.toHaveAttribute('disabled');
      expect(shutdown).toHaveFocus();
      await user.click(shutdown);
      await user.keyboard('{Enter}');
      await user.keyboard(' ');
      expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1);
    } finally {
      await act(async () => { request.release(); });
    }
    await waitFor(() => expect(shutdown).not.toHaveAttribute('aria-busy'));
    expect(shutdown).toHaveTextContent('SHUTDOWN');
    expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1);
  });

  it('Refresh service status and the thread lock are icon buttons with centred glyphs', async () => {
    const user = userEvent.setup();
    const mock = transport(url => (url.pathname === `/api/wardroom/threads/${THREAD.id}` ? json({ ...THREAD, locked: true }) : undefined));
    mount();

    await openStation(user, /^Engineering \(/);
    await openStation(user, /^Communications \(/);
    const refresh = await screen.findByRole('button', { name: 'Refresh service status' });
    const lock = await screen.findByRole('button', { name: `Lock thread ${THREAD.title}` });
    expect(refresh).toHaveAttribute('title', 'Refresh service status');
    expect(lock).toHaveAttribute('title', 'Lock thread');
    expect(refresh.style.width).toBe('28px');
    expect(refresh.style.height).toBe('28px');
    for (const control of [refresh, lock]) {
      expect(control.style.textAlign, control.title).toBe('center');
      expect(control.children, control.title).toHaveLength(1);
      const glyph = control.firstElementChild as HTMLElement;
      expect(glyph, control.title).toHaveAttribute('aria-hidden', 'true');
      expect(glyph.style.display, control.title).toBe('contents');
      expect(glyph.querySelector('svg'), control.title).not.toBeNull();
    }

    await user.click(lock);
    const unlock = await screen.findByRole('button', { name: `Unlock thread ${THREAD.title}` });
    expect(unlock).toHaveAttribute('title', 'Unlock thread');
    const [url, init] = requestsTo(mock, `/api/wardroom/threads/${THREAD.id}`)[0];
    expect(String(url)).toBe(`/api/wardroom/threads/${THREAD.id}`);
    expect(init).toEqual(expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ locked: true }) }));
  });

  it('Communications: both rank selects and the search box are named by their visible labels; Search is pending while a search runs and keeps focus', async () => {
    const user = userEvent.setup();
    const request = hold('/api/wardroom/dms/archive', { results: [] });
    const mock = transport(request.taken);
    mount();

    await openStation(user, /^Communications \(/);
    const dm = await screen.findByRole('combobox', { name: 'Minimum rank to DM:' });
    const play = screen.getByRole('combobox', { name: 'Minimum rank to play:' });
    const box = screen.getByRole('textbox', { name: 'Message History Search' });
    const labels = new Map<HTMLElement, string>([
      [dm, 'Minimum rank to DM:'], [play, 'Minimum rank to play:'], [box, 'Message History Search'],
    ]);
    for (const [field, text] of labels) {
      const label = document.getElementById(field.getAttribute('aria-labelledby')!);
      expect(label, text).toHaveTextContent(text);
      expect(label, text).toBeVisible();
    }
    // Each label belongs to its own control: the two settings differ.
    await waitFor(() => expect(play).toHaveValue(SETTINGS.recreation_min_rank));
    expect(dm).toHaveValue(SETTINGS.dm_min_rank);

    await user.type(box, 'warp core');
    const search = screen.getByRole('button', { name: 'Search' });
    try {
      await user.click(search);
      await waitFor(() => expect(requestsTo(mock, '/api/wardroom/dms/archive')).toHaveLength(1));
      expect(String(requestsTo(mock, '/api/wardroom/dms/archive')[0][0])).toBe('/api/wardroom/dms/archive?q=warp%20core');
      expect(search).toHaveAttribute('aria-busy', 'true');
      expect(search).toHaveAttribute('aria-disabled', 'true');
      expect(search).not.toHaveAttribute('disabled');
      expect(search).toHaveFocus();

      await user.click(search);
      expect(requestsTo(mock, '/api/wardroom/dms/archive')).toHaveLength(1);
    } finally {
      await act(async () => { request.release(); });
    }
    await waitFor(() => expect(search).not.toHaveAttribute('aria-busy'));
    expect(search).toHaveTextContent('Search');
    expect(search).toHaveFocus();
  });

  it('Faults: the row is a disclosure that names its evidence only while it is rendered; Refresh is an icon button; Previous and Next keep native disabled', async () => {
    const user = userEvent.setup();
    transport();
    mount();

    const row = await screen.findByRole('button', { name: HEADLINE });
    const evidenceId = `fault-detail-${FAULT_ID}`;
    expect(row).toHaveAttribute('aria-expanded', 'false');
    expect(row).not.toHaveAttribute('aria-controls');
    expect(document.getElementById(evidenceId)).toBeNull();

    await user.click(row);
    expect(await screen.findByRole('region', { name: 'Fault evidence' })).toHaveAttribute('id', evidenceId);
    expect(row).toHaveAttribute('aria-expanded', 'true');
    expect(row).toHaveAttribute('aria-controls', evidenceId);

    await user.click(row);
    expect(row).toHaveAttribute('aria-expanded', 'false');
    expect(row).not.toHaveAttribute('aria-controls');
    expect(document.getElementById(evidenceId)).toBeNull();

    const refresh = screen.getByRole('button', { name: 'Refresh fault reports' });
    expect(refresh).toHaveAttribute('title', 'Refresh fault reports');
    expect(refresh.children).toHaveLength(1);
    const glyph = refresh.firstElementChild as HTMLElement;
    expect(glyph).toHaveAttribute('aria-hidden', 'true');
    expect(glyph.style.display).toBe('contents');
    expect(glyph.querySelector('svg')).not.toBeNull();

    for (const name of ['Previous faults', 'Next faults']) {
      const pager = screen.getByRole('button', { name });
      expect(pager, name).toBeDisabled();
      expect(pager, name).not.toHaveAttribute('aria-disabled');
      expect(pager, name).not.toHaveAttribute('aria-busy');
    }
  });

  it('every M2 control is a shared primitive and every M2 field is named', async () => {
    const user = userEvent.setup();
    transport();
    mount();

    await openStation(user, /^Engineering \(/);
    const communications = await openStation(user, /^Communications \(/);
    await screen.findByRole('button', { name: `Lock thread ${THREAD.title}` });
    await screen.findByRole('button', { name: HEADLINE });
    const scopes = [
      screen.getByRole('region', { name: 'System services' }),
      communications,
      screen.getByTestId('bridge-faults'),
      screen.getByRole('group', { name: 'Shutdown' }),
    ];
    const buttons = scopes.flatMap(scope => [...scope.querySelectorAll('button')]);
    const fields = scopes.flatMap(scope => [...scope.querySelectorAll<HTMLElement>('input, select, textarea')]);

    // The scan reached the controls it claims to cover.
    for (const name of [
      'Refresh service status', `Lock thread ${THREAD.title}`, 'Search', 'Refresh fault reports',
      HEADLINE, 'Previous faults', 'Next faults', 'SHUTDOWN',
    ]) {
      expect(buttons, name).toContain(screen.getByRole('button', { name }));
    }
    expect(fields).toHaveLength(4);

    for (const button of buttons) {
      const name = button.getAttribute('aria-label') ?? button.textContent ?? '';
      expect(button, name).toHaveAttribute('type', 'button');
      expect(button, name).toHaveAttribute('data-hxi-focus');
      expect(button.style.minWidth, name).toBe('24px');
      expect(button.style.minHeight, name).toBe('24px');
    }
    for (const field of fields) {
      const name = field.getAttribute('placeholder') ?? field.tagName;
      expect(field, name).toHaveAccessibleName();
      expect(document.getElementById(field.getAttribute('aria-labelledby')!), name).toBeInTheDocument();
      expect(field, name).toHaveAttribute('data-hxi-focus');
      expect(field.style.minHeight, name).toBe('24px');
    }
  });
});

// BF-1121 (#2034 F39): a thread's row changes only when the vessel's answer says that the thread is as asked; any other
// answer, or none, shows under the row. An OK answer is the thread (src/probos/routers/wardroom.py:317-328).
describe("BF-1121 the Bridge's thread lock shows the vessel's answer", () => {
  const LOCK = `/api/wardroom/threads/${THREAD.id}`;

  afterEach(() => { window.history.replaceState({}, '', '/'); });

  /** Opens Communications with the thread listed as `locked`; `reply` answers the lock's request. */
  async function openThread(user: User, locked: boolean, reply: Reply) {
    const mock = transport((url, init) => {
      if (url.pathname === '/api/wardroom/activity') return json({ threads: [{ ...THREAD, locked }] });
      return url.pathname === LOCK ? reply(url, init) : undefined;
    });
    mount();
    await openStation(user, /^Communications \(/);
    const control = await screen.findByRole('button', { name: `${locked ? 'Unlock' : 'Lock'} thread ${THREAD.title}` });
    return { mock, control };
  }

  const ROWS: Array<[string, boolean, () => Response | Promise<Response>, string]> = [
    ['Lock answered with a reason (404)', false, () => json({ detail: 'Thread not found' }, 404), 'The vessel did not confirm Lock (404: Thread not found).'],
    ['Lock answered with no reason (500)', false, () => new Response('Internal Server Error', { status: 500 }), 'The vessel did not confirm Lock (500). The thread may still have been locked.'],
    ['Lock with no answer', false, () => Promise.reject(new TypeError('Failed to fetch')), 'Lock got no answer from the vessel. The thread may still have been locked.'],
    ['Lock refused by the crew-scope check (401)', false, () => json({ detail: 'missing_or_malformed_authorization' }, 401), 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
    ['Lock answered with a thread that is not locked', false, () => json({ ...THREAD, locked: false }), "The vessel's answer does not say that the thread was locked."],
    ['Unlock answered OK with a body that is not a thread', true, () => new Response('ok'), "The vessel's answer does not say that the thread was unlocked."],
    ['Unlock with no answer', true, () => Promise.reject(new TypeError('Failed to fetch')), 'Unlock got no answer from the vessel. The thread may still have been unlocked.'],
  ];

  it.each(ROWS)('L-B1 %s: the row stays as it was and shows the text', async (_label, locked, reply, text) => {
    const user = userEvent.setup();
    const { mock, control } = await openThread(user, locked, reply);
    await user.click(control);
    expect(requestsTo(mock, LOCK)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-lock-status')).textContent).toBe(text);
    expect(control).toHaveAccessibleName(`${locked ? 'Unlock' : 'Lock'} thread ${THREAD.title}`);
    expect(control).not.toHaveAttribute('aria-busy');
  });

  it('L-B2 while a Lock runs its control is pending, keeps focus and ignores a press, and the earlier text is gone; the row changes with the answer', async () => {
    const user = userEvent.setup();
    const held = hold(LOCK, { ...THREAD, locked: true });
    let calls = 0;
    const { mock, control } = await openThread(user, false, url => {
      calls += 1;
      return calls === 1 ? new Response('Internal Server Error', { status: 500 }) : held.taken(url);
    });
    await user.click(control);
    expect(requestsTo(mock, LOCK)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-lock-status')).textContent).toBe('The vessel did not confirm Lock (500). The thread may still have been locked.');
    try {
      await user.click(control);
      expect(requestsTo(mock, LOCK)).toHaveLength(2);
      expect(control).toHaveAttribute('aria-busy', 'true');
      expect(control).not.toHaveAttribute('disabled');
      expect(control).toHaveFocus();
      expect(control).toHaveAccessibleName(`Lock thread ${THREAD.title}`);
      expect(screen.queryByTestId('bridge-lock-status')).toBeNull();
      await user.click(control);
      expect(requestsTo(mock, LOCK)).toHaveLength(2);
    } finally {
      await act(async () => { held.release(); });
    }
    await waitFor(() => {
      expect(control).toHaveAccessibleName(`Unlock thread ${THREAD.title}`);
      expect(control).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('bridge-lock-status')).toBeNull();
  });

  it.each([
    ['opened with ?token=', '/?token=tok-bf1121', { authorization: 'Bearer tok-bf1121' }],
    ['opened without a token', '/', {}],
  ] as const)('L-B3 a page %s sends one same-origin PATCH with exactly its headers', async (_page, address, authorization) => {
    window.history.replaceState({}, '', address);
    const user = userEvent.setup();
    const { mock, control } = await openThread(user, false, () => json({ ...THREAD, locked: true }));
    await user.click(control);
    expect(requestsTo(mock, LOCK)).toHaveLength(1);
    const [input, init] = requestsTo(mock, LOCK)[0];
    expect(String(input)).toBe(LOCK);
    expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
      method: 'PATCH', body: JSON.stringify({ locked: true }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
      headers: { 'content-type': 'application/json', ...authorization },
    });
    await waitFor(() => expect(control).toHaveAccessibleName(`Unlock thread ${THREAD.title}`));
  });
});

// BF-1116 (#2034 F37, F39): Mark all read, the Bridge's Shutdown and a card's Accept across its move between sections show
// the text for the vessel's answer. Each answer has its route's shape (src/probos/routers/system.py:551-555, :384-438 and
// :558-615), except the row of an answer that cannot be read; a refusal carries FastAPI's {"detail": ...}.
describe('BF-1116 the Bridge\'s writes show the vessel\'s answer', () => {
  const ACK_ALL = '/api/notifications/ack-all';
  const SHUTDOWN = '/api/system/shutdown';
  const noAnswer = (): Promise<Response> => Promise.reject(new TypeError('Failed to fetch'));
  const UNREAD = {
    id: 'unread-1', agent_id: 'engineering-3', agent_type: 'builder', department: 'engineering',
    notification_type: 'info' as const, title: 'Unread notice', detail: '', action_url: '', created_at: 1, acknowledged: false,
  };

  const ACK_ALL_ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['a count of zero', () => json({ acknowledged: 0 }), 'The vessel had no unread notifications to mark.'],
    ['a refusal (503)', () => json({ detail: 'unavailable' }, 503), 'The vessel refused Mark all read (503).'],
    ['no answer', noAnswer, 'Mark all read got no answer from the vessel.'],
    ['a list, not a count', () => json([]), "The vessel's answer to Mark all read could not be read."],
  ];

  it.each(ACK_ALL_ROWS)('B-M1 Mark all read answered with %s shows its text', async (_label, reply, text) => {
    const user = userEvent.setup();
    useStore.setState({ notifications: [UNREAD] });
    const mock = transport(url => (url.pathname === ACK_ALL ? reply() : undefined));
    mount();
    await user.click(await screen.findByRole('button', { name: 'Mark all read' }));
    expect(requestsTo(mock, ACK_ALL)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-ack-all-status')).textContent).toBe(text);
  });

  it('B-M2 Mark all read answered with a count above zero: the answer is read and no text shows', async () => {
    const user = userEvent.setup();
    let sent: Response | undefined;
    useStore.setState({ notifications: [UNREAD] });
    const mock = transport(url => (url.pathname === ACK_ALL ? (sent = json({ acknowledged: 1 })) : undefined));
    mount();
    const markAll = await screen.findByRole('button', { name: 'Mark all read' });
    await user.click(markAll);
    expect(requestsTo(mock, ACK_ALL)).toHaveLength(1);
    expect(sent).toBeDefined();
    await waitFor(() => {
      expect(sent?.bodyUsed).toBe(true);
      expect(markAll).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('bridge-ack-all-status')).toBeNull();
  });

  it('B-P1 after a refused Mark all read, a held one is pending, clears the text and ignores a press; its answer then shows', async () => {
    const user = userEvent.setup();
    const held = hold(ACK_ALL, { acknowledged: 0 });
    let calls = 0;
    useStore.setState({ notifications: [UNREAD] });
    const mock = transport(url => {
      if (url.pathname !== ACK_ALL) return undefined;
      calls += 1;
      return calls === 1 ? json({ detail: 'unavailable' }, 503) : held.taken(url);
    });
    mount();
    const markAll = await screen.findByRole('button', { name: 'Mark all read' });
    await user.click(markAll);
    expect(requestsTo(mock, ACK_ALL)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-ack-all-status')).textContent).toBe('The vessel refused Mark all read (503).');
    try {
      await user.click(markAll);
      expect(requestsTo(mock, ACK_ALL)).toHaveLength(2);
      expect(markAll).toHaveAttribute('aria-busy', 'true');
      expect(screen.queryByTestId('bridge-ack-all-status')).toBeNull();
      await user.click(markAll);
      expect(requestsTo(mock, ACK_ALL)).toHaveLength(2);
    } finally {
      await act(async () => { held.release(); });
    }
    expect((await screen.findByTestId('bridge-ack-all-status')).textContent).toBe('The vessel had no unread notifications to mark.');
  });

  const SHUTDOWN_ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['acceptance', () => json({ status: 'shutting_down', reason: '' }), 'The vessel accepted the shutdown request.'],
    ['a refusal (500)', () => json({ detail: 'Internal Server Error' }, 500), 'The vessel refused the shutdown request (500).'],
    ['no answer', noAnswer, 'The shutdown request got no answer from the vessel.'],
  ];

  it.each(SHUTDOWN_ROWS)("B-S1 the Bridge's Shutdown answered with %s shows its text", async (_label, reply, text) => {
    const user = userEvent.setup();
    const mock = transport(url => (url.pathname === SHUTDOWN ? reply() : undefined));
    mount();
    const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    await user.click(shutdown);
    await waitFor(() => expect(requestsTo(mock, SHUTDOWN)).toHaveLength(1));
    expect((await screen.findByTestId('bridge-shutdown-status')).textContent).toBe(text);
  });

  it('B-S2 a second shutdown request clears the earlier text while it runs; its answer then shows', async () => {
    const user = userEvent.setup();
    let release: ((response: Response) => void) | undefined;
    let calls = 0;
    const mock = transport(url => {
      if (url.pathname !== SHUTDOWN) return undefined;
      calls += 1;
      return calls === 1 ? json({ detail: 'Internal Server Error' }, 500) : new Promise<Response>(resolve => { release = resolve; });
    });
    mount();
    const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    await user.click(shutdown);
    await waitFor(() => expect(requestsTo(mock, SHUTDOWN)).toHaveLength(1));
    expect((await screen.findByTestId('bridge-shutdown-status')).textContent).toBe('The vessel refused the shutdown request (500).');
    try {
      await user.click(shutdown);
      await user.click(shutdown);
      await waitFor(() => expect(requestsTo(mock, SHUTDOWN)).toHaveLength(2));
      expect(shutdown).toHaveAttribute('aria-busy', 'true');
      expect(screen.queryByTestId('bridge-shutdown-status')).toBeNull();
    } finally {
      await act(async () => { release?.(json({ status: 'shutting_down', reason: '' })); });
    }
    expect((await screen.findByTestId('bridge-shutdown-status')).textContent).toBe('The vessel accepted the shutdown request.');
  });

  // A card's Accept across the vessel's acknowledgement, which moves the card from Attention to Notifications.
  const ACTION = {
    id: 'action-1', agent_id: 'engineering-3', agent_type: 'builder', department: 'engineering',
    notification_type: 'action_required' as const, title: 'Action notice', detail: '', action_url: '', created_at: 1,
    acknowledged: false, suggested_action: { label: 'Do it', intent: 'direct_message' },
  };
  const ACCEPT = '/api/notifications/action-1/accept';
  const NO_RESPONDER = { dispatched: true, intent: 'direct_message', responders: 0 };
  /** The vessel's acknowledgement: the card leaves Attention for Notifications, which mounts a new card. */
  function acknowledge(): void {
    act(() => { useStore.setState({ notifications: [{ ...ACTION, acknowledged: true }] }); });
  }

  it('B-R1 an Accept answered before the vessel acknowledges keeps its text on the moved card, whose Notifications section opens; the text goes with the notification', async () => {
    const user = userEvent.setup();
    useStore.setState({ notifications: [ACTION] });
    const mock = transport(url => (url.pathname === ACCEPT ? json(NO_RESPONDER) : undefined));
    mount();
    await user.click(await screen.findByTestId('notification-accept'));
    expect(requestsTo(mock, ACCEPT)).toHaveLength(1);
    expect((await screen.findByTestId('notification-write-status')).textContent).toBe('The action was sent; no agent responded.');
    acknowledge();
    expect(screen.queryByRole('button', { name: /^Attention \(/ })).toBeNull();
    expect(screen.getByRole('button', { name: /^Notifications \(/ })).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByTestId('notification-write-status').textContent).toBe('The action was sent; no agent responded.');
    act(() => { useStore.setState({ notifications: [] }); });
    act(() => { useStore.setState({ notifications: [ACTION] }); });
    expect(screen.getByTestId('notification-accept')).toBeInTheDocument();
    expect(screen.queryByTestId('notification-write-status')).toBeNull();
  });

  it('B-R2 an Accept the vessel acknowledges before it answers keeps the moved card pending; its text then shows on the moved card', async () => {
    const user = userEvent.setup();
    const held = hold(ACCEPT, NO_RESPONDER);
    useStore.setState({ notifications: [ACTION] });
    const mock = transport(held.taken);
    mount();
    try {
      await user.click(await screen.findByTestId('notification-accept'));
      expect(requestsTo(mock, ACCEPT)).toHaveLength(1);
      acknowledge();
      expect(screen.queryByRole('button', { name: /^Attention \(/ })).toBeNull();
      expect(await screen.findByTestId('notification-accept')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await act(async () => { held.release(); });
    }
    expect((await screen.findByTestId('notification-write-status')).textContent).toBe('The action was sent; no agent responded.');
    expect(screen.getByTestId('notification-accept')).not.toHaveAttribute('aria-busy');
  });

  it('B-R3 an Accept whose notification leaves the list before it answers leaves no write behind: the notification comes back with no text and not pending', async () => {
    const user = userEvent.setup();
    const sent = json(NO_RESPONDER);
    let release: ((response: Response) => void) | undefined;
    useStore.setState({ notifications: [ACTION] });
    const mock = transport(url => (url.pathname === ACCEPT ? new Promise<Response>(resolve => { release = resolve; }) : undefined));
    mount();
    const accept = await screen.findByTestId('notification-accept');
    try {
      await user.click(accept);
      expect(requestsTo(mock, ACCEPT)).toHaveLength(1);
      expect(accept).toHaveAttribute('aria-busy', 'true');
      act(() => { useStore.setState({ notifications: [] }); });
      expect(screen.queryByTestId('notification-accept')).toBeNull();
    } finally {
      await act(async () => { release?.(sent); });
    }
    // No card shows the write now, so the case waits for its answer to be read.
    await waitFor(() => expect(sent.bodyUsed).toBe(true));
    act(() => { useStore.setState({ notifications: [ACTION] }); });
    expect(screen.getByTestId('notification-accept')).not.toHaveAttribute('aria-busy');
    expect(screen.queryByTestId('notification-write-status')).toBeNull();
  });

  // BF-1118 (#2034): both writes send the page's `?token=` as their bearer, and each answer of `require_crew_scope`
  // (src/probos/routers/auth.py:53, :68, :72) shows the crew-scope words.
  describe.each([
    ['Mark all read', {
      path: ACK_ALL,
      statusId: 'bridge-ack-all-status',
      init: { method: 'POST' },
      ownHeaders: {},
      reply: { acknowledged: 0 },
      press: async (user: User): Promise<void> => {
        await user.click(await screen.findByRole('button', { name: 'Mark all read' }));
      },
    }],
    ['Shutdown', {
      path: SHUTDOWN,
      statusId: 'bridge-shutdown-status',
      init: { method: 'POST', body: JSON.stringify({ reason: '' }) },
      ownHeaders: { 'content-type': 'application/json' },
      reply: { status: 'shutting_down', reason: '' },
      press: async (user: User): Promise<void> => {
        const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
        await user.click(shutdown);
        await user.click(shutdown);
      },
    }],
  ] as const)("BF-1118 the Bridge's %s and the page's crew-scope token", (_name, write) => {
    beforeEach(() => { useStore.setState({ notifications: [UNREAD] }); });
    afterEach(() => { window.history.replaceState({}, '', '/'); });

    it.each([
      ['opened with ?token=', '/?token=tok-bf1118', { authorization: 'Bearer tok-bf1118' }],
      ['opened without a token', '/', {}],
    ] as const)('B-T1 a page %s sends one same-origin POST with exactly its headers', async (_page, address, authorization) => {
      window.history.replaceState({}, '', address);
      const user = userEvent.setup();
      const mock = transport(url => (url.pathname === write.path ? json(write.reply) : undefined));
      mount();
      await write.press(user);
      await waitFor(() => expect(requestsTo(mock, write.path)).toHaveLength(1));
      const [input, init] = requestsTo(mock, write.path)[0];
      expect(String(input)).toBe(write.path);
      expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
        ...write.init, mode: 'same-origin', redirect: 'error', cache: 'no-store',
        headers: { ...write.ownHeaders, ...authorization },
      });
      expect(await screen.findByTestId(write.statusId)).toBeInTheDocument();
    });

    it.each([
      [401, 'missing_or_malformed_authorization', 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
      [401, 'invalid_token', "The token in this page's address was refused. Nothing was sent."],
      [403, 'crew_scope_token_unavailable', 'The crew-scope token cannot be read on the vessel. Nothing was sent.'],
    ] as const)('B-C1 a %i %s answer shows the crew-scope words', async (status, detail, text) => {
      const user = userEvent.setup();
      const mock = transport(url => (url.pathname === write.path ? json({ detail }, status) : undefined));
      mount();
      await write.press(user);
      await waitFor(() => expect(requestsTo(mock, write.path)).toHaveLength(1));
      expect((await screen.findByTestId(write.statusId)).textContent).toBe(text);
    });
  });
});
