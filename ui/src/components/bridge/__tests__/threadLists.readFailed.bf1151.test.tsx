/** BF-1151 (#2034 F311, F321): the thread lists of the Bridge and of the System view, and the DM channels of the Communications
 * settings, say when they could not be read. The components and the store are real. `fetch` is doubled: READS and LISTS name
 * its routes, each read of a list takes the next answer lined up, and any other request fails the case. */
import type { ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

import { BridgeCommunications } from '../BridgeCommunications';
import { BridgeThreads } from '../BridgeSystem';
import { FullSystem } from '../FullSystem';
import { WardRoomPanel } from '../../wardroom/WardRoomPanel';
import { useStore } from '../../../store/useStore';
import type { WardRoomThread } from '../../../store/types';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }
type Reply = () => Promise<Answer>;

const answer = (body: unknown, status = 200): Reply => () =>
  Promise.resolve({ ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) });
/** An answer whose body is not JSON, as an unhandled error of the vessel is. */
const plain = (status: number): Reply => () =>
  Promise.resolve({ ok: status >= 200 && status < 300, status, json: () => Promise.reject(new SyntaxError('not JSON')) });
const noAnswer: Reply = () => Promise.reject(new TypeError('Failed to fetch'));
const never: Reply = () => new Promise<Answer>(() => {});

const FAILED = 'Request failed. Retry the request.';
const UNAVAILABLE = 'Unavailable. Retry the request.';
const ACTIVITY = (limit: number): string => `/api/wardroom/activity?limit=${limit}&sort=recent`;
const DMS = '/api/wardroom/dms';

// Each route answers with the same object every time. The System view's DesktopConsole reads its status again whenever it gets a
// new object, a defect of its own that no case here is about.
const READS = new Map<string, unknown>([
  ['/api/system/services', { services: [] }],
  ['/api/system/communications/settings', { dm_min_rank: 'ensign', recreation_min_rank: 'ensign' }],
  ['/api/desktop/status', {
    enabled: false, active: false, tray: { active: false, autostart: false }, hotkey: { active: false, binding: '' },
    notifications: { active: false, timeout_sec: 0 }, quiet_hours: { start: '', end: '' }, autostart_enabled: false,
    lock: { name: '', present: false },
  }],
]);
const LISTS = new Set([ACTIVITY(10), ACTIVITY(25), DMS]);

const THREAD: WardRoomThread = {
  id: 't-hull', channel_id: 'c-eng', author_id: 'crew-0042', title: 'Hull review', body: '', created_at: 0, last_activity: 0,
  pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 2, net_score: 0, author_callsign: '',
  channel_name: 'engineering',
};
const DM_ENTRY = {
  channel: { id: 'dm-1', name: 'dm-captain-aria', description: 'Aria', created_at: 0 },
  latest_thread: null, thread_count: 1, target_agent_id: null,
};

let asked: string[] = [];
let replies: Reply[] = [];
let unexpected: string[] = [];

beforeEach(() => {
  asked = [];
  replies = [];
  unexpected = [];
  vi.stubGlobal('fetch', (input: RequestInfo | URL): Promise<Answer> => {
    const url = String(input);
    if (READS.has(url)) return answer(READS.get(url))();
    if (!LISTS.has(url)) {
      unexpected.push(url);
      return answer({ detail: 'Not Found' }, 404)();
    }
    asked.push(url);
    const reply = replies.shift();
    if (reply) return reply();
    unexpected.push(`${url}, with no answer lined up`);
    return noAnswer();
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

/** Lets every answer that is ready be handled. It uses no timer. */
async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); });
}

async function show(ui: ReactElement): Promise<void> {
  render(ui);
  await flush();
}

const page = (): string => document.body.textContent ?? '';
const line = (list: string): string | null => screen.queryByRole('status', { name: `${list} status` })?.textContent ?? null;

async function pressRetry(list: string): Promise<void> {
  const retry = screen.getByRole('button', { name: `Retry ${list}` });
  act(() => { retry.focus(); });
  fireEvent.click(retry);
  await flush();
}

async function readDms(): Promise<void> {
  await act(async () => { await useStore.getState().refreshWardRoomDmChannels(); });
}

const THREADS = 'Ward Room threads';
const SURFACES = [
  { surface: 'Bridge', url: ACTIVITY(10), mount: () => <BridgeThreads />, empty: 'No threads' },
  { surface: 'System', url: ACTIVITY(25), mount: () => <FullSystem />, empty: 'WARD ROOM THREADS (0)' },
];
const THREAD_FAILURES: { what: string; reply: Reply; words: string }[] = [
  { what: 'an error (500)', reply: plain(500), words: FAILED },
  { what: 'an error (503)', reply: plain(503), words: UNAVAILABLE },
  { what: 'no answer', reply: noAnswer, words: UNAVAILABLE },
  { what: 'a body that is not JSON', reply: plain(200), words: FAILED },
  { what: 'a body without the list', reply: answer({}), words: FAILED },
  { what: 'a thread that is null', reply: answer({ threads: [null] }), words: FAILED },
  { what: 'a thread with an empty id', reply: answer({ threads: [{ ...THREAD, id: '' }] }), words: FAILED },
];

