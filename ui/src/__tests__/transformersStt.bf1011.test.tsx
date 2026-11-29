/** BF-1011 (#1898) — the HXI applies the configured Whisper model and reports
 * the model it actually loaded.
 *
 * Seam tests for ``../audio/transformersStt`` against the FakeWorker pattern of
 * ``transformersStt.bf301.test.tsx``. Every assertion reads an observed
 * ``postMessage`` payload, a progress event or the status store, never the
 * source. The ``voiceActivity`` module is mocked so PcmTapHandler callbacks can
 * be driven deterministically.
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
  armTransformersStt,
  disarmTransformersStt,
  onTransformersProgress,
  onTransformersTranscribing,
  onTransformersTranscript,
  terminateTransformersStt,
  _isArmed,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
  type TransformersProgressEvent,
} from '../audio/transformersStt';
import {
  _resetTransformersSttStatus,
  getTransformersSttStatus,
  onTransformersSttStatus,
  setTransformersSttStatus,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';

const TINY = 'Xenova/whisper-tiny.en';
const BASE = 'Xenova/whisper-base.en';
const MEDIUM = 'Xenova/whisper-medium.en';
const KB = 1024;
const MB = 1024 * 1024;

/** Request-derived fake worker (copied from transformersStt.bf301.test.tsx). */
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

/** One whisper load as transformers.js 3.8.1 sends it: byte-bearing per-file progress in 0..100. */
function whisperLoad(model: string): Array<Record<string, unknown>> {
  const events: Array<Record<string, unknown>> = [];
  const step = (file: string, total: number, index: number, steps: number): void => {
    const loaded = Math.round((total * index) / steps);
    events.push({ status: 'progress', name: model, file, progress: (loaded / total) * 100, loaded, total });
  };
  const small = (file: string, total: number, steps: number): void => {
    events.push({ status: 'initiate', name: model, file }, { status: 'download', name: model, file });
    for (let index = 1; index <= steps; index++) step(file, total, index, steps);
    events.push({ status: 'done', name: model, file });
  };
  small('config.json', 2 * KB, 2);
  small('tokenizer.json', 2 * MB, 4);
  small('preprocessor_config.json', 1 * KB, 1);
  const encoder = 'onnx/encoder_model_quantized.onnx';
  const decoder = 'onnx/decoder_model_merged_quantized.onnx';
  events.push({ status: 'initiate', name: model, file: encoder }, { status: 'initiate', name: model, file: decoder });
  for (let index = 1; index <= 5; index++) {
    step(encoder, 30 * MB, index, 5);
    step(decoder, 50 * MB, index, 5);
  }
  events.push({ status: 'done', name: model, file: encoder }, { status: 'done', name: model, file: decoder });
  events.push({ status: 'ready', task: 'automatic-speech-recognition', model });
  events.push({ status: 'ready', name: model });
  return events;
}

let seenSignal: AbortSignal | undefined;

beforeEach(() => {
  FakeWorker.instances = [];
  hoisted.taps.length = 0;
  hoisted.subscribePcmMock.mockClear();
  seenSignal = undefined;
  _resetTransformersStt();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
});

