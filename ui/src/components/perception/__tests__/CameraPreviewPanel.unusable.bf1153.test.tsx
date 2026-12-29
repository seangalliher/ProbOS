/** BF-1153 (#2034 F403): the camera preview says that the model gave no usable description, and counts only what the
 * vessel's list says. The component and the store are real; `fetch` answers one route, and any other request fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen } from '@testing-library/react';
import CameraPreviewPanel from '../CameraPreviewPanel';
import { useCameraStore } from '../../../store/useCameraStore';

interface Entry { timestamp: number; reason: string; sha: string; novelty_score: number }
interface Recent { observations: unknown[]; recent_decisions: Entry[] }

const RECENT = 'GET /api/perception/recent?limit=16';
/** The time at which each case starts, in seconds. */
const NOW = 1_900_000_000;

let answer: Recent = { observations: [], recent_decisions: [] };
/** A read whose answer waits until `settle` is called. */
interface HeldRead {
  state: 'planned' | 'held' | 'answered';
  reply: Promise<Recent>;
  settle: (reply: Recent) => void;
}
/** The next read takes this one, when there is one. */
let nextHeld: HeldRead | null = null;
/** Every such read of the case. The teardown settles them all. */
let heldReads: HeldRead[] = [];
let unexpected: string[] = [];

const entry = (reason: string, sha: string, age: number, novelty_score = 0): Entry => (
  { timestamp: NOW - age, reason, sha, novelty_score }
);
const described = (description: string, age: number): unknown => ({
  agent_id: 'ezri-1', timestamp: NOW - age, attachment_ref: 'aaaa1111ffff', description, novelty_score: 0.3,
  subject_identity: 'unknown', session_id: 'cam-1',
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === RECENT) {
    const read = nextHeld;
    nextHeld = null;
    if (read === null) return new Response(JSON.stringify(answer), { status: 200 });
    read.state = 'held';
    const reply = await read.reply;
    read.state = 'answered';
    return new Response(JSON.stringify(reply), { status: 200 });
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

async function pass(ms: number): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function mount(first: Recent): Promise<void> {
  answer = first;
  render(<CameraPreviewPanel />);
  await pass(0);
}

/** The panel reads every two seconds. */
async function nextRead(next: Recent): Promise<void> {
  answer = next;
  await pass(2000);
}

/** The next read gets its answer only when the case, or the teardown, settles it. */
function holdNextRead(): HeldRead {
  let settle: (reply: Recent) => void = () => {};
  const reply = new Promise<Recent>((resolve) => { settle = resolve; });
  const read: HeldRead = { state: 'planned', reply, settle };
  nextHeld = read;
  heldReads.push(read);
  return read;
}

const line = (): string | null => screen.queryByTestId('camera-preview-unusable')?.textContent ?? null;
const area = (): HTMLElement => screen.getByTestId('camera-preview-description');
const summary = (): Array<string | null> => (
  Array.from(screen.getByTestId('camera-preview-supervisor').children).map((part) => part.textContent)
);

const FAILED: Recent = {
  observations: [described('A person in a blue shirt.', 58)],
  recent_decisions: [
    entry('unusable_description', 'bbbb2222', 12, 0.42), entry('novel', 'bbbb2222', 14, 0.42), entry('first_frame', 'aaaa1111', 60, 1),
  ],
};

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW * 1000);
  nextHeld = null;
  heldReads = [];
  unexpected = [];
  useCameraStore.setState({ ...useCameraStore.getInitialState(), active: true, previewEnabled: true, previewPosition: null }, true);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held read stays open. The panel is gone, so the answer changes nothing.
  for (const read of heldReads) read.settle({ observations: [], recent_decisions: [] });
  await pass(0);
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
  expect(heldReads.map((read) => read.state)).not.toContain('held');
});