describe('BF-1151 the thread lists of the Bridge and of the System view', () => {
  it.each(SURFACES.flatMap((surface) => THREAD_FAILURES.map((failure) => ({ ...surface, ...failure }))))(
    'L-1 $surface, $what: the list says so, and Retry reads it',
    async ({ url, mount, empty, reply, words }) => {
      replies.push(reply, answer({ threads: [THREAD] }));
      await show(mount());
      expect(line(THREADS)).toBe(`${THREADS}: ${words}`);
      expect(page()).not.toContain(empty);

      await pressRetry(THREADS);
      expect(page()).toContain('Hull review');
      expect(line(THREADS)).toBeNull();
      expect(document.activeElement).not.toBe(document.body);
      expect(asked).toEqual([url, url]);
    },
  );

  it.each(SURFACES)('L-2 $surface: an empty list keeps its own words', async ({ mount, empty }) => {
    replies.push(answer({ threads: [] }));
    await show(mount());
    expect(page()).toContain(empty);
    expect(line(THREADS)).toBeNull();
  });

  it.each(SURFACES)('L-3 $surface: a vessel that never answers is reported at the time limit', async ({ url, mount, empty }) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    replies.push(never, never);
    await show(mount());
    expect(line(THREADS)).toBe(`${THREADS}: Loading.`);
    expect(page()).not.toContain(empty);

    await act(async () => { await vi.advanceTimersByTimeAsync(RESOURCE_TIMEOUT_MS); });
    expect(line(THREADS)).toBe(`${THREADS}: ${UNAVAILABLE}`);

    await pressRetry(THREADS);
    expect(line(THREADS)).toBe(`${THREADS}: Loading.`);
    expect(screen.queryByRole('button', { name: `Retry ${THREADS}` })).toBeNull();
    expect(asked).toEqual([url, url]);
  });

  it('L-4 the System view names an author without a callsign by the id', async () => {
    replies.push(answer({ threads: [THREAD] }));
    await show(<FullSystem />);
    expect(page()).toContain('crew-0042');
  });
});

describe('BF-1151 the DM channels of the Communications settings', () => {
  it.each<{ what: string; reply: Reply; words: string }>([
    { what: 'an error (500)', reply: plain(500), words: FAILED },
    { what: 'no answer', reply: noAnswer, words: UNAVAILABLE },
    { what: 'an entry without a channel', reply: answer([{ thread_count: 1 }]), words: FAILED },
    {
      what: 'a channel with an empty id', words: FAILED,
      reply: answer([{ ...DM_ENTRY, channel: { ...DM_ENTRY.channel, id: '' } }]),
    },
  ])('D-1 $what: the list says so, and Retry reads it', async ({ reply, words }) => {
    replies.push(reply, answer([DM_ENTRY]));
    await show(<BridgeCommunications />);
    expect(line('DM channels')).toBe(`DM channels: ${words}`);
    expect(page()).not.toContain('No DM activity yet.');
    expect(page()).not.toContain('DM Channels (');

    await pressRetry('DM channels');
    expect(page()).toContain('DM Channels (1)');
    expect(page()).toContain('Aria');
    expect(line('DM channels')).toBeNull();
    expect(asked).toEqual([DMS, DMS]);
  });

  it('D-2 a failed second read keeps the rows and marks them old', async () => {
    replies.push(answer([DM_ENTRY]), plain(500), answer([DM_ENTRY]));
    await show(<BridgeCommunications />);
    await readDms();
    expect(line('DM channels')).toContain(`DM channels: ${FAILED} Stale: showing last successful result.`);
    expect(page()).toContain('DM Channels (1)');
    expect(page()).toContain('Aria');

    await readDms();
    expect(line('DM channels')).toBeNull();
    expect(page()).toContain('Aria');
  });

  it('D-3 an empty list keeps its own words', async () => {
    replies.push(answer([]));
    await show(<BridgeCommunications />);
    expect(page()).toContain('DM Channels (0)');
    expect(page()).toContain('No DM activity yet.');
    expect(line('DM channels')).toBeNull();
  });

  it('D-4 a line that goes while its Retry does not have the focus does not take the focus', async () => {
    replies.push(plain(500), answer([DM_ENTRY]));
    await show(<BridgeCommunications />);
    expect(line('DM channels')).toBe(`DM channels: ${FAILED}`);
    expect(screen.getByRole('button', { name: 'Retry DM channels' })).toBeInTheDocument();
    expect(document.activeElement).toBe(document.body);

    await readDms();
    expect(line('DM channels')).toBeNull();
    expect(document.activeElement).toBe(document.body);
  });

  it('D-5 beside the DM log, the focus stays with the line whose Retry had it', async () => {
    useStore.setState({ wardRoomOpen: true, wardRoomView: 'dms' });
    replies.push(plain(500), plain(500), answer([DM_ENTRY])); // each surface reads the list when it mounts
    await show(<><BridgeCommunications /><WardRoomPanel /></>); // in the order of the page
    expect(line('DM channels')).toBe(`DM channels: ${FAILED}`);
    expect(line('DM log')).toBe(`DM log: ${FAILED}`);
    expect(screen.getByRole('button', { name: 'Retry DM channels' })).toBeInTheDocument();
    const retry = screen.getByRole('button', { name: 'Retry DM log' });
    const region = retry.closest('[tabindex="-1"]');
    act(() => { retry.focus(); });
    expect(document.activeElement).toBe(retry);

    await readDms();
    expect(line('DM channels')).toBeNull();
    expect(line('DM log')).toBeNull();
    expect(document.activeElement).toBe(region);
    expect(asked).toEqual([DMS, DMS, DMS]);
  });
});
