/** BF-1154 (#2034 F432): a camera stream reads the bindings before its first upload, and sends no frame until it has them. The
 * hook, the stores and the components are real. `fetch` answers the routes below, and a request for anything else fails the
 * case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import CameraLiveIndicator from '../../components/perception/CameraLiveIndicator';
import PerceptionLivePanel from '../../components/settings/sections/PerceptionLivePanel';
import { useCameraMultiplexerStore } from '../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../store/useSourceBindingsStore';
import { _testReset, forceNextFrame, startCameraStream, stopCameraStream } from '../useCameraStream';

type Reply = () => Response | Promise<Response>;
type Bindings = Record<string, string>;

const CAMERAS = 'GET /api/perception/cameras';
const SOURCES = 'GET /api/perception/sources';
const ROSTER = 'GET /api/crew/roster';
const BIND = 'POST /api/perception/cameras/binding';
const FRAME = 'POST /api/perception/camera/frame';

const UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';
const BOUND: Bindings = { 'yeo-1': 'cam-a', 'reed-1': '' };
const CHANGED: Bindings = { 'yeo-1': '', 'ezri-1': 'cam-b' };

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

/** A picture that the encoder was given. `finish` hands it over; without `holding` that happens at once. */
interface Picture {
  ready: boolean;
  finish: () => void;
}

/** The answers to the reads of the bindings, in order. */
let reads: Reply[] = [];
let heldReplies: HeldReply[] = [];
let requests: string[] = [];
let frames: FormData[] = [];
let unexpected: string[] = [];
let devices: MediaDeviceInfo[] = [];
let opened = 0;
let pictures: Picture[] = [];
let holding = false;

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const good = (bindings: Bindings): Reply => () => json({ bindings });
const failed: Reply = () => json({ detail: 'x' }, 500);

function answer(key: string, init?: RequestInit): Response | Promise<Response> {
  if (key === SOURCES) return json({ bindings: {} });
  if (key === ROSTER) return json({ crew: [] });
  if (key === BIND) return json({ ok: true });
  if (key === FRAME) {
    frames.push(init?.body as FormData);
    return json({ ok: true });
  }
  const reply = key === CAMERAS ? reads.shift() : undefined;
  if (reply) return reply();
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

/** As the browser does, a request rejects when its signal aborts. */
async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  requests.push(key);
  const aborted = new Promise<never>((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
  });
  return Promise.race([answer(key, init), aborted]);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const value = await response;
      held.state = 'answered';
      return value;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

function encode(done: BlobCallback): void {
  const picture: Picture = {
    ready: false,
    finish: () => {
      picture.ready = true;
      done(new Blob(['frame'], { type: 'image/jpeg' }));
    },
  };
  pictures.push(picture);
  if (!holding) picture.finish();
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

const start = async (): Promise<void> => { await act(async () => { await startCameraStream(); }); };
const stop = async (): Promise<void> => { await act(async () => { await stopCameraStream(); }); };
const refresh = async (): Promise<void> => {
  await act(async () => { await useCameraMultiplexerStore.getState().refresh(); });
};

const sent = (): Array<FormDataEntryValue | null> => frames.map((form) => form.get('agent_ids'));
const camera = (deviceId: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label: deviceId, toJSON: () => ({}) }
);

beforeEach(() => {
  vi.useFakeTimers();
  reads = [];
  heldReplies = [];
  requests = [];
  frames = [];
  unexpected = [];
  devices = [camera('cam-a')];
  opened = 0;
  pictures = [];
  holding = false;

  const track = { label: 'cam-a', stop: () => {}, getSettings: () => ({ deviceId: 'cam-a' }) };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: {
      getUserMedia: async () => {
        opened += 1;
        return stream;
      },
      enumerateDevices: async () => devices,
    },
  });
  const real = document.createElement.bind(document);
  vi.spyOn(document, 'createElement').mockImplementation(((tag: string, options?: ElementCreationOptions) => {
    if (tag === 'video') return { videoWidth: 640, videoHeight: 480, play: async () => undefined } as unknown as HTMLVideoElement;
    if (tag === 'canvas') {
      return {
        getContext: () => ({ drawImage: () => undefined }),
        toBlob: encode,
      } as unknown as HTMLCanvasElement;
    }
    return real(tag, options);
  }) as typeof document.createElement);
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  _testReset();
  // Also after a failed assertion: no held answer or picture stays open. A failure changes no bindings, so nothing is asked again.
  for (const held of heldReplies) held.settle(failed() as Response);
  for (const picture of pictures) picture.finish();
  await pass();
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
  expect(pictures.map((picture) => picture.ready)).not.toContain(false);
});

