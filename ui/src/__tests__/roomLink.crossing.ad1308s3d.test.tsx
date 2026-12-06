/* ProbOS HXI — a room link from its writer to each reader (AD-1308 slice 3d, 6.8)
 *
 * The App's wiring without App: installAddressReaders and installRoomUrlSync on the real stores, a `location` and a
 * `history` that are fakes (the history's replaceState moves the hash, as a browser's does), the real AgentProfilePanel,
 * and a `fetch` stubbed per case. A found thread is answered with status 200, as the presence read requires. Every case
 * that expects silence first shows that the server was asked and its answer read. The writer is the panel's own Copy
 * link control, so a link that a reader cannot read fails here rather than in either half's own file.
 */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AgentProfilePanel } from '../components/profile/AgentProfilePanel';
import { createShellPresenter, installConversationShellReaders } from '../navigation/conversationShell';
import { navigate } from '../navigation/navigate';
import { installAddressReaders, installRoomUrlSync } from '../navigation/roomUrl';
import type { Agent } from '../store/types';
import { resetLessonsStoreForTests } from '../store/useLessonsStore';
import { useSettingsStore } from '../store/useSettingsStore';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

vi.mock('../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../audio/speechInput', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../audio/speechInput')>()),
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
}));
vi.mock('../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: vi.fn(), speakingAgentId: null }),
}));
vi.mock('../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));
vi.mock('../components/profile/MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../components/workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => null }));
vi.mock('@react-three/fiber', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@react-three/fiber')>()),
  Canvas: () => null,
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../components/profile/CrewVRM', () => ({ CrewVRM: () => null }));
vi.mock('../components/profile/ParametricAvatar', () => ({ ParametricAvatar: () => null }));
vi.mock('../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../components/profile/ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../components/profile/ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../components/profile/ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../components/profile/ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../components/profile/ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../components/profile/SelfImageTab', () => ({ SelfImageTab: () => null }));

// What the writer's case replaces, put back exactly afterwards (jsdom defines neither).
const ORIGINAL_SECURE = Object.getOwnPropertyDescriptor(window, 'isSecureContext');
const ORIGINAL_CLIPBOARD = Object.getOwnPropertyDescriptor(navigator, 'clipboard');

function restoreProperty(target: object, key: string, original: PropertyDescriptor | undefined): void {
  if (original) Object.defineProperty(target, key, original);
  else delete (target as Record<string, unknown>)[key];
}

const ALPHA = 'alpha';
const BETA = 'beta';

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

/** What the server answers for the group: every required field of the view and a non-empty metadata payload, so only a hydration of the server's own copy equals it. */
function served(): AD791aChatThreadView {
  return { id: 'g1', title: 'Bridge watch', participants: ['captain', ALPHA, BETA], created_at: 1700000000, last_active_at: 1700000900, metadata: { topic: 'watch' } };
}

/** The roster the snapshot gives: crew only, because the host rule counts crew. */
function seedRoster(): void {
  useStore.setState({ agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [BETA, agent(BETA, 'Beta')]]) });
}

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

type Route = { status: number; body?: unknown } | 'refuse';

/**
 * What the server answers, by path; any other path is a 404. `reads(path)` lists the requests that reached a route, each
 * with whether the reader looked at its answer (its status) or had it refused.
 */
function serve(routes: Record<string, Route> = {}) {
  const reads: Array<{ url: string; consumed: boolean }> = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL): Promise<Response> => {
    const url = String(input);
    if (url === '/api/config/avatars-enabled') return new Response(JSON.stringify({ enabled: false }));
    const route = routes[url];
    if (route === undefined) return new Response('{}', { status: 404 });
    const read = { url, consumed: false };
    reads.push(read);
    if (route === 'refuse') {
      read.consumed = true;
      throw new TypeError('Failed to fetch');
    }
    const response = new Response(JSON.stringify(route.body ?? {}), { status: route.status });
    Object.defineProperty(response, 'status', { get: () => { read.consumed = true; return route.status; } });
    return response;
  }));
  return { reads: (url: string) => reads.filter((read) => read.url === url) };
}

