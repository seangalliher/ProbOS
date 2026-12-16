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
 *   no-op; ``startVoiceActivity()`` resolves cleanly without armed state.
 * - ``getUserMedia`` rejects → no-op; permission denial is a Captain
 *   choice, not an error.
 * - Endpoint returns 503 (``vad_engagement_enabled=false``) → loop
 *   stops firing further POSTs for the lifetime of this session.
 */
import { createVadSession, type VadSession } from './silero-vad';
import { usePerceptionModeStore } from '../store/usePerceptionModeStore';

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
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. */
  speechEndHangoverMs?: number;
}

const SAMPLE_RATE = 16000;
const FRAME_SAMPLES = 480; // 30 ms @ 16 kHz

// Module-scoped subscribers — populated only when the AD-705a STT path
// (or any other consumer) is armed. Empty set = zero overhead.
const _pcmSubscribers: Set<PcmTapHandler> = new Set();
let _speechActiveForTap = false;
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
let _silenceStartAt: number | null = null;
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
const SPEECH_END_HANGOVER_MAX_MS = 5000;
function _speechEndHangoverMs(): number {
  let hangover = SILENCE_HANGOVER_MS;
  for (const handler of _pcmSubscribers) {
    const asked = handler.speechEndHangoverMs;
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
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
    if (aboveThreshold && !_speechActiveForTap) {
      _speechActiveForTap = true;
      _silenceStartAt = null;
      for (const handler of _pcmSubscribers) {
        if (_loopStale(loop)) return;
        try {
          handler.onSpeechStart?.(now);
        } catch {
          // Tier-2.
        }
      }
    } else if (aboveThreshold && _speechActiveForTap) {
      // BF-316: ANY new above-threshold frame during speech resets the
      // silence-hangover timer. This lets micro-pauses between syllables
      // pass without ending the utterance.
      _silenceStartAt = null;
    } else if (!aboveThreshold && _speechActiveForTap) {
      // BF-316: don't fire onSpeechEnd until the silence has been
      // sustained for SILENCE_HANGOVER_MS. The first sub-threshold
      // frame just starts the clock.
      if (_silenceStartAt === null) {
        _silenceStartAt = now;
      } else if (now - _silenceStartAt >= _speechEndHangoverMs()) {
        _speechActiveForTap = false;
        _silenceStartAt = null;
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
  const generation = ++_generation;
  const startup: Promise<boolean> = _startup(opts, generation).finally(() => {
    if (_pending === startup) _pending = null;
  });
  _pending = startup;
  return startup;
}

// AD-1378 S1-H: ``stopVoiceActivity`` bumps the generation; a startup that finds its own
// generation stale after an ``await`` releases what it acquired and returns false.
let _generation = 0;
let _pending: Promise<boolean> | null = null;

async function _startup(opts: VadOptions, generation: number): Promise<boolean> {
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
    return false;
  }
  if (cancelled()) return abandon(false);
  try {
    const md = (globalThis as any).navigator?.mediaDevices;
    if (!md || typeof md.getUserMedia !== 'function') {
      session.destroy();
      return false;
    }
    // AD-760: enable echo cancellation, noise suppression, and AGC on
    // the conversation pipeline's single getUserMedia call. First-line
    // defense against TTS bleed driving false barge-ins.
    stream = await md.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
  } catch {
    session.destroy();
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
  };
  _scheduleNextTick();
  return true;
}

/**
 * Stop the loop and release the mic. Idempotent.
 */
export function stopVoiceActivity(): void {
  // AD-1378 S1-H: cancels a pending startup as well as stopping a running loop.
  _generation += 1;
  _pending = null;
  if (!_state) return;
  _state.active = false;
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
    if (_pcmSubscribers.size === 0) {
      _speechActiveForTap = false;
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
  _speechActiveForTap = false;
}
