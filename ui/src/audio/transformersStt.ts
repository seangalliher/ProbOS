/**
 * BF-301 (#775) — transformers.js Whisper STT consumer.
 *
 * Replaces the AD-705a whisper.cpp WASM path (abandoned upstream — HF tag
 * deleted, CDN dead, npm package incomplete). Uses ``@huggingface/transformers``
 * v4 ``pipeline('automatic-speech-recognition', 'Xenova/whisper-tiny.en')``
 * running inside a dedicated Web Worker for thread isolation. Browser
 * Cache API persists model shards on first use; subsequent loads hit cache.
 *
 * No-argument APIs retain a shared legacy capture domain. ProfileChatTab
 * passes one fresh optional scope through arm and subscriptions so each
 * explicit capture owns its PCM window, worker jobs and delivery lifetime.
 *
 * New surface vs. AD-705a: ``onTransformersProgress(handler)`` exposes
 * the first-load download status so the UI can render a progress bar
 * during initial model fetch.
 *
 * Privacy invariant (AD-733c-7 extended, AD-705a load-bearing): audio
 * bytes NEVER leave the browser via this module. The model fetch
 * traffic is HF CDN ↔ browser for ONNX weights only — never operator
 * audio. The transcript STRING is the sole output crossing the wire.
 *
 * BF-1011 (#1898) model contract:
 *   - The configured model (``cognitive.transformers_model``) is resolved
 *     from ``/api/voice/health`` at arm time, so every arm path gets it.
 *   - ``init`` is deferred until the model is known; utterances captured
 *     meanwhile are queued, never posted ahead of ``init``.
 *   - One model per worker: the main thread retires the worker to change
 *     or retry a model. The worker is never asked to re-initialise.
 *   - The model being loaded or resident, its aggregated download
 *     fraction and any failure live in ``./transformersSttStatus``.
 *   - ``DEFAULT_MODEL`` is used only when the server names no model, or
 *     cannot be reached and this browser remembers no model it named.
 *     An invalid configured id loads nothing.
 *
 * BF-1029 (#1964) fallback contract:
 *   - Every model the vessel names is remembered in this browser
 *     (``STT_MODEL_MEMORY_KEY``). When the first read cannot reach the
 *     vessel, the remembered model loads, or ``DEFAULT_MODEL`` when there
 *     is none; the status carries ``fallback`` so the HXI says so.
 *   - While a fallback is resident the read is retried (2, 4, 8, 16, 32 s,
 *     then every 60 s) until the vessel answers. An answer naming the same
 *     model clears the mark; another model replaces an idle worker; an
 *     invalid id fails the session as ``invalid-model``.
 *   - ``loading`` carries ``bytes`` (the sized files' total) whenever it
 *     carries a fraction.
 *
 * Honest-degrade paths:
 *   - Worker model load fails → one ``{status: 'error'}`` progress event
 *     and status ``error``; no transcripts emitted; the worker is retired
 *     and the next arm retries. ProfileChatTab cancels its owned local
 *     capture and returns to idle without inventing recognized text.
 *   - VAD subscription absent → arm() succeeds idempotently; no frames
 *     collected; no transcripts emitted.
 */
import {
  subscribePcm,
  type PcmTapHandler,
} from './voiceActivity';
import { registerSpeechModelPreloader } from './speechModelPreload';
import { isSttErrorClass } from './sttErrorClass';
import {
  IDLE,
  getTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttErrorClass,
  type TransformersSttFailure,
  type TransformersSttFallback,
} from './transformersSttStatus';

const SAMPLE_RATE = 16000;
// Hard ceiling on collected audio per utterance — guards against a
// missed speech_end signal eating unbounded memory. ~30 s of 16 kHz
// f32 mono = ~1.9 MB. Matches whisperStt.ts.
const MAX_UTTERANCE_SAMPLES = SAMPLE_RATE * 30;
// BF-310: pre-roll buffer length. The VAD's minSpeechMs=400 ms means
// onSpeechStart fires ~400 ms AFTER speech actually began — without a
// pre-roll, whisper sees audio that starts mid-word and routinely
// hallucinates ("Testing" → "as retail"). Keep a 600 ms rolling
// pre-buffer at all times; prepend it to the utterance when
// speech_start fires so whisper gets the word onset.
const PREROLL_SAMPLES = Math.floor(SAMPLE_RATE * 0.6);

