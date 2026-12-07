/* ProbOS HXI — the conversation shell's room-link readers, tests (AD-1308 slice 3d, 6.7)
 *
 * installConversationShellReaders over a REAL createShellPresenter: the fake store is slice 3b's idiom (every store
 * action the full App's readers could reach is recorded) and also holds the open room, the chat threads and their
 * hydration, with one log for every write and selection so a case can assert their order. The server's answer is the
 * real readThreadPresence over a stubbed `fetch` that each case answers when it chooses, so the read is in flight for
 * exactly as long as the case needs. Every case that expects silence first shows that the read was asked, answered and
 * consumed, and ends by showing that the same wiring does select a room the server has. Cases 6.7-6 and 6.7-7 render the
 * real CompactApp and MobileShell on the real store, with ProfileChatTab a stub that shows the agent and thread it was
 * given and the sockets, settings and audio stubbed as the shells' own suites stub them.
 */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import CompactApp from '../../CompactApp';
import MobileShell from '../../MobileShell';
import type { DestinationOutcome, DestinationRef } from '../destinations';
import { createShellPresenter, installConversationShellReaders, type ShellPresenter } from '../conversationShell';
import type { Agent } from '../../store/types';
import { useStore, type AD791aChatThreadView } from '../../store/useStore';

vi.mock('../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(), getServerVoiceCatalogue: vi.fn(async () => null), setSpeechPlaybackHold: vi.fn(),
  speakResponse: vi.fn(), stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false, startListening: vi.fn() }));
