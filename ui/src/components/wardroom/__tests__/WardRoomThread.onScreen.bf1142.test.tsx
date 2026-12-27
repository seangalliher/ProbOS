/** BF-1142 (#2034 F278): only a click opens a Ward Room thread, and the thread on screen is the open one. The real panel, its
 *  parts and the real store; the network is the only double. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { WSEvent } from '../../../store/types';
import { WardRoomPanel } from '../WardRoomPanel';
import {
  A, B, CHAT, POST, READ, SHIP, WardRoomNetwork, composer, enter, flush, openThread, postOf, replyBox, resetWardRoom,
  seedWardRoom, send, threadOf, typeInto, type Plan,
} from './wardRoomNetwork';

const LOADING = 'Loading the thread…';
const UNREADABLE = 'This thread could not be read. Open it again to retry.';
const WORDS_A = `Words of ${A}`;
const WORDS_B = `Words of ${B}`;
const GENERATION = 'e'.repeat(32);

let net: WardRoomNetwork;

const activeThread = () => useStore.getState().wardRoomActiveThread;
const notShown = () => screen.queryByTestId('wardroom-thread-not-shown')?.textContent ?? null;

function frame(type: string, data: Record<string, unknown>, sequence: number): WSEvent {
  return { type, data, timestamp: 1, stream: { generation: GENERATION, sequence } };
}

/** A crew member posts in `threadId`: the live event, which reads the Ward Room again 300 ms later. */
function crewPostsIn(threadId: string): void {
  act(() => {
    useStore.getState().handleEvent(frame('state_snapshot', {
      agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
    }, 0));
    useStore.getState().handleEvent(frame('ward_room_post_created', { thread_id: threadId, channel_id: SHIP }, 1));
  });
}

beforeEach(() => { net = new WardRoomNetwork(); });
afterEach(() => { cleanup(); resetWardRoom(); expect(net.unexpected).toEqual([]); });