const DEFAULT_MODEL = 'Xenova/whisper-tiny.en';
// BF-1011: bounds for the arm-time configured-model read and the work that
// waits on it. A slow health answer holds the first init for at most this long.
const HEALTH_TIMEOUT_MS = 3000;
// BF-1029 (#1964): while a fallback is resident the read is retried after 2, 4, 8, 16 and 32 s, then every
// 60 s, until the vessel answers. One pending timer and no count limit, so the HXI's "checking again until
// it answers" stays true. A mic arm also reads, as before; it joins a read already in flight.
const HEALTH_RETRY_BASE_MS = 2000;
const HEALTH_RETRY_MAX_MS = 60_000;
/** BF-1029: the last model the vessel named, kept in this browser; validated like a health answer on read. */
export const STT_MODEL_MEMORY_KEY = 'hxi_stt_configured_model';
const MAX_QUEUED_BEFORE_INIT = 4;
const MAX_TRACKED_FILES = 64;
// BF-1011 R1: copied from isValidHfModelId in @huggingface/transformers 3.8.1 (src/utils/hub.js),
// unchanged in 4.3.2 (src/utils/hub/constants.js and src/utils/hub/utils.js);
// the check here must stay at least as strict as the library's, so a rejected id never reaches pipeline().
const MODEL_ID_PATTERN = /^(\b[\w\-.]+\b\/)?\b[\w\-.]{1,96}\b$/;
const FAILURE_REASON: Record<TransformersSttFailure, string> = {
  'load-failed': 'Local STT model failed to load; explicit re-arm can retry.',
  'worker-failed': 'Local STT worker unavailable; explicit re-arm can retry.',
  'invalid-model': 'Configured STT model id is not valid; explicit re-arm can retry.',
  'inference-failed': 'Local STT model could not transcribe; explicit re-arm can retry.',
};

export interface TransformersProgressEvent {
  status: 'initiate' | 'download' | 'progress' | 'done' | 'ready' | 'error';
  name?: string;
  file?: string;
  loaded?: number;
  total?: number;
  progress?: number;
}

type TranscriptListener = (text: string) => void;
type TranscribingListener = (active: boolean) => void;
type ProgressListener = (event: TransformersProgressEvent) => void;

export type TransformersCaptureScope = symbol;

export interface TransformersJobIdentity {
  readonly captureId: string;
  readonly jobId: string;
}

export interface TransformersTranscribeRequest extends TransformersJobIdentity {
  readonly type: 'transcribe';
  readonly samples: Float32Array;
  readonly sampleRate: number;
}

export type TransformersJobEvent = TransformersJobIdentity & {
  readonly sequence: number;
} & (
  | { type: 'transcript'; text: string; isPartial: boolean }
  | { type: 'transcribing'; active: boolean }
  | { type: 'complete'; outcome: 'success' | 'error'; reason?: 'inference'; errorClass?: TransformersSttErrorClass }
);

interface Registration<Value> {
  scope: TransformersCaptureScope | undefined;
  owner: Engaged | null;
  listener: ((value: Value) => void) | null;
  jobs: Set<string>;
  processing: boolean;
}

interface Engaged {
  readonly captureId: string;
  readonly scope: TransformersCaptureScope | undefined;
  active: boolean;
  speaking: boolean;
  unsubscribe: () => void;
  ringBuffers: Float32Array[];
  ringSampleCount: number;
  preroll: Float32Array[];
  prerollCount: number;
  jobs: Set<string>;
}

interface WorkerSession {
  readonly worker: Worker;
  detach: () => void;
  // BF-1011: null until the model is known; no init or transcribe is posted before then.
  model: string | null;
  queue: Array<{ job: PendingJob; request: TransformersTranscribeRequest }>;
  files: Map<string, { loaded: number; total: number } | 'unsized'>;
  fraction: number | null;
  // BF-1029: the sized files' total behind ``fraction``; published only with a fraction.
  bytes: number;
  // BF-1029: set when the model was chosen without the vessel naming it; cleared when it does.
  fallback: TransformersSttFallback | null;
}

type ModelOutcome =
  | { readonly kind: 'model'; readonly model: string }
  | { readonly kind: 'unreachable' }
  | { readonly kind: 'invalid' };

type HealthSource = (signal: AbortSignal) => Promise<unknown>;

interface PendingJob {
  readonly session: WorkerSession;
  readonly owner: Engaged;
  readonly jobId: string;
  sequence: number;
  final: boolean;
  transcripts: Set<Registration<string>>;
  processing: Set<Registration<boolean>>;
}

let _session: WorkerSession | null = null;
let _nextIdentity = 0;
const _captures = new Map<TransformersCaptureScope | undefined, Engaged>();
const _jobs = new Map<string, PendingJob>();
const _transcriptListeners = new Set<Registration<string>>();
const _transcribingListeners = new Set<Registration<boolean>>();
const _progressListeners: Set<ProgressListener> = new Set();
const _retiringWorkers = new Map<Worker, ReturnType<typeof setTimeout>>();
let _workerOverride: (() => Worker) | null = null;
// BF-1011: the configured model last read from /api/voice/health. Kept across
// worker retirement so a re-arm starts init at once; cleared by reset only.
let _knownModel: string | null = null;
let _healthSource: HealthSource = _defaultHealthSource;
let _resolving: Promise<void> | null = null;
let _resolveEpoch = 0;
// BF-1029: the one pending fallback retry, and how many have been scheduled in this fallback episode.
let _retryTimer: ReturnType<typeof setTimeout> | null = null;
let _retryCount = 0;

/**
 * Test seam — vitest stubs the Worker boundary with a MessageChannel-
 * backed fake. Production code MUST NOT import ``Worker`` from anywhere
 * mockable; this is the only injection point.
 */
