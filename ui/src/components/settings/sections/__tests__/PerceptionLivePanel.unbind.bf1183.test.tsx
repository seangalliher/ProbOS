/** BF-1183 (#2034 F458): a member whose camera is taken off keeps his row in SOURCE BINDINGS and can be given another camera. The
 * panel, the indicator, the stores and the camera hook are real. `fetch` answers the routes below, and a request for anything else
 * fails the case. BF-1192 (the last describe): a change of camera that the vessel did not confirm. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import CameraLiveIndicator from '../../../perception/CameraLiveIndicator';
import PerceptionLivePanel from '../PerceptionLivePanel';
import { _testReset, startCameraStream } from '../../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';

const CLEAR = 'perception-camera-binding-clear-yeo-1';

const camera = (deviceId: string, label: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label, toJSON: () => ({}) }
);
const FRONT = camera('front-cam-0001', 'Front Cam');
const SIDE = camera('side-cam-0002', 'Side Cam');

/** What the vessel has stored. A confirmed POST changes it. */
let bindings: Record<string, string> = {};
/** When set, it answers the binding POST in the place of the vessel's confirmation. */
let refusal: (() => Promise<Response>) | null = null;
let reads = 0;
let binds: Array<{ agent_id: string; device_id: string }> = [];
let frames: FormData[] = [];
let unexpected: string[] = [];
/** The answers to the reads of the bindings wait for this. */
let gate: Promise<void> = Promise.resolve();
let release: () => void = () => {};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/perception/cameras') {
    reads += 1;
    const answer = json({ bindings }); // what was stored when the request came
    await gate;
    return answer;
  }
  if (key === 'GET /api/perception/sources') return json({ bindings: {} });
  if (key === 'GET /api/crew/roster') return json({ crew: [] });
  if (key === 'POST /api/perception/cameras/binding') {
    const body = JSON.parse(String(init?.body)) as { agent_id: string; device_id: string };
    binds.push(body);
    if (refusal !== null) return refusal();
    bindings = { ...bindings, [body.agent_id]: body.device_id };
    return json({ ok: true });
  }
  if (key === 'POST /api/perception/camera/frame') {
    frames.push(init?.body as FormData);
    return json({ ok: true });
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function press(testId: string): Promise<void> {
  fireEvent.click(screen.getByTestId(testId));
  await pass();
}

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  await press('perception-camera-bindings-toggle');
}

const select = (): HTMLSelectElement => screen.getByTestId<HTMLSelectElement>('perception-camera-binding-select-yeo-1');
const chosen = (): string | null | undefined => select().selectedOptions[0]?.textContent;

async function choose(deviceId: string): Promise<void> {
  fireEvent.change(select(), { target: { value: deviceId } });
  await pass();
}

const sent = (): Array<FormDataEntryValue | null> => frames.map((form) => form.get('agent_ids'));
const cams = (): string | null => screen.queryByTestId('perception-cams-label')?.textContent ?? null;

/** A camera that the browser opens at once, with a video and a canvas that deliver a frame. */
function installCamera(): void {
  const track = { label: FRONT.label, stop: () => {}, getSettings: () => ({ deviceId: FRONT.deviceId }) };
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
}

beforeEach(() => {
  bindings = { 'yeo-1': SIDE.deviceId };
  refusal = null;
  reads = 0;
  binds = [];
  frames = [];
  unexpected = [];
  gate = Promise.resolve();
  release = () => {};
  vi.useFakeTimers();
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { enumerateDevices: async () => [FRONT, SIDE] } });
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', network);
});

afterEach(async () => {
  cleanup();
  release(); // also after a failed assertion: no read stays open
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
});

describe('BF-1183: a member whose camera is taken off', () => {
  it.each([
    { by: 'the select', takeOff: () => choose('') },
    { by: 'the clear button', takeOff: () => press(CLEAR) },
  ])('U-1 [$by] the only member keeps his row, and can be given another camera without a read', async ({ takeOff }) => {
    await openTable();
    expect(chosen(), 'premise: a camera is bound').toBe('Side Cam');
    const before = select();

    await takeOff();
    expect(binds).toEqual([{ agent_id: 'yeo-1', device_id: '' }]);
    expect(screen.queryByTestId('perception-camera-bindings-empty')).toBeNull();
    expect(chosen()).toBe('(unbound)');
    expect(screen.queryByTestId(CLEAR)).toBeNull();

    await choose(FRONT.deviceId);
    expect(binds.slice(1)).toEqual([{ agent_id: 'yeo-1', device_id: 'front-cam-0001' }]);
    expect(chosen()).toBe('Front Cam');
    expect(screen.queryByTestId(CLEAR)).not.toBeNull();
    expect(select() === before, 'it is the same element').toBe(true);
    expect(reads).toBe(1);
  });

  it.each<{ name: string; reply: () => Promise<Response> }>([
    { name: 'refused', reply: async () => json({ error: 'persist_failed' }, 500) },
    { name: 'no answer', reply: () => Promise.reject(new TypeError('network')) },
  ])('U-2 [$name] a camera that was not taken off stays', async ({ reply }) => {
    refusal = reply;
    await openTable();
    await choose('');
    expect(binds, 'premise: it was asked').toEqual([{ agent_id: 'yeo-1', device_id: '' }]);
    expect(chosen()).toBe('Side Cam');
    expect(screen.queryByTestId(CLEAR)).not.toBeNull();
  });

  it('U-3 a read from before does not bring the camera back', async () => {
    await openTable();
    gate = new Promise<void>((resolve) => { release = resolve; });
    await press('perception-camera-bindings-refresh');
    expect([reads, chosen()], 'premise: the second read is on its way').toEqual([2, 'Side Cam']);

    await choose('');
    expect(chosen()).toBe('(unbound)');

    release();
    await pass();
    expect(chosen()).toBe('(unbound)');
    expect(reads, 'the overtaken read asks again').toBe(3);
  });

  it('U-4 the frames and the indicator leave him out', async () => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': FRONT.deviceId };
    installCamera();
    render(<CameraLiveIndicator />);
    await openTable();
    await act(async () => { await startCameraStream(); });
    await pass(1000);
    expect([sent(), cams()], 'premise: both are bound').toEqual([['yeo-1,ezri-1'], 'CAMS:2']);

    await choose('');
    expect(useCameraMultiplexerStore.getState().bindings, 'premise: he is kept with an empty id')
      .toEqual({ 'yeo-1': '', 'ezri-1': 'front-cam-0001' });
    expect(cams()).toBeNull();
    await pass(1000);
    expect(sent()).toEqual(['yeo-1,ezri-1', 'ezri-1']);
  });
});

