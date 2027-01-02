/* BF-1220 (#2034): the Self-image tab shows the crew member on screen, not the one before him.
 *
 * Real: AgentProfilePanel, SelfImageTab with its divergence history, useStore and useLessonsStore.
 * Module doubles (8 `vi.mock`s, each renders nothing): the chat tab, the artifact drawer, the avatar popout, and the
 * Work, Info, Service, Health and Memory tabs.
 * Global doubles:
 * - `fetch` answers the panel's own reads at once (the avatars flag, the lesson status, the profiles) and does not list
 *   them. It lists each telemetry and history read in `calls` and holds it until the case or the afterEach settles it.
 *   It lists and rejects any other request.
 * - `WebSocket`, in the cases that open the tab with 'socket': it lists each socket in `calls` and delivers only what the
 *   case gives it. The other cases have no WebSocket (`src/test/setup.ts`), so the tab uses its HTTP fallback at once.
 * - fake timers: the tab's polls (2 s and 5 s) run only when a case moves the clock.
 * BF-1242 (#2034 F528) adds the H cases: a read of the divergence history that fails. They wrap the `fetch` double in a
 * counter, because it does not list the panel's own reads.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { Agent, AgentProfileData } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('../ProfileChatTab', () => ({ ProfileChatTab: () => null }));
vi.mock('../../artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));

type Id = 'kirk' | 'spock';

const TREND: Record<Id, number> = { kirk: 0.12, spock: -0.05 };
const EMOTION: Record<Id, string> = { kirk: 'warm', spock: 'concerned' };

// What the tab shows for each of them.
const LOADING = 'Awaiting telemetry…';
const HISTORY_LOADING = 'loading…';
const FAILED = 'telemetry error: Error: HTTP 500';
const SIGNAL: Record<Id, string> = { kirk: 'trust_delta: +0.12', spock: 'trust_delta: -0.05' };
const noteOf = (id: Id): string => `Reply intended as \`${EMOTION[id]}\`: the rule check named \`intent_${EMOTION[id]}\` `
  + '(rule match 1.00, signed divergence +0.00).';
const entryOf = (id: Id): string => `22:13:20 ${noteOf(id)}`;

const telemetry = (id: Id): string => `/api/agent/${id}/avatar-telemetry`;
const history = (id: Id): string => `/api/agent/${id}/avatar-telemetry/divergence-history?limit=20`;
const stream = (id: Id): string => `socket /api/agent/${id}/avatar-telemetry-stream`;
const TAB_READ = /^\/api\/agent\/(kirk|spock)\/avatar-telemetry(\/divergence-history\?limit=20)?$/;
const PROFILE_READ = /^\/api\/agent\/(kirk|spock)\/profile$/;

const agentOf = (id: Id): Agent => ({
  id, agentType: 'scout', callsign: id, displayName: 'Scout', pool: 'ops', state: 'active',
  confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
});

const profileOf = (id: Id): AgentProfileData => ({
  id, agentType: 'scout', callsign: id, displayName: 'Scout', rank: 'ensign', agencyLevel: 'reactive',
  department: 'ops', state: 'active', tier: 'domain', pool: 'ops', isCrew: true, trust: 0.7, confidence: 0.8,
  trustHistory: [], personality: {}, specialization: [], hebbianConnections: [],
  memoryCount: 0, uptime: 0, proactiveCooldown: null,
});

const snapshotOf = (id: Id) => ({
  agent_id: id,
  expression_resting: 'neutral',
  current_signals: { trust_delta: TREND[id], load: 0, working_state: 'idle', tier3_alert: false },
  mouth_active: false,
  applied_modulation: null,
  dsl_summary: null,
  last_observed_at: 1700000000,
  degraded_reasons: [],
  sampling_rate_ms: 250,
  sampling_tier: 'high',
});

const historyOf = (id: Id) => ({
  agent_id: id,
  history: [{
    timestamp: 1700000000,
    result: {
      intent_emotion: EMOTION[id], applied_fired_rules: [`intent_${EMOTION[id]}`], match_score: 1,
      signed_divergence: 0, magnitude: 0, corrected: false, delivery: null,
    },
    note: noteOf(id),
  }],
  aggregate: { window_size: 1, total: 1, diverged: 0, percentage: 0 },
});

const reply = (body: unknown, status = 200): Response =>
  ({ ok: status === 200, status, json: async () => body }) as Response;

let calls: string[];
let held: Array<{ url: string; resolve: (response: Response) => void; reject: (reason: Error) => void }>;
let sockets: FakeSocket[];

class FakeSocket {
  path: string;
  closed = false;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(url: string) {
    this.path = `socket ${new URL(url).pathname}`;
    calls.push(this.path);
    sockets.push(this);
  }

  close(): void {
    this.closed = true;
  }
}

const flush = (): Promise<void> => act(async () => {
  for (let turn = 0; turn < 12; turn += 1) await Promise.resolve();
});

/** Settles every held read of `url` with an answer. */
async function answer(url: string, body: unknown, status = 200): Promise<void> {
  for (const read of held) if (read.url === url) read.resolve(reply(body, status));
  await flush();
}