export function _setTransformersWorkerOverride(
  factory: (() => Worker) | null,
): void {
  _workerOverride = factory;
}

/**
 * Test seam — replace the ``/api/voice/health`` read that resolves the
 * configured model (BF-1011). ``null`` restores the default fetch.
 */
export function _setTransformersHealthSource(
  source: ((signal: AbortSignal) => Promise<unknown>) | null,
): void {
  _healthSource = source ?? _defaultHealthSource;
}

/**
 * Test seam — start a configured-model read, or join the one in flight, and
 * resolve once its outcome is applied (BF-1011).
 */
export function _primeTransformersModel(): Promise<void> {
  return _resolveConfiguredModel();
}

/** Test seam — reset module-scoped state between tests. */
export function _resetTransformersStt(): void {
  terminateTransformersStt();
  for (const [worker, timer] of _retiringWorkers) {
    clearTimeout(timer);
    _safely(() => worker.terminate());
  }
  _retiringWorkers.clear();
  for (const registration of _transcriptListeners) _releaseRegistration(registration);
  for (const registration of _transcribingListeners) _releaseRegistration(registration);
  _transcriptListeners.clear();
  _transcribingListeners.clear();
  _progressListeners.clear();
  _workerOverride = null;
  _healthSource = _defaultHealthSource;
  _knownModel = null;
  _resolving = null;
  _resolveEpoch += 1;
  _safely(() => localStorage.removeItem(STT_MODEL_MEMORY_KEY));
  _resetTransformersSttStatus();
}

/** Test seam: true while any legacy or explicitly scoped capture is armed. */
export function _isArmed(): boolean {
  return _captures.size > 0;
}

function _safely(operation: () => void): void {
  try { operation(); } catch {
    console.warn('Local STT callback or cleanup failed; other capture owners remain active.');
  }
}

function _releaseRegistration<Value>(registration: Registration<Value>): void {
  registration.listener = null;
  registration.owner = null;
  registration.jobs.clear();
  registration.processing = false;
}

function _updateProcessing(registration: Registration<boolean>): void {
  const active = registration.jobs.size > 0;
  if (!registration.listener || registration.processing === active) return;
  registration.processing = active;
  const listener = registration.listener;
  _safely(() => listener(active));
}

function _settleJob(job: PendingJob): void {
  if (_jobs.get(job.jobId) !== job) return;
  _jobs.delete(job.jobId);
  job.owner.jobs.delete(job.jobId);
  const registrations = [...job.processing];
  for (const registration of job.transcripts) registration.jobs.delete(job.jobId);
  for (const registration of registrations) registration.jobs.delete(job.jobId);
  job.transcripts.clear();
  job.processing.clear();
  for (const registration of registrations) _updateProcessing(registration);
}

function _cancelCapture(owner: Engaged): void {
  if (!owner.active) return;
  owner.active = false;
  if (_captures.get(owner.scope) === owner) _captures.delete(owner.scope);
  const unsubscribe = owner.unsubscribe;
  owner.unsubscribe = () => {};
  owner.ringBuffers = [];
  owner.ringSampleCount = 0;
  owner.preroll = [];
  owner.prerollCount = 0;
  owner.speaking = false;
  const processingCallbacks: TranscribingListener[] = [];
  if (owner.scope !== undefined) {
    for (const registration of _transcriptListeners) {
      if (registration.owner !== owner) continue;
      _transcriptListeners.delete(registration);
      _releaseRegistration(registration);
    }
    for (const registration of _transcribingListeners) {
      if (registration.owner !== owner) continue;
      if (registration.processing && registration.listener) processingCallbacks.push(registration.listener);
      _transcribingListeners.delete(registration);
      _releaseRegistration(registration);
    }
  }
  for (const jobId of [...owner.jobs]) {
    const job = _jobs.get(jobId);
    if (job) _settleJob(job);
  }
  _safely(unsubscribe);
  for (const listener of processingCallbacks) _safely(() => listener(false));
}

function _emitProgress(event: TransformersProgressEvent): void {
  for (const cb of _progressListeners) {
    try {
      cb(event);
    } catch {
      // Tier-2.
    }
  }
}

function _defaultWorkerFactory(): Worker {
  // Vite-native: `new Worker(new URL(..., import.meta.url), { type: 'module' })`.
  // Vite 6 emits an ES-module worker chunk; rollupOptions in vite.config.ts
  // colocates this with the @huggingface/transformers bundle as `stt-vendor`.
  return new Worker(
    new URL('./transformersWorker.ts', import.meta.url),
    { type: 'module' },
  );
}

async function _defaultHealthSource(signal: AbortSignal): Promise<unknown> {
  const res = await fetch('/api/voice/health', { signal });
  if (!res.ok) throw new Error(`Voice health answered HTTP ${res.status}.`);
  return res.json();
}