describe('BF-1154: a stream reads the bindings before its first upload', () => {
  it('H-1 on a fresh page the first frame carries the bound member', async () => {
    reads = [good(BOUND)];
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME, FRAME]);
    expect(sent()).toEqual(['yeo-1', 'yeo-1']);
  });

  it('H-2 when nobody is bound, the frame goes without the field', async () => {
    reads = [good({ 'yeo-1': '' })];
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual([null]);
  });

  it('H-3 no frame goes while the read is on its way, and a second start shares the stream', async () => {
    const held = hold();
    reads = [held.reply];
    await start();
    forceNextFrame();
    await pass(1000);
    await pass(2000);
    await start();
    expect(requests).toEqual([CAMERAS]);
    expect(opened).toBe(1);

    held.settle(json({ bindings: BOUND }));
    await pass();
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
    expect(frames[0].get('force')).toBe('1');
  });

  it.each<{ name: string; reply: Reply }>([
    { name: 'a 500 with a list', reply: () => json({ bindings: {} }, 500) },
    { name: 'the network', reply: () => Promise.reject(new TypeError('network')) },
    { name: 'not JSON', reply: () => new Response('<html></html>', { status: 200 }) },
    { name: 'no bindings', reply: () => json({}) },
    { name: 'an array', reply: () => json({ bindings: [] }) },
  ])('H-4 [$name] a failed read sends no frame and says so, and the next tick reads again', async ({ reply }) => {
    reads = [reply, good(BOUND)];
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS]);
    expect(useCameraStore.getState().error).toBe(UNREAD);
    expect(useCameraStore.getState().active).toBe(true);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
    expect(useCameraStore.getState().error).toBeNull();
  });

  it('H-5 a read that never answers is ended after ten seconds, and the page reads again', async () => {
    const first = hold();
    const second = hold();
    reads = [first.reply, second.reply];
    await start();
    await pass(1000);
    await pass(9500);
    expect(requests).toEqual([CAMERAS]);
    expect(useCameraStore.getState().error).toBeNull();

    await pass(1000);
    expect(useCameraStore.getState().error).toBe(UNREAD);
    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS]);

    second.settle(json({ bindings: BOUND }));
    await pass();
    expect(requests).toEqual([CAMERAS, CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
    expect(useCameraStore.getState().error).toBeNull();
  });

  it.each<{ name: string; reply: Reply }>([
    { name: 'answered', reply: good(BOUND) },
    { name: 'failed', reply: failed },
  ])('H-6 [$name] an answer after a stop sends nothing and says nothing', async ({ reply }) => {
    const held = hold();
    reads = [held.reply];
    await start();
    await pass(1000);
    await stop();
    held.settle(await reply());
    await pass(2000);
    expect(held.state).toBe('answered');
    expect(requests).toEqual([CAMERAS]);
    expect(useCameraStore.getState().error).toBeNull();
    expect(useCameraStore.getState().active).toBe(false);
  });

  it('H-7 the answer of a stopped stream does not count for the next one', async () => {
    const first = hold();
    reads = [first.reply, good(CHANGED)];
    await start();
    await pass(1000);
    await stop();
    await start();
    first.settle(json({ bindings: BOUND }));
    await pass();
    expect(first.state).toBe('answered');
    expect(requests).toEqual([CAMERAS]);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS, FRAME]);
    expect(sent()).toEqual(['ezri-1']);
  });

  it('H-8 each stream reads the bindings again', async () => {
    reads = [good(BOUND), good(CHANGED)];
    await start();
    await pass(1000);
    await stop();
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME, CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1', 'ezri-1']);
  });

  it('H-9 a new stream whose read fails sends nothing, also when earlier bindings are known', async () => {
    reads = [good(BOUND), failed];
    await start();
    await pass(1000);
    await stop();
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME, CAMERAS]);
    expect(useCameraStore.getState().error).toBe(UNREAD);
  });

  it('H-10 a picture that is ready only after a stop is not sent, also not for the next stream', async () => {
    reads = [good(BOUND), good(CHANGED), good(CHANGED)];
    holding = true;
    await start();
    await pass(1000);
    expect(pictures).toHaveLength(1);
    await stop();
    pictures[0].finish();
    await pass();
    expect(sent()).toEqual([]);

    await start();
    await pass(1000);
    expect(pictures).toHaveLength(2);
    await stop();
    await start();
    pictures[1].finish();
    await pass();
    expect(requests).toEqual([CAMERAS, CAMERAS]);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS, CAMERAS]);
    expect(pictures.map((picture) => picture.ready)).toEqual([true, true, false]);
  });
});

