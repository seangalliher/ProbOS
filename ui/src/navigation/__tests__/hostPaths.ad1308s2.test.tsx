/**
 * AD-1308 S2a: the crossing test of the shell host. Each case drives a REAL opener (the Bridge's notification card through
 * IntentSurface and BridgePanel, the roster, the Chats list, the Operations Expand control, the room's composer) with
 * installShellHost installed on the real stores, as App installs it, so a seam between an opener, the host's rule table
 * and the store cannot hide behind a stub. The #1373 cases hold the order the card relies on: the room opens, the Bridge
 * closes inside that same navigate, and the navigation record is written after both.
 *
 * Stubbed, and nothing else: fetch, speech output and input, and what AgentProfilePanel's own suites stub around the
 * chat tab (the other tabs, the artifact drawer, the avatar popout). A closed Bridge stays mounted but inert and
 * aria-hidden, so its card is found by text after it closes: getByText does not filter by accessibility as getByRole does.
 */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import CrewRosterPanel from '../../components/CrewRosterPanel';
import { IntentSurface } from '../../components/IntentSurface';
import ChatsPanel from '../../components/chats/ChatsPanel';
import { AgentProfilePanel } from '../../components/profile/AgentProfilePanel';
import type { NotificationContext } from '../../components/sidebar/threadApi';
import { resetLessonsStoreForTests } from '../../store/useLessonsStore';
import { useSettingsStore } from '../../store/useSettingsStore';
import type { Agent, CrewManifestEntry, NotificationView } from '../../store/types';
import { useStore, type AD791aChatThreadView, type HXIState } from '../../store/useStore';
import { CONVERSATIONS_LAUNCHER_ID, installShellHost } from '../host';
import { navigate } from '../navigate';
import { installAddressReaders } from '../roomUrl';

vi.mock('../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../audio/speechInput', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../audio/speechInput')>()),
  isSpeechRecognitionSupported: () => false,
  startListening: vi.fn(),
}));
vi.mock('../../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../../components/profile/CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../../components/profile/ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../../components/profile/ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../../components/profile/ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../../components/profile/ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../../components/profile/ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../../components/profile/SelfImageTab', () => ({ SelfImageTab: () => null }));

const ALPHA = 'alpha';
const BETA = 'beta';
const HOST = 'host';
const NOTIFICATION_ID = 'a'.repeat(64);
const CARD_NAME = 'Open room context: Crew session failed';
const CANCELLED = 'Context opening cancelled. Retry to open it from this view.';
const GROUP: AD791aChatThreadView = {
  id: 'g1', title: 'Bridge Sync', participants: [ALPHA, BETA], created_at: 0, last_active_at: 0,
};

const initialViewport = window.innerWidth;
const realFetchPresence = useStore.getState().fetchPresence;
const stops: Array<() => void> = [];

function setViewport(width: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
}

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => { resolve = r; });
  return { promise, resolve };
}