function _validModelId(value: unknown): value is string {
  return typeof value === 'string' && value.length <= 192 &&
    MODEL_ID_PATTERN.test(value) && !value.includes('..') && !value.includes('--') &&
    !value.endsWith('.git') && !value.endsWith('.ipynb');
}

// BF-1011: one health answer becomes one outcome. The server does not validate
// cognitive.transformers_model, so this is the only shape check before the id
// reaches the worker.
function _classifyHealth(json: unknown): ModelOutcome {
  if (!json || typeof json !== 'object') return { kind: 'unreachable' };
  const health = json as Record<string, unknown>;
  if (typeof health.engine !== 'string') return { kind: 'unreachable' };
  if (health.engine !== 'transformers') return { kind: 'model', model: DEFAULT_MODEL };
  const model = health.model;
  if (model === null || model === undefined || model === '') return { kind: 'model', model: DEFAULT_MODEL };
  return _validModelId(model) ? { kind: 'model', model } : { kind: 'invalid' };
}

function _readHealth(source: HealthSource): Promise<ModelOutcome> {
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => {
      controller.abort();
      reject(new Error('Voice health read timed out.'));
    }, HEALTH_TIMEOUT_MS);
  });
  const read = new Promise<unknown>(resolve => resolve(source(controller.signal)));
  return Promise.race([read, timeout])
    .then(_classifyHealth, (): ModelOutcome => ({ kind: 'unreachable' }))
    .finally(() => clearTimeout(timer));
}

// BF-1029: a model the vessel named, remembered for a page that opens while the vessel cannot be reached.
function _rememberedModel(): string | null {
  try {
    const value = localStorage.getItem(STT_MODEL_MEMORY_KEY);
    return _validModelId(value) ? value : null;
  } catch {
    return null;
  }
}

function _rememberModel(model: string): void {
  try {
    localStorage.setItem(STT_MODEL_MEMORY_KEY, model);
  } catch {
    console.warn('Local STT could not remember the configured speech model; a page opened while the vessel is unreachable uses the default.');
  }
}

function _cancelRetry(): void {
  if (_retryTimer !== null) clearTimeout(_retryTimer);
  _retryTimer = null;
}

// BF-1029: one pending retry at a time; the delay doubles from 2 s to at most 60 s. A pending timer
// implies the current session holds a fallback (every path that clears one cancels it).
function _scheduleRetry(): void {
  if (_retryTimer !== null) return;
  const delay = Math.min(HEALTH_RETRY_BASE_MS * 2 ** _retryCount, HEALTH_RETRY_MAX_MS);
  _retryCount += 1;
  _retryTimer = setTimeout(() => {
    _retryTimer = null;
    void _resolveConfiguredModel();
  }, delay);
}

// BF-1029: the only builders of loading and ready, so fraction, bytes and the fallback mark travel together.
function _publishLoading(session: WorkerSession, model: string): void {
  setTransformersSttStatus({
    state: 'loading', model, fraction: session.fraction,
    ...(session.fraction === null ? {} : { bytes: session.bytes }),
    ...(session.fallback === null ? {} : { fallback: session.fallback }),
  });
}

function _publishReady(session: WorkerSession, model: string): void {
  setTransformersSttStatus({ state: 'ready', model, ...(session.fallback === null ? {} : { fallback: session.fallback }) });
}

function _startFallback(session: WorkerSession): void {
  const remembered = _rememberedModel();
  _retryCount = 0; // a new fallback episode starts at 2 s
  _startInit(session, remembered ?? DEFAULT_MODEL, remembered === null ? 'default' : 'remembered');
  if (_session === session) _scheduleRetry();
}

function _confirmFallback(session: WorkerSession): void {
  session.fallback = null;
  _cancelRetry(); // confirmed: nothing to retry
  const model = session.model;
  if (model === null) return;
  if (getTransformersSttStatus().state === 'ready') _publishReady(session, model);
  else _publishLoading(session, model);
}

function _sessionBusy(session: WorkerSession): boolean {
  for (const job of _jobs.values()) {
    if (job.session === session) return true;
  }
  return false;
}

function _applyModelOutcome(outcome: ModelOutcome): void {
  if (outcome.kind === 'model') {
    _knownModel = outcome.model;
    _rememberModel(outcome.model);
  }
  const session = _session;
  if (!session) return;
  if (session.model === null) {
    // BF-1029: unreachable loads the remembered model, else DEFAULT_MODEL, marked and retried; an invalid id loads nothing.
    if (outcome.kind === 'model') _startInit(session, outcome.model, null);
    else if (outcome.kind === 'unreachable') _startFallback(session);
    else _failWorker(session, 'invalid-model');
    return;
  }
  if (outcome.kind === 'unreachable') {
    if (session.fallback !== null) _scheduleRetry(); // still unreachable: try again later
    return;
  }
  if (outcome.kind === 'invalid') {
    if (session.fallback !== null) {
      _failWorker(session, 'invalid-model'); // the fallback stood in for an id that is not valid
      return;
    }
    console.warn('Configured speech model id is not valid; the loaded model stays in use until it is corrected.');
    return;
  }
  if (outcome.model === session.model) {
    // BF-1029: the vessel named the model already resident: no reload; the mark clears.
    if (session.fallback !== null) _confirmFallback(session);
    return;
  }
  // A busy session keeps its model; a fallback retries, otherwise the next arm reads again.
  if (_sessionBusy(session)) {
    if (session.fallback !== null) _scheduleRetry(); // busy: switch on a later retry
    return;
  }
  try {
    _createSession(outcome.model, session);
  } catch {
    console.warn('Local STT worker replacement failed; the loaded model stays in use until the next arm.');
    if (session.fallback !== null) _scheduleRetry(); // replacement failed: try again later
  }
}

