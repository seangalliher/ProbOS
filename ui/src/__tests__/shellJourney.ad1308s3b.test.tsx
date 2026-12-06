/* ProbOS HXI -- one way in on every shell, end to end (AD-1308 slice 3b, 6.11)
 *
 * Each case crosses the path from the link to the pane: the link is BUILT by the address module (crewHash,
 * buildCrewRoomLink), the entry reader names the shell from it as main.tsx does (resolveEntryTarget over a real
 * isPadDevice()), that shell mounts its real readers, presenter and ThreadSidebar, the presenter reads the thread from a
 * routed fetch stub, and the conversation pane and the props the chat pane received are read. The doubles are the
 * transport (fetch and the WebSocket), the settings store, the audio and camera modules, and the chat tab (the stub of
 * the shell tests: it shows the agent and thread it was given; the Yeo greeting and chips render nothing). main.tsx
 * builds its root at import, so the case picks the root from the entry target the way main.tsx does (shellFor).
 *
 * The store, the address, innerWidth, matchMedia and localStorage are put back after each case.
 */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import type { ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { resolveEntryTarget, type EntryTarget } from '../entryRoute';
import { isPadDevice } from '../hooks/usePadDevice';
import { buildCrewRoomLink, crewHash } from '../navigation/roomUrl';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(), getServerVoiceCatalogue: vi.fn(async () => null), setSpeechPlaybackHold: vi.fn(),
  speakResponse: vi.fn(), stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false, startListening: vi.fn() }));
vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../hooks/useCameraStream', () => ({ stopCameraStream: vi.fn() }));
vi.mock('../audio/voiceActivity', () => ({
  startVoiceActivity: vi.fn(),
  stopVoiceActivity: vi.fn(),
  subscribePcm: vi.fn(() => () => {}),
}));
vi.mock('../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: (state: unknown) => unknown) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../components/profile/ProfileChatTab', () => ({
  ProfileChatTab: (props: { agentId: string; threadId?: string }) => (
    <div data-testid="profile-chat-stub" data-agent-id={props.agentId} data-thread-id={props.threadId ?? ''} />
  ),
}));
vi.mock('../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));

import CompactApp from '../CompactApp';
import MobileShell from '../MobileShell';

const HOME = window.location.href;
const originalInnerWidth = window.innerWidth;
const DM = (agentId: string): string => `POST /api/agent/${agentId}/thread`;

type Reply = () => Response | Promise<Response>;

let storeBefore: ReturnType<typeof useStore.getState>;
let storageBefore: Array<[string, string]>;

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

function restoreStorage(entries: Array<[string, string]>): void {
  localStorage.clear();
  for (const [key, value] of entries) localStorage.setItem(key, value);
}

function setWidth(value: number): void {
  Object.defineProperty(window, 'innerWidth', { value, writable: true, configurable: true });
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

const roster = (): Map<string, Agent> => new Map([
  ['yeo', mkAgent('yeo', 'Yeo')],
  ['alpha', mkAgent('alpha', 'Alpha')],
  ['compact-scout', mkAgent('compact-scout', 'Scout')],
]);

function mkThread(id: string, participants: string[], title: string): AD791aChatThreadView {
  return { id, title, participants, created_at: 1, last_active_at: Date.now() / 1000, pinned: false, archived: false };
}

function answer(body: unknown): Response {
  return { ok: true, status: 200, redirected: false, json: async () => body } as unknown as Response;
}

function installNetwork(routes: Record<string, Reply>) {
  const requests: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = new URL(String(input), 'http://localhost/');
    const key = `${init?.method ?? 'GET'} ${url.pathname}${url.search}`;
    requests.push(key);
    return (await routes[key]?.()) ?? new Response('{}', { status: 404 });
  }));
  return {
    posts: (): string[] => requests.filter((key) => key.startsWith('POST ')),
    count: (key: string): number => requests.filter((request) => request === key).length,
  };
}

/** What main.tsx's entry reads: the target for a hash on a machine with a mouse at 1440, or on a phone at 390 with touch.
 *  The device's width and matchMedia stay in place for the mount that follows; afterEach puts them back. */
function entryTargetOf(hash: string, device: 'mouse' | 'phone'): EntryTarget {
  const phone = device === 'phone';
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: phone && String(query).includes('coarse'),
    media: query, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
    dispatchEvent() { return false; },
  }));
  setWidth(phone ? 390 : 1440);
  return resolveEntryTarget(hash, isPadDevice());
}

/** main.tsx's choice of root for an entry target. */
function shellFor(target: EntryTarget): ReactElement {
  if (target === 'compact') return <CompactApp />;
  if (target === 'mobile') return <MobileShell />;
  throw new Error(`the full App is not a conversation shell: ${target}`);
}

