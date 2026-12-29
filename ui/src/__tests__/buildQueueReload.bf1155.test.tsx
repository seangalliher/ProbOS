/** BF-1155 (#2034 F315): a page that connects reads the vessel's build queue. The store, the socket hook and the surfaces are
 * real. `fetch` answers the queue's planned replies and the routes in READS, and a request for anything else fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react';
import { FullKanban } from '../components/bridge/FullKanban';
import { IntentSurface } from '../components/IntentSurface';
import { ViewSwitcher } from '../components/ViewSwitcher';
import { useWebSocket } from '../hooks/useWebSocket';
import type { BuildQueueItem } from '../store/types';
import { useStore } from '../store/useStore';

type Reply = () => Response | Promise<Response>;

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

const QUEUE = '/api/build/queue';
const UNREAD = 'The build queue could not be read; the page keeps what it shows.';
const FIRST = 'a'.repeat(32);
const SECOND = 'b'.repeat(32);
/** What the store asks for after a snapshot, and what the main chat asks for when it mounts. */
const READS: Record<string, unknown> = {
  '/api/recreation/active': { game: null },
  '/api/wardroom/dms': [],
  '/api/capability-requests/actionable': { view: 'actionable', requests: [] },
  '/api/skill-requests?status=pending': { requests: [] },
  '/api/system/extensions': { commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] },
};

class FakeSocket {
  static all: FakeSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor() {
    FakeSocket.all.push(this);
  }

  close(): void {}
}

/** The answers to the reads of the queue, in order. */
let replies: Reply[] = [];
let heldReplies: HeldReply[] = [];
let queueReads = 0;
let unexpected: string[] = [];
let sequence = 0;
let warnings: string[] = [];

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const build = (id: string, status: BuildQueueItem['status']): BuildQueueItem => ({
  id, title: `Build ${id}`, ad_number: 0, status, priority: 5, worktree_path: '', builder_id: '',
  error: status === 'failed' ? 'rejected by Captain' : '', file_footprint: ['ui/src/a.ts'], commit_hash: '',
});
const answer = (...items: unknown[]): Response => json({ status: 'ok', items, active_count: items.length });
const good = (...items: unknown[]): Reply => () => answer(...items);
const failure = (): Response => json({ status: 'ok', items: [] }, 500);

function respond(url: string): Response | Promise<Response> {
  if (url in READS) return json(READS[url]);
  if (url === QUEUE) {
    queueReads += 1;
    const reply = replies.shift();
    if (reply) return reply();
  }
  unexpected.push(url);
  throw new TypeError(`no reply planned for ${url}`);
}

/** As the browser does, a request rejects when its signal aborts. */
async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const aborted = new Promise<never>((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
  });
  return Promise.race([respond(`${init?.method && init.method !== 'GET' ? `${init.method} ` : ''}${String(input)}`), aborted]);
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

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

const socket = (): FakeSocket => FakeSocket.all[FakeSocket.all.length - 1];

async function send(type: string, data: Record<string, unknown>, generation = FIRST): Promise<void> {
  sequence += 1;
  const data_ = JSON.stringify({ type, data, timestamp: 1, stream: { generation, sequence } });
  act(() => { socket().onmessage?.({ data: data_ }); });
  await pass();
}

async function open(): Promise<void> {
  act(() => { socket().onopen?.(); });
  await pass();
}

async function connect(generation = FIRST): Promise<void> {
  await open();
  await send('state_snapshot', {
    agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
  }, generation);
}

/** The socket drops, and the hook opens the next one after its first delay. */
async function drop(): Promise<void> {
  const before = FakeSocket.all.length;
  act(() => { socket().onclose?.(); });
  await pass(1000);
  expect(FakeSocket.all).toHaveLength(before + 1);
}

async function settle(held: HeldReply, response: Response): Promise<void> {
  held.settle(response);
  await pass();
}