function _resolveConfiguredModel(): Promise<void> {
  if (_resolving) return _resolving;
  const epoch = _resolveEpoch;
  const read: Promise<void> = _readHealth(_healthSource)
    .then(outcome => {
      if (epoch === _resolveEpoch) _applyModelOutcome(outcome);
    })
    .catch(() => {
      console.warn('Local STT model resolution failed unexpectedly; the current model choice is unchanged.');
    })
    .finally(() => {
      if (_resolving === read) _resolving = null;
    });
  _resolving = read;
  return read;
}

function _flushQueue(session: WorkerSession): void {
  const queued = session.queue.splice(0);
  for (const { job, request } of queued) {
    if (_session !== session) return;
    if (_jobs.get(job.jobId) !== job || !job.owner.active) continue;
    try {
      session.worker.postMessage(request, [request.samples.buffer as ArrayBuffer]);
    } catch {
      _settleJob(job);
      console.warn('Local STT dispatch failed; the job was settled without recognized text.');
    }
  }
}

function _startInit(session: WorkerSession, model: string, fallback: TransformersSttFallback | null): void {
  if (_session !== session) return;
  session.model = model;
  session.fallback = fallback;
  try {
    session.worker.postMessage({ type: 'init', model });
  } catch {
    _failWorker(session, 'worker-failed');
    return;
  }
  // BF-1011 R1: publish after init is posted; a synchronous subscriber may re-enter the PCM tap.
  _publishLoading(session, model);
  _flushQueue(session);
}

// The factory runs first so a failure leaves the resident worker untouched.
function _createSession(model: string | null, replacing?: WorkerSession): void {
  const worker = (_workerOverride ?? _defaultWorkerFactory)();
  if (replacing) _retireSession(replacing);
  const session: WorkerSession = {
    worker, detach: () => {}, model: null, queue: [], files: new Map(), fraction: null, bytes: 0, fallback: null,
  };
  _session = session;
  _wireWorker(session);
  if (model === null) setTransformersSttStatus({ state: 'resolving' });
  else _startInit(session, model, null);
}

function _retireSession(session: WorkerSession): void {
  if (_session === session) _session = null;
  _cancelRetry(); // a retired session's fallback retries end with it
  session.detach();
  const worker = session.worker;
  _safely(() => worker.postMessage({ type: 'shutdown' }));
  const timer = setTimeout(() => {
    _retiringWorkers.delete(worker);
    _safely(() => worker.terminate());
  }, 250);
  _retiringWorkers.set(worker, timer);
}

function _dispatch(owner: Engaged, buffers: Float32Array[]): void {
  const session = _session;
  if (!owner.active || !session) return;
  const total = buffers.reduce((count, buffer) => count + buffer.length, 0);
  if (!total) return;
  const merged = new Float32Array(total);
  let offset = 0;
  for (const buffer of buffers) {
    merged.set(buffer, offset);
    offset += buffer.length;
  }
  const jobId = String(++_nextIdentity);
  const eligible = <Value>(registration: Registration<Value>): boolean =>
    registration.listener !== null && registration.scope === owner.scope &&
    (owner.scope === undefined || registration.owner === owner);
  const job: PendingJob = {
    session, owner, jobId, sequence: 0, final: false,
    transcripts: new Set([..._transcriptListeners].filter(eligible)),
    processing: new Set([..._transcribingListeners].filter(eligible)),
  };
  _jobs.set(jobId, job);
  owner.jobs.add(jobId);
  for (const registration of job.transcripts) registration.jobs.add(jobId);
  for (const registration of job.processing) registration.jobs.add(jobId);
  for (const registration of [...job.processing]) _updateProcessing(registration);
  if (!owner.active || _session !== session || _jobs.get(jobId) !== job) return;
  const request: TransformersTranscribeRequest = {
    type: 'transcribe', captureId: owner.captureId, jobId,
    samples: merged, sampleRate: SAMPLE_RATE,
  };
  if (session.model === null) {
    // BF-1011: init has not been posted; hold the request so transcribe never precedes it.
    if (session.queue.length >= MAX_QUEUED_BEFORE_INIT) {
      _settleJob(job);
      console.warn('Local STT is still resolving its model and the queue is full; the job was settled without recognized text.');
      return;
    }
    session.queue.push({ job, request });
    return;
  }
  try {
    session.worker.postMessage(request, [merged.buffer]);
  } catch {
    _settleJob(job);
    console.warn('Local STT dispatch failed; the job was settled without recognized text.');
  }
}