const tick = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));
const paneOf = (testId: string) => {
  const pane = screen.getByTestId(testId);
  return { agent: pane.getAttribute('data-agent-id'), thread: pane.getAttribute('data-thread-id') };
};
const stub = () => {
  const chat = screen.getByTestId('profile-chat-stub');
  return { agent: chat.getAttribute('data-agent-id'), thread: chat.getAttribute('data-thread-id') };
};
/** Mobile's header label: the span before the CHAT / MESH toggle. */
const header = (): string => screen.getByTestId('mobile-view-toggle').previousElementSibling?.textContent ?? '';
const quarters = () => {
  const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
  return { activeProfileAgent, activeProfileThreadId };
};

beforeEach(() => {
  storageBefore = snapshotStorage();
  localStorage.clear();
  storeBefore = useStore.getState();
  useStore.setState({
    agents: new Map(), chatThreads: new Map(), activeThreadId: null, threadIdByAgent: new Map(),
    activeProfileAgent: null, activeProfileThreadId: null, agentConversations: new Map(),
    threadMessages: new Map(), chatsOpen: false,
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  setWidth(originalInnerWidth);
  window.history.replaceState(null, '', HOME);
  useStore.setState({
    agents: storeBefore.agents,
    chatThreads: storeBefore.chatThreads,
    activeThreadId: storeBefore.activeThreadId,
    threadIdByAgent: storeBefore.threadIdByAgent,
    activeProfileAgent: storeBefore.activeProfileAgent,
    activeProfileThreadId: storeBefore.activeProfileThreadId,
    agentConversations: storeBefore.agentConversations,
    threadMessages: storeBefore.threadMessages,
    chatsOpen: storeBefore.chatsOpen,
  });
  restoreStorage(storageBefore);
});

describe('one way in on every shell, end to end (AD-1308 S3b)', () => {
  it("6.11-1 Compact: #compact&view=crew&agent=alpha routes compact, posts alpha's thread once, and the conversation pane shows it", async () => {
    // The link as the address module writes it for Alpha's room on the tray page.
    const hash = crewHash('#compact', 'alpha');
    expect(hash).toBe('#compact&view=crew&agent=alpha');
    window.history.replaceState(null, '', hash);

    // The entry reader names Compact from the compact key.
    const target = entryTargetOf(hash, 'mouse');
    expect(target).toBe('compact');

    const net = installNetwork({ [DM('alpha')]: () => answer(mkThread('alpha-dm', ['alpha'], 'Alpha')) });
    render(shellFor(target));

    // The reader waits for the roster: nothing is shown and nothing is asked until it arrives.
    expect(paneOf('compact-conversation')).toEqual({ agent: '', thread: '' });
    expect(net.count(DM('alpha'))).toBe(0);
    await act(async () => {
      useStore.setState({ agents: roster() });
      await tick();
    });
    await waitFor(() => expect(paneOf('compact-conversation')).toEqual({ agent: 'alpha', thread: 'alpha-dm' }));
    expect(stub()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(net.posts()).toEqual([DM('alpha')]);
    // The real sidebar lists the thread the presenter hydrated, and the quarters were never opened.
    expect(screen.getByTestId('thread-row-alpha-dm')).toBeInTheDocument();
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
  });

  it("6.11-2 Mobile: #view=crew&agent=compact-scout on a PADD routes mobile, not compact, and opens compact-scout's conversation", async () => {
    // The link the Copy link control builds for an id that holds the word compact.
    const link = buildCrewRoomLink({ origin: 'https://probos.example:8443', pathname: '/hxi/' }, 'compact-scout');
    expect(link).toBe('https://probos.example:8443/hxi/#view=crew&agent=compact-scout');
    const hash = new URL(link as string).hash;
    expect(hash).toBe('#view=crew&agent=compact-scout');
    window.history.replaceState(null, '', hash);

    // On a phone the entry reader names Mobile: the id is a value, and a value never names the shell.
    const target = entryTargetOf(hash, 'phone');
    expect(target).toBe('mobile');

    const net = installNetwork({ [DM('compact-scout')]: () => answer(mkThread('compact-scout-dm', ['compact-scout'], 'Scout')) });
    useStore.setState({ agents: roster() });
    render(shellFor(target));

    await waitFor(() => expect(paneOf('mobile-conversation')).toEqual({ agent: 'compact-scout', thread: 'compact-scout-dm' }));
    expect(stub()).toEqual({ agent: 'compact-scout', thread: 'compact-scout-dm' });
    expect(header()).toBe('Scout');
    expect(screen.queryByTestId('compact-conversation')).toBeNull();
    expect(net.posts()).toEqual([DM('compact-scout')]);
    expect(screen.getByTestId('thread-row-compact-scout-dm')).toBeInTheDocument();
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
  });
});
