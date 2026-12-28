/** BF-1151 (#2034 F321, F388): the Ward Room's thread list and its DM log say when they could not be read, and a channel never
 * shows another channel's list. The panel and the store are real; `WardRoomNetwork` doubles `fetch`. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';

import { WardRoomPanel } from '../WardRoomPanel';
import { useStore } from '../../../store/useStore';
import {
  DM, LAB, LOG_WORDS, SHIP, WardRoomNetwork, flush, resetWardRoom, seedWardRoom, threadOf, type Answer, type Plan,
} from './wardRoomNetwork';

const LIST = (channelId: string): string => `GET /api/wardroom/channels/${channelId}/threads`;
const DMS = 'GET /api/wardroom/dms';
const rows = (...ids: string[]): Answer => ({ status: 200, body: { threads: ids.map((id) => threadOf(id)) } });
const ERROR: Answer = { status: 500, body: { detail: 'Internal Server Error' } };
const FAILED = 'Request failed. Retry the request.';
const UNAVAILABLE = 'Unavailable. Retry the request.';
const STALE = ' Stale: showing last successful result.';
const POLL_MS = 15_000;

let net: WardRoomNetwork;

beforeEach(() => { net = new WardRoomNetwork(); });

afterEach(async () => {
  cleanup();
  await net.dispose(); // before the timers, `fetch` and the store go back: a held read has a time limit that would end it later
  const { unexpected, holding } = net;
  resetWardRoom();
  vi.restoreAllMocks();
  expect(unexpected).toEqual([]);
  expect(holding).toBe(0);
});

const line = (list: string): string | null => screen.queryByRole('status', { name: `${list} status` })?.textContent ?? null;
const shown = (): string[] => screen.queryAllByText(/^Thread wr-/).map((row) => row.textContent ?? '');
const focusInPanel = (): boolean => screen.getByTestId('wardroom-panel').contains(document.activeElement);

/** The three panes: the channels, and the ship channel's list with threads A and B. */
async function showChannels(): Promise<void> {
  seedWardRoom('channels', 'maximized');
  render(<WardRoomPanel />);
  await flush();
}

/** The DM log, before its first read ended. */
async function showLog(): Promise<void> {
  seedWardRoom('channels', 'maximized');
  useStore.setState({ wardRoomView: 'dms', wardRoomDmChannels: [] });
  render(<WardRoomPanel />);
  await flush();
}

async function choose(name: 'ship' | 'lab'): Promise<void> {
  fireEvent.click(within(screen.getByTestId('wardroom-pane-channels')).getByText(name));
  await flush();
}

async function pressRetry(list: string): Promise<void> {
  const retry = screen.getByRole('button', { name: `Retry ${list}` });
  act(() => { retry.focus(); });
  fireEvent.click(retry);
  await flush();
}

/** What a Ward Room event runs once its 300 ms are over. The read may still run when this returns. */
async function refreshThreads(): Promise<void> {
  act(() => { void useStore.getState().refreshWardRoomThreads(); });
  await flush();
}

async function refreshDms(): Promise<void> {
  act(() => { void useStore.getState().refreshWardRoomDmChannels(); });
  await flush();
}

const useTimers = (): void => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
};

async function wait(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  await flush();
}

