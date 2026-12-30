/** BF-1176 (#2034 F430): the desktop readout reads its status once each time it is shown. The components are real and `fetch` is
 * doubled. The double answers a new object for each read, as the vessel does: one shared object stops the loop that this change
 * repairs. A request that is not listed fails the case. */
import type { ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen } from '@testing-library/react';

import { FullSystem } from '../bridge/FullSystem';
import DesktopConsole, { type DesktopStatusView } from './DesktopConsole';

const STATUS = 'GET /api/desktop/status';
const SERVICES = 'GET /api/system/services';
const THREADS = 'GET /api/wardroom/activity?limit=25&sort=recent';

/** The double answers this many reads of the status and leaves the next one open, so that code that reads without end stops. */
const ANSWERED = 10;

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }

const answer = (body: unknown, status = 200): Answer => (
  { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) }
);
const desktopStatus = (): DesktopStatusView => ({
  enabled: true, active: true, tray: { active: true, autostart: true }, hotkey: { active: true, binding: 'ctrl+shift+space' },
  notifications: { active: true, timeout_sec: 5 }, quiet_hours: { start: '19:00', end: '08:00' }, autostart_enabled: false,
  lock: { name: 'yeo.lock', present: true },
});

let asked: string[] = [];
let unexpected: string[] = [];
/** One for each read of the status that the double left open; the teardown calls them. */
let held: ((reply: Answer) => void)[] = [];
let answerStatus: () => Promise<Answer>;

const count = (key: string): number => asked.filter((entry) => entry === key).length;

function network(input: RequestInfo | URL, init?: RequestInit): Promise<Answer> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  asked.push(key);
  if (key === STATUS) return count(STATUS) > ANSWERED ? new Promise<Answer>((resolve) => { held.push(resolve); }) : answerStatus();
  if (key === SERVICES) return Promise.resolve(answer({ services: [] }));
  if (key === THREADS) return Promise.resolve(answer({ threads: [] }));
  unexpected.push(key);
  return Promise.resolve(answer({ detail: 'Not Found' }, 404));
}

beforeEach(async () => {
  asked = []; // The last case may have left more than ANSWERED reads counted; the premise reads below must be answered.
  unexpected = [];
  held = [];
  answerStatus = () => Promise.resolve(answer(desktopStatus()));
  const first = await (await network('/api/desktop/status')).json();
  const second = await (await network('/api/desktop/status')).json();
  expect(first, 'premise: the double answers a new object for each read').not.toBe(second);
  asked = [];
  vi.stubGlobal('fetch', network);
});

afterEach(async () => {
  cleanup(); // Leaving clears the services poll's timer; the readout starts no timer.
  // Only code that reads without end leaves a read open. An unmounted readout ignores the answer, so no other read starts.
  await act(async () => { for (const settle of held) settle(answer({}, 503)); });
  vi.useRealTimers();
  vi.unstubAllGlobals();
  expect(unexpected).toEqual([]);
});

describe('BF-1176: the reads of the desktop status', () => {
  it('R-1 the System view reads the status once and shows it, also after a minute', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    await act(async () => { render(<FullSystem />); });
    expect(screen.getByTestId('desktop-row-hotkey')).toHaveTextContent('ctrl+shift+space');
    expect(count(STATUS)).toBe(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(count(SERVICES), 'premise: the view went on reading its services').toBeGreaterThan(1);
    expect(count(STATUS)).toBe(1);
  });

  it.each([
    { what: 'an error (503)', reply: (): Promise<Answer> => Promise.resolve(answer({}, 503)) },
    { what: 'no answer', reply: (): Promise<Answer> => Promise.reject(new TypeError('Failed to fetch')) },
  ])('R-2 [$what] a failed read shows nothing and is not repeated', async ({ reply }) => {
    answerStatus = reply;
    await act(async () => { render(<DesktopConsole />); });
    expect(screen.queryByTestId('desktop-console')).toBeNull();
    expect(count(STATUS)).toBe(1);
  });

  it('R-3 a parent that passes a new function on each of its renders gets one read for each', async () => {
    const Parent = (): ReactElement => (
      <DesktopConsole fetchImpl={(input: RequestInfo | URL, init?: RequestInit) => network(input, init) as Promise<Response>} />
    );
    let rerender: (ui: ReactElement) => void = () => {};
    await act(async () => { ({ rerender } = render(<Parent />)); });
    expect(screen.getByTestId('desktop-console')).toBeInTheDocument();
    expect(count(STATUS)).toBe(1);

    await act(async () => { rerender(<Parent />); });
    expect(count(STATUS)).toBe(2);
  });
});