function _buildTapHandler(owner: Engaged): PcmTapHandler {
  return {
    onFrame(frame, sampleRate) {
      if (!owner.active || sampleRate !== SAMPLE_RATE || !(frame instanceof Float32Array) || !frame.length) return;
      if (!owner.speaking) {
        owner.preroll.push(new Float32Array(frame));
        owner.prerollCount += frame.length;
        while (owner.prerollCount > PREROLL_SAMPLES) {
          const first = owner.preroll[0];
          const excess = owner.prerollCount - PREROLL_SAMPLES;
          if (first.length <= excess) {
            owner.preroll.shift();
            owner.prerollCount -= first.length;
          } else {
            owner.preroll[0] = first.slice(excess);
            owner.prerollCount -= excess;
          }
        }
        return;
      }
      const count = Math.min(frame.length, MAX_UTTERANCE_SAMPLES - owner.ringSampleCount);
      if (!count) return;
      owner.ringBuffers.push(frame.slice(0, count));
      owner.ringSampleCount += count;
    },
    onSpeechStart() {
      if (!owner.active || owner.speaking) return;
      owner.speaking = true;
      owner.ringBuffers = owner.preroll;
      owner.ringSampleCount = owner.prerollCount;
      owner.preroll = [];
      owner.prerollCount = 0;
    },
    onSpeechEnd() {
      if (!owner.active) return;
      owner.preroll = [];
      owner.prerollCount = 0;
      if (!owner.speaking) return;
      owner.speaking = false;
      const buffers = owner.ringBuffers;
      owner.ringBuffers = [];
      owner.ringSampleCount = 0;
      _dispatch(owner, buffers);
    },
    onLoopStopped() {
      // BF-1032 (#1979): every sample held came from the stopped loop's microphone, so none reaches a job.
      owner.speaking = false; // the next loop's first speech opens a new utterance
      owner.ringBuffers = []; owner.ringSampleCount = 0; // an utterance in progress is dropped, not sent
      owner.preroll = []; owner.prerollCount = 0; // the pre-roll is the stopped microphone's audio too
    },
  };
}

function _isJobEvent(value: Record<string, unknown>): value is Record<string, unknown> & TransformersJobEvent {
  if (typeof value.captureId !== 'string' || !/^[A-Za-z0-9_-]{1,128}$/.test(value.captureId) ||
      typeof value.jobId !== 'string' || !/^[A-Za-z0-9_-]{1,128}$/.test(value.jobId) ||
      !Number.isSafeInteger(value.sequence) || (value.sequence as number) < 1) return false;
  return (value.type === 'transcript' && typeof value.text === 'string' && typeof value.isPartial === 'boolean') ||
    (value.type === 'transcribing' && typeof value.active === 'boolean') ||
    (value.type === 'complete' && (value.outcome === 'success' || value.outcome === 'error'));
}

function _validProgress(value: unknown): value is TransformersProgressEvent {
  if (!value || typeof value !== 'object') return false;
  const event = value as Record<string, unknown>;
  return ['initiate', 'download', 'progress', 'done', 'ready', 'error'].includes(event.status as string) &&
    ['name', 'file'].every(key => event[key] === undefined || typeof event[key] === 'string') &&
    ['loaded', 'total', 'progress'].every(key => event[key] === undefined ||
      (typeof event[key] === 'number' && Number.isFinite(event[key]) && event[key] >= 0));
}

function _failWorker(session: WorkerSession, failure: TransformersSttFailure, errorClass?: TransformersSttErrorClass): void {
  if (_session !== session) return;
  _session = null;
  session.detach();
  _cancelRetry(); // a failed session retries nothing
  // BF-1029 S3 (#1964): only an inference failure passes a class, and only one of the fixed set.
  setTransformersSttStatus(errorClass === undefined
    ? { state: 'error', model: session.model, failure }
    : { state: 'error', model: session.model, failure, errorClass });
  const owners = [..._captures.values()];
  for (const owner of owners) _cancelCapture(owner);
  _safely(() => session.worker.terminate());
  _emitProgress({ status: 'error', name: session.model ?? undefined, file: FAILURE_REASON[failure] });
}