describe('BF-1151 the threads of a channel', () => {
  it.each<{ what: string; plan: Plan; words: string }>([
    { what: 'an error', plan: ERROR, words: FAILED },
    { what: 'no answer', plan: 'reject', words: UNAVAILABLE },
    { what: 'a body without the list', plan: { status: 200, body: {} }, words: FAILED },
  ])('W-1 $what: the chosen channel says so and shows no other list, and Retry reads it', async ({ plan, words }) => {
    await showChannels();
    net.plan(LIST(LAB), plan, rows('wr-lab-1'));
    await choose('lab');
    expect(line('Threads')).toBe(`Threads: ${words}`);
    expect(shown()).toEqual([]);
    expect(screen.queryByText('No threads yet')).toBeNull();

    await pressRetry('Threads');
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
    expect(focusInPanel()).toBe(true);
    expect(net.of(LIST(LAB))).toHaveLength(2);
  });

  it('W-2 between the choice and the answer the list says that it is being read', async () => {
    await showChannels();
    net.plan(LIST(LAB), 'hold');
    await choose('lab');
    expect(shown()).toEqual([]);
    expect(line('Threads')).toBe('Threads: Loading.');
    expect(screen.queryByText('No threads yet')).toBeNull();

    await net.settle(LIST(LAB), rows('wr-lab-1'));
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
  });

  it.each<{ what: string; outcome: Answer }>([
    { what: 'its list', outcome: rows('wr-lab-1') },
    { what: 'a failure', outcome: ERROR },
  ])('W-3 $what of a channel he left does not reach the next one', async ({ outcome }) => {
    await showChannels();
    net.plan(LIST(LAB), 'hold');
    net.plan(LIST(SHIP), 'hold');
    await choose('lab');
    await choose('ship');
    await net.settle(LIST(LAB), outcome);
    expect(shown()).toEqual([]);
    expect(line('Threads')).toBe('Threads: Loading.');

    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-4 an older read that fails after a newer good one shows nothing', async () => {
    await showChannels();
    net.plan(LIST(SHIP), 'hold', rows('wr-ship-1'));
    await refreshThreads();
    await refreshThreads();
    await net.settle(LIST(SHIP), 'reject');
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-5 an older list does not replace a newer one', async () => {
    await showChannels();
    net.plan(LIST(SHIP), 'hold', rows('wr-ship-2'));
    await refreshThreads();
    await refreshThreads();
    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-2']);
  });

  it('W-6 an older list after a newer failure is shown, and the line goes', async () => {
    await showChannels();
    net.plan(LIST(SHIP), 'hold', ERROR);
    await refreshThreads();
    await refreshThreads();
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);

    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-7 a refresh shows nothing while it runs; when it fails the rows stay, marked as old', async () => {
    await showChannels();
    await refreshThreads();
    net.plan(LIST(SHIP), 'hold');
    await refreshThreads();
    expect(line('Threads')).toBeNull();

    await net.settle(LIST(SHIP), 'reject');
    expect(line('Threads')).toContain(`Threads: ${UNAVAILABLE}${STALE}`);
    expect(shown()).toEqual(['Thread wr-a', 'Thread wr-b']);

    await refreshThreads();
    expect(line('Threads')).toBeNull();
  });

  it('W-8 an empty channel keeps its own words', async () => {
    await showChannels();
    net.plan(LIST(LAB), rows());
    await choose('lab');
    expect(screen.getByText('No threads yet')).toBeInTheDocument();
    expect(line('Threads')).toBeNull();
  });

  it('W-13 the line stays when he chooses the same channel, and a fresh list comes back without it', async () => {
    await showChannels();
    await refreshThreads();
    net.plan(LIST(SHIP), ERROR);
    await refreshThreads();
    expect(line('Threads')).toContain(`Threads: ${FAILED}${STALE}`);
    await choose('ship');
    expect(line('Threads')).toContain(`Threads: ${FAILED}${STALE}`);
    expect(net.of(LIST(SHIP))).toHaveLength(2);

    net.plan(LIST(LAB), 'reject');
    await choose('lab');
    expect(line('Threads')).toBe(`Threads: ${UNAVAILABLE}`);
    await choose('ship');
    expect(shown()).toEqual(['Thread wr-a', 'Thread wr-b']);
    expect(line('Threads')).toBeNull();
    expect(net.of(LIST(SHIP))).toHaveLength(2);
  });

  it('W-15 a Retry that runs in a channel he left does not hold the line of this one', async () => {
    await showChannels();
    net.plan(LIST(LAB), ERROR, 'hold');
    net.plan(LIST(SHIP), ERROR, 'hold');
    await choose('lab');
    await pressRetry('Threads');
    expect(line('Threads')).toBe('Threads: Loading.');

    await choose('ship');
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);
    await pressRetry('Threads');
    await net.settle(LIST(LAB), rows('wr-lab-1'));
    expect(line('Threads')).toBe('Threads: Loading.');
    expect(shown()).toEqual([]);

    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
    expect(net.of(LIST(SHIP))).toHaveLength(2);
  });

  it('W-16 back in a channel whose Retry still runs, the line stays held until that read ends', async () => {
    await showChannels();
    net.plan(LIST(LAB), ERROR, 'hold', ERROR, rows('wr-lab-1'));
    net.plan(LIST(SHIP), ERROR, 'hold');
    await choose('lab');
    await pressRetry('Threads');
    await choose('ship');
    await pressRetry('Threads');

    await choose('lab');
    expect(line('Threads')).toBe('Threads: Loading.');
    expect(screen.queryByRole('button', { name: 'Retry Threads' })).toBeNull();
    expect(net.of(LIST(LAB))).toHaveLength(3);

    await net.settle(LIST(LAB), 'reject');
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);
    await pressRetry('Threads');
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
    expect(net.of(LIST(LAB))).toHaveLength(4);
  });

  it('W-17 a Retry whose read throws lets go of the line', async () => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => {});
    await showChannels();
    net.plan(LIST(LAB), ERROR, rows('wr-lab-1'));
    await choose('lab');
    const { refreshWardRoomThreads } = useStore.getState();
    act(() => { useStore.setState({ refreshWardRoomThreads: () => Promise.reject(new Error('not a read')) }); });
    await pressRetry('Threads');
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);
    expect(warned).toHaveBeenCalledTimes(1);

    act(() => { useStore.setState({ refreshWardRoomThreads }); });
    await pressRetry('Threads');
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
  });
});