describe('BF-1192: a change of camera that the vessel did not confirm', () => {
  const answered = (status: number): string => (
    `The vessel did not confirm the camera change (${status}). Check it with REFRESH DEVICES.`
  );
  const SILENT = 'The camera change got no answer from the vessel. Check it with REFRESH DEVICES.';
  const refused = async (): Promise<Response> => json({ error: 'persist_failed' }, 500);
  const lost = (): Promise<Response> => Promise.reject(new TypeError('network'));
  const notes = (id = 'yeo-1'): Array<string | null> => (
    within(screen.getByTestId(`perception-camera-binding-row-${id}`)).queryAllByRole('alert').map((line) => line.textContent)
  );
  /** From here on, an answer that waits for `gate` waits until `release`. */
  const hold = (): void => { gate = new Promise<void>((resolve) => { release = resolve; }); };

  it.each<{ name: string; reply: () => Promise<Response>; text: string }>([
    { name: 'refused', reply: refused, text: answered(500) },
    { name: 'not ok', reply: async () => json({ ok: false }), text: answered(200) },
    { name: 'not JSON', reply: async () => new Response('<html>'), text: answered(200) },
    { name: 'no answer', reply: lost, text: SILENT },
  ])('N-1 [$name] the row says so, and the camera from before stays', async ({ reply, text }) => {
    refusal = reply;
    await openTable();
    expect(notes(), 'premise: no note yet').toEqual([]);
    await choose(FRONT.deviceId);
    expect(binds, 'premise: it was asked').toEqual([{ agent_id: 'yeo-1', device_id: 'front-cam-0001' }]);
    expect(notes()).toEqual([text]);
    expect(chosen()).toBe('Side Cam');
  });

  it('N-2 the next change takes the note away at once, and a confirmed one leaves none', async () => {
    refusal = refused;
    await openTable();
    await choose(FRONT.deviceId);
    expect(notes(), 'premise: the first change left a note').toEqual([answered(500)]);

    hold();
    refusal = async () => { await gate; return json({ ok: true }); };
    await choose(FRONT.deviceId);
    expect([binds.length, chosen()], 'premise: the second change is under way').toEqual([2, 'Side Cam']);
    expect(notes()).toEqual([]);

    release();
    await pass();
    expect([chosen(), notes()]).toEqual(['Front Cam', []]);
  });

  it('N-3 an earlier change that fails late says nothing over a confirmed one', async () => {
    await openTable();
    hold();
    let late = false;
    refusal = async () => { await gate; late = true; return refused(); };
    await choose('');
    refusal = null;
    await choose(FRONT.deviceId);
    expect([binds.length, chosen(), late], 'premise: only the second change was answered').toEqual([2, 'Front Cam', false]);

    release();
    await pass();
    expect([late, chosen(), notes()]).toEqual([true, 'Front Cam', []]);

    refusal = refused;
    await choose(SIDE.deviceId);
    expect(notes(), 'the newest change still speaks').toEqual([answered(500)]);
  });

  it('N-4 each member has his own note', async () => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': FRONT.deviceId };
    const chooseForEzri = async (deviceId: string): Promise<void> => {
      fireEvent.change(screen.getByTestId('perception-camera-binding-select-ezri-1'), { target: { value: deviceId } });
      await pass();
    };
    await openTable();
    refusal = refused;
    await choose('');
    expect([notes(), notes('ezri-1')]).toEqual([[answered(500)], []]);

    refusal = null;
    await chooseForEzri(SIDE.deviceId);
    expect([notes(), notes('ezri-1')]).toEqual([[answered(500)], []]);

    refusal = lost;
    await chooseForEzri('');
    expect([notes(), notes('ezri-1')]).toEqual([[answered(500)], [SILENT]]);
  });

  it('N-5 the clear button says so too, and a read leaves the note', async () => {
    refusal = refused;
    await openTable();
    await press(CLEAR);
    expect(notes()).toEqual([answered(500)]);
    expect(chosen()).toBe('Side Cam');
    expect(screen.queryByTestId(CLEAR)).not.toBeNull();

    bindings = { 'yeo-1': '' }; // after this 500 the running vessel holds the change (routers/perception.py:713-723)
    await press('perception-camera-bindings-refresh');
    expect([reads, chosen()], 'premise: the bindings were read again').toEqual([2, '(unbound)']);
    expect(notes()).toEqual([answered(500)]);
  });

  it('N-6 an earlier change that is confirmed late leaves the note of the newer one', async () => {
    await openTable();
    hold();
    refusal = async () => { await gate; return json({ ok: true }); };
    await choose('');
    refusal = refused;
    await choose(FRONT.deviceId);
    expect([chosen(), notes()]).toEqual(['Side Cam', [answered(500)]]);

    release();
    await pass();
    expect([chosen(), notes()]).toEqual(['(unbound)', [answered(500)]]);
  });
});
