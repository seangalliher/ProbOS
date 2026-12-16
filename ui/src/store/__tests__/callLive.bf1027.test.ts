/** BF-1027 (#1961, review round 1): a call started or ended in another tab reaches this tab's copy of the thread,
 *  and `setMeetingActive` tells the other tabs. The lock fake is on `navigator.locks` except in S5. Each case names
 *  the section 6 mutation row it kills (or says it kills none). Review round 2 (F1 to F9): a thread read that left
 *  before a notice cannot put the older flag back (`callLiveFence.ts`). Review round 3 (F10): the sidebar's mount
 *  hydration writes the list after the projects answer too, and keeps a notice heard in between. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, waitFor } from '@testing-library/react';
import { createElement } from 'react';
import { fakeLockManager } from '../../audio/__tests__/fakeLockManager';
import {
  addParticipant, createThread, fetchNotificationContext, getOrCreateAgentThread, getThread, listThreads,
  patchThread, readThreadPresence, removeParticipant, searchThreads, setMeetingActive,
} from '../../components/sidebar/threadApi';
import threadApiSource from '../../components/sidebar/threadApi.ts?raw';
import { ThreadSidebar } from '../../components/sidebar/ThreadSidebar';
import {
  CALL_LIVE_CHANNEL_NAME, CALL_LIVE_KIND, resetCallLiveChannelForTests,
} from '../callLiveChannel';
import { callLiveMark, fenceCallLive, recordCallLive } from '../callLiveFence';
import { applyCallLiveNotice, startCallLiveSync } from '../callLiveSync';
import type { CrewSessionDetailProjection } from '../types';
import { useStore, type AD791aChatThreadView } from '../useStore';
import { FakeBroadcastChannel } from './fakeBroadcastChannel';

const THREAD_ID = 'bf1027-live-thread';

/** One microtask turn delivers a posted message; ten leave room for a chain. */
async function settle(): Promise<void> {
  for (let turn = 0; turn < 10; turn += 1) await Promise.resolve();
}

function thread(live: boolean): AD791aChatThreadView {
  return {
    id: THREAD_ID, title: 'Crew call', participants: ['captain', 'host', 'peer'], created_at: 1, last_active_at: 1,
    metadata: { is_default: true, ...(live ? { meeting_active: true } : {}) },
  };
}

function seedThread(live: boolean): void {
  useStore.setState({ chatThreads: new Map([[THREAD_ID, thread(live)]]) });
}

let stopSync: (() => void) | null = null;
let peer: FakeBroadcastChannel;

beforeEach(() => {
  vi.stubGlobal('BroadcastChannel', FakeBroadcastChannel);
  peer = new FakeBroadcastChannel(CALL_LIVE_CHANNEL_NAME);
});

afterEach(() => {
  stopSync?.();
  stopSync = null;
  resetCallLiveChannelForTests();
  FakeBroadcastChannel.reset();
  delete (window.navigator as { locks?: unknown }).locks;
  vi.unstubAllGlobals();
});

function installLocks(): void {
  Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fakeLockManager().manager });
}

function post(threadId: string, live: boolean): void {
  peer.postMessage({ kind: CALL_LIVE_KIND, threadId, live });
}

/** A `fetch` that holds every request until the test answers it, so a read can leave before a notice and come back
 *  after it. `release` answers the oldest waiting request of that method, and fails when none is waiting. */
function holdFetch(): {
  waiting: (method: string) => number;
  release: (method: string, body: unknown, status?: number) => void;
} {
  const waiting: Array<{ method: string; answer: (response: Response) => void }> = [];
  vi.stubGlobal('fetch', vi.fn((_input: RequestInfo | URL, init?: RequestInit) => new Promise<Response>((resolve, reject) => {
    waiting.push({ method: init?.method ?? 'GET', answer: resolve });
    init?.signal?.addEventListener('abort', () => reject(new DOMException('The operation was aborted.', 'AbortError')));
  })));
  return {
    waiting: (method) => waiting.filter((request) => request.method === method).length,
    release: (method, body, status = 200) => {
      const index = waiting.findIndex((request) => request.method === method);
      if (index === -1) throw new Error(`no ${method} request is waiting`);
      const [request] = waiting.splice(index, 1);
      request.answer({
        ok: status >= 200 && status < 300, status, redirected: false, json: () => Promise.resolve(body),
      } as Response);
    },
  };
}