describe('BF-1154: what a read does to the known bindings', () => {
  it('S-1 a refresh that cannot read them keeps them, and takes the new list of cameras', async () => {
    reads = [good(BOUND), failed];
    await refresh();
    devices = [camera('cam-a'), camera('cam-b')];
    await refresh();
    const state = useCameraMultiplexerStore.getState();
    expect(requests).toEqual([CAMERAS, CAMERAS]);
    expect(state.bindings).toEqual(BOUND);
    expect(state.loaded).toBe(true);
    expect(state.devices.map((device) => device.deviceId)).toEqual(['cam-a', 'cam-b']);
  });

  it('S-2 a binding that is saved while a read is on its way stays', async () => {
    const held = hold();
    const after: Bindings = { ...BOUND, 'ezri-1': 'cam-b' };
    reads = [good(BOUND), held.reply, good(after)];
    await refresh();
    void useCameraMultiplexerStore.getState().refresh();
    await pass();
    await act(async () => { await useCameraMultiplexerStore.getState().bindAgent('ezri-1', 'cam-b'); });
    held.settle(json({ bindings: BOUND }));
    await pass();
    expect(held.state).toBe('answered');
    expect(useCameraMultiplexerStore.getState().bindings).toEqual(after);
    expect(requests).toEqual([CAMERAS, CAMERAS, BIND, CAMERAS]);
  });

  it('S-3 an older read that answers late does not replace a newer one', async () => {
    const first = hold();
    reads = [first.reply, good(CHANGED), good(CHANGED)];
    void useCameraMultiplexerStore.getState().refresh();
    await pass();
    await refresh();
    expect(useCameraMultiplexerStore.getState().bindings).toEqual(CHANGED);

    first.settle(json({ bindings: BOUND }));
    await pass();
    expect(first.state).toBe('answered');
    expect(useCameraMultiplexerStore.getState().bindings).toEqual(CHANGED);
    expect(requests).toEqual([CAMERAS, CAMERAS, CAMERAS]);
  });
});

describe('BF-1154: what the Captain sees', () => {
  it('L-1 START with the bindings table closed: the first frame carries the bound member', async () => {
    reads = [good(BOUND)];
    render(<PerceptionLivePanel />);
    fireEvent.click(screen.getByTestId('perception-camera-toggle'));
    await pass();
    await pass(1000);
    expect(screen.queryByTestId('perception-camera-bindings-table')).toBeNull();
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
  });

  it('L-2 a failed read shows under the camera, and goes with the next good one', async () => {
    reads = [failed, good(BOUND)];
    render(<PerceptionLivePanel />);
    fireEvent.click(screen.getByTestId('perception-camera-toggle'));
    await pass();
    await pass(1000);
    expect(screen.queryByTestId('perception-camera-error')?.textContent).toBe(UNREAD);
    expect(screen.queryByText('frames sent: 0')).not.toBeNull();

    await pass(1000);
    expect(screen.queryByTestId('perception-camera-error')).toBeNull();
    expect(screen.queryByText('frames sent: 1')).not.toBeNull();
  });

  it('L-3 the table says that nobody is configured only after a read', async () => {
    reads = [failed, good({})];
    render(<PerceptionLivePanel />);
    fireEvent.click(screen.getByTestId('perception-camera-bindings-toggle'));
    await pass();
    expect(screen.getByTestId('perception-camera-bindings-empty').textContent).toBe('The camera bindings have not been read.');

    fireEvent.click(screen.getByTestId('perception-camera-bindings-refresh'));
    await pass();
    expect(screen.getByTestId('perception-camera-bindings-empty').textContent).toBe('No crew agents configured for camera binding.');
  });

  it('L-4 the indicator counts the bound cameras once the stream has read them', async () => {
    reads = [good({ 'yeo-1': 'cam-a', 'ezri-1': 'cam-b' })];
    render(<CameraLiveIndicator />);
    await start();
    expect(screen.queryByTestId('perception-cams-label')).toBeNull();
    await pass(1000);
    expect(screen.queryByTestId('perception-cams-label')?.textContent).toBe('CAMS:2');
  });
});
