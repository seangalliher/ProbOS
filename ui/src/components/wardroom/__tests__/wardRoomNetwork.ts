/** BF-1142 to BF-1144 (#2034): the network double of the Ward Room tests. The panel, its parts and the store are the real
 *  ones. Each route is listed with its usual answer. A case can line up other answers for a request, or hold one and settle it
 *  later. A request that is not listed is kept in `unexpected`, which each file checks after every case: the page's own `catch`
 *  could turn a refusal by this double into an ordinary line. */
import { act, fireEvent, screen, within } from '@testing-library/react';
import { vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { WardRoomChannel, WardRoomPost, WardRoomThread } from '../../../store/types';

export const SHIP = 'wr-ship';
export const LAB = 'wr-lab';
export const DM = 'wr-dm';
export const AGENT = 'wr-agent';
export const A = 'wr-a';
export const B = 'wr-b';
export const ANSWER = 'Aye, Captain.';
export const LOG_WORDS = 'A word in private';

export const READ = (threadId: string): string => `GET /api/wardroom/threads/${threadId}`;
export const POST = (threadId: string): string => `POST /api/wardroom/threads/${threadId}/posts`;
export const CHAT = `POST /api/agent/${AGENT}/chat`;
export const NEW_THREAD = (channelId: string): string => `POST /api/wardroom/channels/${channelId}/threads`;

export interface Answer { status: number; body: unknown }
export type Plan = Answer | 'hold' | 'reject';
interface Sent { key: string; body: Record<string, unknown> | null; headers: Headers }
interface Held { key: string; settle: (outcome: Answer | 'reject') => void }

export function threadOf(id: string, over: Partial<WardRoomThread> = {}): WardRoomThread {
  return {
    id, channel_id: SHIP, author_id: AGENT, title: `Thread ${id}`, body: '', created_at: 0, last_activity: 0,
    pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 1, net_score: 0,
    author_callsign: 'Aria', channel_name: 'ship', target_agent_id: AGENT, ...over,
  };
}

export function postOf(threadId: string, id = `${threadId}-post`, body = `Words of ${threadId}`): WardRoomPost {
  return {
    id, thread_id: threadId, parent_id: null, author_id: AGENT, body, created_at: 0, edited_at: null, deleted: false,
    delete_reason: '', deleted_by: '', net_score: 0, author_callsign: 'Aria',
  };
}

export function channelOf(id: string, name: string, type: WardRoomChannel['channel_type']): WardRoomChannel {
  return {
    id, name, channel_type: type, department: '', created_by: 'system', created_at: 0, archived: false, description: '',
  };
}

function dmChannels() {
  return [{
    channel: { id: DM, name: 'dm-captain-aria', description: 'Aria', created_at: 0 },
    latest_thread: threadOf('wr-dm-thread', { body: LOG_WORDS }), thread_count: 1, target_agent_id: AGENT,
  }];
}

function response({ status, body }: Answer): Response {
  return { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) } as unknown as Response;
}

const usualRead = (threadId: string) => () => ({ thread: threadOf(threadId), posts: [postOf(threadId)] });
const usualList = () => ({ threads: [threadOf(A), threadOf(B)] });
const unread = () => ({});

/** Every route the cases reach, without its query, and the body of its usual answer. The page does not read an `unread` one. */
const ROUTES: ReadonlyMap<string, () => unknown> = new Map<string, () => unknown>([
  [READ(A), usualRead(A)],
  [READ(B), usualRead(B)],
  [POST(A), unread],
  [POST(B), unread],
  [CHAT, () => ({ response: ANSWER })],
  ['POST /api/chat/attachments/multipart', () => (
    { attachment_id: 'wr-file', url: '', mime: 'image/png', sha256: '', size_bytes: 1 }
  )],
  [NEW_THREAD(SHIP), unread],
  [`GET /api/wardroom/channels/${SHIP}/threads`, usualList],
  [`GET /api/wardroom/channels/${LAB}/threads`, usualList],
  [`GET /api/wardroom/channels/${DM}/threads`, usualList],
  ['GET /api/wardroom/channels', () => ({ channels: [channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom')] })],
  ['GET /api/wardroom/dms', dmChannels],
  ['GET /api/wardroom/notifications', () => ({ unread: {} })],
  ['GET /api/recreation/active', () => ({ game: null })], // the store asks for it after a snapshot
  ['GET /api/build/queue', () => ({ status: 'ok', items: [], active_count: 0 })], // and for this one (BF-1155)
]);

function usualAnswer(key: string): Answer {
  const body = ROUTES.get(key);
  return body ? { status: 200, body: body() } : { status: 404, body: { detail: 'Not Found' } };
}

/** Lets every answer that is ready be handled. It uses no timer. */
export async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); });
}

