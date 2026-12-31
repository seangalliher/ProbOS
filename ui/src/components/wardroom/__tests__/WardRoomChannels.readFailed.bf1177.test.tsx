/** BF-1177 (#2034 F425): the Ward Room's channel list and its unread counts say when they could not be read. The panel and the
 *  store are real; `WardRoomNetwork` doubles `fetch`, lists the routes, and builds a new body for each usual answer. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';

import { WardRoomPanel } from '../WardRoomPanel';
import { useStore } from '../../../store/useStore';
import {
  LAB, SHIP, WardRoomNetwork, channelOf, flush, resetWardRoom, type Answer, type Plan,
} from './wardRoomNetwork';

const CHANNELS = 'GET /api/wardroom/channels';
const UNREAD = 'GET /api/wardroom/notifications';
const THREADS = (channelId: string): string => `GET /api/wardroom/channels/${channelId}/threads`;
const listed = (...channels: unknown[]): Answer => ({ status: 200, body: { channels } });
const counts = (ship: unknown): Answer => ({ status: 200, body: { unread: { [SHIP]: ship } } });
const ERROR: Answer = { status: 500, body: { detail: 'Internal Server Error' } };
const FAILED = 'Request failed. Retry the request.';
const UNAVAILABLE = 'Unavailable. Retry the request.';
const STALE = ' Stale: showing last successful result.';

let net: WardRoomNetwork;

beforeEach(() => { net = new WardRoomNetwork(); });

afterEach(async () => {
  cleanup();
  // The only timer that these reads start is their time limit, and a read that ends clears it. This ends the held ones.
  await net.dispose();
  const { unexpected, holding } = net;
  resetWardRoom();
  vi.restoreAllMocks();
  expect(unexpected).toEqual([]);
  expect(holding).toBe(0);
});

const rail = () => within(screen.getByTestId('wardroom-pane-channels'));
const shown = (): string[] => ['ship', 'lab', 'old', 'nameless'].filter((name) => rail().queryByText(name) !== null);
const badge = (): string | null => rail().queryByText(/^\d+$/)?.textContent ?? null;
const line = (list: string): string | null => screen.queryByRole('status', { name: `${list} status` })?.textContent ?? null;
const chosen = (): string | null => useStore.getState().wardRoomActiveChannel;
const focusInPanel = (): boolean => screen.getByTestId('wardroom-panel').contains(document.activeElement);

/** The three panes of a page that holds no channel yet. */
async function show(): Promise<void> {
  useStore.setState({ wardRoomDisplayMode: 'maximized' });
  render(<WardRoomPanel />);
  await flush();
}

async function openWardRoom(channelId?: string): Promise<void> {
  act(() => { void useStore.getState().openWardRoom(channelId); });
  await flush();
}

/** What a Ward Room event runs once its 300 ms are over. The read may still run when this returns. */
async function refreshCounts(): Promise<void> {
  act(() => { void useStore.getState().refreshWardRoomUnread(); });
  await flush();
}

async function snapshot(...channels: unknown[]): Promise<void> {
  act(() => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: 'c'.repeat(32), sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, ward_room_channels: channels,
      },
    });
  });
  await flush();
}

async function pressRetry(list: string): Promise<void> {
  const retry = screen.getByRole('button', { name: `Retry ${list}` });
  act(() => { retry.focus(); });
  expect(document.activeElement, 'premise: Retry has the focus').toBe(retry);
  fireEvent.click(retry);
  await flush();
}