function json(body: unknown, status = 200): Promise<Response> {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

let contextRead = deferred<Response>();
let fetchMock: ReturnType<typeof vi.fn>;

function stubFetch(): void {
  fetchMock = vi.fn((input: RequestInfo | URL): Promise<Response> => {
    const path = String(input);
    if (path.includes('/context')) return contextRead.promise;
    if (path === '/api/config/avatars-enabled') return json({ enabled: false });
    if (path === '/api/recreation/active') return json({ game: null });
    if (path.startsWith('/api/capability-requests')) return json({ view: 'actionable', requests: [] });
    if (path.startsWith('/api/skill-requests')) return json({ requests: [] });
    if (path === '/api/threads/summaries') return json({ summaries: {} });
    if (path.startsWith('/api/threads?')) return json({ threads: [GROUP] });
    if (path === `/api/threads/${GROUP.id}`) return json(GROUP);
    return json([]);
  });
  vi.stubGlobal('fetch', fetchMock);
}

function contextFixture(): NotificationContext {
  return {
    kind: 'crew_session', notification_id: NOTIFICATION_ID, delivery_revision: 1,
    thread: {
      id: 'room', task_id: 'parent', title: 'Failed room', participants: [HOST],
      project_id: null, pinned: false, archived: false, personality_override: null,
      workspace_root: null, created_at: 1, last_active_at: 3, preprompt: null,
      model: null, metadata: {},
    },
    session: {
      task_id: 'parent', thread_id: 'room', goal: 'Prepare report', origin: 'captain',
      originator_id: 'captain', facilitator_id: HOST, owner_ids: [HOST],
      state: 'failed', revision: 1, success_criteria: ['Complete'], expected_deliverable: 'Report',
      timestamps: { created_at: 1, transitioned_at: 3, started_at: 2, first_result_at: null, verified_at: null, completed_at: 3 },
      progress: { total: 1, done: 0, failed: 1, active: 0, active_child: null },
      last_result_summary: '', blocker: null, result: null, verification: null, duplicate_resume_count: 0,
    },
  };
}

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function manifestEntry(agentId: string, callsign: string): CrewManifestEntry {
  return { agentId, agentType: 'scout', callsign, department: 'ops', post: 'Scout', rank: 'ensign', trustScore: 0.7 };
}

function notification(): NotificationView {
  return {
    id: NOTIFICATION_ID, agent_id: 'p', agent_type: 'producer', department: 'ops',
    notification_type: 'action_required', title: 'Crew session failed', detail: 'd',
    action_url: '', created_at: Math.floor(Date.now() / 1000), acknowledged: false,
  };
}

// The baseline is every host surface closed, so installing the host over it sees only what a case does.
function seedStore(crew: Agent[] = [agent(ALPHA, 'Alpha'), agent(BETA, 'Beta'), agent(HOST, 'Host')]): void {
  localStorage.clear();
  resetLessonsStoreForTests();
  const initial = useStore.getInitialState();
  useStore.setState({
    approvalResources: initial.approvalResources,
    approvalPoll: initial.approvalPoll,
    approvalControllers: { capability: null, skill: null },
    approvalIssuedSeq: { capability: 0, skill: 0 },
    pendingApprovals: [],
    decidedApprovals: new Set<string>(),
    approvalAppliedSeq: { capability: 0, skill: 0 },
    approvalsCenterOpen: false,
    agents: new Map(crew.map((a): [string, Agent] => [a.id, a])),
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    notificationNavigation: null,
    profilePanelPos: { x: 100, y: 100 },
    pinnedAgent: null,
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    composerDrafts: new Map(),
    crewSessionsByParent: new Map(),
    voiceEnabled: false,
    chatsOpen: false,
    crewManifestOpen: false,
    crewManifest: null,
    wardRoomOpen: false,
    knowledgeBrowserOpen: false,
    bridgeOpen: false,
    presence: {},
    chatHistory: [],
    activeDag: [],
    agentTasks: [],
    pendingRequests: 0,
    wardRoomDmChannels: [],
    missionControlTasks: [],
    wardRoomUnread: {},
    notifications: [],
    liveGeneration: 'b'.repeat(32),
    liveSequence: 0,
    mainViewer: 'canvas',
  });
  useSettingsStore.setState({ open: false, draftCount: 0, draft: {} });
}

interface Step { room: string | null; bridge: boolean; record: 'none' | 'pending' | 'destination' }
const steps: Step[] = [];

function recordStep(state: HXIState): void {
  const navigation = state.notificationNavigation;
  steps.push({
    room: state.activeProfileAgent,
    bridge: state.bridgeOpen,
    record: navigation === null ? 'none' : navigation.destination ? 'destination' : 'pending',
  });
}

const recordOf = (): Step['record'] => {
  const navigation = useStore.getState().notificationNavigation;
  return navigation === null ? 'none' : navigation.destination ? 'destination' : 'pending';
};

/** Seed the Bridge open with one unread action-required card, click it, and leave its context read pending. */
async function startCardOpen(user: ReturnType<typeof userEvent.setup>): Promise<void> {
  render(<IntentSurface />);
  act(() => { useStore.setState({ bridgeOpen: true, notifications: [notification()] }); });
  expect(useStore.getState().bridgeOpen).toBe(true);
  steps.length = 0;
  await user.click(screen.getByRole('button', { name: CARD_NAME }));
  expect(fetchMock.mock.calls.filter(([url]) => String(url).includes('/context'))).toHaveLength(1);
  expect(recordOf()).toBe('pending');
  expect(useStore.getState().activeProfileAgent).toBeNull();
  expect(useStore.getState().bridgeOpen).toBe(true);
}

async function resolveRead(): Promise<void> {
  await act(async () => { contextRead.resolve(new Response(JSON.stringify(contextFixture()), { status: 200 })); });
}

const flush = async (): Promise<void> => { await act(async () => { await Promise.resolve(); await Promise.resolve(); }); };

const ROOM_DESTINATION = { hostId: HOST, threadId: 'room', parentId: 'parent', updated: false };

beforeEach(() => {
  contextRead = deferred<Response>();
  stubFetch();
  seedStore();
  steps.length = 0;
  stops.push(useStore.subscribe(recordStep));
  stops.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => window.innerWidth }));
});

