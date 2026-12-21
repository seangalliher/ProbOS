/**
 * AD-733c-7-5 — Browser-side voice-activity detection loop.
 *
 * Opens a dedicated ``getUserMedia({audio: true})`` stream (no shared
 * mic-tap exists in the codebase: ``wakeWord.ts`` uses the
 * ``SpeechRecognition`` transcript API; ``useCameraStream`` requests
 * ``audio: false`` explicitly). Chunks PCM frames at 16 kHz / 30 ms,
 * feeds each frame to a ``VadSession`` (created via
 * ``createVadSession`` from ``silero-vad.ts``), and POSTs to
 * ``/api/perception/voice-activity`` when sustained speech is detected
 * above the configured ``vad_min_speech_duration_ms`` floor.
 *
 * **Privacy invariant (AD-733c-7).** Audio bytes NEVER leave the
 * browser. The POST body carries ONLY ``{agent?, source}`` metadata.
 * Tests assert by string-matching on the captured request body — see
 * ``__tests__/voiceActivity.test.ts``.
 *
 * Honest-degrade paths:
 *
 * - ``createVadSession()`` returns ``null`` (runtime or model absent) →
 *   no-op at a first start (``startVoiceActivity()`` resolves cleanly without armed state); a reopen
 *   has released the old stream, so it publishes ``failed`` ``unknown`` instead (BF-1022 A1, rule I4).
 * - ``getUserMedia`` rejects → the loop stays unarmed and the reason is published (BF-1022, ``speechMicDevice.ts``); start resolves false and nothing throws.
 * - Endpoint returns 503 (``vad_engagement_enabled=false``) → loop
 *   stops firing further POSTs for the lifetime of this session.
 */
import { createVadSession, type VadSession } from './silero-vad';
import { usePerceptionModeStore } from '../store/usePerceptionModeStore';
import {
  audioInputFingerprint,
  classifyMicError,
  loadSpeechMicChoice,
  publishSpeechMicStatus,
  setSpeechMicReopenHandler,
  type SpeechMicFailureKind,
} from './speechMicDevice';

interface VadOptions {
  /** Agent ID to engage; omit for runtime-wide engagement. */
  agent?: string;
  /** Sustained speech duration floor (ms) — backend default is 400. */
  minSpeechMs?: number;
  /** Score threshold; default 0.5 mirrors common Silero examples. */
  scoreThreshold?: number;
  /** AD-1378 S1-H (#1935): checked after getUserMedia, before anything is wired. A refusal stops
   *  the stream and leaves the loop unarmed. Absent: today's behaviour, byte for byte. */
  guard?: SpeechMicGuard;
}

/**
 * AD-1378 S1-H (#1935) — a veto on the opened speech microphone. ``check`` sees the stream
 * ``getUserMedia`` returned and answers whether speech capture may arm on it (it may be async:
 * the hearing state is read from the vessel). ``released`` is called when the loop stops.
 * Both receive the owner of the startup they belong to: a check whose owner is no longer current
 * publishes nothing, and a release clears only what that owner published.
 */
export interface SpeechMicOwner {
  current(): boolean;
}

export interface SpeechMicGuard {
  check(stream: MediaStream, owner?: SpeechMicOwner): Promise<boolean>;
  released(owner?: SpeechMicOwner): void;
}

/**
 * AD-705a — PCM tap handler. Subscribers receive raw 16 kHz PCM frames
 * from the existing VAD loop (zero overhead when no subscribers exist).
 * ``onSpeechStart`` / ``onSpeechEnd`` fire on VAD score crossings so a
 * downstream STT consumer can window utterances without opening a
 * second mic stream (DRY per the AD-705a Architect decision).
 *
 * Privacy invariant (AD-733c-7, extended by AD-705a): PCM tap consumers
 * MUST process frames in-browser only. Audio bytes NEVER leave the
 * browser — the tap is internal-only.
 */
export interface PcmTapHandler {
  /** AD-760: ``score`` is the Silero VAD probability for this frame
   *  (0..1), or ``undefined`` when the score isn't available (e.g.
   *  fan-out happened before scoring). Existing subscribers may ignore
   *  the new arg — the signature is backward-compatible. */
  onFrame(frame: Float32Array, sampleRate: number, score?: number): void;
  onSpeechStart?(now: number): void;
  onSpeechEnd?(now: number): void;
  /** BF-1025 S1 (#1959): the sustained silence (ms) this subscriber needs before ``onSpeechEnd``.
   *  The end of speech is one event for every subscriber, so the tap waits for the longest any
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. BF-1025 S2b-1: read
   *  at each silent frame of a pause after the first, which only starts the silence clock, so a getter's
   *  change applies at the next such frame. */
  speechEndHangoverMs?: number;
  /** BF-1025 S2b-1 (#1959): ``true`` at the frame that starts the silence clock (a pause in speech began);
   *  ``false`` at the frame of speech that resumes before the pause reaches the hangover. A pause that reaches
   *  the hangover ends with ``onSpeechEnd``, and a stopped loop with ``onLoopStopped``: neither tells ``false``. */
  onPauseChange?(pausing: boolean, now: number): void;
  /** BF-1032 (#1979): the loop was stopped by ``stopVoiceActivity``. Every sample this subscriber holds came
   *  from the stopped loop's microphone: drop it, an utterance in progress included, and dispatch nothing.
   *  No ``onSpeechEnd`` follows for that utterance; the next loop's first speech frame fires ``onSpeechStart``.
   *  Told once per stop that releases a running loop or a pending startup, after the release. A device
   *  reopen is not a stop: it closes the utterance with ``onSpeechEnd`` instead. */
  onLoopStopped?(): void;
}

