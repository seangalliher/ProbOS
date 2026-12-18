/** BF-1029 slice 2 (#1964): a preload loads the speech model with no capture, and the first arm after it only
 * listens (File 1 of the build prompt, section 4).
 *
 * The real ``../transformersStt``, its status store and ``../speechModelPreload``, with the FakeWorker and the
 * counted health source of ``src/__tests__/transformersStt.bf1029.test.tsx`` (copied below). ``../voiceActivity``
 * is mocked so the PCM taps are counted. The preload is requested the way the view requests it, through
 * ``requestSpeechModelPreload``. Every assertion reads a ``postMessage`` payload, the status store, a counted
 * health read or a counted tap, never the source. The first line of each case's comment names the case; the
 * second, its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const hoisted = vi.hoisted(() => {
  const taps: any[] = [];
  const subscribePcmMock = vi.fn((handler: any) => {
    taps.push(handler);
    return () => {
      const index = taps.indexOf(handler);
      if (index >= 0) taps.splice(index, 1);
    };
  });
  return { taps, subscribePcmMock };
});

vi.mock('../voiceActivity', () => ({
  subscribePcm: hoisted.subscribePcmMock,
}));

import {
  armTransformersStt,
  disarmTransformersStt,
  _isArmed,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
} from '../transformersStt';
import { requestSpeechModelPreload } from '../speechModelPreload';
import { getTransformersSttStatus } from '../transformersSttStatus';

const SMALL = 'Xenova/whisper-small.en';
const MEDIUM = 'Xenova/whisper-medium.en';

/** Request-derived fake worker (copied from transformersStt.bf1029.test.tsx). */
class FakeWorker {
  static instances: FakeWorker[] = [];
  posted: any[] = [];
  terminated = false;
  listeners = new Map<string, Set<(event: MessageEvent) => void>>();

  constructor() {
    FakeWorker.instances.push(this);
  }

  postMessage(message: any, _transfer?: any[]): void {
    this.posted.push(message);
  }

  addEventListener(type: string, listener: (e: MessageEvent) => void): void {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(listener);
  }

  removeEventListener(type: string, listener: (e: MessageEvent) => void): void {
    this.listeners.get(type)?.delete(listener);
  }

  terminate(): void {
    this.terminated = true;
  }

  /** Simulate a worker → main thread message. */
  emit(data: any, type = 'message'): void {
    const event = { data } as MessageEvent;
    for (const listener of [...this.listeners.get(type) ?? []]) listener(event);
  }
}

let reads = 0;
// The model the vessel names; read at each call, so a case can change it.
let configured = SMALL;

function vessel(): Promise<unknown> {
  reads += 1;
  return Promise.resolve({ engine: 'transformers', model: configured });
}

function inits(worker: FakeWorker): unknown[] {
  return worker.posted.filter(message => message.type === 'init');
}

/** Preloads with nothing resident; returns the one worker once its model has reported ready. */
async function preloadReady(): Promise<FakeWorker> {
  requestSpeechModelPreload();
  await _primeTransformersModel();
  expect(FakeWorker.instances).toHaveLength(1);
  const worker = FakeWorker.instances[0];
  expect(worker.posted).toEqual([{ type: 'init', model: configured }]);
  worker.emit({ type: 'progress', event: { status: 'ready', name: configured } });
  expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: configured });
  return worker;
}

beforeEach(() => {
  FakeWorker.instances = [];
  hoisted.taps.length = 0;
  hoisted.subscribePcmMock.mockClear();
  _resetTransformersStt();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
  _setTransformersHealthSource(vessel);
  reads = 0;
  configured = SMALL;
});

afterEach(() => {
  _resetTransformersStt();
  vi.restoreAllMocks();
});