/** Settles every held read of `url` with no answer. */
async function drop(url: string): Promise<void> {
  for (const read of held) if (read.url === url) read.reject(new TypeError('Failed to fetch'));
  await flush();
}

function socketOf(id: Id): FakeSocket {
  const socket = sockets.find((candidate) => candidate.path === stream(id));
  if (!socket) throw new Error(`premise: no socket was opened for ${id}`);
  return socket;
}

/** Opens a crew member's socket and delivers a full first snapshot, as when the vessel's first send succeeds. */
async function connect(id: Id): Promise<void> {
  const socket = socketOf(id);
  await act(async () => {
    socket.onopen?.();
    socket.onmessage?.({ data: JSON.stringify({ type: 'snapshot', ...snapshotOf(id) }) });
  });
  await flush();
}

/** What the tab shows of its loading line, its error line, its trust signal and its divergence history, in this order. */
const shown = (): string[] => [
  'self-image-loading', 'self-image-error', 'signal-trust-delta',
  'divergence-loading', 'divergence-error', 'divergence-history-entry',
].flatMap((id) => screen.queryAllByTestId(id).map((element) => element.textContent ?? ''));

/** Shows a crew member in the panel with the store's action that the roster, an orb and the palette reach. */
async function show(id: Id): Promise<void> {
  act(() => { useStore.getState().openAgentProfile(id); });
  await flush();
}

/** Opens the panel for kirk on its Self-image tab, with his first snapshot still on its way. */
async function open(transport: 'socket' | 'http'): Promise<void> {
  if (transport === 'socket') vi.stubGlobal('WebSocket', FakeSocket);
  render(<AgentProfilePanel />);
  await flush();
  fireEvent.click(screen.getByRole('button', { name: 'Self-image' }));
  await flush();
  expect(shown(), 'premise: kirk has no snapshot yet').toEqual([LOADING]);
  expect(calls, 'premise: one request for kirk').toEqual([transport === 'socket' ? stream('kirk') : telemetry('kirk')]);
}

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.clear();
  resetLessonsStoreForTests();
  calls = [];
  held = [];
  sockets = [];
  vi.stubGlobal('fetch', async (input: unknown): Promise<Response> => {
    const url = String(input);
    if (url === '/api/config/avatars-enabled') return reply({ enabled: false });
    if (url === '/api/lessons/status') return reply({}, 404);
    const profile = PROFILE_READ.exec(url);
    if (profile) return reply(profileOf(profile[1] as Id));
    calls.push(url);
    if (!TAB_READ.test(url)) throw new Error('Not expected');
    return new Promise<Response>((resolve, reject) => { held.push({ url, resolve, reject }); });
  });
  useStore.setState({
    agents: new Map([['kirk', agentOf('kirk')], ['spock', agentOf('spock')]]),
    activeProfileAgent: 'kirk',
    activeProfileThreadId: null,
    notificationNavigation: null,
    chatThreads: new Map(),
    threadIdByAgent: new Map(),
    agentConversations: new Map(),
  });
});

// The panel goes first, so that a read settled here starts nothing new. Also when an assertion threw.
afterEach(async () => {
  cleanup();
  for (const read of held) read.resolve(reply({}, 404));
  await flush();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
});