afterEach(() => {
  _resetTransformersStt();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('BF-1011 configured model at arm time', () => {
  it('cold arm posts no init until health resolves, then init carries the configured id', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    expect(FakeWorker.instances).toHaveLength(1);
    const worker = FakeWorker.instances[0];
    expect(worker.posted).toEqual([]);
    expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
    await _primeTransformersModel();
    expect(worker.posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    expect(FakeWorker.instances).toHaveLength(1);
  });

  it.each(['Xenova/whisper-medium.en', 'onnx-community/whisper-large-v3-turbo', 'whisper-base'])(
    'accepts the namespaced or plain model id %s',
    async id => {
      _setTransformersHealthSource(answer(id));
      armTransformersStt();
      await _primeTransformersModel();
      expect(FakeWorker.instances[0].posted[0]).toEqual({ type: 'init', model: id });
    },
  );

  it('utterance before resolution is queued and posted after init', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    const states: boolean[] = [];
    onTransformersTranscribing(active => states.push(active));
    armTransformersStt();
    const worker = FakeWorker.instances[0];
    speak(lastTap());
    expect(states).toEqual([true]);
    expect(worker.posted).toEqual([]);
    await _primeTransformersModel();
    expect(types(worker)).toEqual(['init', 'transcribe']);
    expect(worker.posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(Array.from(requests(worker)[0].samples)).toEqual([1, 2]);
  });

  it('transcribe never precedes init across a cancelled queued job', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    const states: boolean[] = [];
    onTransformersTranscribing(active => states.push(active));
    armTransformersStt();
    const worker = FakeWorker.instances[0];
    speak(lastTap());
    disarmTransformersStt();
    expect(states).toEqual([true, false]);
    await _primeTransformersModel();
    expect(types(worker)).toEqual(['init']);
  });

  it('queue cap settles excess jobs without text', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    _setTransformersHealthSource(answer(MEDIUM));
    const states: boolean[] = [];
    const texts: string[] = [];
    onTransformersTranscribing(active => states.push(active));
    onTransformersTranscript(text => texts.push(text));
    armTransformersStt();
    const worker = FakeWorker.instances[0];
    const tap = lastTap();
    for (let index = 1; index <= 5; index++) speak(tap, [index]);
    expect(warn).toHaveBeenCalledTimes(1);
    await _primeTransformersModel();
    expect(types(worker)).toEqual(['init', 'transcribe', 'transcribe', 'transcribe', 'transcribe']);
    expect(requests(worker).map(request => Array.from(request.samples))).toEqual([[1], [2], [3], [4]]);
    for (const request of requests(worker)) finishJob(worker, request, 'text');
    expect(states).toEqual([true, false]);
    expect(texts).toEqual(['text', 'text', 'text', 'text']);
  });
});

describe('BF-1011 health fallbacks and classification', () => {
  const unreachable: Array<{
    label: string;
    arrange: () => void;
    afterArm?: (worker: FakeWorker) => Promise<void>;
  }> = [
    { label: 'fetch rejects', arrange: () => _setTransformersHealthSource(() => Promise.reject(new Error('down'))) },
    {
      label: 'non-ok status',
      arrange: () => {
        vi.stubGlobal('fetch', vi.fn(async () => ({
          ok: false, status: 503, json: async () => ({ engine: 'transformers', model: MEDIUM }),
        })));
      },
    },
    {
      label: 'non-JSON body',
      arrange: () => {
        vi.stubGlobal('fetch', vi.fn(async () => ({
          ok: true, status: 200, json: async () => { throw new SyntaxError('Unexpected token <'); },
        })));
      },
    },
    {
      label: 'timeout',
      arrange: () => {
        vi.useFakeTimers();
        _setTransformersHealthSource(signal => {
          seenSignal = signal;
          return new Promise(() => {});
        });
      },
      afterArm: async worker => {
        await vi.advanceTimersByTimeAsync(2999);
        expect(worker.posted).toEqual([]);
        expect(seenSignal?.aborted).toBe(false);
        vi.advanceTimersByTime(1);
        expect(seenSignal?.aborted).toBe(true);
      },
    },
    { label: 'not an object', arrange: () => _setTransformersHealthSource(() => Promise.resolve('ok')) },
    { label: 'null body', arrange: () => _setTransformersHealthSource(() => Promise.resolve(null)) },
    { label: 'engine missing', arrange: () => _setTransformersHealthSource(() => Promise.resolve({ model: MEDIUM })) },
    { label: 'engine not a string', arrange: () => _setTransformersHealthSource(answer(MEDIUM, 7)) },
  ];

  it.each(unreachable)(
    'unreachable health (reject), non-ok, timeout and wrong shape all init DEFAULT_MODEL: $label',
    async ({ arrange, afterArm }) => {
      arrange();
      armTransformersStt();
      const worker = FakeWorker.instances[0];
      expect(worker.posted).toEqual([]);
      await afterArm?.(worker);
      await _primeTransformersModel();
      expect(worker.posted[0]).toEqual({ type: 'init', model: TINY });
      expect(getTransformersSttStatus()).toEqual(loading(TINY));
      // The fallback is not remembered as the configured model: the next arm reads again.
      terminateTransformersStt();
      armTransformersStt();
      expect(FakeWorker.instances[1].posted).toEqual([]);
    },
  );

  const defaults: Array<{ label: string; health: unknown }> = [
    { label: 'engine browser', health: { engine: 'browser', model: MEDIUM } },
    { label: 'null model', health: { engine: 'transformers', model: null } },
    { label: 'empty model', health: { engine: 'transformers', model: '' } },
    { label: 'model absent', health: { engine: 'transformers' } },
  ];

  it.each(defaults)('engine browser, null model and empty model init DEFAULT_MODEL: $label', async ({ health }) => {
    _setTransformersHealthSource(() => Promise.resolve(health));
    armTransformersStt();
    await _primeTransformersModel();
    expect(FakeWorker.instances[0].posted[0]).toEqual({ type: 'init', model: TINY });
    // A server answer is remembered: the next arm posts init at once.
    terminateTransformersStt();
    armTransformersStt();
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: TINY });
  });

  const invalid: Array<[string, string]> = [
    ['path traversal', '../etc'],
    ['whitespace', 'a b'],
    ['URL', 'https://x/y'],
    ['300 characters', 'a'.repeat(300)],
  ];

  it.each(invalid)('invalid model id fails the awaiting session as invalid-model with no init: %s', async (_label, id) => {
    _setTransformersHealthSource(answer(id));
    const events: TransformersProgressEvent[] = [];
    onTransformersProgress(event => events.push(event));
    armTransformersStt();
    const worker = FakeWorker.instances[0];
    await _primeTransformersModel();
    expect(worker.posted).toEqual([]);
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: null, failure: 'invalid-model' });
    expect(worker.terminated).toBe(true);
    expect(_isArmed()).toBe(false);
    expect(events).toHaveLength(1);
    expect(events[0].status).toBe('error');
    expect(events[0].name).toBeUndefined();
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    expect(FakeWorker.instances).toHaveLength(2);
    await _primeTransformersModel();
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
  });
});