const page = (): void => { renderHook(() => useWebSocket()); };
const shown = (): string[] => (useStore.getState().buildQueue ?? []).map((item) => `${item.id} ${item.status}`);
const tasks = (): string[] => (useStore.getState().missionControlTasks ?? []).map((task) => `${task.id} ${task.status}`);
const warned = (): number => warnings.filter((text) => text === UNREAD).length;

function ChatPage() {
  useWebSocket();
  return <IntentSurface />;
}

function StagePage() {
  useWebSocket();
  return <><ViewSwitcher /><FullKanban /></>;
}

beforeEach(() => {
  vi.useFakeTimers();
  FakeSocket.all = [];
  replies = [];
  heldReplies = [];
  queueReads = 0;
  unexpected = [];
  sequence = 0;
  warnings = [];
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useStore.setState({ chatHistory: [] });
  vi.spyOn(console, 'warn').mockImplementation((...parts: unknown[]) => { warnings.push(String(parts[0])); });
  vi.stubGlobal('fetch', vi.fn(network));
  vi.stubGlobal('WebSocket', FakeSocket);
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open. A failure changes nothing that the page holds.
  for (const held of heldReplies) held.settle(failure());
  await pass();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
});

describe('BF-1155: a page that connects shows the build queue', () => {
  it('Q-1 a fresh page shows a build in review in the main chat, with Approve and Reject', async () => {
    replies = [good(build('b-1', 'reviewing'))];
    render(<ChatPage />);
    fireEvent.click(screen.getByText(/Ask ProbOS/));
    await open();
    expect(queueReads).toBe(0);

    await connect();
    expect(queueReads).toBe(1);
    expect(screen.getAllByText('Build b-1')).toHaveLength(1);
    expect(screen.getAllByText('Approve')).toHaveLength(1);
    expect(screen.getAllByText('Reject')).toHaveLength(1);
    expect(useStore.getState().chatHistory).toEqual([]);
  });

  it('Q-2 a fresh page offers KANBAN, and the board has the build', async () => {
    replies = [good(build('b-1', 'reviewing'))];
    useStore.setState({ mainViewer: 'work' });
    render(<StagePage />);
    expect(screen.queryByText('KANBAN')).toBeNull();

    await connect();
    expect(screen.getAllByText('KANBAN')).toHaveLength(1);
    expect(screen.getAllByText('1 task')).toHaveLength(1);
    expect(screen.getAllByText('Approve')).toHaveLength(1);
    expect(screen.getAllByText('Reject')).toHaveLength(1);
  });

  it('Q-3 a reconnect reads again, and an empty queue clears the page', async () => {
    const second = hold();
    replies = [good(build('b-1', 'reviewing')), second.reply];
    page();
    await connect();
    expect(shown()).toEqual(['b-1 reviewing']);

    await drop();
    await connect(SECOND);
    expect(second.state).toBe('held');
    expect(shown()).toEqual(['b-1 reviewing']);

    await settle(second, answer());
    expect(useStore.getState().buildQueue).toBeNull();
    expect(useStore.getState().missionControlTasks).toBeNull();
    expect(queueReads).toBe(2);
    expect(warned()).toBe(0);
  });

  it('Q-4 a resync reads again', async () => {
    replies = [good(build('b-1', 'queued')), good(build('b-1', 'reviewing'))];
    page();
    await connect();
    expect(shown()).toEqual(['b-1 queued']);

    await send('resync_required', {});
    expect(queueReads).toBe(2);
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(tasks()).toEqual(['b-1 review']);
  });

  it.each<{ name: string; reply: Reply }>([
    { name: 'a 500 that holds an empty list', reply: failure },
    { name: 'a rejected request', reply: () => Promise.reject(new TypeError('Failed to fetch')) },
    { name: 'not JSON', reply: () => new Response('<html></html>', { status: 200 }) },
    { name: 'no list', reply: () => json({ status: 'ok' }) },
    { name: 'an entry without its files', reply: good({ ...build('b-2', 'reviewing'), file_footprint: null }) },
  ])('Q-5 [$name] a failed read keeps what the page shows', async ({ reply }) => {
    replies = [good(build('b-1', 'reviewing')), reply];
    page();
    await connect();
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(warned()).toBe(0);

    await send('resync_required', {});
    expect(queueReads).toBe(2);
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(tasks()).toEqual(['b-1 review']);
    expect(warned()).toBe(1);
  });

  it('Q-6 a read without an answer ends after 15 s, and the events still count', async () => {
    const held = hold();
    replies = [held.reply];
    page();
    await connect();
    expect(held.state).toBe('held');

    await pass(14_000);
    expect(warned()).toBe(0);
    await pass(1_000);
    expect(warned()).toBe(1);
    expect(shown()).toEqual([]);

    await send('build_queue_item', { item: build('b-1', 'reviewing') });
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(queueReads).toBe(1);
  });
});