describe('the Self-image tab belongs to the crew member on screen (BF-1220)', () => {
  it('S-1 until the new crew member has a snapshot the tab says that it waits, and then his own values come', async () => {
    await open('socket');
    await connect('kirk');
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), "premise: kirk's values and history are on screen").toEqual([SIGNAL.kirk, entryOf('kirk')]);
    const body = screen.getByTestId('self-image-tab').parentElement;

    await show('spock');
    expect(shown()).toEqual([LOADING]);
    expect(body?.isConnected, "the panel's body was not rebuilt").toBe(true);
    expect(socketOf('kirk').closed, "kirk's socket is closed").toBe(true);

    await connect('spock');
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);
    await answer(history('spock'), historyOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, entryOf('spock')]);
    expect(calls).toEqual([stream('kirk'), history('kirk'), stream('spock'), history('spock')]);
  });

  it.each<[string, boolean]>([
    ['answer', false],
    ['fail', true],
  ])('S-2 the reads of the earlier crew member %s late: they change nothing', async (_label, fails) => {
    await open('http');
    await answer(telemetry('kirk'), snapshotOf('kirk'));
    await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
    expect(calls, "premise: kirk's history and his second telemetry read run")
      .toEqual([telemetry('kirk'), history('kirk'), telemetry('kirk')]);
    await show('spock');
    await answer(telemetry('spock'), snapshotOf('spock'));
    expect(shown(), "premise: spock's values are on screen").toEqual([SIGNAL.spock, HISTORY_LOADING]);

    if (fails) {
      await drop(telemetry('kirk'));
      await drop(history('kirk'));
    } else {
      await answer(telemetry('kirk'), snapshotOf('kirk'));
      await answer(history('kirk'), historyOf('kirk'));
    }
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);

    await answer(history('spock'), historyOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, entryOf('spock')]);
    // Sorted: the order of spock's two reads is not what this case is about.
    expect([...calls].sort()).toEqual([
      telemetry('kirk'), history('kirk'), telemetry('kirk'), telemetry('spock'), history('spock'),
    ].sort());
  });

  it('S-3 when the read for the new crew member fails, the earlier values do not stand under his error', async () => {
    await open('http');
    await answer(telemetry('kirk'), snapshotOf('kirk'));
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), "premise: kirk's values and history are on screen").toEqual([SIGNAL.kirk, entryOf('kirk')]);

    await show('spock');
    await answer(telemetry('spock'), null, 500);
    expect(shown()).toEqual([FAILED, HISTORY_LOADING]);
    expect(calls).toEqual([telemetry('kirk'), history('kirk'), telemetry('spock'), history('spock')]);
  });

  it('S-4 the error of one crew member does not stay for the next', async () => {
    await open('http');
    await answer(telemetry('kirk'), null, 500);
    expect(shown(), "premise: kirk's error is on screen").toEqual([FAILED, HISTORY_LOADING]);

    await show('spock');
    expect(shown()).toEqual([LOADING]);
    await answer(telemetry('spock'), snapshotOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);
    expect(calls).toEqual([telemetry('kirk'), history('kirk'), telemetry('spock'), history('spock')]);
  });

  it('S-5 the same crew member again, and a panel that draws again, keep the values and read nothing', async () => {
    await open('socket');
    await connect('kirk');
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), "premise: kirk's values and history are on screen").toEqual([SIGNAL.kirk, entryOf('kirk')]);

    await show('kirk');
    // A new map of the crew, as an event of the vessel gives the store: the panel draws again.
    act(() => { useStore.setState({ agents: new Map(useStore.getState().agents) }); });
    await flush();
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expect(calls).toEqual([stream('kirk'), history('kirk')]);
  });
});