/** A `location` and a `history` whose replaceState records its call and then moves the hash, as a browser does. */
function makeUrl(hash: string) {
  const location = { hash, pathname: '/hxi/', search: '?q=1' };
  const history = {
    state: null as unknown,
    replaceState: vi.fn((_data: unknown, _unused: string, url?: string): void => {
      const target = url ?? '';
      const at = target.indexOf('#');
      location.hash = at === -1 ? '' : target.slice(at);
    }),
  };
  const urls = (): Array<string | undefined> => history.replaceState.mock.calls.map((call) => call[2]);
  return { location, history, urls };
}

function makeTarget() {
  const listeners = new Set<() => void>();
  const target = {
    addEventListener: (_type: 'hashchange', listener: () => void): void => { listeners.add(listener); },
    removeEventListener: (_type: 'hashchange', listener: () => void): void => { listeners.delete(listener); },
  };
  return { target };
}

const stoppers: Array<() => void> = [];

/** The full App's wiring of the address: the readers first, then the sync, on the real stores. */
function wireApp(hash: string) {
  const url = makeUrl(hash);
  const events = makeTarget();
  stoppers.push(installAddressReaders({
    location: url.location, history: url.history, target: events.target, store: useStore, settings: useSettingsStore,
  }));
  stoppers.push(installRoomUrlSync({ location: url.location, history: url.history, store: useStore }));
  return url;
}

const settle = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));
const activeRoom = () => ({
  agent: useStore.getState().activeProfileAgent,
  thread: useStore.getState().activeProfileThreadId,
});

/** The writer: the group room open in the quarters, its Copy link clicked, and the link the clipboard received. The store is then a fresh one, with the roster and nothing else. */
async function linkCopiedFromGroupRoom(): Promise<string> {
  const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined);
  Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true, writable: true });
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true, writable: true });
  seedRoster();
  useStore.setState({ chatThreads: new Map([['g1', served()]]) });
  const view = render(<AgentProfilePanel />);
  act(() => { navigate({ kind: 'room', hostId: ALPHA, threadId: 'g1' }); });
  // The premise: the group room is on screen, and its control is what writes.
  expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Copy link to this room' })); });
  expect(writeText).toHaveBeenCalledTimes(1);
  await act(async () => { await settle(); });
  view.unmount();
  useStore.setState(useStore.getInitialState(), true);
  seedRoster();
  expect(useStore.getState().chatThreads.size).toBe(0);
  expect(activeRoom()).toEqual({ agent: null, thread: null });
  return writeText.mock.calls[0][0];
}

let storageBefore: Array<[string, string]>;

beforeEach(() => {
  storageBefore = snapshotStorage();
  localStorage.clear();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  seedRoster();
  serve();
});