describe('BF-1177 the channel list', () => {
  it.each<{ what: string; plan: Plan; words: string }>([
    { what: 'an error', plan: ERROR, words: FAILED },
    { what: 'no answer', plan: 'reject', words: UNAVAILABLE },
    { what: 'a body without the list', plan: { status: 200, body: {} }, words: FAILED },
  ])('C-1 $what: the list says so once, and Retry opens it as the first opening would have', async ({ plan, words }) => {
    net.plan(CHANNELS, plan);
    net.plan(UNREAD, ERROR, counts(3));
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe(`Channels: ${words}`);
    expect(line('Unread counts')).toBeNull();
    expect(shown()).toEqual([]);
    expect(chosen()).toBeNull();

    await pressRetry('Channels');
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(line('Unread counts')).toBeNull();
    expect(badge()).toBe('3');
    expect(chosen()).toBe(SHIP);
    expect(focusInPanel()).toBe(true);
    expect(net.of(CHANNELS)).toHaveLength(2);
    expect(net.of(UNREAD)).toHaveLength(2);
    expect(net.of(THREADS(SHIP))).toHaveLength(1);
  });

  it('C-2 while the first read runs the list says that it is being read', async () => {
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe('Channels: Loading.');
    expect(shown()).toEqual([]);

    await net.settle(CHANNELS);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(chosen()).toBe(SHIP);
  });

  it('C-3 a good empty list shows no line', async () => {
    net.plan(CHANNELS, listed());
    await show();
    await openWardRoom();
    expect(net.of(CHANNELS)).toHaveLength(1);
    expect(shown()).toEqual([]);
    expect(line('Channels')).toBeNull();
  });

  it('C-4 a snapshot after a failed read brings the channels and takes the line down', async () => {
    net.plan(CHANNELS, ERROR);
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe(`Channels: ${FAILED}`);

    await snapshot(channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom'));
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
  });

  it.each<{ what: string; outcome: Answer }>([
    { what: 'a failure', outcome: ERROR },
    { what: 'an older list', outcome: listed(channelOf('wr-old', 'old', 'custom')) },
  ])('C-5 $what of a read that a snapshot overtook changes nothing, and the first channel opens', async ({ outcome }) => {
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    await snapshot(channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom'));
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();

    await net.settle(CHANNELS, outcome);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(chosen()).toBe(SHIP);
  });

  it('C-6 he opens it again while the first read runs: a late failure of that read shows nothing', async () => {
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe('Channels: Loading.');
    await openWardRoom();
    expect(shown()).toEqual(['ship', 'lab']);

    await net.settle(CHANNELS, 'reject');
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(net.of(CHANNELS)).toHaveLength(2);
  });

  it('C-7 a late good answer after a newer failure is shown, and the line goes', async () => {
    net.plan(CHANNELS, 'hold', ERROR);
    await show();
    await openWardRoom();
    await openWardRoom();
    expect(line('Channels')).toBe(`Channels: ${FAILED}`);

    await net.settle(CHANNELS);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
  });

  it('C-8 Retry leaves the channel he opened by name', async () => {
    net.plan(CHANNELS, ERROR);
    await show();
    await openWardRoom(LAB);
    expect(line('Channels')).toBe(`Channels: ${FAILED}`);
    expect(chosen()).toBe(LAB);

    await pressRetry('Channels');
    expect(shown()).toEqual(['ship', 'lab']);
    expect(chosen()).toBe(LAB);
    expect(net.of(THREADS(SHIP))).toHaveLength(0);
  });

  it('C-9 a vessel that never answers is reported at the time limit', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    expect(net.of(CHANNELS)).toHaveLength(1);
    expect(line('Channels')).toBe('Channels: Loading.');
    await act(async () => { await vi.advanceTimersByTimeAsync(14_999); });
    await flush();
    expect(line('Channels')).toBe('Channels: Loading.');
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    await flush();
    expect(line('Channels')).toBe(`Channels: ${UNAVAILABLE}`);
  });

  it.each<{ where: string; arrive: (...channels: unknown[]) => Promise<void> }>([
    {
      where: 'the answer',
      arrive: async (...channels) => {
        net.plan(CHANNELS, listed(...channels));
        await openWardRoom();
      },
    },
    {
      where: 'a snapshot',
      arrive: async (...channels) => {
        net.plan(CHANNELS, listed());
        await openWardRoom();
        await snapshot(...channels);
      },
    },
  ])('C-10 $where: entries without an id or a name are left out, and the others stay', async ({ arrive }) => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => {});
    await show();
    await arrive(
      channelOf('', 'nameless', 'custom'), null, { ...channelOf('wr-odd', '', 'custom'), name: null }, channelOf(SHIP, 'ship', 'ship'),
    );
    expect(shown()).toEqual(['ship']);
    expect(line('Channels')).toBeNull();
    expect(warned.mock.calls).toEqual([[expect.stringContaining('BF-1177'), 3]]);
  });

  it('C-11 when every entry is left out nothing is shown and nothing is opened', async () => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => {});
    net.plan(CHANNELS, listed(channelOf('', 'nameless', 'custom')));
    await show();
    await openWardRoom();
    expect(shown()).toEqual([]);
    expect(line('Channels')).toBeNull();
    expect(chosen()).toBeNull();
    expect(warned.mock.calls).toEqual([[expect.stringContaining('BF-1177'), 1]]);
  });

  it('C-12 he opens it twice and the first read brings the channels: a failure of the second shows nothing', async () => {
    net.plan(CHANNELS, 'hold', 'hold');
    await show();
    await openWardRoom();
    await openWardRoom();
    expect(net.holding, 'premise: both openings read the channels').toBe(2);
    await net.settle(CHANNELS);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();

    await net.settle(CHANNELS, ERROR);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Channels' })).toBeNull();
  });
});