describe('a read of the divergence history that fails (BF-1242)', () => {
  const lineOf = (cause: string): string => `history read failed: ${cause}`;
  /** How often `fetch` was called, for any address. */
  const asked = (): number => vi.mocked(fetch).mock.calls.length;
  /** `asked()` before the first read of the history. */
  let before: number;

  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn(fetch));
  });

  /** So far the tab opened kirk's socket and read his history `reads` times; since `before` nothing else was requested. */
  function expectReads(reads: number): void {
    expect(calls).toEqual([stream('kirk'), ...Array<string>(reads).fill(history('kirk'))]);
    expect(asked()).toBe(before + reads);
  }

  /** Opens the tab with kirk's values on screen and the first read of his history out. */
  async function openHistory(): Promise<void> {
    await open('socket');
    before = asked();
    await connect('kirk');
    expect(shown(), 'premise: his history is being read').toEqual([SIGNAL.kirk, HISTORY_LOADING]);
    expectReads(1);
  }

  /** Moves the clock to the next read of the history, which is number `reads`. */
  async function poll(reads: number): Promise<void> {
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expectReads(reads);
  }

  it.each<{ label: string; fail: () => Promise<void>; cause: string }>([
    { label: 'unknown', fail: () => answer(history('kirk'), { detail: 'Agent kirk not found' }, 404), cause: 'Error: HTTP 404' },
    { label: 'lost', fail: () => drop(history('kirk')), cause: 'TypeError: Failed to fetch' },
    {
      label: 'not-json',
      fail: async () => {
        const page = { ok: true, status: 200, json: async () => { throw new SyntaxError('Unexpected token'); } };
        for (const read of held) if (read.url === history('kirk')) read.resolve(page as unknown as Response);
        await flush();
      },
      cause: 'SyntaxError: Unexpected token',
    },
  ])('H-1 [$label] the first read fails: the line replaces the loading line until a read succeeds', async ({ fail, cause }) => {
    await openHistory();
    await fail();
    expect(shown()).toEqual([SIGNAL.kirk, lineOf(cause)]);

    await poll(2);
    expect(shown()).toEqual([SIGNAL.kirk, lineOf(cause)]);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(2);
  });

  it('H-2 a later read fails: the last history stays under the line, and a second failure replaces the cause', async () => {
    await openHistory();
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), 'premise: his history is on screen').toEqual([SIGNAL.kirk, entryOf('kirk')]);

    await poll(2);
    await drop(history('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, lineOf('TypeError: Failed to fetch'), entryOf('kirk')]);
    expect(screen.getByTestId('divergence-error').nextElementSibling).toBe(screen.getByTestId('divergence-aggregate'));

    await poll(3);
    await answer(history('kirk'), null, 500);
    expect(shown()).toEqual([SIGNAL.kirk, lineOf('Error: HTTP 500'), entryOf('kirk')]);

    await poll(4);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(4);
  });

  it('H-3 a section that a 503 has hidden stays hidden when a read fails', async () => {
    await openHistory();
    await answer(history('kirk'), { detail: 'divergence_detection_disabled' }, 503);
    expect(shown()).toEqual([SIGNAL.kirk]);

    await poll(2);
    await drop(history('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk]);

    await poll(3);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(3);
  });

  it('H-4 a 503 hides the line too, and it does not come back with the history', async () => {
    await openHistory();
    await answer(history('kirk'), null, 500);
    expect(shown()).toEqual([SIGNAL.kirk, lineOf('Error: HTTP 500')]);

    await poll(2);
    await answer(history('kirk'), { detail: 'divergence_detection_disabled' }, 503);
    expect(shown()).toEqual([SIGNAL.kirk]);

    await poll(3);
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expectReads(3);
  });

  it('H-5 the line stands beside the telemetry error, and neither stays for the next crew member', async () => {
    await open('http');
    await answer(telemetry('kirk'), null, 500);
    expect(shown(), "premise: kirk's telemetry error is on screen").toEqual([FAILED, HISTORY_LOADING]);
    before = asked();
    await answer(history('kirk'), null, 500);
    expect(shown()).toEqual([FAILED, lineOf('Error: HTTP 500')]);
    expect(asked(), 'a failure asks for nothing').toBe(before);

    await show('spock');
    expect(shown()).toEqual([LOADING]);
    await answer(telemetry('spock'), snapshotOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);
    expect(calls).toEqual([telemetry('kirk'), history('kirk'), telemetry('spock'), history('spock')]);
  });
});