describe('BF-1153: the camera preview and an answer that is no description', () => {
  it('A-1 the line stands above the last real text, and the frame is no drop', async () => {
    await mount(FAILED);

    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    const note = screen.getByTestId('camera-preview-unusable');
    expect(area().firstElementChild).toBe(note);
    expect([area().style.position, note.style.position], 'the line takes no height').toEqual(['relative', 'absolute']);
    expect(area()).toHaveTextContent('LAST DESCRIBED · 58s ago');
    expect(area()).toHaveTextContent('A person in a blue shirt.');
    expect(summary()).toEqual(['supervisor: 2 admitted · 1 unusable · 0 dropped', 'no drops yet']);
  });

  it('A-2 without any description the line is there too', async () => {
    await mount({ ...FAILED, observations: [] });

    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    expect(area()).toHaveTextContent('Waiting for first description');

    // Left to the teardown, which must settle it.
    const last = holdNextRead();
    await pass(2000);
    expect(last.state).toBe('held');
  });

  it('A-3 the line outlives its entry in the list and goes with a newer description', async () => {
    await mount(FAILED);

    await nextRead({ ...FAILED, recent_decisions: [entry('throttled', 'cccc3333', 0)] });
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 14s ago');
    expect(summary()).toEqual(['supervisor: 0 admitted · 1 dropped', 'last drop: throttled 0.00']);

    await nextRead({ observations: [described('A mug.', -3)], recent_decisions: [entry('novel', 'dddd4444', -2, 0.5)] });
    expect(line()).toBeNull();
    expect(area()).toHaveTextContent('A mug.');
  });

  it.each([
    {
      name: 'forced, found busy', list: [entry('busy', 'cccc3333', 1, 1), entry('forced', 'cccc3333', 1, 1), entry('novel', 'aaaa1111', 9, 0.5)],
      left: 'supervisor: 1 admitted · 1 dropped', right: 'last drop: busy 1.00',
    },
    {
      name: 'the same picture again, not forced', list: [entry('busy', 'cccc3333', 1), entry('forced', 'cccc3333', 2, 1)],
      left: 'supervisor: 1 admitted · 1 dropped', right: 'last drop: busy 0.00',
    },
    {
      name: 'admit all', list: [entry('always_strategy', 'aaaa1111', 1, 1)],
      left: 'supervisor: 1 admitted · 0 dropped', right: 'no drops yet',
    },
    {
      name: 'a drop after an unusable answer',
      list: [entry('low_novelty', 'cccc3333', 1, 0.04), entry('unusable_description', 'bbbb2222', 5, 0.42), entry('novel', 'bbbb2222', 7, 0.42)],
      left: 'supervisor: 1 admitted · 1 unusable · 1 dropped', right: 'last drop: low_novelty 0.04',
    },
  ])('A-4 [$name] the summary', async ({ list, left, right }) => {
    await mount({ observations: [], recent_decisions: list });
    expect(summary()).toEqual([left, right]);
  });

  it('A-6 an older list that arrives late does not replace a newer failure', async () => {
    await mount({ observations: [], recent_decisions: [] });
    const older = holdNextRead();
    await pass(2000);
    expect(older.state).toBe('held');
    await nextRead({ ...FAILED, recent_decisions: [entry('unusable_description', 'dddd4444', -3, 0.5)] });
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 1s ago');
    expect(summary()[0]).toBe('supervisor: 0 admitted · 1 unusable · 0 dropped');

    older.settle(FAILED);
    await pass(0);
    expect(older.state).toBe('answered');
    expect(summary()[0], 'the older list arrived').toBe('supervisor: 2 admitted · 1 unusable · 0 dropped');
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 1s ago');
  });

  it('A-7 an older list that arrives late does not bring back a line that a newer description ended', async () => {
    await mount(FAILED);
    expect(line()).toBe('MODEL: NO USABLE DESCRIPTION · 12s ago');
    const older = holdNextRead();
    await pass(2000);
    expect(older.state).toBe('held');
    await nextRead({ observations: [described('A mug.', -3)], recent_decisions: [entry('novel', 'dddd4444', -2, 0.5)] });
    expect(line()).toBeNull();
    expect(summary()[0]).toBe('supervisor: 1 admitted · 0 dropped');

    older.settle(FAILED);
    await pass(0);
    expect(older.state).toBe('answered');
    expect(summary()[0], 'the older list arrived').toBe('supervisor: 2 admitted · 1 unusable · 0 dropped');
    expect(line()).toBeNull();
    expect(area()).toHaveTextContent('A mug.');
  });
});