describe('BF-1011 switching and retrying', () => {
  it('changed configured model re-initialises on next arm when idle', async () => {
    vi.useFakeTimers();
    _setTransformersHealthSource(answer(TINY));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    expect(first.posted[0]).toEqual({ type: 'init', model: TINY });
    _setTransformersHealthSource(answer(MEDIUM));
    disarmTransformersStt();
    armTransformersStt();
    await _primeTransformersModel();
    expect(FakeWorker.instances).toHaveLength(2);
    const second = FakeWorker.instances[1];
    expect(types(first)).toEqual(['init', 'shutdown']);
    expect(second.posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    // The armed capture survives the switch; its next utterance goes to the new worker.
    expect(_isArmed()).toBe(true);
    speak(lastTap());
    expect(types(second)).toEqual(['init', 'transcribe']);
    expect(requests(first)).toEqual([]);
    vi.advanceTimersByTime(260);
    expect(first.terminated).toBe(true);
    expect(second.terminated).toBe(false);
  });

  it('switch is deferred while a job is pending', async () => {
    vi.useFakeTimers();
    _setTransformersHealthSource(answer(TINY));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    speak(lastTap());
    const [job] = requests(first);
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt(Symbol('second'));
    await _primeTransformersModel();
    expect(FakeWorker.instances).toHaveLength(1);
    expect(types(first)).toEqual(['init', 'transcribe']);
    expect(getTransformersSttStatus()).toEqual(loading(TINY));
    finishJob(first, job, 'done');
    armTransformersStt(Symbol('third'));
    await _primeTransformersModel();
    expect(FakeWorker.instances).toHaveLength(2);
    expect(types(first)).toEqual(['init', 'transcribe', 'shutdown']);
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: MEDIUM });
  });

  it('unreachable or invalid answer keeps a resident model', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    for (const source of [() => Promise.reject(new Error('down')), answer('../etc')]) {
      _setTransformersHealthSource(source);
      armTransformersStt(Symbol());
      await _primeTransformersModel();
    }
    expect(FakeWorker.instances).toHaveLength(1);
    expect(types(first)).toEqual(['init']);
    expect(first.terminated).toBe(false);
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    expect(warn).toHaveBeenCalledTimes(1);
  });

  it.each(['same model', 'changed model'])('failed init is retryable with the same and with a changed model: %s', async which => {
    _setTransformersHealthSource(answer(MEDIUM));
    const events: TransformersProgressEvent[] = [];
    onTransformersProgress(event => events.push(event));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    progress(first, { status: 'error', name: MEDIUM, file: 'Local model initialization failed; jobs return explicit failure.' });
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: MEDIUM, failure: 'load-failed' });
    expect(events).toHaveLength(1);
    expect(events[0].status).toBe('error');
    expect(events[0].name).toBe(MEDIUM);
    expect(first.terminated).toBe(true);
    expect(_isArmed()).toBe(false);
    const retry = which === 'same model' ? MEDIUM : BASE;
    if (retry !== MEDIUM) {
      _setTransformersHealthSource(answer(retry));
      await _primeTransformersModel();
    }
    armTransformersStt();
    expect(FakeWorker.instances).toHaveLength(2);
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: retry });
    expect(getTransformersSttStatus()).toEqual(loading(retry));
  });
});