describe('BF-1151 the DM log', () => {
  it('W-9 a vessel that never answers is reported at the time limit, also while the log keeps asking', async () => {
    useTimers();
    net.plan(DMS, 'hold', 'hold', 'hold');
    await showLog();
    expect(line('DM log')).toBe('DM log: Loading.');
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();

    await wait(10_000);
    await refreshDms();
    await wait(POLL_MS - 10_000);
    expect(line('DM log')).toBe(`DM log: ${UNAVAILABLE}`);
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();
    expect(net.of(DMS)).toHaveLength(3);
  });

  it('W-10 a failed first read says so, and the next timed read brings the conversations', async () => {
    useTimers();
    net.plan(DMS, ERROR);
    await showLog();
    expect(line('DM log')).toBe(`DM log: ${FAILED}`);
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();

    await wait(POLL_MS);
    expect(screen.getByText(LOG_WORDS)).toBeInTheDocument();
    expect(line('DM log')).toBeNull();
  });

  it('W-11 a failed read keeps the conversations, and a second press of Retry sends nothing', async () => {
    await showLog();
    net.plan(DMS, ERROR, 'hold');
    await refreshDms();
    expect(line('DM log')).toContain(`DM log: ${FAILED}${STALE}`);
    expect(screen.getByText(LOG_WORDS)).toBeInTheDocument();

    await pressRetry('DM log');
    expect(line('DM log')).toContain('Refreshing last successful result.');
    await pressRetry('DM log');
    expect(net.of(DMS)).toHaveLength(3);

    await net.settle(DMS);
    expect(line('DM log')).toBeNull();
    expect(screen.getByText(LOG_WORDS)).toBeInTheDocument();
    expect(focusInPanel()).toBe(true);
  });

  it('W-12 a DM opens at once, and its list says that it is being read', async () => {
    await showLog();
    net.plan(LIST(DM), 'hold');
    fireEvent.click(screen.getByText(LOG_WORDS));
    await flush();
    expect(screen.queryByText(LOG_WORDS)).toBeNull();
    expect(line('Threads')).toBe('Threads: Loading.');

    await net.settle(LIST(DM), rows('wr-dm-1'));
    expect(shown()).toEqual(['Thread wr-dm-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-14 an older list does not replace a newer one, and a failure after an empty list says so', async () => {
    net.plan(DMS, 'hold', { status: 200, body: [] });
    await showLog();
    await refreshDms();
    expect(screen.getByText(/No DM activity yet/)).toBeInTheDocument();

    await net.settle(DMS);
    expect(screen.queryByText(LOG_WORDS)).toBeNull();
    expect(screen.getByText(/No DM activity yet/)).toBeInTheDocument();

    net.plan(DMS, ERROR, 'hold');
    await refreshDms();
    expect(line('DM log')).toContain(`DM log: ${FAILED} Stale: last successful result was empty.`);
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();
    await pressRetry('DM log');
    expect(line('DM log')).toContain('Refreshing last successful result.');
    expect(screen.getByRole('button', { name: 'Retry DM log' })).toBeInTheDocument();
  });
});