describe('BF-1029 S2 the preload and the arm after it', () => {
  // S1 (§4): a preload with nothing resident starts one worker for the configured model and subscribes no tap.
  // Premise: nothing is resident, the status is idle and the vessel has not been read.
  it('a_preload_with_nothing_resident_loads_the_configured_model_and_listens_to_nothing', async () => {
    expect(FakeWorker.instances).toHaveLength(0);
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
    expect(reads).toBe(0);

    requestSpeechModelPreload();

    expect(FakeWorker.instances).toHaveLength(1);
    expect(reads, 'the preload read the vessel').toBe(1);
    expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
    await _primeTransformersModel();
    expect(reads, 'priming joined the read in flight').toBe(1);
    expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: SMALL }]);
    expect(getTransformersSttStatus()).toEqual({ state: 'loading', model: SMALL, fraction: null });
    expect(hoisted.subscribePcmMock).not.toHaveBeenCalled();
    expect(_isArmed()).toBe(false);
  });

  // S2 (§4): the first arm after a preloaded model starts no worker and posts no init; it subscribes its tap.
  // Premise: the preloaded model reported ready on the one worker, and no tap is subscribed.
  it('the_first_arm_after_a_preload_only_listens', async () => {
    const worker = await preloadReady();
    expect(hoisted.subscribePcmMock).not.toHaveBeenCalled();

    const disarm = armTransformersStt();
    await _primeTransformersModel();

    expect(FakeWorker.instances).toHaveLength(1);
    expect(inits(worker)).toHaveLength(1);
    expect(hoisted.subscribePcmMock).toHaveBeenCalledTimes(1);
    expect(_isArmed()).toBe(true);
    expect(reads, 'the arm re-read the vessel, which named the resident model').toBe(2);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
    disarm();
  });

  // S3 (§4): disarming and arming again after a preload reloads nothing, and the worker stays resident.
  // Premise: the first arm after the preload subscribed one tap.
  it('disarm_and_rearm_after_a_preload_reload_nothing', async () => {
    const worker = await preloadReady();
    armTransformersStt();
    expect(hoisted.subscribePcmMock).toHaveBeenCalledTimes(1);

    disarmTransformersStt();
    expect(_isArmed()).toBe(false);
    armTransformersStt();
    await _primeTransformersModel();

    expect(hoisted.subscribePcmMock).toHaveBeenCalledTimes(2);
    expect(FakeWorker.instances).toHaveLength(1);
    expect(inits(worker)).toHaveLength(1);
    expect(worker.posted.some(message => message.type === 'shutdown')).toBe(false);
    expect(worker.terminated).toBe(false);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
    disarmTransformersStt();
  });

  // S4 (§4): a second preload with the model resident (the next call) reads the vessel once and loads nothing.
  // Premise: the first preload's model reported ready after one read.
  it('a_second_preload_with_the_model_resident_reads_the_vessel_once_and_loads_nothing', async () => {
    const worker = await preloadReady();
    expect(reads).toBe(1);

    requestSpeechModelPreload();
    expect(reads, 'the second preload read the vessel').toBe(2);
    await _primeTransformersModel();

    expect(reads).toBe(2);
    expect(FakeWorker.instances).toHaveLength(1);
    expect(inits(worker)).toHaveLength(1);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
  });

  // S5 (§4): a preload after a failed load starts nothing and reads nothing: an explicit arm retries.
  // Premise: the arm's load failed, so the status is the error and its worker was terminated.
  it('a_preload_after_a_failed_load_does_nothing', async () => {
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    worker.emit({ type: 'progress', event: { status: 'error', name: SMALL } });
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: SMALL, failure: 'load-failed' });
    expect(worker.terminated).toBe(true);
    const readsBefore = reads;

    requestSpeechModelPreload();

    expect(FakeWorker.instances).toHaveLength(1);
    expect(reads).toBe(readsBefore);
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: SMALL, failure: 'load-failed' });
  });

  // S6 (§4): a preload after the vessel names another model replaces the idle worker then, not at the next arm.
  // Premise: the first model reported ready and nothing is armed.
  it('a_preload_after_the_configured_model_changed_loads_the_new_model', async () => {
    const first = await preloadReady();
    expect(_isArmed()).toBe(false);
    configured = MEDIUM;

    requestSpeechModelPreload();
    await _primeTransformersModel();

    expect(FakeWorker.instances).toHaveLength(2);
    expect(first.posted).toContainEqual({ type: 'shutdown' });
    expect(FakeWorker.instances[1].posted).toEqual([{ type: 'init', model: MEDIUM }]);
    expect(getTransformersSttStatus()).toEqual({ state: 'loading', model: MEDIUM, fraction: null });
    expect(hoisted.subscribePcmMock).not.toHaveBeenCalled();
  });
});