describe('BF-1142 the thread on screen is the one he opened', () => {
  it('O-1 an answer that comes after he opened another thread leaves that thread on screen', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold');
    await openThread(A);
    await openThread(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();

    await net.settle(READ(A));

    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(screen.queryByText(WORDS_A)).toBeNull();
  });

  it.each<[string, Plan]>([
    ['an error', { status: 500, body: null }],
    ['no answer', 'reject'],
    ['an answer without a thread', { status: 200, body: { thread: null, posts: [] } }],
  ])('O-2 a thread that cannot be read says so, with no composer and no other thread: %s', async (_label, plan) => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    expect(composer()).not.toBeNull();
    net.plan(READ(B), plan, 'hold');

    await openThread(B);

    expect(notShown()).toBe(UNREADABLE);
    expect(composer()).toBeNull();
    expect(screen.queryByText(WORDS_A)).toBeNull();

    await openThread(B); // he tries again
    expect(notShown()).toBe(LOADING);
    await net.settle(READ(B));
    expect(notShown()).toBeNull();
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(composer()).not.toBeNull();
  });

  it('O-3 while a thread is read, the view says so and shows neither a composer nor the thread he left', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(READ(B), 'hold');

    await openThread(B);

    expect(notShown()).toBe(LOADING);
    expect(composer()).toBeNull();
    expect(screen.queryByText(WORDS_A)).toBeNull();
  });

  it('O-4 a channel reply that is accepted after he moved on does not bring him back', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(POST(A), 'hold');
    await send('For A');
    await openThread(B);

    await net.settle(POST(A));

    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(net.of(READ(A))).toHaveLength(1);
  });

  it('O-5 a reply to a post that is accepted after he moved on does not bring him back', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    fireEvent.click(screen.getByText('Reply'));
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), 'For A');
    enter(replyBox());
    await flush();
    await openThread(B);

    await net.settle(POST(A));

    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(net.of(READ(A))).toHaveLength(1);
  });

  it('O-6 a DM answer that comes after he moved on neither brings him back nor ends the wait of the DM he sent since', async () => {
    seedWardRoom('dm-detail', 'maximized');
    render(<WardRoomPanel />);
    net.plan(CHAT, 'hold', 'hold');
    await openThread(A);
    await send('For A');
    await openThread(B);
    await send('For B');
    expect(net.of(CHAT)).toHaveLength(2);

    await net.settle(CHAT); // the answer to A

    expect(net.of(POST(A))).toHaveLength(2);
    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(net.of(READ(A))).toHaveLength(1);
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it.each<[string, () => Promise<void>, string | null]>([
    ['he opens another thread', () => openThread(B), B],
    ['he closes the thread', async () => { act(() => { useStore.getState().closeWardRoomThread(); }); }, null],
    ['he stays', async () => {}, A],
  ])('O-7 a crew post within 300 ms reads its thread again only while it is open: %s', async (_label, move, expected) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(READ(A), { status: 200, body: { thread: threadOf(A), posts: [postOf(A), postOf(A, 'news', 'Crew news')] } });

    crewPostsIn(A);
    await move();
    act(() => { vi.advanceTimersByTime(300); });
    await flush();

    expect(activeThread()).toBe(expected);
    expect(net.of(READ(A))).toHaveLength(expected === A ? 2 : 1);
    expect(screen.queryAllByText('Crew news')).toHaveLength(expected === A ? 1 : 0);
  });

  it('O-8 an older read of the same thread does not replace a newer one', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', {
      status: 200, body: { thread: threadOf(A), posts: [postOf(A), postOf(A, 'newer', 'Newer words')] },
    });
    await openThread(A);
    await openThread(A);
    expect(screen.queryByText('Newer words')).not.toBeNull();

    await net.settle(READ(A));

    expect(screen.queryByText('Newer words')).not.toBeNull();
  });

  it('O-9 a second read that fails leaves the thread on screen', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(READ(A), { status: 500, body: null });

    await openThread(A);

    expect(screen.queryByText(WORDS_A)).not.toBeNull();
    expect(composer()).not.toBeNull();
    expect(notShown()).toBeNull();
  });

  it('O-10 an older read that fails says nothing while a newer one is awaited', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', 'hold');
    await openThread(A);
    await openThread(A);

    await net.settle(READ(A), 'reject');
    expect(notShown()).toBe(LOADING);

    await net.settle(READ(A));
    expect(screen.queryByText(WORDS_A)).not.toBeNull();
  });

  it('O-11 an older read that answers after a newer one failed is shown', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', 'reject');
    await openThread(A);
    await openThread(B); // read and shown after A's first read was asked for
    await openThread(A);
    expect(notShown()).toBe(UNREADABLE);

    await net.settle(READ(A));

    expect(notShown()).toBeNull();
    expect(screen.queryByText(WORDS_A)).not.toBeNull();
  });

  it('O-12 an answer older than one he was shown stays away, also when he has read another thread since', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', {
      status: 200, body: { thread: threadOf(A), posts: [postOf(A), postOf(A, 'newer', 'Newer words')] },
    }, 'reject');
    await openThread(A);
    await openThread(A);
    expect(screen.queryByText('Newer words')).not.toBeNull();
    await openThread(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    await openThread(A);
    expect(notShown()).toBe(UNREADABLE);

    await net.settle(READ(A)); // the first read, without the newer words

    expect(notShown()).toBe(UNREADABLE);
    expect(screen.queryByText(WORDS_A)).toBeNull();
  });

  it('O-13 a thread that could not be read says that it is being read while a crew post has it read again', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'reject', 'hold');
    await openThread(A);
    expect(notShown()).toBe(UNREADABLE);

    crewPostsIn(A);
    act(() => { vi.advanceTimersByTime(300); });
    await flush();

    expect(net.of(READ(A))).toHaveLength(2); // the second one is held
    expect(notShown()).toBe(LOADING);

    await net.settle(READ(A));
    expect(notShown()).toBeNull();
    expect(screen.queryByText(WORDS_A)).not.toBeNull();
  });
});