describe('BF-1027 -- a call started or ended in another tab', () => {
  beforeEach(() => {
    installLocks();
    seedThread(false);
    stopSync = startCallLiveSync();
  });

  // Kills Y-R3 (the merge replacing the thread's metadata): only the flag may change.
  it('a notice from another tab marks the held thread live and keeps the rest of it', async () => {
    post(THREAD_ID, true);
    await settle();

    const merged = useStore.getState().chatThreads.get(THREAD_ID);
    expect(merged?.metadata?.meeting_active).toBe(true);
    expect(merged?.metadata?.is_default).toBe(true);
    expect(merged?.participants).toEqual(['captain', 'host', 'peer']);
    expect(merged?.title).toBe('Crew call');
  });

  // Kills Y-R2 (the guard for a thread this tab does not hold): without it the listener reads a thread that is not
  // there and throws, which the posted-message path surfaces only as an unhandled error after the case has passed,
  // so the case also calls the function directly. A held thread is told too, so the listener is shown to run.
  it('a notice for a thread this tab does not hold changes nothing', async () => {
    const before = useStore.getState().chatThreads;

    expect(() => applyCallLiveNotice({ threadId: 'bf1027-unheld-thread', live: true })).not.toThrow();
    post('bf1027-unheld-thread', true);
    await settle();

    expect(useStore.getState().chatThreads).toBe(before);
    expect(useStore.getState().chatThreads.has('bf1027-unheld-thread')).toBe(false);

    post(THREAD_ID, true);
    await settle();
    expect(useStore.getState().chatThreads).not.toBe(before);
  });

  // Kills Y-R4 (a notice that matches this tab's copy rewriting it, which would re-render every subscriber).
  it('a notice that matches this tab\'s copy changes nothing', async () => {
    const before = useStore.getState().chatThreads;

    post(THREAD_ID, false);
    await settle();

    expect(useStore.getState().chatThreads).toBe(before);

    post(THREAD_ID, true);
    await settle();
    const live = useStore.getState().chatThreads;
    expect(live).not.toBe(before);

    post(THREAD_ID, true);
    await settle();
    expect(useStore.getState().chatThreads).toBe(live);
  });

  // Kills no section 6 row. Fails if an end notice did not clear the flag.
  it('a call ended in another tab ends in this tab\'s copy', async () => {
    seedThread(true);

    post(THREAD_ID, false);
    await settle();

    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(false);
  });
});

describe('BF-1027 -- without Web Locks', () => {
  // Kills Y-R1 (a tab listening where there is no election to feed).
  it('without Web Locks this tab does not listen', async () => {
    expect('locks' in window.navigator).toBe(false);
    seedThread(false);
    stopSync = startCallLiveSync();

    post(THREAD_ID, true);
    await settle();

    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBeUndefined();
  });
});

describe('BF-1027 -- starting or ending a call tells the other tabs', () => {
  function heardNotices(): unknown[] {
    const heard: unknown[] = [];
    peer.addEventListener('message', (event) => { heard.push(event.data); });
    return heard;
  }

  function answerPatch(status: number, body: unknown): void {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({
      ok: status >= 200 && status < 300,
      status,
      json: () => Promise.resolve(body),
    } as Response)));
  }

  // Kills T-R1 (`setMeetingActive` not telling the other tabs). The notice carries the server's answer.
  it('starting or ending a call tells the other tabs the server\'s answer', async () => {
    const heard = heardNotices();
    answerPatch(200, thread(true));

    const updated = await setMeetingActive(THREAD_ID, true);
    await settle();

    expect(updated?.metadata?.meeting_active).toBe(true);
    expect(heard).toEqual([{ kind: CALL_LIVE_KIND, threadId: THREAD_ID, live: true }]);
  });

  // Kills no section 6 row. Fails if a refused Start announced a call that is not live.
  it('a failed start tells the other tabs nothing', async () => {
    const heard = heardNotices();
    answerPatch(500, {});

    const updated = await setMeetingActive(THREAD_ID, true);
    await settle();

    expect(updated).toBeNull();
    expect(heard).toEqual([]);
  });

  // Kills F-R6 (`setMeetingActive` reading its own answer through the fenced `patchThread`). Green before the
  // repair: a pin. A notice heard while the PATCH is out must not turn the server's answer to this Start back to not
  // live, and the other tabs are told that answer.
  it('this tab\'s own Start answer is not overridden by a notice heard during it', async () => {
    installLocks();
    seedThread(false);
    stopSync = startCallLiveSync();
    const heard = heardNotices();
    const held = holdFetch();

    const started = setMeetingActive(THREAD_ID, true);
    expect(held.waiting('PATCH')).toBe(1);
    post(THREAD_ID, false);
    await settle();
    held.release('PATCH', thread(true));
    const updated = await started;
    await settle();

    expect(updated?.metadata?.meeting_active).toBe(true);
    expect(heard).toEqual([{ kind: CALL_LIVE_KIND, threadId: THREAD_ID, live: true }]);
  });
});