// BF-1011 A2: byte fraction over *sized* files only. A file is sized when its first progress
// event has loaded < total, and stays sized while its total is unchanged. Files whose total grows
// with loaded (no content-length: the small JSON files) or whose only event is loaded === total
// (a cache hit) never move the fraction. Monotonic, 1% grid, at most 0.99 until the worker's ready.
function _trackLoad(session: WorkerSession, event: TransformersProgressEvent): void {
  const model = session.model;
  if (_session !== session || model === null) return;
  if (event.status === 'ready') {
    // The library sends its own ready (no name) before the worker's; only the worker's names the model.
    if (event.name === model) _publishReady(session, model);
    return;
  }
  if (getTransformersSttStatus().state !== 'loading') return;
  const { file, loaded, total } = event;
  if (event.status !== 'progress' || typeof file !== 'string' ||
      loaded === undefined || total === undefined || total <= 0) return;
  const entry = session.files.get(file);
  if (entry === undefined) {
    if (session.files.size >= MAX_TRACKED_FILES) return;
    if (loaded >= total) {
      session.files.set(file, 'unsized');
      return;
    }
    session.files.set(file, { loaded, total });
  } else if (entry === 'unsized') {
    return;
  } else if (entry.total !== total) {
    session.files.set(file, 'unsized');
  } else {
    entry.loaded = Math.min(Math.max(entry.loaded, loaded), total);
  }
  let sumLoaded = 0;
  let sumTotal = 0;
  for (const value of session.files.values()) {
    if (value === 'unsized') continue;
    sumLoaded += value.loaded;
    sumTotal += value.total;
  }
  if (sumTotal === 0) return; // no sized file left: keep the last values (null and 0 if none yet)
  const next = Math.min(0.99, Math.max(session.fraction ?? 0, Math.floor((sumLoaded / sumTotal) * 100) / 100));
  // BF-1029: a joining file changes the size even while it stalls the fraction.
  if (next === session.fraction && sumTotal === session.bytes) return;
  session.fraction = next;
  session.bytes = sumTotal;
  _publishLoading(session, model);
}

function _wireWorker(session: WorkerSession): void {
  const message = (event: MessageEvent): void => {
    if (_session !== session || !event.data || typeof event.data !== 'object') return;
    const msg = event.data as Record<string, unknown>;
    if (msg.type === 'progress' && _validProgress(msg.event)) {
      if (msg.event.status === 'error') {
        _failWorker(session, 'load-failed');
        return;
      }
      _emitProgress(msg.event);
      _trackLoad(session, msg.event);
      return;
    }
    if (!_isJobEvent(msg)) return;
    if (msg.type === 'complete' && msg.reason === 'inference') {
      // BF-1011 A1: the pipeline threw. The measured failure leaves the ONNX session dead for
      // every later job, so the worker is retired whichever job it was; the next arm retries
      // with a fresh worker for the configured model. BF-1029 S3: a class outside the fixed set is dropped.
      _failWorker(session, 'inference-failed', isSttErrorClass(msg.errorClass) ? msg.errorClass : undefined);
      return;
    }
    const job = _jobs.get(msg.jobId);
    if (!job || job.session !== session || !job.owner.active ||
        job.owner.captureId !== msg.captureId || msg.sequence <= job.sequence) return;
    job.sequence = msg.sequence;
    if (msg.type === 'complete') {
      _settleJob(job);
    } else if (msg.type === 'transcript' && !job.final) {
      if (!msg.isPartial) job.final = true;
      if (msg.isPartial && job.owner.scope !== undefined) return;
      if (!msg.text.trim() && job.owner.scope === undefined) return;
      const recipients = [...job.transcripts].filter(registration => registration.jobs.has(job.jobId));
      for (const registration of recipients) {
        if (_session !== session) break;
        if (job.owner.scope !== undefined && (!job.owner.active || _jobs.get(job.jobId) !== job)) break;
        const listener = registration.listener;
        if (listener) _safely(() => listener(msg.text));
      }
    }
  };
  const failure = (): void => _failWorker(session, 'worker-failed');
  session.worker.addEventListener('message', message);
  session.worker.addEventListener('error', failure);
  session.worker.addEventListener('messageerror', failure);
  session.detach = () => {
    session.worker.removeEventListener('message', message);
    session.worker.removeEventListener('error', failure);
    session.worker.removeEventListener('messageerror', failure);
  };
}

/**
 * BF-1029 slice 2 (#1964): load the configured model with no capture, so the first arm after it only listens.
 * Starts a worker when none is resident and re-reads the configured model, as an arm does: a session with no
 * model yet loads the model the read names, and one whose model differs from the read's is replaced when no job
 * is pending on it, now rather than at the next arm (BF-1112, #2034 F244). A failed model is not retried here;
 * an explicit arm retries it, as the failure text says. Registered with ./speechModelPreload, which
 * ProfileChatTab calls when a call opens.
 */
function _preloadModel(): void {
  if (getTransformersSttStatus().state === 'error') return; // only an explicit arm retries a failure (BF-1011)
  if (_session === null) _createSession(_knownModel);
  void _resolveConfiguredModel(); // BF-1029 S2: the call open reads the vessel, as an arm does
}

registerSpeechModelPreloader(_preloadModel);

/**
 * Arm the legacy domain, or the supplied optional capture scope.
 * Repeated active calls are idempotent. A scoped return cancels only its
 * captured generation; an unscoped return keeps legacy disarm semantics.
 *
 * BF-320: the Worker + whisper pipeline is created ONCE per page
 * lifetime and reused across arm/disarm cycles. Subsequent arm calls
 * only re-subscribe the PCM tap; the model stays resident. BF-1011:
 * a new arm also re-reads the configured model; a resident worker whose
 * model differs from the read's is retired and replaced when no job is
 * pending on it (BF-1112, #2034 F244), and a failed one is replaced.
 */
