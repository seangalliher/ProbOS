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
import { RECORDED_MODEL, recordedWhisperLoad } from './fixtures/bf1011ProgressStream';

const TINY = 'Xenova/whisper-tiny.en';
const BASE = 'Xenova/whisper-base.en';
const MEDIUM = 'Xenova/whisper-medium.en';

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

  // BF-1011 R1: an underscore is a word character in the library's pattern and must stay accepted.
  it.each(['Xenova/whisper-medium.en', 'onnx-community/whisper-large-v3-turbo', 'whisper-base', 'Xenova/whisper_small.en'])(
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
      // BF-1029: the fallback is marked so the HXI says so
      expect(getTransformersSttStatus()).toEqual({ ...loading(TINY), fallback: 'default' });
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
    // BF-1011 R1: transformers.js isValidHfModelId (3.8.1, unchanged in 4.3.2) rejects these; they must not reach pipeline().
    ['double hyphen', 'Xenova/whisper--small.en'],
    ['trailing dot', 'Xenova/whisper-small.'],
    ['.git suffix', 'Xenova/whisper-small.git'],
    ['.ipynb suffix', 'Xenova/whisper.ipynb'],
    ['leading hyphen namespace', '-bad/name'],
    ['three segments', 'a/b/c'],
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

  // BF-1011 A2: replaces the synthetic whisperLoad test, whose smallDone assertion pinned the defect
  // (0.99 at the first small file). The recorded stream shows sized files carry the bytes: the two
  // ONNX files and, from transformers.js 4.x, tokenizer.json (BF-1008 batch F A4).
  it('recorded whisper-small.en load: null until a sized file, tracks sized-file bytes, ≤0.99, ready last', async () => {
    _setTransformersHealthSource(answer(RECORDED_MODEL));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    const events = recordedWhisperLoad();
    const isOnnx = (event: Record<string, unknown>): boolean =>
      event.status === 'progress' && String(event.file).endsWith('.onnx');

    // The oracle selects files by name, not by the sized rule under test: the ONNX files and
    // tokenizer.json (4.x sends its content-length) carry bytes; every other file reports loaded == total.
    const isSized = (event: Record<string, unknown>): boolean =>
      isOnnx(event) || (event.status === 'progress' && event.file === 'tokenizer.json');
    const totals = new Map<string, number>();
    for (const event of events) {
      if (event.status !== 'progress') continue;
      if (isSized(event)) {
        const file = String(event.file);
        if (!totals.has(file)) {
          expect(event.loaded as number).toBeLessThan(event.total as number);
          totals.set(file, event.total as number);
        }
        expect(event.total).toBe(totals.get(file));
      } else {
        expect(event.loaded).toBe(event.total);
      }
    }
    expect(totals.size).toBe(3);
    const sumTotal = [...totals.values()].reduce((a, b) => a + b, 0);
    const latest = new Map<string, number>();
    const truth = events.map(event => {
      if (isSized(event)) latest.set(String(event.file), event.loaded as number);
      return [...latest.values()].reduce((a, b) => a + b, 0) / sumTotal;
    });
    const firstOnnx = events.findIndex(isOnnx);
    const firstFile = String(events[firstOnnx].file);
    const secondOnnx = events.findIndex(event => isOnnx(event) && event.file !== firstFile);
    const half = truth.findIndex(value => value >= 0.5);

    const states: TransformersSttStatus[] = [];
    for (const event of events) {
      progress(worker, event);
      states.push(getTransformersSttStatus());
    }
    const last = states.length - 1;
    const fractionAt = (index: number): number | null => {
      const status = states[index];
      if (status.state !== 'loading') throw new Error(`state ${status.state} at event ${index}`);
      return status.fraction;
    };

    for (let index = 0; index < firstOnnx; index++) expect(states[index]).toEqual(loading(RECORDED_MODEL, null));
    for (let index = firstOnnx; index < secondOnnx; index++) {
      expect(fractionAt(index) ?? 0).toBeLessThanOrEqual(0.01);
    }
    for (let index = secondOnnx; index < last; index++) {
      const fraction = fractionAt(index);
      expect(fraction).not.toBeNull();
      expect(fraction!).toBeGreaterThanOrEqual(truth[index] - 0.01 - 1e-9);
      expect(fraction!).toBeLessThanOrEqual(Math.min(0.99, truth[index]) + 1e-9);
    }
    expect(fractionAt(half)!).toBeGreaterThanOrEqual(0.40);
    expect(fractionAt(half)!).toBeLessThanOrEqual(0.60);
    const fractions = states.slice(0, last).flatMap(status =>
      status.state === 'loading' && status.fraction !== null ? [status.fraction] : []);
    for (let index = 1; index < fractions.length; index++) {
      expect(fractions[index]).toBeGreaterThanOrEqual(fractions[index - 1]);
    }
    expect(Math.max(...fractions)).toBeLessThanOrEqual(0.99);
    // Session creation: the library's ready (no name) arrives with every byte in, before the worker's.
    // BF-1029: a loading status carries the sized files' total whenever it carries a fraction
    expect(states[last - 1]).toEqual({ ...loading(RECORDED_MODEL, 0.99), bytes: sumTotal });
    expect(states[last]).toEqual({ state: 'ready', model: RECORDED_MODEL });
  });

  it.each([
    ['cache hit', [
      { status: 'progress', file: 'onnx/decoder_model_merged_quantized.onnx', loaded: 40, total: 100 },
      { status: 'progress', file: 'onnx/encoder_model_quantized.onnx', loaded: 92_324_819, total: 92_324_819 },
    ], [0.4, 0.4]],
    ['total changes', [
      { status: 'progress', file: 'a.onnx', loaded: 40, total: 100 },
      { status: 'progress', file: 'a.onnx', loaded: 300, total: 300 },
    ], [0.4, 0.4]],
    ['warm load', [
      { status: 'progress', file: 'config.json', loaded: 2048, total: 2048 },
      { status: 'progress', file: 'onnx/encoder_model_quantized.onnx', loaded: 90, total: 90 },
      { status: 'progress', file: 'onnx/decoder_model_merged_quantized.onnx', loaded: 150, total: 150 },
    ], [null, null, null]],
  ])('unsized shapes never move the fraction: %s', async (_label, events, fractions) => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    events.forEach((event, index) => {
      progress(worker, { name: MEDIUM, ...event });
      // BF-1029: a fraction carries the sized files' total (100 in each row that reaches one)
      expect(getTransformersSttStatus()).toEqual(
        fractions[index] === null ? loading(MEDIUM, null) : { ...loading(MEDIUM, fractions[index]), bytes: 100 });
    });
    if (_label === 'warm load') {
      progress(worker, { status: 'ready', task: 'automatic-speech-recognition', model: MEDIUM });
      expect(getTransformersSttStatus()).toEqual(loading(MEDIUM, null));
      progress(worker, { status: 'ready', name: MEDIUM });
      expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: MEDIUM });
    }
  });

  it('a joining sized file stalls the fraction, never lowers it', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    const fractions: Array<number | null> = [];
    for (const [file, loaded, total] of [['a.onnx', 50, 100], ['b.onnx', 1, 1000], ['b.onnx', 650, 1000], ['a.onnx', 100, 100]] as const) {
      progress(worker, { status: 'progress', name: MEDIUM, file, loaded, total });
      const status = getTransformersSttStatus();
      fractions.push(status.state === 'loading' ? status.fraction : -1);
    }
    expect(fractions).toEqual([0.5, 0.5, 0.63, 0.68]);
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

  // BF-1011 R1: _wireWorker emits raw progress to subscribers before _trackLoad, so a subscriber can
  // retire and re-arm the worker in between; the session fence in _trackLoad keeps the old ready out.
  it('BF-1011 R1: a raw-progress subscriber that replaces the worker cannot mark the replacement ready', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    await _primeTransformersModel();
    const first = FakeWorker.instances[0];
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    let replaced = false;
    onTransformersProgress(event => {
      if (event.status !== 'ready' || replaced) return;
      replaced = true;
      terminateTransformersStt();
      armTransformersStt();
    });
    progress(first, { status: 'ready', name: MEDIUM });
    expect(replaced).toBe(true);
    expect(FakeWorker.instances).toHaveLength(2);
    const second = FakeWorker.instances[1];
    expect(second.posted[0]).toEqual({ type: 'init', model: MEDIUM });
    // BF-1011 R1: the retired session's ready must not be applied to the replacement.
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
    progress(second, { status: 'ready', name: MEDIUM });
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: MEDIUM });
  });

  // BF-1011 R1: a synchronous status subscriber that speaks must not reach a worker before its init.
  it('BF-1011 R1: status subscribers run after init is posted', async () => {
    _setTransformersHealthSource(answer(MEDIUM));
    armTransformersStt();
    const worker = FakeWorker.instances[0];
    let spoke = false;
    onTransformersSttStatus(() => {
      if (getTransformersSttStatus().state !== 'loading' || spoke) return;
      spoke = true;
      speak(lastTap());
    });
    await _primeTransformersModel();
    expect(spoke).toBe(true);
    // BF-1011 R1: init first, then the utterance the subscriber dispatched.
    expect(types(worker)).toEqual(['init', 'transcribe']);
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

describe('BF-1011 A1 inference failure', () => {
  async function armedWithJob(
    health: () => Promise<unknown> = answer(MEDIUM),
  ): Promise<{ worker: FakeWorker; job: TransformersTranscribeRequest }> {
    _setTransformersHealthSource(health);
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    progress(worker, { status: 'ready', name: MEDIUM });
    speak(lastTap());
    const [job] = requests(worker);
    worker.reply(job, 1, { type: 'transcribing', active: true });
    return { worker, job };
  }

  it('an inference failure retires the worker with inference-failed', async () => {
    const events: TransformersProgressEvent[] = [];
    onTransformersProgress(event => events.push(event));
    const { worker, job } = await armedWithJob();
    worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference' });
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: MEDIUM, failure: 'inference-failed' });
    const errors = events.filter(event => event.status === 'error');
    expect(errors).toHaveLength(1);
    expect(errors[0].name).toBe(MEDIUM);
    expect(worker.terminated).toBe(true);
    expect(_isArmed()).toBe(false);
  });

  it('an inference failure on a job whose capture was already cancelled still retires the worker', async () => {
    const { worker, job } = await armedWithJob();
    disarmTransformersStt();
    expect(_isArmed()).toBe(false);
    worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference' });
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: MEDIUM, failure: 'inference-failed' });
    expect(worker.terminated).toBe(true);
  });

  it.each([
    ['no reason', { type: 'complete', outcome: 'error' }],
    ['unknown reason', { type: 'complete', outcome: 'error', reason: 'timeout' }],
  ])('a failed job without a reason keeps the worker: %s', async (_label, complete) => {
    const events: TransformersProgressEvent[] = [];
    onTransformersProgress(event => events.push(event));
    const { worker, job } = await armedWithJob();
    worker.reply(job, 2, complete);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: MEDIUM });
    expect(events.filter(event => event.status === 'error')).toHaveLength(0);
    expect(worker.terminated).toBe(false);
    speak(lastTap());
    expect(FakeWorker.instances).toHaveLength(1);
    expect(requests(worker)).toHaveLength(2);
  });

  it('after inference-failed the next arm re-reads health and inits a fresh worker', async () => {
    const health = vi.fn(answer(MEDIUM));
    const { worker, job } = await armedWithJob(health);
    worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference' });
    const calls = health.mock.calls.length;
    armTransformersStt();
    await _primeTransformersModel();
    expect(health.mock.calls.length).toBeGreaterThan(calls);
    expect(FakeWorker.instances).toHaveLength(2);
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
  });

  // BF-1029 slice 3 (#1964): the worker's class reaches the status, and only from the fixed set.
  it('T1 an inference failure with a class keeps it in the status', async () => {
    const { worker, job } = await armedWithJob();
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: MEDIUM });
    worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference', errorClass: 'out-of-memory' });
    expect(getTransformersSttStatus()).toEqual({
      state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'out-of-memory',
    });
    expect(worker.terminated).toBe(true);
  });

  it.each<[string, unknown]>([['an unknown word', 'OOM'], ['a number', 42], ['an empty string', '']])(
    'T2 a class outside the fixed set is dropped: %s', async (_label, errorClass) => {
      const { worker, job } = await armedWithJob();
      worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference', errorClass });
      const status = getTransformersSttStatus();
      expect(status).toEqual({ state: 'error', model: MEDIUM, failure: 'inference-failed' });
      expect('errorClass' in status).toBe(false);
    },
  );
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
