/** BF-1153 (#2034 F404): the source-bindings table says what the page knows about a member's camera. The panel, the stores and
 * the camera hook are real. `fetch` answers the routes below, and a request for anything else fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import PerceptionLivePanel from '../PerceptionLivePanel';
import { _testReset, startCameraStream, stopCameraStream } from '../../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';

type Reply = () => Response | Promise<Response>;

const CAMERAS = 'GET /api/perception/cameras';
const SOURCES = 'GET /api/perception/sources';
const ROSTER = 'GET /api/crew/roster';
const FRAME = 'POST /api/perception/camera/frame';

const OFF = 'Ambient vision is off: frames are not delivered to this member as they come.';
const UNREAD = 'Whether ambient vision is on could not be read.';

const camera = (deviceId: string, label: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label, toJSON: () => ({}) }
);
const FRONT = camera('front-cam-0001', 'Front Cam');
const SIDE = camera('side-cam-0002', 'Side Cam');

let bindings: Record<string, string> = {};
let devices: MediaDeviceInfo[] = [];
let roster: Reply[] = [];
/** The signal of each roster request, in the order of the requests. */
let rosterSignals: Array<AbortSignal | null | undefined> = [];
/** A roster answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}
/** Every such answer of the case. The teardown settles them all. */
let heldReplies: HeldReply[] = [];
let frames: FormData[] = [];
let unexpected: string[] = [];

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const crew = (vision: Record<string, boolean | undefined>): Response => json({
  crew: Object.entries(vision).map(([agent_id, vision_capable]) => ({ agent_id, callsign: agent_id, post: null, vision_capable })),
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === CAMERAS) return json({ bindings });
  if (key === SOURCES) return json({ bindings: {} });
  if (key === FRAME) {
    frames.push(init?.body as FormData);
    return json({ ok: true });
  }
  if (key === ROSTER) {
    rosterSignals.push(init?.signal);
    const reply = roster.shift();
    if (reply) return reply();
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const answer = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const response = await answer;
      held.state = 'answered';
      return response;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  fireEvent.click(screen.getByTestId('perception-camera-bindings-toggle'));
  await pass();
}

async function refreshDevices(): Promise<void> {
  fireEvent.click(screen.getByTestId('perception-camera-bindings-refresh'));
  await pass();
}

const notes = (id: string): Array<string | null> => (
  screen.queryAllByTestId(`perception-binding-note-${id}`).map((note) => note.textContent)
);
const select = (id: string): HTMLSelectElement => screen.getByTestId<HTMLSelectElement>(`perception-camera-binding-select-${id}`);
const chosen = (id: string): string | null | undefined => select(id).selectedOptions[0]?.textContent;

/** A camera that the browser opens at once, with a video and a canvas that deliver a frame. */
function installCamera(label: string, settings: MediaTrackSettings): void {
  const track = { label, stop: () => {}, getSettings: () => settings };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.assign(navigator.mediaDevices, { getUserMedia: async () => stream });
  const real = document.createElement.bind(document);
  vi.spyOn(document, 'createElement').mockImplementation(((tag: string, options?: ElementCreationOptions) => {
    if (tag === 'video') return { videoWidth: 640, videoHeight: 480, play: async () => undefined } as unknown as HTMLVideoElement;
    if (tag === 'canvas') {
      return {
        getContext: () => ({ drawImage: () => undefined }),
        toBlob: (done: BlobCallback) => done(new Blob(['frame'], { type: 'image/jpeg' })),
      } as unknown as HTMLCanvasElement;
    }
    return real(tag, options);
  }) as typeof document.createElement);
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
}

beforeEach(() => {
  vi.useFakeTimers();
  bindings = { 'yeo-1': SIDE.deviceId };
  devices = [FRONT, SIDE];
  roster = [];
  rosterSignals = [];
  heldReplies = [];
  frames = [];
  unexpected = [];
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { enumerateDevices: async () => devices } });
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open. The panel is gone, so the answer changes nothing.
  for (const held of heldReplies) held.settle(crew({}));
  await pass();
  _testReset();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useSourceBindingsStore.setState(useSourceBindingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
});