describe('BF-1155: which answer counts', () => {
  it('Q-7 a whole list by event stands over the answer of a read that was on its way', async () => {
    const held = hold();
    replies = [held.reply];
    page();
    await connect();
    expect(held.state).toBe('held');

    await send('build_queue_update', { items: [build('b-2', 'reviewing')] });
    expect(shown()).toEqual(['b-2 reviewing']);

    await settle(held, answer(build('b-1', 'reviewing')));
    expect(shown()).toEqual(['b-2 reviewing']);
    expect(tasks()).toEqual(['b-2 review']);
    expect(warned()).toBe(0);
  });

  it('Q-8 builds by event stand over the same builds of the answer, and the other builds are added', async () => {
    const held = hold();
    replies = [held.reply];
    page();
    await connect();
    expect(held.state).toBe('held');

    await send('build_queue_item', { item: build('b-1', 'reviewing') });
    await send('build_queue_item', { item: build('b-3', 'failed') });
    expect(shown()).toEqual(['b-1 reviewing', 'b-3 failed']);

    await settle(held, answer(build('b-1', 'queued'), build('b-2', 'reviewing')));
    expect(shown()).toEqual(['b-1 reviewing', 'b-2 reviewing', 'b-3 failed']);
    expect(tasks()).toEqual(['b-1 review', 'b-2 review', 'b-3 failed']);
  });

  it.each(['last', 'first'])('Q-9 [the older answers %s] after a second connect only the newer read counts', async (order) => {
    const older = hold();
    const newer = hold();
    replies = [older.reply, newer.reply];
    page();
    await connect();
    expect(older.state).toBe('held');
    await drop();
    await connect(SECOND);
    expect(newer.state).toBe('held');

    if (order === 'first') {
      await settle(older, answer(build('b-1', 'reviewing')));
      expect(shown()).toEqual([]);
    }
    await settle(newer, answer(build('b-2', 'reviewing')));
    expect(shown()).toEqual(['b-2 reviewing']);
    if (order === 'last') await settle(older, answer(build('b-1', 'reviewing')));
    expect(shown()).toEqual(['b-2 reviewing']);
    expect(older.state).toBe('answered');
    expect(warned()).toBe(0);
  });

  it('Q-10 when the newer read fails, an older answer does not take its place', async () => {
    const older = hold();
    const newer = hold();
    replies = [good(build('b-0', 'reviewing')), older.reply, newer.reply];
    page();
    await connect();
    expect(shown()).toEqual(['b-0 reviewing']);
    await send('resync_required', {});
    await send('resync_required', {});
    expect([older.state, newer.state]).toEqual(['held', 'held']);

    await settle(newer, failure());
    expect(shown()).toEqual(['b-0 reviewing']);
    expect(warned()).toBe(1);

    await settle(older, answer(build('b-1', 'reviewing')));
    expect(older.state).toBe('answered');
    expect(shown()).toEqual(['b-0 reviewing']);
    expect(warned()).toBe(1);
  });
});
