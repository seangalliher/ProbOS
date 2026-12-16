/** BF-1027 (#1961, review round 1): the call-live notice channel. Two channels over the fake stand for two tabs of
 *  one browser profile at one address. Each case names the section 6 mutation row it kills (or says it kills
 *  none). */
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  CALL_LIVE_CHANNEL_NAME, CALL_LIVE_KIND, callLiveChannel, createCallLiveChannel, resetCallLiveChannelForTests,
  type CallLiveNotice,
} from '../callLiveChannel';
import { FakeBroadcastChannel } from './fakeBroadcastChannel';

/** One microtask turn delivers a posted message; ten leave room for a chain. */
async function settle(): Promise<void> {
  for (let turn = 0; turn < 10; turn += 1) await Promise.resolve();
}

afterEach(() => {
  FakeBroadcastChannel.reset();
  vi.unstubAllGlobals();
});

describe('BF-1027 -- the call-live notice channel', () => {
  // Kills no section 6 row. Fails if a notice reached the tab that posted it, or never reached another tab.
  it('a notice posted in one tab reaches the others, never the tab that posted it', async () => {
    const tabA = createCallLiveChannel((name) => new FakeBroadcastChannel(name));
    const tabB = createCallLiveChannel((name) => new FakeBroadcastChannel(name));
    const heardByA = vi.fn<(notice: CallLiveNotice) => void>();
    const heardByB = vi.fn<(notice: CallLiveNotice) => void>();
    tabA.subscribe(heardByA);
    tabB.subscribe(heardByB);

    tabA.publish({ threadId: 't1', live: true });
    await settle();

    expect(heardByB).toHaveBeenCalledTimes(1);
    expect(heardByB).toHaveBeenCalledWith({ threadId: 't1', live: true });
    expect(heardByA).not.toHaveBeenCalled();
  });

  // Kills N-R1 (the kind check), N-R2 (the thread id check) and N-R3 (the flag check). A valid notice is heard
  // first, so a silent listener below means the message was refused, not that nothing was delivered.
  it.each([
    ['null', null],
    ['a string', 'x'],
    ['the wrong kind', { kind: 'other/1', threadId: 't1', live: true }],
    ['no kind', { threadId: 't1', live: true }],
    ['no thread id', { kind: CALL_LIVE_KIND, live: true }],
    ['an empty thread id', { kind: CALL_LIVE_KIND, threadId: '', live: true }],
    ['a flag that is not a boolean', { kind: CALL_LIVE_KIND, threadId: 't1', live: 'yes' }],
  ])('a message that is not a call notice is ignored: %s', async (_label, message) => {
    const tab = createCallLiveChannel((name) => new FakeBroadcastChannel(name));
    const heard = vi.fn<(notice: CallLiveNotice) => void>();
    tab.subscribe(heard);
    const raw = new FakeBroadcastChannel(CALL_LIVE_CHANNEL_NAME);

    raw.postMessage({ kind: CALL_LIVE_KIND, threadId: 'control', live: false });
    await settle();
    expect(heard).toHaveBeenCalledTimes(1);

    raw.postMessage(message);
    await settle();

    expect(heard).toHaveBeenCalledTimes(1);
  });

  // Kills no section 6 row. Fails if a missing BroadcastChannel threw, or if the plain test environment had one.
  it('without BroadcastChannel nothing is sent and nothing breaks', async () => {
    const quiet = createCallLiveChannel(null);
    const heard = vi.fn<(notice: CallLiveNotice) => void>();
    expect(() => quiet.publish({ threadId: 't1', live: true })).not.toThrow();
    const unsubscribe = quiet.subscribe(heard);
    expect(() => unsubscribe()).not.toThrow();
    expect(() => quiet.close()).not.toThrow();

    expect(typeof globalThis.BroadcastChannel).toBe('undefined');
    const shared = callLiveChannel();
    shared.subscribe(heard);
    expect(() => shared.publish({ threadId: 't1', live: true })).not.toThrow();
    await settle();
    expect(heard).not.toHaveBeenCalled();
  });

  // Kills N-R4 (the reset leaving this document's channel open).
  it('the test reset closes this document\'s channel', () => {
    vi.stubGlobal('BroadcastChannel', FakeBroadcastChannel);
    callLiveChannel().subscribe(vi.fn());
    expect(FakeBroadcastChannel.openCount(CALL_LIVE_CHANNEL_NAME)).toBe(1);

    resetCallLiveChannelForTests();

    expect(FakeBroadcastChannel.openCount(CALL_LIVE_CHANNEL_NAME)).toBe(0);
  });
});