export class WardRoomNetwork {
  private readonly sent: Sent[] = [];
  private readonly held: Held[] = [];
  private readonly plans = new Map<string, Plan[]>();
  /** The requests for a route that `ROUTES` does not list, planned or not. */
  readonly unexpected: string[] = [];

  constructor() {
    vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) => this.answer(String(input), init));
  }

  /** Lines up the next answers of `key` (`METHOD /path`, without its query). Each is used once, in order. */
  plan(key: string, ...plans: Plan[]): void {
    this.plans.set(key, [...(this.plans.get(key) ?? []), ...plans]);
  }

  /** The requests of `key` so far. */
  of(key: string): Sent[] {
    return this.sent.filter((request) => request.key === key);
  }

  /** Settles the oldest held request of `key`, with its usual answer unless told otherwise. */
  async settle(key: string, outcome?: Answer | 'reject'): Promise<void> {
    const index = this.held.findIndex((entry) => entry.key === key);
    if (index < 0) throw new Error(`no held request: ${key}`);
    const [entry] = this.held.splice(index, 1);
    entry.settle(outcome ?? usualAnswer(key));
    await flush();
  }

  /** How many requests are still held. */
  get holding(): number {
    return this.held.length;
  }

  /** The end of a case: rejects every request that is still held, so that no read of it ends in a later case. */
  async dispose(): Promise<void> {
    this.plans.clear(); // nothing that is asked from here on is held
    for (const entry of this.held.splice(0)) entry.settle('reject');
    await flush();
  }

  private answer(input: string, init?: RequestInit): Promise<Response> {
    const key = `${init?.method ?? 'GET'} ${input.split('?')[0]}`;
    this.sent.push({
      key,
      body: typeof init?.body === 'string' ? JSON.parse(init.body) as Record<string, unknown> : null,
      headers: new Headers(init?.headers),
    });
    if (!ROUTES.has(key)) this.unexpected.push(key);
    const plan = this.plans.get(key)?.shift() ?? usualAnswer(key);
    if (plan === 'reject') return Promise.reject(new TypeError('Failed to fetch'));
    if (plan !== 'hold') return Promise.resolve(response(plan));
    return new Promise<Response>((resolve, reject) => {
      this.held.push({
        key,
        settle: (outcome) => {
          if (outcome === 'reject') reject(new TypeError('Failed to fetch'));
          else resolve(response(outcome));
        },
      });
    });
  }
}

/** The Ward Room, shown, with threads A and B in its list and none of them open. */
export function seedWardRoom(view: 'channels' | 'dm-detail', mode: 'docked' | 'floating' | 'maximized'): void {
  useStore.setState({
    wardRoomOpen: true,
    wardRoomDisplayMode: mode,
    wardRoomWindowRect: { x: 80, y: 80, w: 720, h: 640 },
    wardRoomView: view,
    wardRoomChannels: [channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom'), channelOf(DM, 'dm-captain-aria', 'dm')],
    wardRoomDmChannels: dmChannels(),
    wardRoomThreads: [threadOf(A), threadOf(B)],
    wardRoomActiveChannel: view === 'dm-detail' ? DM : SHIP,
    wardRoomUnread: {},
  });
}

/** Opens a thread: a click on its row in the three panes, else the action that click runs. */
export async function openThread(threadId: string): Promise<void> {
  const rail = screen.queryByTestId('wardroom-pane-threads');
  if (rail) fireEvent.click(within(rail).getByText(`Thread ${threadId}`));
  else act(() => { useStore.getState().selectWardRoomThread(threadId); });
  await flush();
}

/** The thread's composer, and the reply box under a post. */
export const composer = (): HTMLTextAreaElement | null => document.querySelector('textarea[placeholder="Reply..."]');
export const replyBox = (): HTMLInputElement | null => document.querySelector('input[placeholder="Reply..."]');

export function typeInto(field: Element | null, text: string): void {
  if (field === null) throw new Error('the field is not on screen');
  fireEvent.change(field, { target: { value: text } });
}

export function enter(field: Element | null): void {
  if (field === null) throw new Error('the field is not on screen');
  fireEvent.keyDown(field, { key: 'Enter' });
}

/** Types into the thread's composer and presses Enter. */
export async function send(text: string): Promise<void> {
  typeInto(composer(), text);
  enter(composer());
  await flush();
}

export function resetWardRoom(): void {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
  useStore.setState(useStore.getInitialState(), true);
}