vi.mock('../../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../../hooks/useCameraStream', () => ({ stopCameraStream: vi.fn() }));
vi.mock('../../audio/voiceActivity', () => ({
  startVoiceActivity: vi.fn(),
  stopVoiceActivity: vi.fn(),
  subscribePcm: vi.fn(() => () => {}),
}));
vi.mock('../../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: (state: unknown) => unknown) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../../components/profile/ProfileChatTab', () => ({
  ProfileChatTab: (props: { agentId: string; threadId?: string }) => (
    <div data-testid="profile-chat-stub" data-agent-id={props.agentId} data-thread-id={props.threadId ?? ''} />
  ),
}));
vi.mock('../../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));

const HOME = window.location.href;

type StoreHook = typeof import('../../store/useStore').useStore;

function mkAgent(id: string): Agent {
  return {
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function roster(ids: readonly string[]): Map<string, Agent> {
  return new Map(ids.map((id): [string, Agent] => [id, mkAgent(id)]));
}

function thread(id: string, participants: string[]): AD791aChatThreadView {
  return { id, title: '', participants, created_at: 0, last_active_at: 0, metadata: {} };
}

/** A thread the server answers with: every required field of the view and a non-empty metadata payload, so a hydration of anything less cannot equal it. */
function answeredThread(id: string, participants: string[]): AD791aChatThreadView {
  return { id, title: 'Bridge watch', participants, created_at: 1700000000, last_active_at: 1700000900, metadata: { topic: 'watch' } };
}

interface FakeState {
  agents: Map<string, Agent>;
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
  chatThreads: Map<string, AD791aChatThreadView>;
  threadIdByAgent: Map<string, string>;
  setChatThread: (hydrated: AD791aChatThreadView) => void;
}

function makeFakes(initialIds: readonly string[]) {
  const log: string[] = [];
  const actions = {
    openAgentProfile: vi.fn(), openGroupChatThread: vi.fn(), openWardRoom: vi.fn(), openCrewManifest: vi.fn(),
    setActiveThread: vi.fn(), setThreadForAgent: vi.fn(), setState: vi.fn(),
  };
  const listeners = new Set<(next: FakeState) => void>();
  let state: FakeState;
  // As the store's: the hydrated thread is a new map in state, and the listeners hear it at once.
  const setChatThread = vi.fn((hydrated: AD791aChatThreadView): void => {
    log.push(`hydrate:${hydrated.id}`);
    state = { ...state, chatThreads: new Map(state.chatThreads).set(hydrated.id, hydrated) };
    for (const listener of [...listeners]) listener(state);
  });
  state = {
    agents: roster(initialIds), activeProfileAgent: null, activeProfileThreadId: null,
    chatThreads: new Map(), threadIdByAgent: new Map(), setChatThread,
  };
  const subscribe = vi.fn((listener: (next: FakeState) => void) => {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  });
  const store = { getState: () => ({ ...state, ...actions }), subscribe, setState: actions.setState } as unknown as StoreHook;
  const select = vi.fn<(threadId: string) => void>((threadId) => { log.push(`select:${threadId}`); });
  const notify = (ids: readonly string[]): void => {
    state = { ...state, agents: roster(ids) };
    for (const listener of [...listeners]) listener(state);
  };
  const actionCalls = (): number => Object.values(actions).reduce((sum, action) => sum + action.mock.calls.length, 0);
  return { store, select, setChatThread, log, listeners, notify, actionCalls, current: () => state };
}

function makeTarget() {
  const listeners = new Set<() => void>();
  const target = {
    addEventListener: vi.fn((_type: 'hashchange', listener: () => void): void => { listeners.add(listener); }),
    removeEventListener: vi.fn((_type: 'hashchange', listener: () => void): void => { listeners.delete(listener); }),
  };
  const fire = (): void => { for (const listener of [...listeners]) listener(); };
  return { target, listeners, fire };
}

/** One request of the readers, held until the case answers it. `consumed`: the reader took the answer, or took the rejection, by awaiting it. */
interface Read {
  url: string;
  signal: AbortSignal | undefined;
  consumed: boolean;
  answer(status: number, body?: unknown): void;
  refuse(): void;
}

/** A `fetch` that holds every request and, as a real one does, rejects it when its signal aborts. */
function makeServer() {
  const reads: Read[] = [];
  const fetchStub = vi.fn((url: string, init?: { signal?: AbortSignal }): PromiseLike<unknown> => {
    let refusal = false;
    let hold: { resolve(value: unknown): void; reject(reason: unknown): void };
    const settled = new Promise<unknown>((resolve, reject) => { hold = { resolve, reject }; });
    const read: Read = {
      url,
      signal: init?.signal,
      consumed: false,
      answer: (status, body) => hold.resolve({
        get status() { read.consumed = true; return status; },
        json: async () => body,
      }),
      refuse: () => { refusal = true; hold.reject(new TypeError('Failed to fetch')); },
    };
    const abort = (): void => hold.reject(new DOMException('aborted', 'AbortError'));
    if (init?.signal?.aborted) abort();
    else init?.signal?.addEventListener('abort', abort, { once: true });
    reads.push(read);
    // What the reader awaits: a refusal counts as consumed only when the reader's own await takes the rejection.
    return {
      then(onFulfilled, onRejected) {
        return settled.then(onFulfilled, (reason: unknown) => {
          if (refusal) read.consumed = true;
          if (onRejected) return onRejected(reason);
          throw reason;
        });
      },
    };
  });
  return { fetchStub, reads };
}

const settle = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));

/** The real presenter, observed: what each deferred() presenter was asked to present, and what it answered. */
function observe(real: ShellPresenter) {
  const presented: Array<{ ref: DestinationRef; outcome: DestinationOutcome | Promise<DestinationOutcome> }> = [];
  const observed: ShellPresenter = {
    ...real,
    deferred: () => {
      const inner = real.deferred();
      return (ref, signal) => {
        const outcome = inner(ref, signal);
        presented.push({ ref, outcome });
        return outcome;
      };
    },
  };
  return { observed, presented };
}

/** Every harness's disposer, drained after each case so a failed assertion cannot leave a reader registered. Stopping twice is harmless. */
const stoppers: Array<() => void> = [];

/** The shell's readers over a real presenter, with the server held. `neutralCurrent`: the readers are given a currentness that never lapses. */
function harness(hash: string, ids: readonly string[], options: { neutralCurrent?: boolean } = {}) {
  const fakes = makeFakes(ids);
  const server = makeServer();
  vi.stubGlobal('fetch', server.fetchStub);
  const presenter = createShellPresenter({ store: fakes.store, select: fakes.select });
  const watch = observe(presenter);
  const events = makeTarget();
  const location = { hash };
  const stop = installConversationShellReaders({
    target: events.target,
    location,
    store: fakes.store,
    presenter: options.neutralCurrent ? { ...watch.observed, current: () => () => true } : watch.observed,
  });
  stoppers.push(stop);
  // The Captain picks another thread in the sidebar: the shells' handler cancels the presenter, then selects.
  const pick = (threadId: string): void => {
    presenter.cancel();
    fakes.select(threadId);
  };
  return { fakes, server, events, location, stop, pick, presented: watch.presented };
}

type Harness = ReturnType<typeof harness>;

// Inert recorders: a write the cases forbid must not reach the real history either.
function spyOnHistory() {
  return {
    replaceState: vi.spyOn(window.history, 'replaceState').mockImplementation(() => undefined),
    pushState: vi.spyOn(window.history, 'pushState').mockImplementation(() => undefined),
  };
}

/** Nothing was selected, hydrated, opened or written to the address. */
function expectUntouched(h: Harness, history: ReturnType<typeof spyOnHistory>, label: string): void {
  const state = h.fakes.current();
  expect(h.fakes.log, label).toEqual([]);
  expect(h.fakes.setChatThread, label).not.toHaveBeenCalled();
  expect(h.fakes.select, label).not.toHaveBeenCalled();
  expect(h.fakes.actionCalls(), label).toBe(0);
  expect(h.presented, label).toEqual([]);
  expect(state.chatThreads.size, label).toBe(0);
  expect([state.activeProfileAgent, state.activeProfileThreadId], label).toEqual([null, null]);
  expect(history.replaceState, label).not.toHaveBeenCalled();
  expect(history.pushState, label).not.toHaveBeenCalled();
  expect(h.location.hash, label).toBe('#compact&view=room&thread=room-ab');
}

/** The premise of every silent case: the same wiring hydrates and selects a room the server has. */
async function expectControlSelects(): Promise<void> {
  const h = harness('#compact&view=room&thread=room-ab', ['a1']);
  const answered = answeredThread('room-ab', ['captain', 'a1']);
  expect(h.server.reads).toHaveLength(1);
  // The reader gets its own copy, so a field altered in place cannot alter what is expected.
  h.server.reads[0].answer(200, structuredClone(answered));
  await settle();
  expect(h.fakes.log).toEqual(['hydrate:room-ab', 'select:room-ab']);
  expect(h.fakes.setChatThread.mock.calls).toEqual([[answered]]);
  expect(h.fakes.current().chatThreads.get('room-ab')).toEqual(answered);
  h.stop();
}

afterEach(() => {
  for (const stop of stoppers.splice(0)) stop();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('installConversationShellReaders: room links', () => {
  it('6.7-1 a boot room link waits for the roster, hydrates the found thread, selects it through deferred(), and writes no history', async () => {
    const history = spyOnHistory();
    const h = harness('#compact&view=room&thread=room-ab', []);
    // Waiting for the roster: one subscription, no request, nothing written.
    expect(h.fakes.listeners.size).toBe(1);
    expect(h.server.reads).toHaveLength(0);
    expect(h.fakes.log).toEqual([]);

    h.fakes.notify(['a1', 'a2']);
    await Promise.resolve();
    // The roster arrived: the server is asked once, and nothing is written while the answer is awaited.
    expect(h.server.reads.map((read) => read.url)).toEqual(['/api/threads/room-ab']);
    expect(h.fakes.listeners.size).toBe(0);
    expect(h.fakes.log).toEqual([]);

    const answered = answeredThread('room-ab', ['captain', 'a1', 'a2']);
    h.server.reads[0].answer(200, structuredClone(answered));
    await settle();
    expect(h.server.reads[0].consumed).toBe(true);
    // The thread is hydrated first, then selected, through the presenter deferred() made for this link, with the host the roster gives.
    expect(h.fakes.log).toEqual(['hydrate:room-ab', 'select:room-ab']);
    expect(h.fakes.setChatThread.mock.calls).toEqual([[answered]]);
    expect(h.fakes.current().chatThreads.get('room-ab')).toEqual(answered);
    expect(h.presented).toEqual([{ ref: { kind: 'room', hostId: 'a1', threadId: 'room-ab' }, outcome: 'opened' }]);
    // This shell opens no quarters and writes no address.
    expect(h.fakes.actionCalls()).toBe(0);
    expect([h.fakes.current().activeProfileAgent, h.fakes.current().activeProfileThreadId]).toEqual([null, null]);
    expect(history.replaceState).not.toHaveBeenCalled();
    expect(history.pushState).not.toHaveBeenCalled();
    expect(h.location.hash).toBe('#compact&view=room&thread=room-ab');
    h.stop();
  });

  it('6.7-2 missing: nothing is selected and nothing is written', async () => {
    const history = spyOnHistory();
    const h = harness('#compact&view=room&thread=room-ab', ['a1']);
    // The roster is there, so the read starts at install: one request, in flight.
    expect(h.server.reads.map((read) => read.url)).toEqual(['/api/threads/room-ab']);
    h.server.reads[0].answer(404);
    await settle();
    // The premise: the reader took the server's answer, and only then is silence an answer.
    expect(h.server.reads[0].consumed).toBe(true);
    expect(h.server.reads).toHaveLength(1);
    expectUntouched(h, history, 'missing');
    h.stop();
    await expectControlSelects();
  });

  it('6.7-3 unavailable: nothing is selected and nothing is written', async () => {
    const history = spyOnHistory();
    const answers: Array<[string, (read: Read) => void]> = [
      ['500', (read) => read.answer(500)],
      ['503', (read) => read.answer(503)],
      ['401', (read) => read.answer(401)],
      ['a refused connection', (read) => read.refuse()],
      ['a 200 for another thread', (read) => read.answer(200, thread('room-xy', ['captain', 'a1']))],
      ['a 200 without participants', (read) => read.answer(200, { id: 'room-ab' })],
    ];
    for (const [label, respond] of answers) {
      const h = harness('#compact&view=room&thread=room-ab', ['a1']);
      expect(h.server.reads, label).toHaveLength(1);
      respond(h.server.reads[0]);
      await settle();
      expect(h.server.reads[0].consumed, label).toBe(true);
      expect(h.server.reads, label).toHaveLength(1);
      expectUntouched(h, history, label);
      h.stop();
    }
    await expectControlSelects();
  });

  it('6.7-4 a sidebar pick while the read is in flight wins: the link selects nothing', async () => {
    for (const neutralCurrent of [false, true]) {
      const label = neutralCurrent ? 'with a currentness that never lapses' : "with the shell's currentness";
      const h = harness('#compact&view=room&thread=room-ab', ['a1', 'a2'], { neutralCurrent });
      // The read is in flight when the Captain picks another thread, and settles, found, after the pick.
      expect(h.server.reads, label).toHaveLength(1);
      expect(h.server.reads[0].consumed, label).toBe(false);
      h.pick('picked');
      expect(h.fakes.log, label).toEqual(['select:picked']);
      h.server.reads[0].answer(200, thread('room-ab', ['captain', 'a1', 'a2']));
      await settle();
      expect(h.server.reads[0].consumed, label).toBe(true);

      expect(h.fakes.select.mock.calls, label).toEqual([['picked']]);
      if (neutralCurrent) {
        // Only the link's own presenter is left to refuse it, and it does: deferred() voids a presenter made before the pick.
        expect(h.presented.map((entry) => entry.outcome), label).toEqual(['unavailable']);
      } else {
        expect(h.presented, label).toEqual([]);
      }
      h.stop();
    }
    await expectControlSelects();
  });

  it('6.7-5 a hashchange to another room link aborts the first read and applies the second', async () => {
    const h = harness('#compact&view=room&thread=room-a', ['a1', 'a2']);
    expect(h.server.reads.map((read) => read.url)).toEqual(['/api/threads/room-a']);
    expect(h.server.reads[0].signal?.aborted).toBe(false);

    h.location.hash = '#view=room&thread=room-b';
    h.events.fire();
    // The first read is aborted with its application, and the second link asks for its own room.
    expect(h.server.reads.map((read) => read.url)).toEqual(['/api/threads/room-a', '/api/threads/room-b']);
    expect(h.server.reads[0].signal?.aborted).toBe(true);
    expect(h.server.reads[1].signal?.aborted).toBe(false);

    h.server.reads[1].answer(200, thread('room-b', ['captain', 'a2']));
    await settle();
    expect(h.server.reads[1].consumed).toBe(true);
    expect(h.fakes.log).toEqual(['hydrate:room-b', 'select:room-b']);

    // The first read was aborted: it neither hydrated nor replaced the second.
    expect(h.fakes.current().chatThreads.has('room-a')).toBe(false);
    expect(h.presented).toEqual([{ ref: { kind: 'room', hostId: 'a2', threadId: 'room-b' }, outcome: 'opened' }]);
    h.stop();
  });

  it('6.7-8 a pick while the read is in flight also keeps the found thread from being written: nothing is hydrated and nothing is selected for the link', async () => {
    const h = harness('#compact&view=room&thread=room-ab', ['a1', 'a2']);
    // The premise: the read is in flight, the Captain picks, and only then does the read settle, found.
    expect(h.server.reads).toHaveLength(1);
    expect(h.server.reads[0].consumed).toBe(false);
    h.pick('picked');
    expect(h.fakes.log).toEqual(['select:picked']);
    h.server.reads[0].answer(200, thread('room-ab', ['captain', 'a1', 'a2']));
    await settle();
    expect(h.server.reads[0].consumed).toBe(true);

    // The link is void before it writes: the pick's thread is the only thing selected, and the room's thread never enters the store.
    expect(h.fakes.setChatThread).not.toHaveBeenCalled();
    expect(h.fakes.current().chatThreads.has('room-ab')).toBe(false);
    expect(h.fakes.select.mock.calls).toEqual([['picked']]);
    expect(h.fakes.log).toEqual(['select:picked']);
    expect(h.presented).toEqual([]);
    h.stop();
    await expectControlSelects();
  });
});

/** A bare fetch-like answer with status 200, as the shells' own suites give: the presence read needs the status and the body. */
function answer(body: unknown): Response {
  return { ok: true, status: 200, redirected: false, json: async () => body } as unknown as Response;
}

/** Every request is recorded as `METHOD path`; a route answers from the table, anything else is a 404. */
function installNetwork(routes: Record<string, () => Response>) {
  const requests: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = new URL(String(input), 'http://localhost/');
    const key = `${init?.method ?? 'GET'} ${url.pathname}${url.search}`;
    requests.push(key);
    return routes[key]?.() ?? new Response('{}', { status: 404 });
  }));
  return { count: (key: string): number => requests.filter((request) => request === key).length };
}