afterEach(() => {
  for (const stop of stoppers.splice(0)) stop();
  cleanup();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
  restoreProperty(window, 'isSecureContext', ORIGINAL_SECURE);
  restoreProperty(navigator, 'clipboard', ORIGINAL_CLIPBOARD);
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('a room link, from the address to the quarters', () => {
  it('6.8-1 a boot #desktop&view=room&thread=g1 that reads found opens the group in the quarters and leaves the address as it was', async () => {
    const net = serve({ '/api/threads/g1': { status: 200, body: served() } });
    render(<AgentProfilePanel />);
    const hash = '#desktop&view=room&thread=g1';
    const url = wireApp(hash);
    // The roster is there, so the server is asked at install; nothing is open until it answers.
    expect(net.reads('/api/threads/g1')).toHaveLength(1);
    expect(activeRoom()).toEqual({ agent: null, thread: null });

    await act(async () => { await settle(); });
    await waitFor(() => expect(activeRoom()).toEqual({ agent: ALPHA, thread: 'g1' }));
    expect(net.reads('/api/threads/g1')[0].consumed).toBe(true);
    // The server's copy of the group is hydrated, and the group is open in the quarters under its host.
    expect(useStore.getState().chatThreads.get('g1')).toEqual(served());
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    // The address already names this room: the sync writes nothing.
    expect(url.location.hash).toBe(hash);
    expect(url.history.replaceState).not.toHaveBeenCalled();

    // The premise of that silence: the sync is live, so closing the room strips the link it would have written.
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop']);
    expect(url.location.hash).toBe('#desktop');
    await act(async () => { await settle(); });
  });

  it('6.8-2 a boot stale link (404) opens nothing and the address becomes #desktop', async () => {
    const net = serve({ '/api/threads/gone': { status: 404, body: { detail: 'Thread not found' } } });
    render(<AgentProfilePanel />);
    const url = wireApp('#desktop&view=room&thread=gone');
    expect(net.reads('/api/threads/gone')).toHaveLength(1);

    await act(async () => { await settle(); });
    // The premise: the server was asked once and its answer was read, so the silence below is an answer to it.
    expect(net.reads('/api/threads/gone')).toHaveLength(1);
    expect(net.reads('/api/threads/gone')[0].consumed).toBe(true);
    expect(activeRoom()).toEqual({ agent: null, thread: null });
    expect(screen.queryByRole('region')).toBeNull();
    expect(useStore.getState().chatThreads.size).toBe(0);
    expect(url.urls()).toEqual(['/hxi/?q=1#desktop']);
    expect(url.location.hash).toBe('#desktop');
  });

  it('6.8-3 a boot link whose read rejects opens nothing and keeps the address', async () => {
    const net = serve({ '/api/threads/g1': 'refuse' });
    render(<AgentProfilePanel />);
    const hash = '#desktop&view=room&thread=g1';
    const url = wireApp(hash);
    expect(net.reads('/api/threads/g1')).toHaveLength(1);

    await act(async () => { await settle(); });
    // The premise: the server was asked once and refused, so the silence below is an answer to that.
    expect(net.reads('/api/threads/g1')).toHaveLength(1);
    expect(net.reads('/api/threads/g1')[0].consumed).toBe(true);
    expect(activeRoom()).toEqual({ agent: null, thread: null });
    expect(screen.queryByRole('region')).toBeNull();
    expect(useStore.getState().chatThreads.size).toBe(0);
    expect(url.location.hash).toBe(hash);
    expect(url.history.replaceState).not.toHaveBeenCalled();
  });
});

describe('the link the quarters write, read by each shell', () => {
  it('6.8-4 the link Copy link writes for a group, read in a fresh store, opens the same room (writer to full-App reader)', async () => {
    const link = await linkCopiedFromGroupRoom();
    const hash = new URL(link).hash;
    expect(hash).toBe('#view=room&thread=g1');

    const net = serve({ '/api/threads/g1': { status: 200, body: served() } });
    render(<AgentProfilePanel />);
    const url = wireApp(hash);
    expect(net.reads('/api/threads/g1')).toHaveLength(1);
    await act(async () => { await settle(); });
    await waitFor(() => expect(activeRoom()).toEqual({ agent: ALPHA, thread: 'g1' }));

    // The fresh store had nothing of the room: the reader asked the server, hydrated its copy and opened the same room.
    expect(net.reads('/api/threads/g1')[0].consumed).toBe(true);
    expect(useStore.getState().chatThreads.get('g1')).toEqual(served());
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    expect(url.location.hash).toBe(hash);
    expect(url.history.replaceState).not.toHaveBeenCalled();
    await act(async () => { await settle(); });
  });

  it("6.8-5 the same link read by Compact's readers selects the same thread (writer to shell reader)", async () => {
    const link = await linkCopiedFromGroupRoom();
    const hash = new URL(link).hash;

    const net = serve({ '/api/threads/g1': { status: 200, body: served() } });
    const select = vi.fn<(threadId: string) => void>();
    const presenter = createShellPresenter({ store: useStore, select });
    const events = makeTarget();
    stoppers.push(installConversationShellReaders({
      target: events.target, location: { hash }, store: useStore, presenter,
    }));
    expect(net.reads('/api/threads/g1')).toHaveLength(1);
    await act(async () => { await settle(); });
    await waitFor(() => expect(select).toHaveBeenCalled());

    expect(net.reads('/api/threads/g1')[0].consumed).toBe(true);
    expect(select.mock.calls).toEqual([['g1']]);
    expect(useStore.getState().chatThreads.get('g1')).toEqual(served());
    // The shell opens no quarters.
    expect(activeRoom()).toEqual({ agent: null, thread: null });
  });
});