describe('BF-1027 (review round 2) -- the freshness fence for a call\'s live flag', () => {
  // Kills F-R2 (the replacement keeping only the flag) and F-R3 (no replacement at all). A thread with no record
  // comes back as the same object.
  it('a read that left before a notice cannot erase it, and keeps the rest of what it read', () => {
    const mark = callLiveMark();
    recordCallLive(THREAD_ID, true);
    const read = thread(false);

    const fenced = fenceCallLive(read, mark);

    expect(fenced.metadata).toEqual({ is_default: true, meeting_active: true });
    expect(fenced.title).toBe('Crew call');
    expect(fenced.participants).toEqual(['captain', 'host', 'peer']);
    expect(read.metadata).toEqual({ is_default: true });
    const unrecorded = { ...thread(false), id: 'bf1027-unrecorded-thread' };
    expect(fenceCallLive(unrecorded, mark)).toBe(unrecorded);
  });

  // Kills F-R1 (a record made at the mark still replacing the flag): a read that left after the notice is newer
  // than it, so it keeps what the server sent.
  it('a read that left after the notice keeps the server\'s value', () => {
    recordCallLive(THREAD_ID, true);
    const mark = callLiveMark();
    const read = thread(false);

    expect(fenceCallLive(read, mark)).toBe(read);
  });
});

describe('BF-1027 (review round 2) -- a thread read in flight when the call changes', () => {
  beforeEach(() => {
    installLocks();
    seedThread(false);
    stopSync = startCallLiveSync();
  });

  // Kills F-R4 (the notice recorded only for a thread this tab holds, or not at all). The read is for a thread the
  // store does not hold, so only the record can correct it, and the store must stay as it was.
  it('a notice for a thread this tab does not hold still fences a read in flight', async () => {
    useStore.setState({ chatThreads: new Map() });
    const before = useStore.getState().chatThreads;
    const held = holdFetch();
    const read = getThread(THREAD_ID);
    expect(held.waiting('GET')).toBe(1);

    post(THREAD_ID, true);
    await settle();
    held.release('GET', thread(false));
    const answer = await read;

    expect(answer?.metadata?.meeting_active).toBe(true);
    expect(useStore.getState().chatThreads).toBe(before);
    expect(before.has(THREAD_ID)).toBe(false);
  });

  // Kills no section 6 row: it is the chain (the record in `applyCallLiveNotice`, the fence in `getThread`, the
  // store write), which F1, F3 and F8 kill by row. It mirrors the two lines of `ChatsPanel.handleOpen`
  // (`const fresh = (await getThread(id)) ?? thread;` then `setChatThread(fresh)`) with the real store.
  it('an older thread read cannot erase a newer call notice', async () => {
    const seeded = useStore.getState().chatThreads.get(THREAD_ID) as AD791aChatThreadView;
    const held = holdFetch();
    const read = getThread(THREAD_ID);
    expect(held.waiting('GET')).toBe(1);

    post(THREAD_ID, true);
    await settle();
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    held.release('GET', { ...thread(false), participants: ['captain', 'host', 'peer', 'newcomer'] });
    const fresh = (await read) ?? seeded;
    useStore.getState().setChatThread(fresh);

    const stored = useStore.getState().chatThreads.get(THREAD_ID);
    expect(stored?.metadata?.meeting_active).toBe(true);
    expect(stored?.participants).toEqual(['captain', 'host', 'peer', 'newcomer']);
  });

  // Kills F-R5 (this tab's own Start answer not recorded): the GET left before the Start was answered.
  it('a read that crossed this tab\'s own Start keeps the call live', async () => {
    const held = holdFetch();
    const read = getThread(THREAD_ID);
    expect(held.waiting('GET')).toBe(1);

    const started = setMeetingActive(THREAD_ID, true);
    held.release('PATCH', thread(true));
    expect((await started)?.metadata?.meeting_active).toBe(true);
    held.release('GET', thread(false));
    const answer = await read;

    expect(answer?.metadata?.meeting_active).toBe(true);
  });

  // Kills no section 6 row (a boundary): a read that fails or is aborted records and fences nothing. A record for
  // another thread moves the clock off its start, so "unchanged" is not only "never started".
  it('a failed or aborted read leaves the fence as it was', async () => {
    recordCallLive('bf1027-other-thread', true);
    expect(callLiveMark()).toBe(1);
    const held = holdFetch();
    const controller = new AbortController();

    const aborted = getThread(THREAD_ID, controller.signal);
    expect(held.waiting('GET')).toBe(1);
    controller.abort();
    const refused = setMeetingActive(THREAD_ID, true);
    held.release('PATCH', {}, 500);

    expect(await aborted).toBeNull();
    expect(await refused).toBeNull();
    expect(callLiveMark()).toBe(1);
    const read = thread(false);
    expect(fenceCallLive(read, 0)).toBe(read);
  });
});

