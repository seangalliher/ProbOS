/** BF-1029 (#1964) — a speech model chosen without the vessel's answer is remembered, named and checked
 * until the vessel answers.
 *
 * Seam tests for ``../audio/transformersStt`` and its status store against the FakeWorker pattern of
 * ``transformersStt.bf1011.test.tsx`` (the harness below is copied from it). Every assertion reads an observed
 * ``postMessage`` payload, the status store, the browser's ``localStorage`` or a counted health read, never
 * the source. The ``voiceActivity`` module is mocked so PcmTapHandler callbacks can be driven deterministically.
 * Time is the fake clock: a case that advances it first proves that the clock moved by the amount asked.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { PcmTapHandler } from '../audio/voiceActivity';
import type { TransformersTranscribeRequest } from '../audio/transformersStt';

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

vi.mock('../audio/voiceActivity', () => ({
  subscribePcm: hoisted.subscribePcmMock,
}));

import {
  STT_MODEL_MEMORY_KEY,
  armTransformersStt,
  terminateTransformersStt,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
} from '../audio/transformersStt';
import {
  getTransformersSttStatus,
  onTransformersSttStatus,
  setTransformersSttStatus,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';

const TINY = 'Xenova/whisper-tiny.en';
const SMALL = 'Xenova/whisper-small.en';
const MEDIUM = 'Xenova/whisper-medium.en';

/** Request-derived fake worker (copied from transformersStt.bf1011.test.tsx). */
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

  reply(request: TransformersTranscribeRequest, sequence: number, event: Record<string, unknown>): void {
    this.emit({ captureId: request.captureId, jobId: request.jobId, sequence, ...event });
  }
}

function answer(model: unknown, engine: unknown = 'transformers'): () => Promise<unknown> {
  return () => Promise.resolve({ engine, model });
}

const loading = (model: string, fraction: number | null = null): TransformersSttStatus =>
  ({ state: 'loading', model, fraction });

function lastTap(): PcmTapHandler {
  return hoisted.taps[hoisted.taps.length - 1];
}

function speak(tap: PcmTapHandler, samples = [1, 2]): void {
  tap.onSpeechStart?.(0);
  tap.onFrame(new Float32Array(samples), 16000);
  tap.onSpeechEnd?.(1);
}

function types(worker: FakeWorker): string[] {
  return worker.posted.map(message => message.type);
}

function requests(worker: FakeWorker): TransformersTranscribeRequest[] {
  return worker.posted.filter(message => message.type === 'transcribe');
}

function finishJob(worker: FakeWorker, request: TransformersTranscribeRequest, text: string): void {
  worker.reply(request, 1, { type: 'transcript', text, isPartial: false });
  worker.reply(request, 2, { type: 'complete', outcome: 'success' });
}

function progress(worker: FakeWorker, event: Record<string, unknown>): void {
  worker.emit({ type: 'progress', event });
}

let reads = 0;

/** Wraps a health source so a case counts the reads that reached it. */
function counted(source: () => Promise<unknown>): () => Promise<unknown> {
  return () => {
    reads += 1;
    return source();
  };
}

const rejecting = (): Promise<unknown> => Promise.reject(new Error('down'));

/** Advances the fake clock and proves it moved by ``ms``: a clock that never fires would pass a case vacuously. */
async function advance(ms: number): Promise<void> {
  const before = Date.now();
  await vi.advanceTimersByTimeAsync(ms);
  expect(Date.now() - before).toBe(ms);
}

/** The timers still pending after jsdom's Storage ran its own: it schedules a 0 ms timer for the storage event of every write. */
async function pendingTimers(): Promise<number> {
  await vi.advanceTimersByTimeAsync(0);
  return vi.getTimerCount();
}

/** Arms with a vessel that cannot be reached; returns the first worker once the one refused read is applied. */
async function armUnreachable(): Promise<FakeWorker> {
  _setTransformersHealthSource(counted(rejecting));
  armTransformersStt();
  expect(FakeWorker.instances).toHaveLength(1);
  const worker = FakeWorker.instances[0];
  expect(worker.posted).toEqual([]);
  expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
  await _primeTransformersModel();
  expect(reads).toBe(1);
  return worker;
}