const SAMPLE_RATE = 16000;
const FRAME_SAMPLES = 480; // 30 ms @ 16 kHz

// Module-scoped subscribers — populated only when the AD-705a STT path
// (or any other consumer) is armed. Empty set = zero overhead.
const _pcmSubscribers: Set<PcmTapHandler> = new Set();
// BF-316: silence hangover for onSpeechEnd. Normal speech has natural
// sub-threshold micro-pauses between syllables (Silero score dips below
// 0.5 momentarily between e.g. "Hello" and "Ezri"). The prior code fired
// onSpeechEnd on the FIRST sub-threshold frame (~30 ms), which ended the
// utterance mid-word and shipped clipped audio to whisper. Industry
// pattern (e.g. @ricky0123/vad-web): require sustained silence for ~700 ms
// before declaring end-of-utterance. We track the timestamp of the first
// sub-threshold frame after speech began and only fire onSpeechEnd after
// the hangover elapses. Any new above-threshold frame resets the timer.
const SILENCE_HANGOVER_MS = 700;
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
const SPEECH_END_HANGOVER_MAX_MS = 5000;
/** BF-1091 (#2034 F250): set once reading a subscriber's ``speechEndHangoverMs`` has thrown, so the failure is reported
 *  once per page and not at each silent frame. */