const SHA_A = 'a'.repeat(64);
const SHA_B = 'b'.repeat(64);

/** The session of a notification context: `detail()` of `threadApi.crewSession.test.ts`, for THREAD_ID. */
function sessionDetail(): CrewSessionDetailProjection {
  return {
    task_id: 'parent-1',
    thread_id: THREAD_ID,
    goal: 'Prepare report',
    origin: 'captain',
    originator_id: 'captain',
    facilitator_id: 'facilitator-1',
    owner_ids: ['facilitator-1'],
    state: 'done',
    revision: 2,
    success_criteria: ['Complete'],
    expected_deliverable: 'Report',
    timestamps: {
      created_at: 1,
      transitioned_at: 3,
      started_at: 2,
      first_result_at: 2.5,
      verified_at: 3,
      completed_at: 3,
    },
    progress: { total: 1, done: 1, failed: 0, active: 0, active_child: null },
    last_result_summary: 'Complete',
    blocker: null,
    result: {
      artifact_id: 'artifact-1',
      content_hash: SHA_B,
      result_ref: SHA_A,
      evidence_refs: [SHA_A],
    },
    verification: {
      verifier_agent_id: 'verifier-1',
      confidence: 0.9,
      critique: 'Accepted',
      accepted_count: 1,
      total_count: 1,
      convergence_rounds: 1,
    },
    duplicate_resume_count: 0,
  };
}

/** What `GET /api/notifications/<id>/context` answers for a completed session (`notificationContext()` of the same
 *  file), with the call live or not in its thread. */
function notificationContext(live: boolean) {
  return {
    kind: 'crew_session', notification_id: SHA_A, delivery_revision: 1,
    thread: {
      id: THREAD_ID, task_id: 'parent-1', title: 'Crew call', participants: ['captain', 'host', 'peer'],
      project_id: null, pinned: false, archived: false, personality_override: null,
      workspace_root: null, created_at: 1, last_active_at: 3, preprompt: null,
      model: null, metadata: { is_default: true, ...(live ? { meeting_active: true } : {}) },
    },
    session: sessionDetail(),
  };
}

interface ThreadRead {
  name: string;
  /** The request's method: the held request is the one the test answers. */
  method: string;
  call: () => Promise<unknown>;
  /** What the server sends: the thread without the live flag. */
  sent: () => unknown;
  /** The thread view inside the helper's answer. */
  view: (answer: unknown) => unknown;
  /** What the view must be: the thread as sent, with the call live. */
  expected: () => unknown;
}

const whole = (answer: unknown): unknown => answer;
const first = (answer: unknown): unknown => (answer as unknown[])[0];
const found = (answer: unknown): unknown => (answer as { thread: unknown }).thread;

const THREAD_READS: ThreadRead[] = [
  {
    name: 'fetchNotificationContext', method: 'GET', call: () => fetchNotificationContext(SHA_A),
    sent: () => notificationContext(false), expected: () => notificationContext(true).thread,
    view: (answer) => (answer as { context: { thread: unknown } }).context.thread,
  },
  {
    name: 'listThreads', method: 'GET', call: () => listThreads(),
    sent: () => ({ threads: [thread(false)] }), view: first, expected: () => thread(true),
  },
  {
    name: 'searchThreads', method: 'GET', call: () => searchThreads('crew'),
    sent: () => ({ query: 'crew', results: [thread(false)] }), view: first, expected: () => thread(true),
  },
  {
    name: 'readThreadPresence', method: 'GET', call: () => readThreadPresence(THREAD_ID),
    sent: () => thread(false), view: found, expected: () => thread(true),
  },
  {
    name: 'createThread', method: 'POST',
    call: () => createThread({ title: 'Crew call', participants: ['captain', 'host', 'peer'] }),
    sent: () => thread(false), view: whole, expected: () => thread(true),
  },
  {
    name: 'getThread', method: 'GET', call: () => getThread(THREAD_ID),
    sent: () => thread(false), view: whole, expected: () => thread(true),
  },
  {
    name: 'getOrCreateAgentThread', method: 'POST', call: () => getOrCreateAgentThread('host'),
    sent: () => thread(false), view: whole, expected: () => thread(true),
  },
  {
    name: 'addParticipant', method: 'POST', call: () => addParticipant(THREAD_ID, 'peer'),
    sent: () => thread(false), view: whole, expected: () => thread(true),
  },
  {
    name: 'removeParticipant', method: 'DELETE', call: () => removeParticipant(THREAD_ID, 'peer'),
    sent: () => thread(false), view: whole, expected: () => thread(true),
  },
  {
    name: 'patchThread', method: 'PATCH', call: () => patchThread(THREAD_ID, { title: 'Crew call' }),
    sent: () => thread(false), view: whole, expected: () => thread(true),
  },
];