const shownIn = (testId: string) => {
  const pane = screen.getByTestId(testId);
  return { agent: pane.getAttribute('data-agent-id'), thread: pane.getAttribute('data-thread-id') };
};
const stubShows = () => {
  const stub = screen.getByTestId('profile-chat-stub');
  return { agent: stub.getAttribute('data-agent-id'), thread: stub.getAttribute('data-thread-id') };
};
/** Mobile's header label: the span before the CHAT / MESH toggle. */
const header = (): string => screen.getByTestId('mobile-view-toggle').previousElementSibling?.textContent ?? '';
const quarters = () => {
  const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
  return { activeProfileAgent, activeProfileThreadId };
};

describe('the shells render a room link', () => {
  let storeBefore: ReturnType<typeof useStore.getState>;
  let storageBefore: Array<[string, string]>;

  beforeEach(() => {
    storageBefore = [];
    for (let index = 0; index < localStorage.length; index += 1) {
      const key = localStorage.key(index);
      if (key !== null) storageBefore.push([key, localStorage.getItem(key) ?? '']);
    }
    localStorage.clear();
    storeBefore = useStore.getState();
    useStore.setState({
      agents: roster(['alpha', 'beta']), chatThreads: new Map(), activeThreadId: null, threadIdByAgent: new Map(),
      activeProfileAgent: null, activeProfileThreadId: null, agentConversations: new Map(),
      threadMessages: new Map(), chatsOpen: false,
    });
  });

  afterEach(() => {
    cleanup();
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
    localStorage.clear();
    for (const [key, value] of storageBefore) localStorage.setItem(key, value);
  });

  it('6.7-6 Compact: #compact&view=room&thread=room-ab shows room-ab in compact-conversation, and activeProfileAgent and activeProfileThreadId stay null', async () => {
    const answered = answeredThread('room-ab', ['alpha', 'beta']);
    const net = installNetwork({ 'GET /api/threads/room-ab': () => answer(structuredClone(answered)) });
    window.history.replaceState(null, '', '#compact&view=room&thread=room-ab');
    render(<CompactApp />);
    // The roster is there, so the link's read starts at mount, and the pane has no thread until the server answers.
    expect(net.count('GET /api/threads/room-ab')).toBe(1);
    expect(shownIn('compact-conversation').thread).toBe('');

    await act(async () => { await settle(); });
    await waitFor(() => expect(shownIn('compact-conversation')).toEqual({ agent: 'alpha', thread: 'room-ab' }));
    expect(stubShows()).toEqual({ agent: 'alpha', thread: 'room-ab' });
    expect(net.count('GET /api/threads/room-ab')).toBe(1);
    // The server's copy is hydrated and selected as the conversation; no quarters open and nothing is written to the address.
    expect(useStore.getState().chatThreads.get('room-ab')).toEqual(answered);
    expect(useStore.getState().activeThreadId).toBe('room-ab');
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
    expect(window.location.hash).toBe('#compact&view=room&thread=room-ab');
  });

  it('6.7-7 Mobile: #view=room&thread=room-ab on a PADD shows room-ab in mobile-conversation under its title', async () => {
    const answered = answeredThread('room-ab', ['alpha', 'beta']);
    const net = installNetwork({ 'GET /api/threads/room-ab': () => answer(structuredClone(answered)) });
    window.history.replaceState(null, '', '#view=room&thread=room-ab');
    render(<MobileShell />);
    // The roster is there, so the link's read starts at mount, and the pane has no thread (and the header not the room's title) until the server answers.
    expect(net.count('GET /api/threads/room-ab')).toBe(1);
    expect(shownIn('mobile-conversation').thread).toBe('');
    expect(header()).not.toBe(answered.title);

    await act(async () => { await settle(); });
    await waitFor(() => expect(shownIn('mobile-conversation')).toEqual({ agent: 'alpha', thread: 'room-ab' }));
    expect(stubShows()).toEqual({ agent: 'alpha', thread: 'room-ab' });
    expect(header()).toBe(answered.title);
    expect(net.count('GET /api/threads/room-ab')).toBe(1);
    expect(useStore.getState().chatThreads.get('room-ab')).toEqual(answered);
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
    expect(window.location.hash).toBe('#view=room&thread=room-ab');
  });
});
