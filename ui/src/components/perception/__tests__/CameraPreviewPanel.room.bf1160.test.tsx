/** BF-1160 (#2034 F433): the camera preview's greatest height is what the window has below its top, for a top above the
 * window's lower edge, and a long description scrolls in a box of its own. The component and the store are real; `fetch`
 * answers one route, and any other request fails the case. jsdom has no layout, so these cases read styles, the place and the
 * scroll offset. That FORCE DESCRIBE stays in the window, where there is room for the parts that do not shrink, is measured in
 * Chromium, by section 12 of
 * prompts/bf-1160-a-long-description-in-the-camera-preview-scrolls-instead-of-pushing-force-describe-out-of-the-window.md */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import CameraPreviewPanel from '../CameraPreviewPanel';
import { useCameraStore } from '../../../store/useCameraStore';

interface Entry { timestamp: number; reason: string; sha: string; novelty_score: number }
interface Recent { observations: unknown[]; recent_decisions: Entry[] }
interface Place { x: number; y: number }

const RECENT = 'GET /api/perception/recent?limit=16';
/** The time at which each case starts, in seconds. */
const NOW = 1_900_000_000;
const LONG = `${'A person in a blue shirt sits at a desk and holds a white mug. '.repeat(5)}${'x'.repeat(60)}`;

let answer: Recent = { observations: [], recent_decisions: [] };
let unexpected: string[] = [];

const described = (description: string, age: number): unknown => ({
  agent_id: 'ezri-1', timestamp: NOW - age, attachment_ref: 'aaaa1111ffff', description, novelty_score: 0.3,
  subject_identity: 'unknown', session_id: 'cam-1',
});
const unusable = (age: number): Entry => (
  { timestamp: NOW - age, reason: 'unusable_description', sha: 'bbbb2222', novelty_score: 0.42 }
);

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === RECENT) return new Response(JSON.stringify(answer), { status: 200 });
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

async function pass(ms: number): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function mount(first: Recent, place: Place | null = null): Promise<void> {
  answer = first;
  useCameraStore.setState({ previewPosition: place });
  render(<CameraPreviewPanel />);
  await pass(0);
}

/** The panel reads every two seconds. */
async function nextRead(next: Recent): Promise<void> {
  answer = next;
  await pass(2000);
}

const panel = (): HTMLElement => screen.getByTestId('camera-preview-panel');
const area = (): HTMLElement => screen.getByTestId('camera-preview-description');
const text = (): HTMLElement => screen.getByRole('group', { name: 'last description' });

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW * 1000);
  unexpected = [];
  useCameraStore.setState({ ...useCameraStore.getInitialState(), active: true, previewEnabled: true, previewPosition: null }, true);
  vi.stubGlobal('innerHeight', 800);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  localStorage.clear(); // a drag stores its place
  expect(unexpected).toEqual([]);
});

describe('BF-1160: the camera preview and a long description', () => {
  it.each<{ name: string; height: number; place: Place | null; top: number; room: number }>([
    { name: 'the default place', height: 800, place: null, top: 432, room: 368 },
    { name: 'a place that he chose', height: 800, place: { x: 240, y: 100 }, top: 100, room: 700 },
    { name: 'a low window', height: 300, place: null, top: 8, room: 292 },
  ])('R-1 [$name] the panel is no higher than the window has room below its top', async ({ height, place, top, room }) => {
    vi.stubGlobal('innerHeight', height);
    await mount({ observations: [described(LONG, 5)], recent_decisions: [] }, place);

    expect([panel().style.top, panel().style.maxHeight]).toEqual([`${top}px`, `${room}px`]);
    expect([panel().style.display, panel().style.flexDirection]).toEqual(['flex', 'column']);
  });

  it('R-2 the room follows a drag, and a lower window at the next tick', async () => {
    await mount({ observations: [described(LONG, 5)], recent_decisions: [] }, { x: 240, y: 100 });
    fireEvent.pointerDown(screen.getByTestId('camera-preview-header'), { clientX: 0, clientY: 0 });
    fireEvent.pointerMove(window, { clientX: 0, clientY: 30 });
    fireEvent.pointerUp(window, { clientX: 0, clientY: 30 });
    expect([panel().style.top, panel().style.maxHeight]).toEqual(['130px', '670px']);

    vi.stubGlobal('innerHeight', 600);
    await pass(1000);
    expect([panel().style.top, panel().style.maxHeight]).toEqual(['130px', '470px']);
  });

  it('R-3 the text scrolls in a box of its own, which the line and the picture stand outside of', async () => {
    await mount({ observations: [described(LONG, 58)], recent_decisions: [unusable(12)] });

    expect(area()).toContainElement(text());
    expect(text()).toHaveTextContent('LAST DESCRIBED · 58s ago');
    expect(text()).toHaveTextContent(LONG);
    expect(text()).toHaveAttribute('tabindex', '0');
    expect([text().style.overflowY, text().style.overflowWrap]).toEqual(['auto', 'anywhere']);

    // A scroll on the area would cut the line off, because the line stands above it.
    expect(text()).not.toContainElement(screen.getByTestId('camera-preview-unusable'));
    expect([area().style.overflow, area().style.overflowY]).toEqual(['', '']);
    expect([area().style.minHeight, area().style.display, area().style.flexDirection]).toEqual(['48px', 'flex', 'column']);
    expect(screen.getByTestId('camera-preview-video').style.flexShrink).toBe('0');
  });

  it('R-4 the text for no description yet stands in the same box', async () => {
    await mount({ observations: [], recent_decisions: [] });

    expect(text()).toHaveTextContent('Waiting for first description');
    expect(text()).toHaveAttribute('tabindex', '0');
  });

  it('R-5 only a new description goes back to the beginning', async () => {
    await mount({ observations: [described(LONG, 58)], recent_decisions: [] });
    text().scrollTop = 40;

    await nextRead({ observations: [described(LONG, 58)], recent_decisions: [] });
    expect(text().scrollTop, 'the same description, read again').toBe(40);

    await nextRead({ observations: [described(LONG, 58)], recent_decisions: [unusable(-3)] });
    expect(screen.getByTestId('camera-preview-unusable')).toHaveTextContent('MODEL: NO USABLE DESCRIPTION');
    expect(text().scrollTop, 'an answer that is no description').toBe(40);

    await nextRead({ observations: [described('A mug on the desk.', -5)], recent_decisions: [] });
    expect(text()).toHaveTextContent('A mug on the desk.');
    expect(text().scrollTop, 'a new description').toBe(0);
  });
});