export function armTransformersStt(scope?: TransformersCaptureScope): () => void {
  if (scope !== undefined && typeof scope !== 'symbol') throw new TypeError('Capture scope must be a symbol.');
  const existing = _captures.get(scope);
  if (existing) return scope === undefined ? disarmTransformersStt : () => _cancelCapture(existing);
  const owner: Engaged = {
    captureId: String(++_nextIdentity), scope, active: true, speaking: false,
    unsubscribe: () => {}, ringBuffers: [], ringSampleCount: 0,
    preroll: [], prerollCount: 0, jobs: new Set(),
  };
  _captures.set(scope, owner);
  if (scope !== undefined) {
    for (const registration of _transcriptListeners) {
      if (registration.scope === scope && registration.owner === null) registration.owner = owner;
    }
    for (const registration of _transcribingListeners) {
      if (registration.scope === scope && registration.owner === null) registration.owner = owner;
    }
  }
  try {
    if (!_session) _createSession(_knownModel);
    if (owner.active) {
      const unsubscribe = subscribePcm(_buildTapHandler(owner));
      if (owner.active) owner.unsubscribe = unsubscribe;
      else _safely(unsubscribe);
    }
  } catch (error) {
    _cancelCapture(owner);
    throw error;
  }
  // BF-1011: a new owner re-reads the hot-reloadable configured model; a
  // resident worker may switch to it, or an awaiting one gets its first init.
  void _resolveConfiguredModel();
  return scope === undefined ? disarmTransformersStt : () => _cancelCapture(owner);
}

/**
 * Idempotently cancel only the legacy capture domain and its pending jobs.
 * Explicitly scoped captures and the resident worker/model remain active.
 * An accepted legacy reply still reaches its already-eligible live siblings.
 * Use terminateTransformersStt for page-level teardown of every domain.
 */
export function disarmTransformersStt(): void {
  const owner = _captures.get(undefined);
  if (owner) _cancelCapture(owner);
}

/**
 * Fence the current worker and cancel every capture domain immediately.
 * Request graceful shutdown, then terminate that exact worker after 250 ms.
 * Wired to pagehide; a newly armed replacement is independent.
 */
export function terminateTransformersStt(): void {
  const session = _session;
  if (session) _retireSession(session);
  setTransformersSttStatus(IDLE);
  for (const owner of [..._captures.values()]) _cancelCapture(owner);
}

function _subscribe<Value>(
  registrations: Set<Registration<Value>>, listener: (value: Value) => void,
  scope?: TransformersCaptureScope, settledValue?: Value,
): () => void {
  if (typeof listener !== 'function') throw new TypeError('Capture listener must be a function.');
  if (scope !== undefined && typeof scope !== 'symbol') throw new TypeError('Capture scope must be a symbol.');
  const registration: Registration<Value> = {
    scope, listener, owner: scope === undefined ? null : _captures.get(scope) ?? null,
    jobs: new Set(), processing: false,
  };
  registrations.add(registration);
  return () => {
    registrations.delete(registration);
    for (const jobId of registration.jobs) {
      const job = _jobs.get(jobId);
      job?.transcripts.delete(registration as unknown as Registration<string>);
      job?.processing.delete(registration as unknown as Registration<boolean>);
    }
    const notify = registration.processing ? registration.listener : null;
    _releaseRegistration(registration);
    if (notify && settledValue !== undefined) _safely(() => notify(settledValue));
  };
}

/** Subscribe to future jobs in the legacy domain or one optional scope.
 * Scoped listeners receive final text only; legacy listeners retain partials.
 * Registrations never inherit an already-dispatched job. Returns unsubscribe.
 */
export function onTransformersTranscript(listener: TranscriptListener, scope?: TransformersCaptureScope): () => void {
  return _subscribe(_transcriptListeners, listener, scope);
}

/** Subscribe to pending-job state in the legacy domain or one optional scope.
 * Dispatch/completion drive this aggregate, not worker transcribing booleans.
 * Unsubscribing an active registration emits one terminal false.
 */
export function onTransformersTranscribing(listener: TranscribingListener, scope?: TransformersCaptureScope): () => void {
  return _subscribe(_transcribingListeners, listener, scope, false);
}

/**
 * Subscribe to first-load model download progress. Listeners receive
 * the transformers.js progress event shape verbatim — see the type for
 * the discriminated status field.
 */
export function onTransformersProgress(listener: ProgressListener): () => void {
  _progressListeners.add(listener);
  return () => {
    _progressListeners.delete(listener);
  };
}

// BF-320: tear down the resident worker on page unload so the model
// doesn't keep its WebGPU/wasm allocations alive past the page lifetime.
// BF-1126: on pagehide, because a page that asks on beforeunload may stay.
// Guarded for SSR / non-browser test environments without a real window.
if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
  window.addEventListener('pagehide', () => {
    try { terminateTransformersStt(); } catch { /* Tier-2 */ }
  });
}