const THREAD_READ_ROWS = THREAD_READS.map((read): [string, ThreadRead] => [read.name, read]);

describe('BF-1027 (review round 2) -- every thread read in threadApi fences its answer', () => {
  // Kills H-R1 to H-R4 by row (listThreads, readThreadPresence, fetchNotificationContext, patchThread). The five
  // identical success returns are not rows; this case and the census below cover them.
  it.each(THREAD_READ_ROWS)('every thread read in threadApi fences a crossed answer: %s', async (_name, read) => {
    const held = holdFetch();
    const pending = read.call();
    expect(held.waiting(read.method)).toBe(1);

    recordCallLive(THREAD_ID, true);
    held.release(read.method, read.sent());
    const answer = await pending;

    expect(read.view(answer)).toEqual(read.expected());
  });

  // Kills no section 6 row. Fails when an exported function that answers a thread has no mark and fence, or when
  // `setMeetingActive` does not record its own answer.
  it('the census: every exported threadApi function answering a thread takes a mark', () => {
    const answering = threadApiSource.split(/\r?\n(?=export )/).flatMap((slice) => {
      const signature = /^export async function (\w+)\([\s\S]*?\):\s*Promise<([\s\S]*?)>\s*\{/.exec(slice);
      if (signature === null || !/\b(AD791aChatThreadView|ThreadPresence|NotificationContextOutcome)\b/.test(signature[2])) {
        return [];
      }
      return [{ name: signature[1], slice }];
    });
    expect(answering.map((fn) => fn.name).sort()).toEqual(
      [...THREAD_READS.map((read) => read.name), 'setMeetingActive'].sort(),
    );

    const unfenced = answering
      .filter((fn) => fn.name !== 'setMeetingActive')
      .filter((fn) => !fn.slice.includes('callLiveMark()') || !fn.slice.includes('fenceCallLive('))
      .map((fn) => fn.name);
    expect(unfenced).toEqual([]);
    expect(answering.find((fn) => fn.name === 'setMeetingActive')?.slice).toContain('recordCallLive(');
  });
});

describe('BF-1027 (review round 3) -- the sidebar\'s mount hydration', () => {
  afterEach(() => {
    cleanup();
  });

  // Kills S-R1 (the list written as `listThreads` returned it). The sidebar writes the list only after the projects
  // answer too; a notice heard in between must survive that whole-map write. The notice comes after `listThreads` has
  // returned, so that helper's own fence cannot be what keeps it.
  it("the sidebar's hydration keeps a notice heard after the list answered", async () => {
    seedThread(false);
    const held = holdFetch();

    render(createElement(ThreadSidebar, { onThreadSelected: () => undefined, activeThreadId: null }));
    expect(vi.mocked(fetch).mock.calls.map(([url]) => String(url))).toEqual([
      '/api/threads?include_archived=false&limit=100',
      '/api/projects?include_archived=false&limit=100',
    ]);
    expect(held.waiting('GET')).toBe(2);

    const listed = { ...thread(false), title: 'Listed title', participants: ['captain', 'host', 'peer', 'newcomer'] };
    await act(async () => {
      held.release('GET', { threads: [listed] });
      await settle();
    });
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.title).toBe('Crew call');

    act(() => { applyCallLiveNotice({ threadId: THREAD_ID, live: true }); });
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);

    await act(async () => {
      held.release('GET', { projects: [] });
      await settle();
    });
    await waitFor(() => { expect(useStore.getState().chatThreads.get(THREAD_ID)?.title).toBe('Listed title'); });

    const stored = useStore.getState().chatThreads.get(THREAD_ID);
    expect(stored?.metadata?.meeting_active).toBe(true);
    expect(stored?.metadata).toEqual({ is_default: true, meeting_active: true });
    expect(stored?.participants).toEqual(['captain', 'host', 'peer', 'newcomer']);
  });
});