let _hangoverReadFailureReported = false;
function _speechEndHangoverMs(): number {
  let hangover = SILENCE_HANGOVER_MS;
  for (const handler of _pcmSubscribers) {
    let asked: number | undefined;
    try {
      asked = handler.speechEndHangoverMs;
    } catch (err) {
      // Log-and-degrade, once per page: a getter that throws must not cost every subscriber the end of speech. The
      // subscriber asks nothing at this frame, so the others' asks, or 700 ms, decide.
      if (!_hangoverReadFailureReported) {
        _hangoverReadFailureReported = true;
        console.warn('[voice] BF-1091: the asked pause of a voice-activity tap subscriber could not be read; the tap skips that ask and still ends speech.', err);
      }
      continue; // BF-1091 (#2034 F250): this subscriber asks nothing at this frame
    }
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
}

/** BF-1025 S2b-1 (#1959): set once a pause observer has thrown, so the failure is reported once per page. */
let _pauseObserverFailureReported = false;

/** BF-1025 S2b-1 (#1959): tells every subscriber that a pause in speech began or ended (``onPauseChange``). */
function _tellPause(loop: LoopState, pausing: boolean, now: number): void {
  for (const handler of _pcmSubscribers) {
    if (_loopStale(loop)) return;
    try {
      handler.onPauseChange?.(pausing, now);
    } catch (err) {
      // Log-and-degrade, once per page: an observer of pauses cannot change the speech boundaries, and an
      // observer that throws may throw again at later pauses.
      if (!_pauseObserverFailureReported) {
        _pauseObserverFailureReported = true;
        console.warn('[voice] BF-1025: a pause observer of the voice-activity tap failed; the speech boundaries go on.', err);
      }
    }
  }
}

interface LoopState {
  stream: MediaStream | null;
  audioCtx: AudioContext | null;
  session: VadSession | null;
  active: boolean;
  // 503 latch: once the endpoint says "off", stop firing for this session.
  endpointOff: boolean;
  // Pending speech window: how long we've been above threshold.
  speechStartedAt: number | null;
  options: {
    agent: string | undefined;
    minSpeechMs: number;
    scoreThreshold: number;
  };
  // Bookkeeping for the next-tick scheduler when we are not using an
  // AudioWorklet (jsdom path).
  pendingTimer: ReturnType<typeof setTimeout> | null;
  // BF-308: production capture chain — null in jsdom / test pumps.
  source: MediaStreamAudioSourceNode | null;
  workletNode: AudioWorkletNode | null;
  // AD-1378 S1-H: the guard this loop was armed under, told when the loop stops.
  guard: SpeechMicGuard | null;
  guardOwner: SpeechMicOwner;
  // BF-1022: removes the open track's 'ended' listener.
  untrack: (() => void) | null;
  // BF-1032 (#1979): the PCM tap's speech-boundary state belongs to the loop that heard it, so a new loop
  // starts with no utterance open and no silence clock running.
  tapSpeaking: boolean;
  tapSilenceStartAt: number | null;
}

let _state: LoopState | null = null;

// A loop that was stopped, replaced or latched off takes no further step of the frame it issued.
function _loopStale(loop: LoopState): boolean {
  return loop !== _state || !loop.active || loop.endpointOff;
}

/**
 * Internal: drive a single frame through the pipeline. Exported as a
 * test seam so vitest can pump frames deterministically without an
 * actual ``MediaStream``.
 */
export async function _processFrame(buffer: Float32Array, now: number = Date.now()): Promise<void> {
  const loop = _state;
  if (!loop || !loop.active || !loop.session) return;
  if (loop.endpointOff) return;
  // The loop that issued this frame may have been stopped, replaced or latched off while the score
  // was pending: such a frame is discarded, and nothing below may touch a loop other than ``loop``.
  let score: number;
  try {
    score = await loop.session.score(buffer);
  } catch (error) {
    if (_loopStale(loop)) return;
    throw error;
  }
  if (_loopStale(loop)) return;
  // AD-705a PCM tap — fan out the raw frame to any subscribers after
  // scoring so AD-760's barge-in detector receives the per-frame
  // Silero score without re-running the model. Subscribers cannot
  // influence the VAD scoring path; the score arg is optional so
  // pre-AD-760 subscribers (e.g. whisperStt) continue to ignore it.
  if (_pcmSubscribers.size > 0) {
    for (const handler of _pcmSubscribers) {
      if (_loopStale(loop)) return;
      try {
        handler.onFrame(buffer, SAMPLE_RATE, score);
      } catch {
        // Tier-2: subscriber errors are non-actionable; the VAD path
        // continues regardless.
      }
    }
  }
  // A handler may have stopped the loop: the rest of this frame is dropped.
  if (_loopStale(loop)) return;
  // AD-705a speech-boundary fan-out: track threshold crossings
  // independently of the main loop's sustained-speech window so STT
  // consumers can window utterances at the same cadence Silero hears
  // them.
  if (_pcmSubscribers.size > 0) {
    const aboveThreshold = score >= loop.options.scoreThreshold;
    if (aboveThreshold && !loop.tapSpeaking) {
      loop.tapSpeaking = true;
      loop.tapSilenceStartAt = null;
      for (const handler of _pcmSubscribers) {
        if (_loopStale(loop)) return;
        try {
          handler.onSpeechStart?.(now);
        } catch {
          // Tier-2.
        }
      }
    } else if (aboveThreshold && loop.tapSpeaking) {
      // BF-316: ANY new above-threshold frame during speech resets the
      // silence-hangover timer. This lets micro-pauses between syllables
      // pass without ending the utterance.
      const resumed = loop.tapSilenceStartAt !== null;
      loop.tapSilenceStartAt = null;
      if (resumed) _tellPause(loop, false, now); // BF-1025 S2b-1 (#1959): speech resumed inside the hangover, so the pause is over
    } else if (!aboveThreshold && loop.tapSpeaking) {
      // BF-316: don't fire onSpeechEnd until the silence has been
      // sustained for SILENCE_HANGOVER_MS. The first sub-threshold
      // frame just starts the clock.
      if (loop.tapSilenceStartAt === null) {
        loop.tapSilenceStartAt = now;
        _tellPause(loop, true, now); // BF-1025 S2b-1 (#1959): a pause in speech began at this frame
      } else if (now - loop.tapSilenceStartAt >= _speechEndHangoverMs()) {
        loop.tapSpeaking = false;
        loop.tapSilenceStartAt = null;
        for (const handler of _pcmSubscribers) {
          if (_loopStale(loop)) return;
          try {
            handler.onSpeechEnd?.(now);
          } catch {
            // Tier-2.
          }
        }
      }
    }
  }
  if (_loopStale(loop)) return;
  if (score >= loop.options.scoreThreshold) {
    if (loop.speechStartedAt === null) {
      loop.speechStartedAt = now;
      return;
    }
    const heldFor = now - loop.speechStartedAt;
    if (heldFor >= loop.options.minSpeechMs) {
      // Fire once; reset the window so the next event needs to re-arm.
      loop.speechStartedAt = null;
      await _emitSpeechEvent(loop);
    }
  } else {
    loop.speechStartedAt = null;
  }
}

async function _emitSpeechEvent(loop: LoopState): Promise<void> {
  // Update the local Zustand slice immediately so the SPEECH badge
  // flashes regardless of the network round-trip outcome (honest UX —
  // the browser heard the speech even if the backend is offline).
  try {
    usePerceptionModeStore.getState().noteSpeechEvent();
  } catch {
    // Tier-2: missing setter (unit-test seam without the store) is
    // never fatal — the network POST is the load-bearing side effect.
  }
  // A store subscriber of the note may have stopped the loop.
  if (_loopStale(loop)) return;
  const body: Record<string, string> = { source: 'vad' };
  if (loop.options.agent) body.agent = loop.options.agent;
  try {
    const resp = await fetch('/api/perception/voice-activity', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (resp.status === 503) {
      loop.endpointOff = true;
    }
  } catch {
    // Tier-2: transient network failure — keep the loop armed. The
    // next sustained speech event will retry.
  }
}

function _scheduleNextTick(): void {
  if (!_state || !_state.active) return;
  if (!_state.audioCtx || !_state.stream) return;
  // AudioWorklet path is the production runtime; jsdom does not
  // implement it. We allow the loop to remain in the armed state with
  // no automatic frame production — tests pump frames via
  // ``_processFrame``. Production wires the worklet at first
  // ``startVoiceActivity`` call (out-of-scope for this AD's tests; the
  // worklet shim is a follow-up — see AD-733c-7-5-1).
  _state.pendingTimer = setTimeout(_scheduleNextTick, 1000);
}

/**
 * Start the voice-activity loop. Idempotent: a second call without a
 * matching ``stopVoiceActivity()`` is a no-op.
 *
 * Returns ``false`` when honest-degraded (runtime absent, mic denied,
 * etc.); returns ``true`` when armed.
 */
export function startVoiceActivity(opts: VadOptions = {}): Promise<boolean> {
  if (_state && _state.active) return Promise.resolve(true);
  // AD-1378 S1-H: a second call while a startup is pending joins it (one getUserMedia).
  if (_pending) return _pending;
  // BF-1022 (#1955): follow device changes until the matching stop.
  _ensureFollow(opts);
  return _beginStartup(opts);
}

function _beginStartup(opts: VadOptions, reopen = false): Promise<boolean> {
  const generation = ++_generation;
  if (_follow) _follow.baseline = { state: 'unknown' }; // A4 (I3): the departed stream's list describes no stream now
  const startup: Promise<boolean> = _startup(opts, generation, reopen).finally(() => {
    if (_pending === startup) _pending = null;
  });
  _pending = startup;
  return startup;
}

// AD-1378 S1-H: ``stopVoiceActivity`` bumps the generation; a startup that finds its own
// generation stale after an ``await`` releases what it acquired and returns false.
let _generation = 0;
let _pending: Promise<boolean> | null = null;

// BF-1022 (#1955): device follow. The loop reopens on the current device when the open track ends, or
// when the audio-input list changes while it follows the system default (or a missing choice): read on
// devicechange and on a focus or visibility return, because Chrome fires no devicechange when the OS
// default changes. One reopen per burst, never mid-utterance unless the track ended or
// REOPEN_DEFER_MAX_MS (8 s) has passed, at most AUTO_REOPEN_LIMIT automatic reopens per window, and the
// same startup (so the hearing guard runs again).
const DEVICE_CHANGE_DEBOUNCE_MS = 500;
const REOPEN_DEFER_POLL_MS = 250;
const REOPEN_DEFER_MAX_MS = 8000;
const AUTO_REOPEN_LIMIT = 3;
const AUTO_REOPEN_WINDOW_MS = 30_000;

type LastOutcome = SpeechMicFailureKind | 'refused' | null;

/** A4 (I3): the input list as of the open of the current stream (or of its failed attempt). Only a startup makes it known:
 *  ``unknown`` when it begins, ``reading`` once its getUserMedia attempt settles and its read starts, then ``known`` or
 *  ``unknown`` when the read answers; a release turns ``reading`` into ``unknown`` (A5). A look never writes it. */
type Baseline = { state: 'known'; list: string } | { state: 'reading' } | { state: 'unknown' };

interface Follow {
  opts: VadOptions;
  timer: ReturnType<typeof setTimeout> | null;
  trackEnded: boolean;
  sawDeviceChange: boolean;
  deviceChanges: number; // A4 (I3): devicechange events, counted; focus, visibility, ended and look-agains are not
  reopenDue: boolean;
  deferredSince: number | null;
  attempts: number[];
  stopped: boolean;
  baseline: Baseline;
  lastFailure: LastOutcome;
  missingChoiceId: string | null;
  detach: () => void;
}

let _follow: Follow | null = null;

function _ensureFollow(opts: VadOptions): void {
  if (_follow) return;
  const md = (globalThis as any).navigator?.mediaDevices;
  const win = (globalThis as any).window;
  const doc = (globalThis as any).document;
  const onDeviceChange = (): void => _scheduleReopen('devicechange');
  const onFocus = (): void => _scheduleReopen('focus');
  const onVisibility = (): void => {
    if (doc?.visibilityState === 'visible') _scheduleReopen('focus');
  };
  if (md && typeof md.addEventListener === 'function') md.addEventListener('devicechange', onDeviceChange);
  if (win && typeof win.addEventListener === 'function') win.addEventListener('focus', onFocus);
  if (doc && typeof doc.addEventListener === 'function') doc.addEventListener('visibilitychange', onVisibility);
  _follow = {
    opts, timer: null, trackEnded: false, sawDeviceChange: false, deviceChanges: 0, reopenDue: false, deferredSince: null,
    attempts: [], stopped: false, baseline: { state: 'unknown' }, lastFailure: null, missingChoiceId: null,
    detach: () => {
      if (md && typeof md.removeEventListener === 'function') md.removeEventListener('devicechange', onDeviceChange);
      if (win && typeof win.removeEventListener === 'function') win.removeEventListener('focus', onFocus);
      if (doc && typeof doc.removeEventListener === 'function') doc.removeEventListener('visibilitychange', onVisibility);
    },
  };
  setSpeechMicReopenHandler(() => _reopenNow('captain'));
}

function _endFollow(): void {
  const follow = _follow;
  if (!follow) return;
  _follow = null;
  if (follow.timer !== null) clearTimeout(follow.timer);
  follow.detach();
  setSpeechMicReopenHandler(null);
}

function _scheduleReopen(reason: 'devicechange' | 'focus' | 'ended'): void {
  const follow = _follow;
  if (!follow) return;
  if (reason === 'ended') follow.trackEnded = true;
  if (reason === 'devicechange') {
    follow.sawDeviceChange = true;
    follow.deviceChanges += 1; // A4 (I3): a list change the open in progress may not have answered
  }
  // A reopen is already due and its deferral poll keeps the 8 s limit: a new debounce would restart the
  // wait. The flags stay recorded and the reopen answers them. A track that ended still replaces the poll:
  // its look reopens at once, without waiting for the end of speech.
  if (follow.reopenDue && reason !== 'ended') return;
  _setFollowTimer(follow, DEVICE_CHANGE_DEBOUNCE_MS, () => { void _considerReopen(follow); });
}

/** The follow's one timer, a debounced look or a deferral poll: a new one always replaces the old (A1, I1). */
function _setFollowTimer(follow: Follow, ms: number, run: () => void): void {
  if (follow.timer !== null) clearTimeout(follow.timer); // one timer at a time
  follow.timer = setTimeout(() => { follow.timer = null; run(); }, ms);
}

/** A4 (I3): the baseline is the input list as of the open. ``_startup`` starts this read when its getUserMedia attempt
 *  settles (the exact-id call, or the fallback after it; opened or failed); the baseline is ``reading`` until it answers or a release makes it ``unknown`` (A5).
 *  The answer is the known baseline only if the startup is still the current one, the read returned a list and no
 *  devicechange arrived from just before its first getUserMedia call to the answer; otherwise the baseline is unknown.
 *  A stale startup touches nothing. */
async function _recordBaseline(generation: number, deviceChanges: number): Promise<void> {
  const follow = _follow;
  if (!follow || _generation !== generation) return;
  follow.baseline = { state: 'reading' };
  const fingerprint = await audioInputFingerprint();
  if (_follow !== follow || _generation !== generation) return; // a newer startup or a release (a stop, or the limit giving up a dead stream) owns the baseline now
  follow.baseline = follow.deviceChanges === deviceChanges && fingerprint !== null ? { state: 'known', list: fingerprint } : { state: 'unknown' };
}

/** A4 (I3): whether the input list changed since the open. A known baseline is compared with the look's own read; while
 *  the baseline is being read, or when the look could not read the list, only a devicechange counts; an unknown baseline
 *  counts as a change, so a look certifies a stream only by a known baseline equal to the current list. */
function _listChanged(baseline: Baseline, fingerprint: string | null, sawChange: boolean): boolean {
  if (fingerprint === null || baseline.state === 'reading') return sawChange;
  if (baseline.state === 'unknown') return true; // fail-closed: at most one reopen, under the limit
  return fingerprint !== baseline.list;
}

function _trackEnded(): boolean {
  const track = _state?.stream?.getAudioTracks?.()[0];
  return Boolean(_state?.active) && track?.readyState === 'ended';
}

/** Whether to reopen: the track ended; or the stream is not open after a retryable failure and the input
 *  list changed; or the stream follows the default (or a missing choice) and the list changed. */
function _shouldReopen(state: { ended: boolean; open: boolean; listChanged: boolean; lastFailure: LastOutcome; onChoice: boolean }): boolean {
  if (state.ended) return true;
  if (!state.open) return state.listChanged && state.lastFailure !== null && state.lastFailure !== 'denied' && state.lastFailure !== 'unsupported';
  if (state.onChoice) return false; // on the chosen device: only its end reopens it
  return state.listChanged;
}

async function _considerReopen(follow: Follow): Promise<void> {
  if (_follow !== follow) return;
  if (_pending) {
    _scheduleReopen('focus'); // a startup is running: look again after it
    return;
  }
  const ended = follow.trackEnded || _trackEnded();
  const sawChange = follow.sawDeviceChange;
  follow.trackEnded = false;
  follow.sawDeviceChange = false;
  const generation = _generation;
  const fingerprint = await audioInputFingerprint();
  if (_follow !== follow) return;
  if (_pending !== null || _generation !== generation) {
    // A1 (I2): the generation moved during the read: a startup began, pending or already finished (the
    // Captain's reopen, or a start), or a release ran (the limit gave up a dead stream). This look's reasons
    // were gathered for the old stream, so they are dropped: look again later, as before the read.
    _scheduleReopen('focus');
    return;
  }
  const listChanged = _listChanged(follow.baseline, fingerprint, sawChange); // A4 (I3): a look never writes the baseline
  const onChoice = loadSpeechMicChoice() !== null && follow.missingChoiceId === null;
  const open = Boolean(_state?.active);
  if (!follow.reopenDue && !_shouldReopen({ ended, open, listChanged, lastFailure: follow.lastFailure, onChoice })) return;
  follow.reopenDue = true;
  _reopenWhenQuiet(follow, ended);
}

function _reopenWhenQuiet(follow: Follow, ended: boolean): void {
  if (_follow !== follow) return;
  if (!ended && _state?.tapSpeaking === true) {
    follow.deferredSince ??= Date.now();
    if (Date.now() - follow.deferredSince < REOPEN_DEFER_MAX_MS) {
      _setFollowTimer(follow, REOPEN_DEFER_POLL_MS, () => _reopenWhenQuiet(follow, false));
      return;
    }
  }
  _reopenNow('auto');
}

/** An automatic reopen is allowed while fewer than AUTO_REOPEN_LIMIT ran in the window. At the limit a
 *  working stream stays; a dead or failed one is released and the pause is said. */
function _allowAutoReopen(follow: Follow): boolean {
  const now = Date.now();
  follow.attempts = follow.attempts.filter((at) => now - at < AUTO_REOPEN_WINDOW_MS);
  if (follow.attempts.length >= AUTO_REOPEN_LIMIT) {
    follow.stopped = true;
    if (_state?.active && !_trackEnded()) return false; // a working stream stays: only a dead one is given up
    _flushSpeechForReopen();
    _releaseLoop();
    follow.lastFailure ??= 'unknown'; // A4: the dead stream it releases is a retryable failure (section 2: a list change retries)
    const kind = follow.lastFailure !== null && follow.lastFailure !== 'refused' ? follow.lastFailure : 'unknown';
    publishSpeechMicStatus({ state: 'failed', kind, detail: 'it keeps disconnecting', stopped: true });
    return false;
  }
  follow.attempts.push(now);
  follow.stopped = false;
  return true;
}

function _reopenNow(kind: 'auto' | 'captain'): void {
  const follow = _follow;
  if (!follow) return;
  if (follow.timer !== null) {
    clearTimeout(follow.timer);
    follow.timer = null;
  }
  follow.reopenDue = false;
  follow.deferredSince = null;
  follow.trackEnded = false; // the reopen answers the reasons gathered for the old stream
  follow.sawDeviceChange = false;
  if (kind === 'captain') {
    follow.attempts = []; // the Captain's action resets the automatic limit
    follow.stopped = false;
  } else if (!_allowAutoReopen(follow)) {
    return;
  }
  _flushSpeechForReopen();
  _releaseLoop();
  publishSpeechMicStatus({ state: 'opening' }); // the old stream is released; the new open is pending
  void _beginStartup(follow.opts, true);
}

/** Before the stream is replaced, an utterance in flight is closed as captured, the way a pause closes it. */
function _flushSpeechForReopen(): void {
  const loop = _state;
  if (!loop || !loop.tapSpeaking) return;
  loop.tapSpeaking = false;
  loop.tapSilenceStartAt = null;
  const at = Date.now();
  for (const handler of [..._pcmSubscribers]) {
    try {
      handler.onSpeechEnd?.(at); // close the utterance as captured
    } catch {
      // Tier-2.
    }
  }
}

function _openFailed(failure: { kind: SpeechMicFailureKind; detail: string }): void {
  if (_follow) _follow.lastFailure = failure.kind;
  publishSpeechMicStatus({ state: 'failed', kind: failure.kind, detail: failure.detail, stopped: _follow?.stopped ?? false });
}

async function _startup(opts: VadOptions, generation: number, reopen: boolean): Promise<boolean> {
  const options = {
    agent: opts.agent,
    minSpeechMs: opts.minSpeechMs ?? 400,
    scoreThreshold: opts.scoreThreshold ?? 0.5,
  };
  const cancelled = (): boolean => generation !== _generation;
  const owner: SpeechMicOwner = { current: () => !cancelled() };
  let stream: MediaStream | null = null;
  let audioCtx: AudioContext | null = null;
  let source: MediaStreamAudioSourceNode | null = null;
  let workletNode: AudioWorkletNode | null = null;
  let session: VadSession | null = null;
  // Releases exactly what this startup has acquired so far; ``guardAnswered`` is set once the
  // guard's check has returned, so a cancelled startup tells the guard it no longer holds the mic.
  const abandon = (guardAnswered: boolean): false => {
    try {
      source?.disconnect();
    } catch {
      // Tier-2.
    }
    try {
      if (workletNode) {
        workletNode.port.onmessage = null;
        workletNode.disconnect();
      }
    } catch {
      // Tier-2.
    }
    try {
      stream?.getTracks().forEach((t) => t.stop());
    } catch {
      // Tier-2: track.stop() throwing during teardown is non-actionable.
    }
    try {
      void audioCtx?.close();
    } catch {
      // Tier-2: closing an already-closed context throws.
    }
    try {
      session?.destroy();
    } catch {
      // Tier-2.
    }
    if (guardAnswered) {
      try {
        opts.guard?.released(owner);
      } catch {
        // Tier-2: a guard that throws must not keep the startup from releasing.
      }
    }
    return false;
  };
  session = await createVadSession();
  if (!session) {
    // BF-1022 A1 (I4): a reopen has already released the old stream, so the failure is said. A first start
    // without the detector stays the silent honest degrade it was.
    if (reopen && !cancelled()) _openFailed({ kind: 'unknown', detail: 'the speech detector did not load' });
    return false;
  }
  if (cancelled()) return abandon(false);
  publishSpeechMicStatus({ state: 'opening' });
  // BF-1022: the Captain's per-browser choice, by exact id; a missing one falls back to the default and says so.
  const choice = loadSpeechMicChoice();
  let missingChoice: string | null = null;
  const changesAtOpen = _follow?.deviceChanges ?? 0; // A4 (I3): a devicechange from here on may postdate the open
  try {
    const md = (globalThis as any).navigator?.mediaDevices;
    if (!md || typeof md.getUserMedia !== 'function') {
      session.destroy();
      _openFailed({ kind: 'unsupported', detail: '' });
      return false;
    }
    // AD-760: enable echo cancellation, noise suppression, and AGC on
    // the conversation pipeline's single getUserMedia call. First-line
    // defense against TTS bleed driving false barge-ins.
    const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
    try {
      stream = await md.getUserMedia({ audio: choice !== null ? { ...audio, deviceId: { exact: choice.deviceId } } : audio });
    } catch (error) {
      const failure = classifyMicError(error);
      if (choice !== null && failure.kind === 'no_device' && !cancelled()) {
        stream = await md.getUserMedia({ audio });
        missingChoice = choice.label;
      } else {
        throw error;
      }
    } finally {
      void _recordBaseline(generation, changesAtOpen); // A4 (I3): the list as of the open, opened or failed
    }
  } catch (error) {
    session.destroy();
    if (!cancelled()) _openFailed(classifyMicError(error));
    return false;
  }
  if (cancelled()) return abandon(false);
  // AD-1378 S1-H (#1935): the guard sees the opened device before anything is wired. A refusal
  // (or a guard that throws) releases the microphone and leaves the loop unarmed.
  if (opts.guard) {
    let armed = false;
    try {
      armed = stream !== null && (await opts.guard.check(stream, owner));
    } catch {
      armed = false;
    }
    if (cancelled()) return abandon(true);
    if (!armed) {
      try {
        stream?.getTracks().forEach((t) => t.stop());
      } catch {
        // Tier-2: track.stop() throwing on a refused stream is non-actionable.
      }
      if (_follow) _follow.lastFailure = 'refused';
      publishSpeechMicStatus({ state: 'refused' });
      session.destroy();
      return false;
    }
  }
  // AudioContext is best-effort in jsdom; absent context still leaves the
  // loop in the "armed for ``_processFrame`` test driver" state.
  try {
    const Ctor = (globalThis as any).AudioContext
      ?? (globalThis as any).webkitAudioContext;
    if (Ctor) audioCtx = new Ctor({ sampleRate: SAMPLE_RATE });
  } catch {
    audioCtx = null;
  }
  // BF-308: wire the production PCM capture chain. The previous code
  // opened the mic + AudioContext but never connected anything, so no
  // PCM ever reached ``_processFrame`` — Silero never scored, no
  // speech_start ever fired, every downstream consumer sat forever
  // waiting for events that never came. The "follow-up shim" comment
  // from AD-733c-7-5-1 referred to this missing wiring; BF-308 ships
  // it. jsdom does not implement AudioWorklet, so addModule throws —
  // we honest-degrade to the test-pump path (``_processFrame`` direct
  // invocation) without disabling the loop.
  if (audioCtx && stream && typeof (audioCtx as any).audioWorklet?.addModule === 'function') {
    try {
      const workletUrl = (await import('./pcmCaptureWorklet.js?url')).default;
      if (cancelled()) return abandon(true);
      await (audioCtx as any).audioWorklet.addModule(workletUrl);
      if (cancelled()) return abandon(true);
      source = audioCtx.createMediaStreamSource(stream);
      workletNode = new AudioWorkletNode(audioCtx, 'pcm-capture');
      workletNode.port.onmessage = (e: MessageEvent) => {
        const frame = e.data as Float32Array;
        if (frame && frame.length > 0) {
          void _processFrame(frame);
        }
      };
      source.connect(workletNode);
      // Worklet must connect to destination for ``process()`` to be
      // pumped reliably across browsers — route through a zero-gain
      // node so no audio is actually played back. Chrome/Edge will
      // pump the worklet without this; Safari/Firefox edge-cases
      // require it. Cheap insurance.
      const muteGain = audioCtx.createGain();
      muteGain.gain.value = 0;
      workletNode.connect(muteGain);
      muteGain.connect(audioCtx.destination);
    } catch (err) {
      if (cancelled()) return abandon(true);
      // Tier-2: worklet wiring failure leaves the mic stream open + the
      // loop "armed" so test pumps still work, but production capture is
      // dead. Logged so operators can diagnose (BF-307 retro: silent
      // null is operator-hostile).
      // eslint-disable-next-line no-console
      console.warn('[voiceActivity] BF-308: failed to install PCM capture worklet — VAD will not score live audio', err);
      source = null;
      workletNode = null;
    }
  }
  // BF-1022: an ended track (unplugged, or the device was taken) reopens on the current device.
  let untrack: (() => void) | null = null;
  const opened = stream;
  const track = opened?.getAudioTracks?.()[0];
  if (track && typeof track.addEventListener === 'function') {
    const onEnded = (): void => { if (_state?.stream === opened) _scheduleReopen('ended'); };
    track.addEventListener('ended', onEnded);
    untrack = () => track.removeEventListener('ended', onEnded);
    if (track.readyState === 'ended') _scheduleReopen('ended'); // A2 (I3): it ended before its listener existed
  }
  _state = {
    stream,
    audioCtx,
    session,
    active: true,
    endpointOff: false,
    speechStartedAt: null,
    options,
    pendingTimer: null,
    source,
    workletNode,
    guard: opts.guard ?? null,
    guardOwner: owner,
    untrack,
    tapSpeaking: false,
    tapSilenceStartAt: null,
  };
  if (_follow) {
    _follow.lastFailure = null;
    _follow.missingChoiceId = missingChoice !== null && choice !== null ? choice.deviceId : null;
  }
  const label = track?.label;
  publishSpeechMicStatus({ state: 'open', label: typeof label === 'string' ? label : '', missingChoice });
  _scheduleNextTick();
  return true;
}

/**
 * Stop the loop and release the mic. Idempotent.
 */
export function stopVoiceActivity(): void {
  // BF-1022: an explicit stop ends device following and says the microphone is off.
  _endFollow();
  // BF-1032 (#1979): a stop that releases a loop or a startup tells every subscriber to drop what it holds.
  const released = _state !== null || _pending !== null;
  _releaseLoop(); // BF-1032 (#1979): released first, so a subscriber told of the stop finds no loop
  if (released) _tellLoopStopped();
  publishSpeechMicStatus({ state: 'off' });
}

/** BF-1032 (#1979): the stopped loop's samples reach no transcript. A subscriber that stops again from here
 *  finds nothing released, so no stop tells twice; one that starts a new loop keeps it. */
function _tellLoopStopped(): void {
  for (const handler of [..._pcmSubscribers]) {
    try {
      handler.onLoopStopped?.();
    } catch {
      // Tier-2: a subscriber error must not keep the others from dropping their audio.
    }
  }
}

function _releaseLoop(): void {
  // AD-1378 S1-H: cancels a pending startup as well as stopping a running loop.
  _generation += 1;
  if (_follow && _follow.baseline.state === 'reading') _follow.baseline = { state: 'unknown' }; // A5 (I3): the read in flight belongs to a startup this release made stale, so it will never answer
  _pending = null;
  if (!_state) return;
  _state.active = false;
  try {
    _state.untrack?.();
  } catch {
    // Tier-2.
  }
  if (_state.pendingTimer) {
    clearTimeout(_state.pendingTimer);
    _state.pendingTimer = null;
  }
  // BF-308: tear down the capture chain before closing the context.
  try {
    _state.source?.disconnect();
  } catch {
    // Tier-2.
  }
  try {
    if (_state.workletNode) {
      _state.workletNode.port.onmessage = null;
      _state.workletNode.disconnect();
    }
  } catch {
    // Tier-2.
  }
  try {
    _state.stream?.getTracks().forEach((t) => t.stop());
  } catch {
    // Tier-2: track.stop() throwing during teardown is non-actionable;
    // swallow so unmount does not crash.
  }
  try {
    void _state.audioCtx?.close();
  } catch {
    // Tier-2: same — closing an already-closed context throws.
  }
  try {
    _state.session?.destroy();
  } catch {
    // Tier-2.
  }
  // AD-1378 S1-H: tell the guard this loop no longer holds the microphone.
  try {
    _state.guard?.released(_state.guardOwner);
  } catch {
    // Tier-2: a guard that throws must not keep the loop from stopping.
  }
  _state = null;
}

/** Test seam — vitest can inspect / reset internal state. */
export function _peekState(): LoopState | null {
  return _state;
}

/** Test seam — exposed so ``vad_min_speech_duration_ms`` defaults align. */
export const _FRAME_SAMPLES = FRAME_SAMPLES;

/**
 * AD-705a — subscribe to the PCM tap. Returns an unsubscribe handle.
 * Frames flow at 16 kHz / 30 ms cadence (the existing VAD loop's
 * native rate). Speech-boundary callbacks fire on Silero threshold
 * crossings. The tap is zero-overhead when no subscribers exist.
 */
export function subscribePcm(handler: PcmTapHandler): () => void {
  _pcmSubscribers.add(handler);
  return () => {
    _pcmSubscribers.delete(handler);
    if (_pcmSubscribers.size === 0 && _state) {
      _state.tapSpeaking = false; // nobody listens: no reopen waits on this utterance
    }
  };
}

/** Test seam — expose subscriber count for vitest. */
export function _peekPcmSubscriberCount(): number {
  return _pcmSubscribers.size;
}

/** Test seam — clear PCM subscribers between tests. */
export function _resetPcmSubscribers(): void {
  _pcmSubscribers.clear();
  if (_state) _state.tapSpeaking = false;
  _pauseObserverFailureReported = false; // BF-1025 S2b-1: the once-per-page report, for test order
  _hangoverReadFailureReported = false; // BF-1091 (#2034 F250): the once-per-page report, for test order
}