describe('BF-1011 status and progress', () => {
  it('ready only from the worker event naming the session model', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    const events: TransformersProgressEvent[] = [];
    onTransformersProgress(event => events.push(event));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    progress(worker, { status: 'ready', task: 'automatic-speech-recognition', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    progress(worker, { status: 'ready', name: 'Xenova/other' });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    progress(worker, { status: 'ready', name: MEDIUM });
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: MEDIUM });
    expect(events).toHaveLength(3);
  });

  it('real-shape multi-file load: monotonic fraction, ≤0.99 until ready, ready last', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    const events = whisperLoad(MEDIUM);
    const states: TransformersSttStatus[] = [];
    for (const event of events) {
      progress(worker, event);
      states.push(getTransformersSttStatus());
    }
    const last = states.length - 1;
    expect(states.slice(0, last).every(status => status.state === 'loading')).toBe(true);
    expect(states[last]).toEqual({ state: 'ready', model: MEDIUM });
    const fractions = states.slice(0, last).flatMap(status =>
      status.state === 'loading' && status.fraction !== null ? [status.fraction] : []);
    expect(fractions.length).toBeGreaterThan(0);
    expect(states[0]).toEqual(loading(MEDIUM));
    for (let index = 1; index < fractions.length; index++) {
      expect(fractions[index]).toBeGreaterThanOrEqual(fractions[index - 1]);
    }
    expect(Math.max(...fractions)).toBeLessThanOrEqual(0.99);
    // Once the small files are done the large ones have not started: the bar must not read complete.
    const smallDone = events.findIndex(event => event.status === 'done' && event.file === 'preprocessor_config.json');
    expect(states[smallDone]).toEqual(loading(MEDIUM, 0.99));
    expect(states[last - 1]).toEqual(loading(MEDIUM, 0.99));
  });

  it('progress events without loaded/total leave fraction null', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    for (const event of [
      { status: 'progress', name: MEDIUM, file: 'a.onnx', progress: 42 },
      { status: 'progress', name: MEDIUM, file: 'a.onnx', loaded: 10 },
      { status: 'progress', name: MEDIUM, file: 'a.onnx', loaded: 10, total: 0 },
      { status: 'progress', name: MEDIUM, progress: 50, loaded: 5, total: 10 },
    ]) {
      progress(worker, event);
      expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    }
  });

  it('stale session events and late resolutions are fenced', async () => {
    vi.useFakeTimers();
    _setTransformersHealthSource(answer(TINY));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    const staleHandler = [...first.listeners.get('message')!][0];
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt(Symbol('second'));
    await _primeTransformersModel();
    expect(FakeWorker.instances).toHaveLength(2);
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    staleHandler({ data: { type: 'progress', event: { status: 'ready', name: TINY } } } as MessageEvent);
    staleHandler({ data: { type: 'progress', event: { status: 'error' } } } as MessageEvent);
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    expect(FakeWorker.instances[1].terminated).toBe(false);

    // A read that settles after a reset must not init the session armed after it.
    _resetTransformersStt();
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
    _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
    let settleLate!: (value: unknown) => void;
    _setTransformersHealthSource(() => new Promise<unknown>(resolve => { settleLate = resolve; }));
    armTransformersStt();
    const beforeReset = FakeWorker.instances[2];
    _resetTransformersStt();
    _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
    _setTransformersHealthSource(() => new Promise<unknown>(() => {}));
    armTransformersStt();
    const afterReset = FakeWorker.instances[3];
    settleLate({ engine: 'transformers', model: MEDIUM });
    await vi.advanceTimersByTimeAsync(0);
    expect(beforeReset.posted.some(message => message.type === 'init')).toBe(false);
    expect(afterReset.posted).toEqual([]);
    expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
  });

  it('_resetTransformersStt resets status, known model and health source', async () => {
    const fetchStub = vi.fn(() => new Promise<Response>(() => {}));
    vi.stubGlobal('fetch', fetchStub);
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    _resetTransformersStt();
    expect(getTransformersSttStatus().state).toBe('idle');
    _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
    armTransformersStt();
    const worker = FakeWorker.instances[1];
    await new Promise<void>(resolve => setTimeout(resolve, 0));
    expect(worker.posted).toEqual([]);
    expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
    expect(fetchStub).toHaveBeenCalledWith('/api/voice/health', expect.objectContaining({ signal: expect.anything() }));
  });

  it('terminateTransformersStt sets idle and an armed capture re-arms with the known model synchronously', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    terminateTransformersStt();
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
    expect(_isArmed()).toBe(false);
    expect(types(first)).toEqual(['init', 'shutdown']);
    armTransformersStt();
    expect(FakeWorker.instances).toHaveLength(2);
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
  });
});

