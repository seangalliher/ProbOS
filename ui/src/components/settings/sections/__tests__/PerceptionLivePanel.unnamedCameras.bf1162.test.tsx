/** BF-1162 (#2034 F437): the camera select offers only cameras with an id. While the last list has cameras and none has an id, and
 * no camera is live, one line says why there is none to choose. The panel, the stores and the camera hook are real. The
 * browser's list is a double: it gives ids once the camera is allowed. `fetch` answers the routes below, and a request for
 * anything else fails the case. No case waits for the first frame. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import PerceptionLivePanel from '../PerceptionLivePanel';
import { _testReset } from '../../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';

const LINE = 'This browser has not named its cameras yet. START above asks to use one and then sends frames.';

const camera = (deviceId: string, label: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label, toJSON: () => ({}) }
);
const BLANK = camera('', '');
const FRONT = camera('front-cam-0001', 'Front Cam');
const SIDE = camera('side-cam-0002', 'Side Cam');

const UNBOUND: string[] = ['', '(unbound)'];
const NAMED: string[][] = [['front-cam-0001', 'Front Cam'], ['side-cam-0002', 'Side Cam']];

let bindings: Record<string, string> = {};
/** What the browser lists before it allows the camera. After that it lists FRONT and SIDE. */
let before: MediaDeviceInfo[] = [];
let allowed = false;
let refused = false;
let listReads = 0;
let binds: Array<{ agent_id: string; device_id: string }> = [];
let unexpected: string[] = [];
/** The answers to the reads of the bindings wait for this. */
let gate: Promise<void> = Promise.resolve();
let release: () => void = () => {};

const json = (body: unknown): Response => new Response(JSON.stringify(body), {
  status: 200, headers: { 'Content-Type': 'application/json' },
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/perception/cameras') {
    await gate;
    return json({ bindings });
  }
  if (key === 'GET /api/perception/sources') return json({ bindings: {} });
  if (key === 'GET /api/crew/roster') return json({ crew: [] });
  if (key === 'POST /api/perception/cameras/binding') {
    const body = JSON.parse(String(init?.body)) as { agent_id: string; device_id: string };
    binds.push(body);
    bindings = { ...bindings, [body.agent_id]: body.device_id };
    return json({ ok: true });
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

/** Two passes: an effect that runs when the first one ends starts a read, and the second one waits for it. */
async function pass(): Promise<void> {
  for (let round = 0; round < 2; round += 1) {
    await act(async () => {
      for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
    });
  }
}

async function press(testId: string): Promise<void> {
  fireEvent.click(screen.getByTestId(testId));
  await pass();
}

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  await press('perception-camera-bindings-toggle');
}

async function choose(id: string, value: string): Promise<void> {
  fireEvent.change(select(id), { target: { value } });
  await pass();
}

const select = (id: string): HTMLSelectElement => screen.getByTestId<HTMLSelectElement>(`perception-camera-binding-select-${id}`);
const options = (id: string): Array<Array<string | null>> => (
  Array.from(select(id).options).map((option) => [option.value, option.textContent])
);
const lines = (): Array<string | null> => screen.queryAllByTestId('perception-cameras-unnamed').map((line) => line.textContent);

beforeEach(() => {
  vi.useFakeTimers();
  bindings = { 'yeo-1': SIDE.deviceId, 'reed-1': '' };
  before = [BLANK];
  allowed = false;
  refused = false;
  listReads = 0;
  binds = [];
  unexpected = [];
  gate = Promise.resolve();
  release = () => {};

  const track = { label: FRONT.label, stop: () => {}, getSettings: () => ({ deviceId: FRONT.deviceId }) };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: {
      enumerateDevices: async () => {
        listReads += 1;
        return allowed ? [FRONT, SIDE] : before;
      },
      getUserMedia: async () => {
        if (refused) throw new DOMException('refused', 'NotAllowedError');
        allowed = true;
        return stream;
      },
    },
  });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', vi.fn(network));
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

describe('BF-1162: the camera select before and after the browser allows the camera', () => {
  it.each([
    { name: 'one entry', list: [BLANK] },
    { name: 'one for each camera', list: [BLANK, BLANK] },
  ])('C-1 [$name] no blank option, and one line says why', async ({ list }) => {
    before = list;
    const errors = vi.spyOn(console, 'error');
    await openTable();

    expect(options('reed-1')).toEqual([UNBOUND]);
    expect(options('yeo-1')).toEqual([UNBOUND, ['side-cam-0002', 'camera side-cam']]);
    expect(select('yeo-1').value).toBe('side-cam-0002');
    expect(lines()).toEqual([LINE]);
    expect(screen.getByTestId('perception-cameras-unnamed').previousElementSibling)
      .toBe(screen.getByTestId('perception-camera-bindings-refresh'));
    expect(listReads, 'without a live camera the list is read once').toBe(1);
    expect(errors.mock.calls.filter(([message]) => String(message).includes('same key'))).toEqual([]);
  });

  it.each([
    { name: 'names are given', list: [FRONT, SIDE], cameras: NAMED },
    { name: 'ids without names', list: [camera('front-cam-0001', '')], cameras: [['front-cam-0001', 'front-ca']] },
    { name: 'one entry without an id', list: [BLANK, FRONT], cameras: [['front-cam-0001', 'Front Cam']] },
    { name: 'no camera', list: [], cameras: [] },
  ])('C-2 [$name] the cameras with an id are offered, and there is no line', async ({ list, cameras }) => {
    before = list;
    await openTable();
    expect(options('reed-1')).toEqual([UNBOUND, ...cameras]);
    expect(lines()).toEqual([]);
  });

  it('C-3 START names the cameras in the open table, and a choice sends its id', async () => {
    await openTable();
    gate = new Promise<void>((resolve) => { release = resolve; });
    await press('perception-camera-toggle');
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect(lines(), 'the button says STOP now, so no line names START').toEqual([]);

    release();
    await pass();
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(options('yeo-1')).toEqual([UNBOUND, ...NAMED]);
    expect(lines()).toEqual([]);
    expect(listReads).toBe(2);

    await choose('reed-1', FRONT.deviceId);
    await choose('yeo-1', '');
    expect(binds).toEqual([
      { agent_id: 'reed-1', device_id: 'front-cam-0001' },
      { agent_id: 'yeo-1', device_id: '' },
    ]);
  });

  it('C-4 START with the names already known reads nothing again', async () => {
    before = [FRONT, SIDE];
    await openTable();
    await press('perception-camera-toggle');
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(listReads).toBe(1);
  });

  it('C-5 a refused camera leaves the line, and REFRESH DEVICES takes the names once they are there', async () => {
    refused = true;
    await openTable();
    await press('perception-camera-toggle');
    expect(screen.getByTestId('perception-camera-error')).toHaveTextContent('getUserMedia failed');
    expect(options('reed-1')).toEqual([UNBOUND]);
    expect(lines()).toEqual([LINE]);
    expect(listReads).toBe(1);

    allowed = true;
    await press('perception-camera-bindings-refresh');
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(lines()).toEqual([]);
  });

  it('C-6 a list from before the permission that arrives after the start is read again', async () => {
    gate = new Promise<void>((resolve) => { release = resolve; });
    await openTable();
    await press('perception-camera-toggle');
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect([listReads, lines()], 'premise: the first list has not arrived').toEqual([1, []]);

    release();
    await pass();
    expect(listReads).toBe(2);
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(lines()).toEqual([]);
  });
});