describe('BF-1153: what the bindings table says about a bound member', () => {
  it('B-1 ambient vision is off', async () => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': SIDE.deviceId, 'reed-1': '' };
    roster = [() => crew({ 'yeo-1': false, 'ezri-1': true, 'reed-1': false })];
    await openTable();

    expect([notes('yeo-1'), notes('ezri-1'), notes('reed-1')]).toEqual([[OFF], [], []]);
    const place = screen.getByTestId('perception-binding-note-yeo-1');
    expect(place.previousElementSibling).toContainElement(select('yeo-1'));
    expect(place.nextElementSibling).toBe(screen.getByTestId('perception-source-bindings-row-yeo-1'));
  });

  it.each([
    { name: 'the read fails', response: () => json({ detail: 'x' }, 500) },
    { name: 'no value for the member', response: () => crew({ 'yeo-1': undefined }) },
  ])('B-2 [$name] nothing before the answer, then that it could not be read', async ({ response }) => {
    const held = hold();
    roster = [held.reply];
    await openTable();
    expect(notes('yeo-1')).toEqual([]);

    held.settle(response());
    await pass();
    expect(notes('yeo-1')).toEqual([UNREAD]);
  });

  it('B-3 REFRESH DEVICES reads it again, and the old line stays until the answer', async () => {
    const held = hold();
    roster = [() => crew({ 'yeo-1': false }), held.reply];
    await openTable();
    expect(notes('yeo-1')).toEqual([OFF]);

    await refreshDevices();
    expect(notes('yeo-1')).toEqual([OFF]);
    held.settle(crew({ 'yeo-1': true }));
    await pass();
    expect(notes('yeo-1')).toEqual([]);
    expect(roster).toEqual([]);
  });

  it('B-4 a read that a newer one ended says nothing', async () => {
    const first = hold();
    const second = hold();
    roster = [first.reply, second.reply];
    await openTable();
    expect(first.state).toBe('held');
    await refreshDevices();
    expect(rosterSignals.map((signal) => signal?.aborted)).toEqual([true, false]);
    expect(notes('yeo-1')).toEqual([]);

    second.settle(crew({ 'yeo-1': false }));
    await pass();
    expect(notes('yeo-1')).toEqual([OFF]);
  });

  it.each([
    { name: 'listed', list: [FRONT, SIDE], text: 'Side Cam', options: 3 },
    { name: 'not listed', list: [FRONT], text: "camera side-cam (not in this browser's list)", options: 2 },
    // BF-1162: 1, not 2. The entry without an id is no longer offered.
    { name: 'a list without ids', list: [camera('', '')], text: 'camera side-cam', options: 1 },
    { name: 'no camera', list: [], text: 'camera side-cam', options: 1 },
  ])('B-5 [$name] the select names the bound camera', async ({ list, text, options }) => {
    bindings = { 'yeo-1': SIDE.deviceId, 'reed-1': '' };
    devices = list;
    roster = [() => crew({ 'yeo-1': true, 'reed-1': true })];
    await openTable();

    expect(chosen('yeo-1')).toBe(text);
    expect(chosen('reed-1')).toBe('(unbound)');
    expect(select('reed-1').options).toHaveLength(options);
    expect(Array.from(select('yeo-1').options).filter((option) => option.value === SIDE.deviceId)).toHaveLength(1);
  });

  it.each([
    { name: 'with a name', label: 'Front Cam', text: 'Another camera is live (Front Cam). The binding applies to its frames too.' },
    { name: 'without a name', label: '', text: 'Another camera is live. The binding applies to its frames too.' },
  ])('B-6 [$name] another camera is live, and its frames carry the binding', async ({ label, text }) => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': FRONT.deviceId, 'reed-1': '' };
    roster = [() => crew({ 'yeo-1': true, 'ezri-1': true, 'reed-1': true })];
    installCamera(label, { deviceId: FRONT.deviceId });
    await openTable();
    expect(notes('yeo-1')).toEqual([]);

    await act(async () => { await startCameraStream(); });
    await pass(1000);
    expect(frames.map((form) => form.get('agent_ids'))).toEqual(['yeo-1,ezri-1']);
    expect([notes('yeo-1'), notes('ezri-1'), notes('reed-1')]).toEqual([[text], [], []]);

    await act(async () => { await stopCameraStream(); });
    expect(notes('yeo-1')).toEqual([]);
  });

  it('B-7 a live camera whose device the browser does not name is not compared', async () => {
    roster = [() => crew({ 'yeo-1': true })];
    installCamera('Front Cam', {});
    await openTable();

    await act(async () => { await startCameraStream(); });
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect(notes('yeo-1')).toEqual([]);
  });
});