describe('BF-1011 transformersSttStatus store', () => {
  it('keeps a stable frozen snapshot and notifies only when a field changes', () => {
    _resetTransformersSttStatus();
    const listener = vi.fn();
    const unsubscribe = onTransformersSttStatus(listener);
    const idle = getTransformersSttStatus();
    expect(Object.isFrozen(idle)).toBe(true);
    setTransformersSttStatus({ state: 'idle' });
    expect(getTransformersSttStatus()).toBe(idle);
    expect(listener).not.toHaveBeenCalled();
    setTransformersSttStatus(loading(TINY));
    const snapshot = getTransformersSttStatus();
    expect(Object.isFrozen(snapshot)).toBe(true);
    setTransformersSttStatus(loading(TINY));
    expect(getTransformersSttStatus()).toBe(snapshot);
    expect(listener).toHaveBeenCalledTimes(1);
    const changes: TransformersSttStatus[] = [
      loading(TINY, 0.5),
      loading(MEDIUM, 0.5),
      { state: 'ready', model: MEDIUM },
      { state: 'error', model: MEDIUM, failure: 'load-failed' },
      { state: 'error', model: MEDIUM, failure: 'worker-failed' },
      { state: 'error', model: null, failure: 'worker-failed' },
    ];
    for (const next of changes) {
      const before = listener.mock.calls.length;
      setTransformersSttStatus(next);
      expect(listener).toHaveBeenCalledTimes(before + 1);
      expect(getTransformersSttStatus()).toEqual(next);
    }
    unsubscribe();
    const settled = listener.mock.calls.length;
    _resetTransformersSttStatus();
    expect(getTransformersSttStatus()).toBe(idle);
    expect(listener).toHaveBeenCalledTimes(settled);
  });

  it('isolates a throwing listener from its siblings', () => {
    _resetTransformersSttStatus();
    const sibling = vi.fn();
    const stopThrowing = onTransformersSttStatus(() => { throw new Error('listener failure'); });
    const stopSibling = onTransformersSttStatus(sibling);
    try {
      setTransformersSttStatus({ state: 'resolving' });
      expect(sibling).toHaveBeenCalledTimes(1);
      expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
    } finally {
      stopThrowing();
      stopSibling();
    }
  });
});