beforeEach(() => {
  FakeWorker.instances = [];
  hoisted.taps.length = 0;
  hoisted.subscribePcmMock.mockClear();
  _resetTransformersStt();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
  localStorage.removeItem(STT_MODEL_MEMORY_KEY);
  reads = 0;
  vi.useFakeTimers();
});

afterEach(() => {
  _resetTransformersStt();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('BF-1029 the model chosen without the vessel', () => {
  // U1 (§4): the vessel cannot be reached and nothing is remembered: tiny loads, marked default.
  it('unreachable_with_nothing_remembered_loads_the_default_marked_default', async () => {
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBeNull();
    const worker = await armUnreachable();
    expect(worker.posted).toEqual([{ type: 'init', model: TINY }]);
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(TINY), fallback: 'default' });
  });

  // U2 (§4): the vessel cannot be reached and small.en is remembered: small.en loads, marked remembered.
  it('unreachable_with_a_remembered_model_loads_it_marked_remembered', async () => {
    localStorage.setItem(STT_MODEL_MEMORY_KEY, SMALL);
    const worker = await armUnreachable();
    expect(worker.posted).toEqual([{ type: 'init', model: SMALL }]);
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(SMALL), fallback: 'remembered' });
  });

  // U3 (§4): a remembered value that is not a model id is ignored: tiny loads, marked default.
  it('an_invalid_remembered_value_is_ignored', async () => {
    localStorage.setItem(STT_MODEL_MEMORY_KEY, '../etc');
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBe('../etc');
    const worker = await armUnreachable();
    expect(worker.posted).toEqual([{ type: 'init', model: TINY }]);
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(TINY), fallback: 'default' });
  });

  // U4 (§4): a model the vessel names is remembered in this browser.
  it('a_vessel_answer_is_remembered_in_this_browser', async () => {
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBeNull();
    _setTransformersHealthSource(counted(answer(MEDIUM)));
    armTransformersStt();
    await _primeTransformersModel();
    expect(reads).toBe(1);
    expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: MEDIUM }]);
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBe(MEDIUM);
  });

  // U5 (§4): the fallback reads again after waits of 2, 4, 8, 16 and 32 s, then every 60 s.
  it('the_fallback_retries_on_the_backoff_schedule', async () => {
    await armUnreachable();
    // [milliseconds to advance, reads expected after it]: 2, 4, 8, 16 and 32 s, then every 60 s.
    const schedule: Array<[number, number]> = [
      [1999, 1], [1, 2], [3999, 2], [1, 3], [8000, 4], [16000, 5], [32000, 6], [59999, 6], [1, 7], [60000, 8],
    ];
    for (const [ms, expected] of schedule) {
      await advance(ms);
      expect(reads, `reads after advancing ${ms} ms`).toBe(expected);
    }
  });

  // U6 (§4): an idle fallback worker is replaced when the vessel names another model, and the retries stop.
  it('an_idle_fallback_switches_when_the_vessel_names_another_and_retries_stop', async () => {
    const first = await armUnreachable();
    _setTransformersHealthSource(counted(answer(MEDIUM)));
    await advance(2000);
    expect(reads).toBe(2);
    expect(FakeWorker.instances).toHaveLength(2);
    expect(types(first)).toEqual(['init', 'shutdown']);
    expect(FakeWorker.instances[1].posted).toEqual([{ type: 'init', model: MEDIUM }]);
    expect(getTransformersSttStatus()).toStrictEqual(loading(MEDIUM));
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBe(MEDIUM);
    await advance(120000);
    expect(first.terminated).toBe(true);
    expect(reads).toBe(2);
  });

  // U7 (§4): the vessel confirming the remembered model clears the fallback mark without a reload.
  it('a_vessel_confirming_the_remembered_model_clears_the_mark_without_reload', async () => {
    localStorage.setItem(STT_MODEL_MEMORY_KEY, SMALL);
    const worker = await armUnreachable();
    progress(worker, { status: 'ready', name: SMALL });
    expect(getTransformersSttStatus()).toStrictEqual({ state: 'ready', model: SMALL, fallback: 'remembered' });
    expect(await pendingTimers()).toBe(1);
    _setTransformersHealthSource(counted(answer(SMALL)));
    armTransformersStt(Symbol('second'));
    await _primeTransformersModel();
    expect(reads).toBe(2);
    expect(getTransformersSttStatus()).toStrictEqual({ state: 'ready', model: SMALL });
    expect(FakeWorker.instances).toHaveLength(1);
    expect(worker.posted).toEqual([{ type: 'init', model: SMALL }]);
    expect(await pendingTimers()).toBe(0);
    await advance(10000);
    expect(reads).toBe(2);
  });

  // U8 (§4): a busy fallback worker is replaced on a later retry, once its job has finished.
  it('a_busy_fallback_switches_on_a_later_retry', async () => {
    const first = await armUnreachable();
    speak(lastTap());
    const [job] = requests(first);
    expect(types(first)).toEqual(['init', 'transcribe']);
    _setTransformersHealthSource(counted(answer(MEDIUM)));
    await advance(2000);
    expect(reads).toBe(2);
    expect(FakeWorker.instances).toHaveLength(1);
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(TINY), fallback: 'default' });
    finishJob(first, job, 'done');
    await advance(4000);
    expect(reads).toBe(3);
    expect(FakeWorker.instances).toHaveLength(2);
    expect(FakeWorker.instances[1].posted).toEqual([{ type: 'init', model: MEDIUM }]);
  });

  // U9 (§4): a model id the vessel names that is not valid fails as invalid-model, and the retries stop.
  it('an_invalid_configured_id_after_a_fallback_fails_as_invalid_model', async () => {
    const worker = await armUnreachable();
    _setTransformersHealthSource(counted(answer('../etc')));
    await advance(2000);
    expect(reads).toBe(2);
    expect(getTransformersSttStatus()).toStrictEqual({ state: 'error', model: TINY, failure: 'invalid-model' });
    expect(worker.terminated).toBe(true);
    await advance(60000);
    expect(reads).toBe(2);
  });

  // U10 (§4): a model the vessel named stays on today's rule: nothing is retried.
  it('a_resident_vessel_named_model_schedules_nothing_on_unreachable', async () => {
    _setTransformersHealthSource(counted(answer(MEDIUM)));
    armTransformersStt();
    await _primeTransformersModel();
    expect(reads).toBe(1);
    expect(getTransformersSttStatus()).toStrictEqual(loading(MEDIUM));
    _setTransformersHealthSource(counted(rejecting));
    armTransformersStt(Symbol('second'));
    await _primeTransformersModel();
    expect(reads).toBe(2);
    expect(await pendingTimers()).toBe(0);
    expect(getTransformersSttStatus()).toStrictEqual(loading(MEDIUM));
  });

  // U11 (§4): terminate cancels the retry, and a new fallback starts again at two seconds.
  it('terminate_cancels_the_retry_and_a_new_fallback_starts_at_two_seconds', async () => {
    await armUnreachable();
    expect(await pendingTimers()).toBe(1);
    terminateTransformersStt();
    await advance(10000);
    expect(reads).toBe(1);
    armTransformersStt();
    await _primeTransformersModel();
    expect(reads).toBe(2);
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(TINY), fallback: 'default' });
    await advance(1999);
    expect(reads).toBe(2);
    await advance(1);
    expect(reads).toBe(3);
    localStorage.setItem(STT_MODEL_MEMORY_KEY, SMALL);
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBe(SMALL);
    _resetTransformersStt();
    expect(localStorage.getItem(STT_MODEL_MEMORY_KEY)).toBeNull();
  });

  // U12 (§4): progress and ready keep the fallback mark.
  it('progress_and_ready_keep_the_fallback_mark', async () => {
    const worker = await armUnreachable();
    progress(worker, { status: 'progress', name: TINY, file: 'a.onnx', loaded: 50, total: 100 });
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(TINY, 0.5), bytes: 100, fallback: 'default' });
    progress(worker, { status: 'ready', name: TINY });
    expect(getTransformersSttStatus()).toStrictEqual({ state: 'ready', model: TINY, fallback: 'default' });
  });

  // U13 (§4): bytes is the sized total, and is present only with a fraction.
  it('bytes_is_the_sized_total_and_present_only_with_a_fraction', async () => {
    _setTransformersHealthSource(counted(answer(MEDIUM)));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    const before = getTransformersSttStatus();
    expect(before).toStrictEqual(loading(MEDIUM));
    expect('bytes' in before).toBe(false);
    progress(worker, { status: 'progress', name: MEDIUM, file: 'a.onnx', loaded: 50, total: 100 });
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(MEDIUM, 0.5), bytes: 100 });
    // A second sized file joins: the fraction stays at 0.5 (it never lowers) but the size is now 1100.
    progress(worker, { status: 'progress', name: MEDIUM, file: 'b.onnx', loaded: 1, total: 1000 });
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(MEDIUM, 0.5), bytes: 1100 });
  });

  // U14 (§4): a fallback worker that fails to load stops the retries.
  it('a_failed_fallback_worker_stops_retrying', async () => {
    const worker = await armUnreachable();
    expect(await pendingTimers()).toBe(1);
    progress(worker, { status: 'error', name: TINY, file: 'Local model initialization failed; jobs return explicit failure.' });
    expect(getTransformersSttStatus()).toStrictEqual({ state: 'error', model: TINY, failure: 'load-failed' });
    await advance(10000);
    expect(reads).toBe(1);
  });

  // U15 (§4): a replacement worker that fails to start keeps the fallback and retries.
  it('a_failed_replacement_keeps_the_fallback_and_retries', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    let blocked = false;
    _setTransformersWorkerOverride(() => {
      if (blocked) throw new Error('worker blocked');
      return new FakeWorker() as unknown as Worker;
    });
    const first = await armUnreachable();
    blocked = true;
    _setTransformersHealthSource(counted(answer(MEDIUM)));
    await advance(2000);
    expect(reads).toBe(2);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(FakeWorker.instances).toHaveLength(1);
    expect(types(first)).toEqual(['init']);
    expect(getTransformersSttStatus()).toStrictEqual({ ...loading(TINY), fallback: 'default' });
    await advance(4000);
    expect(reads).toBe(3);
    blocked = false;
    await advance(8000);
    expect(reads).toBe(4);
    expect(FakeWorker.instances).toHaveLength(2);
    expect(FakeWorker.instances[1].posted).toEqual([{ type: 'init', model: MEDIUM }]);
    expect(getTransformersSttStatus()).toStrictEqual(loading(MEDIUM));
  });
});

describe('BF-1029 status store', () => {
  // S1 (§4): a change in bytes or in the fallback mark alone notifies the store's listeners.
  it('a_change_in_bytes_or_fallback_alone_notifies', () => {
    let notified = 0;
    const stop = onTransformersSttStatus(() => {
      notified += 1;
    });
    try {
      setTransformersSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.5, bytes: 100 });
      expect(notified).toBe(1);
      setTransformersSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.5, bytes: 100 });
      expect(notified).toBe(1);
      setTransformersSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.5, bytes: 200 });
      expect(notified).toBe(2);
      setTransformersSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.5, bytes: 200, fallback: 'default' });
      expect(notified).toBe(3);
      setTransformersSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.5, bytes: 200, fallback: 'remembered' });
      expect(notified).toBe(4);
      setTransformersSttStatus({ state: 'ready', model: MEDIUM, fallback: 'remembered' });
      expect(notified).toBe(5);
      setTransformersSttStatus({ state: 'ready', model: MEDIUM });
      expect(notified).toBe(6);
    } finally {
      stop();
    }
  });
});
