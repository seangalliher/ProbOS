/** BF-1027 (#1961, review round 1): a call started or ended in another tab reaches this tab's copy of the thread,
 *  and `setMeetingActive` tells the other tabs. The lock fake is on `navigator.locks` except in S5. Each case names
 *  the section 6 mutation row it kills (or says it kills none). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fakeLockManager } from '../../audio/__tests__/fakeLockManager';
import { setMeetingActive } from '../../components/sidebar/threadApi';
import {
  CALL_LIVE_CHANNEL_NAME, CALL_LIVE_KIND, resetCallLiveChannelForTests,
} from '../callLiveChannel';
import { applyCallLiveNotice, startCallLiveSync } from '../callLiveSync';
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
});