afterEach(() => {
  cleanup();
  while (stops.length > 0) stops.pop()?.();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useStore.getState().cancelPendingApprovals();
  useStore.setState({ fetchPresence: realFetchPresence });
  seedStore([]);
  window.history.replaceState(null, '', window.location.pathname + window.location.search);
  setViewport(initialViewport);
});

describe('one place at a time: the host across the real openers (AD-1308 S2a)', () => {
  it('6.5-1 #1373 order at 390: the card opens the room, then the Bridge closes, and the navigation record is written after the open', async () => {
    setViewport(390);
    const user = userEvent.setup();
    await startCardOpen(user);
    expect(screen.getByTestId('crew-collab-pill')).toHaveAttribute('id', CONVERSATIONS_LAUNCHER_ID);
    await resolveRead();
    await waitFor(() => expect(screen.getByText('Room context opened.')).toBeInTheDocument());

    const opened = steps.findIndex((s) => s.room === HOST);
    const closed = steps.findIndex((s) => !s.bridge);
    const written = steps.findIndex((s) => s.record === 'destination');
    expect(opened).toBeGreaterThanOrEqual(0);
    expect(closed).toBeGreaterThan(opened);
    expect(written).toBeGreaterThan(closed);
    expect(steps[opened]).toEqual({ room: HOST, bridge: true, record: 'none' });
    const records = steps.map((s) => s.record);
    expect(records.slice(records.indexOf('pending')).filter((r, i, all) => r !== all[i - 1])).toEqual(['pending', 'none', 'destination']);
    const state = useStore.getState();
    expect(state.bridgeOpen).toBe(false);
    expect(state.activeProfileAgent).toBe(HOST);
    expect(state.activeProfileThreadId).toBe('room');
    expect(state.notificationNavigation?.destination).toEqual(ROOM_DESTINATION);
  });

  it('6.5-2 #1373 at 1280: the same journey leaves the Bridge open', async () => {
    setViewport(1280);
    const user = userEvent.setup();
    await startCardOpen(user);
    await resolveRead();
    await waitFor(() => expect(screen.getByText('Room context opened.')).toBeInTheDocument());

    const state = useStore.getState();
    expect(steps.some((s) => s.room === HOST)).toBe(true);
    expect(steps.every((s) => s.bridge)).toBe(true);
    expect(state.bridgeOpen).toBe(true);
    expect(state.activeProfileAgent).toBe(HOST);
    expect(state.activeProfileThreadId).toBe('room');
    expect(state.notificationNavigation?.destination).toEqual(ROOM_DESTINATION);
  });

  it('6.5-3 a pending card open cancels when the Captain opens Chats at 390, and no room opens even when the read then resolves', async () => {
    setViewport(390);
    const user = userEvent.setup();
    await startCardOpen(user);
    const signal = (fetchMock.mock.calls.find(([url]) => String(url).includes('/context'))?.[1] as RequestInit).signal;
    expect(signal?.aborted).toBe(false);

    act(() => { useStore.getState().openChats(); });
    await waitFor(() => expect(screen.getByText(CANCELLED)).toBeInTheDocument());
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useStore.getState().bridgeOpen).toBe(false);
    expect(useStore.getState().notificationNavigation).toBeNull();
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(signal?.aborted).toBe(true);

    await resolveRead();
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    expect(useStore.getState().chatThreads.has('room')).toBe(false);
    expect(useStore.getState().notificationNavigation).toBeNull();
    expect(screen.getByText(CANCELLED)).toBeInTheDocument();
  });

  it('6.5-4 the roster row opens the room and the roster closes', async () => {
    useStore.setState({
      crewManifestOpen: true,
      crewManifest: [manifestEntry(BETA, 'Beta'), manifestEntry(ALPHA, 'Alpha')],
      fetchPresence: vi.fn(async () => {}),
    });
    const user = userEvent.setup();
    render(<><CrewRosterPanel /><AgentProfilePanel /></>);
    expect(screen.getByText("SHIP'S COMPLEMENT")).toBeInTheDocument();
    expect(useStore.getState().activeProfileAgent).toBeNull();

    await user.click(screen.getByText('Alpha'));
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().crewManifestOpen).toBe(false);
    expect(screen.queryByText("SHIP'S COMPLEMENT")).toBeNull();
    expect(screen.getByRole('heading', { level: 2, name: 'Alpha' })).toBeInTheDocument();
  });

  it('6.5-5 Chats opens a room and the host has closed Chats by the time the room is first seen open (no error)', async () => {
    // ChatsPanel closes Chats itself only after navigate returns, so only the first notification that shows the room open tells the host's close from the panel's.
    useStore.setState({ chatsOpen: true });
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    const user = userEvent.setup();
    render(<><ChatsPanel /><AgentProfilePanel /></>);
    const row = await screen.findByTestId(`chat-row-${GROUP.id}`);
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useStore.getState().activeProfileAgent).toBeNull();

    let chatsOpenWhenRoomFirstOpen: boolean | null = null;
    const stop = useStore.subscribe(() => {
      const { activeProfileAgent, chatsOpen } = useStore.getState();
      if (chatsOpenWhenRoomFirstOpen === null && activeProfileAgent === ALPHA) chatsOpenWhenRoomFirstOpen = chatsOpen;
    });
    try {
      await user.click(row);
      await waitFor(() => expect(useStore.getState().activeProfileAgent).toBe(ALPHA));
    } finally {
      stop();
    }
    expect(chatsOpenWhenRoomFirstOpen).toBe(false);
    expect(useStore.getState().activeProfileThreadId).toBe(GROUP.id);
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(screen.queryByTestId('chats-panel')).toBeNull();
    expect(error).not.toHaveBeenCalled();
  });

  it('6.5-6 Settings with a draft closes when another place opens and keeps its draft', () => {
    // AD-1312 S3-D9: the host closes Settings like any other slot surface; the draft stays in the settings store.
    act(() => { useSettingsStore.setState({ open: true, draftCount: 1 }); });
    expect(useSettingsStore.getState().open).toBe(true);
    act(() => { useStore.setState({ chatsOpen: true }); });
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useSettingsStore.getState().open).toBe(false);
    expect(useSettingsStore.getState().draftCount).toBe(1);

    // Reopen Settings with its draft, so the room open is the one place opening and has an open Settings to close.
    act(() => { useSettingsStore.setState({ open: true }); });
    expect(useSettingsStore.getState().open).toBe(true);
    expect(useSettingsStore.getState().draftCount).toBe(1);
    expect(useStore.getState().chatsOpen).toBe(false);
    act(() => { navigate({ kind: 'room', hostId: ALPHA, threadId: GROUP.id }); });
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(useSettingsStore.getState().open).toBe(false);
    expect(useSettingsStore.getState().draftCount).toBe(1);
  });

  it('6.5-7 Operations Expand at 1440 sets the Work stage and closes the Bridge', async () => {
    setViewport(1440);
    render(<IntentSurface />);
    act(() => { useStore.setState({ bridgeOpen: true }); });
    act(() => { useStore.setState({ chatsOpen: true }); });
    // At 1440 the Bridge sits beside the other surfaces, so Chats opening after it closed nothing.
    expect(useStore.getState().bridgeOpen).toBe(true);
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useStore.getState().mainViewer).toBe('canvas');

    await userEvent.setup().click(screen.getByRole('button', { name: 'Expand Operations to full view' }));
    const state = useStore.getState();
    expect(state.mainViewer).toBe('work');
    expect(state.bridgeOpen).toBe(false);
    expect(state.chatsOpen).toBe(true);
  });

  it("6.5-8 minimized by the host, the room's conversation keeps its draft and reopens through navigate with the same text", async () => {
    const user = userEvent.setup();
    render(<AgentProfilePanel />);
    act(() => { navigate({ kind: 'crew', agentId: ALPHA }); });
    await user.type(screen.getByPlaceholderText('Message...'), 'half a thought');
    expect(useStore.getState().composerDrafts.get(`agent:${ALPHA}`)?.text).toBe('half a thought');

    act(() => { useStore.getState().openChats(); });
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByPlaceholderText('Message...')).toBeNull();
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useStore.getState().composerDrafts.get(`agent:${ALPHA}`)?.text).toBe('half a thought');

    act(() => { navigate({ kind: 'crew', agentId: ALPHA }); });
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('half a thought');
  });

  it('6.5-9 a boot crew link cancelled by a hashchange opens nothing when the roster arrives', async () => {
    seedStore([]);
    const install = (): (() => void) => installAddressReaders({
      target: window, location: window.location, history: window.history, store: useStore, settings: useSettingsStore,
    });

    window.history.replaceState(null, '', '#view=crew&agent=a1');
    const remove = install();
    stops.push(remove);
    expect(useStore.getState().agents.size).toBe(0);
    window.history.replaceState(null, '', '#desktop');
    act(() => { window.dispatchEvent(new HashChangeEvent('hashchange')); });
    act(() => { useStore.setState({ agents: new Map([['a1', agent('a1', 'A1')]]) }); });
    await flush();
    expect(useStore.getState().activeProfileAgent).toBeNull();

    // The same setup without the hashchange opens the room: the link above was live until the hashchange cancelled it.
    remove();
    stops.pop();
    seedStore([]);
    window.history.replaceState(null, '', '#view=crew&agent=a1');
    stops.push(install());
    act(() => { useStore.setState({ agents: new Map([['a1', agent('a1', 'A1')]]) }); });
    await flush();
    expect(useStore.getState().activeProfileAgent).toBe('a1');
  });

  it('6.5-10 installAddressReaders reads only what it is given: the target, the location and the history', async () => {
    const A1 = agent('a1', 'A1');
    const NOBODY_LINK = '#view=crew&agent=nobody';

    function begin(hash: string, roster: Agent[]) {
      seedStore(roster);
      const location = { hash, pathname: '/', search: '' };
      const replaceState = vi.fn((_state: unknown, _unused: string, url?: string) => {
        const at = (url ?? '').indexOf('#');
        location.hash = at < 0 ? '' : (url ?? '').slice(at);
      });
      const target = new EventTarget();
      const stop = installAddressReaders({
        target, location, history: { state: null, replaceState }, store: useStore, settings: useSettingsStore,
      });
      stops.push(stop);
      const fire = (next: string): void => {
        location.hash = next;
        act(() => { target.dispatchEvent(new Event('hashchange')); });
      };
      const end = (): void => { stops.pop(); stop(); };
      return { location, replaceState, fire, end };
    }

    // Injection: the window's own hash, and an event on the window, are not what the function reads.
    window.history.replaceState(null, '', '#view=wardroom');
    expect(useStore.getState().wardRoomOpen).toBe(false);
    expect(useStore.getState().activeProfileAgent).toBeNull();
    const injected = begin('#view=crew&agent=a1', [A1, agent('b1', 'B1')]);
    expect(useStore.getState().activeProfileAgent).toBe('a1');
    expect(useStore.getState().wardRoomOpen).toBe(false);
    injected.location.hash = '#view=crew&agent=b1';
    act(() => { window.dispatchEvent(new HashChangeEvent('hashchange')); });
    expect(useStore.getState().activeProfileAgent).toBe('a1');
    injected.fire('#view=crew&agent=b1');
    expect(useStore.getState().activeProfileAgent).toBe('b1');
    expect(useStore.getState().wardRoomOpen).toBe(false);
    injected.end();

    // A boot link to an agent the roster lacks clears itself once the roster is known.
    const boot = begin(NOBODY_LINK, []);
    expect(boot.replaceState).not.toHaveBeenCalled();
    expect(boot.location.hash).toBe(NOBODY_LINK);
    act(() => { useStore.setState({ agents: new Map([['a1', A1]]) }); });
    await flush();
    expect(useStore.getState().agents.has('nobody')).toBe(false);
    expect(boot.replaceState).toHaveBeenCalledTimes(1);
    expect(boot.location.hash).toBe('');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    boot.end();

    // So does a typed one.
    const typed = begin('', [A1]);
    expect(typed.replaceState).not.toHaveBeenCalled();
    typed.fire(NOBODY_LINK);
    expect(useStore.getState().agents.has('nobody')).toBe(false);
    expect(typed.replaceState).toHaveBeenCalledTimes(1);
    expect(typed.location.hash).toBe('');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    typed.end();

    // A typed link is cancelled by the next hashchange; the control without it opens the room.
    const cancelled = begin('', []);
    cancelled.fire('#view=crew&agent=a1');
    cancelled.fire('#desktop');
    expect(useStore.getState().agents.size).toBe(0);
    act(() => { useStore.setState({ agents: new Map([['a1', A1]]) }); });
    await flush();
    expect(useStore.getState().activeProfileAgent).toBeNull();
    cancelled.end();
    const control = begin('', []);
    control.fire('#view=crew&agent=a1');
    expect(useStore.getState().agents.size).toBe(0);
    act(() => { useStore.setState({ agents: new Map([['a1', A1]]) }); });
    await flush();
    expect(useStore.getState().activeProfileAgent).toBe('a1');
    control.end();

    // A typed #view=wardroom is applied.
    const wardroom = begin('', [A1]);
    expect(useStore.getState().wardRoomOpen).toBe(false);
    wardroom.fire('#view=wardroom');
    expect(useStore.getState().wardRoomOpen).toBe(true);
    wardroom.end();
    await flush();
  });
});