describe('BF-1177 the unread counts', () => {
  it.each<{ what: string; plan: Plan; words: string }>([
    { what: 'an error', plan: ERROR, words: FAILED },
    { what: 'no answer', plan: 'reject', words: UNAVAILABLE },
    { what: 'a body without the counts', plan: { status: 200, body: {} }, words: FAILED },
    { what: 'a count that is not a number', plan: counts('many'), words: FAILED },
  ])('U-1 $what: the channels show, the counts say so, and Retry reads the counts alone', async ({ plan, words }) => {
    net.plan(UNREAD, plan, counts(3));
    await show();
    await openWardRoom();
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(line('Unread counts')).toBe(`Unread counts: ${words}`);
    expect(badge()).toBeNull();

    await pressRetry('Unread counts');
    expect(badge()).toBe('3');
    expect(line('Unread counts')).toBeNull();
    expect(focusInPanel()).toBe(true);
    expect(net.of(UNREAD)).toHaveLength(2);
    expect(net.of(CHANNELS)).toHaveLength(1);
  });

  it('U-2 a refresh shows nothing while it runs; when it fails the counts stay, marked as old', async () => {
    net.plan(UNREAD, counts(3), 'hold', counts(4));
    await show();
    await openWardRoom();
    expect(badge()).toBe('3');
    await refreshCounts();
    expect(line('Unread counts')).toBeNull();

    await net.settle(UNREAD, 'reject');
    expect(line('Unread counts')).toContain(`Unread counts: ${UNAVAILABLE}${STALE}`);
    expect(badge()).toBe('3');

    await refreshCounts();
    expect(line('Unread counts')).toBeNull();
    expect(badge()).toBe('4');
  });

  it('U-3 older counts do not replace newer ones', async () => {
    net.plan(UNREAD, counts(1), 'hold', counts(5));
    await show();
    await openWardRoom();
    await refreshCounts();
    await refreshCounts();
    expect(badge()).toBe('5');

    await net.settle(UNREAD, counts(3));
    expect(badge()).toBe('5');
  });

  it('U-4 while the first read of the counts runs they say that they are being read', async () => {
    net.plan(UNREAD, 'hold');
    await show();
    await openWardRoom();
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Unread counts')).toBe('Unread counts: Loading.');

    await net.settle(UNREAD, counts(3));
    expect(badge()).toBe('3');
    expect(line('Unread counts')).toBeNull();
  });
});

describe('BF-1195 a department that is not text', () => {
  it('C-13 the channel stays in the list, and the page still draws', async () => {
    const odd = { ...channelOf(LAB, 'lab', 'department'), department: { toString: 1 } }; // it throws as the key of a lookup
    net.plan(CHANNELS, listed(channelOf(SHIP, 'ship', 'ship'), odd));
    await show();
    const problem = await openWardRoom().then(() => null, String);
    expect(net.of(CHANNELS), 'premise: the channels were read once').toHaveLength(1);
    expect(problem, 'the page still draws').toBeNull();
    expect(shown()).toEqual(['ship', 'lab']);
  });
});
