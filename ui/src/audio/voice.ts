/* Voice output — browser SpeechSynthesis (zero dependencies) */

import { applyEmotionalModulation } from './voiceModulation';
import { deriveAgentSignals } from '../components/profile/avatarSignals';
import { useStore } from '../store/useStore';
import { injectLipSyncFrames } from './useLipSyncCapture';
import type { LipSyncFrame } from './lipSyncCapture';
import { splitIntoSentences, runPrefetchQueue } from './voiceChunking';
import {
  speechQueueState,
  type SpeechClass,
  type SpeechQueueEntry,
  type SpeechQueueState,
} from './speechQueueStore';
import { isSpeechPlaybackHeld, onSpeechHoldTaken, speechHoldReleased } from './speechHold';
import { noteSpeechEvent, noteSpeechStopped } from './speechPlaying';

export type { SpeechClass } from './speechQueueStore';
// AD-1378 S2-H: the hold lives in speechHold.ts (no imports, so hearingLink needs nothing from here).
export { SPEECH_HOLD_MAX_MS, setSpeechPlaybackHold, isSpeechPlaybackHeld, _resetSpeechHoldForTests } from './speechHold';

/** AD-1291 (was BF-764's `SPEECH_JOIN_TIMEOUT_MS`, moved here with the queue).
 *  Ceiling on how long the arbiter waits for one entry's terminal 'end' before
 *  moving on. It must never fire on a legitimate utterance -- doing so would
 *  reintroduce the overlap this fixes -- so it is generous. Its only job is to
 *  stop a lost 'end' from wedging every later entry, because a silent queue is
 *  a worse defect than the clipped audio being fixed. Exported so the component
 *  and its tests read ONE constant rather than two that can drift apart. */
export const SPEECH_JOIN_TIMEOUT_MS = 45000;

let voicesLoaded = false;
let cachedVoice: SpeechSynthesisVoice | null = null;

/** AD-718: Per-call voice override. All fields optional. */
export interface VoiceProfile {
  voice_name?: string;   // exact SpeechSynthesisVoice name; falls back to global default if missing
  pitch?: number;        // 0.0–2.0; default 0.9 (matches v0 behaviour)
  rate?: number;         // 0.1–10.0; default 0.95 (matches v0)
  volume?: number;       // 0.0–1.0; default 0.8 (matches v0)
  /** AD-718c: optional per-agent wake phrase (≤ 50 chars). Empty = no
   *  per-agent wake; system-wide "Computer" still works via @callsign. */
  wake_phrase?: string;
  /** AD-718e: ISO 639-1 / BCP 47 short tag for the preferred language.
   *  When set, voice fallback prefers voices whose ``lang`` starts with
   *  this prefix before degrading to en. Defaults to 'en' server-side. */
  language?: string;
}

/** AD-718 / AD-721 hook: subscribers fire on every utterance lifecycle event.
/** AD-721: SpeechEvent lifecycle for TTS playback. Listeners drive avatar
 *  mouth animation, lip-sync capture, and viseme handoff.
 *  v1 emits 'start' and 'end' only; 'boundary' is reserved for AD-721b phoneme work.
 *
 *  BF-293: ``source`` distinguishes the server-streamed Piper path (visemes
 *  already injected; consumers MUST NOT re-capture or re-upload) from the
 *  browser SpeechSynthesisUtterance fallback path (no server visemes;
 *  consumers MAY capture audio for server-side rhubarb processing). */
/** AD-1291: 'dropped' is ADDITIVE. Every existing consumer filters on `type`
 *  with `===` / `!==`, so the new variant is inert to all nine of them. It is
 *  deliberately NOT folded into 'end': the BF-764 drain, BF-290 and the AD-921
 *  meeting sequencer all read 'end' as "audio finished", and a dropped
 *  utterance never started. */
export type SpeechEventType = 'start' | 'end' | 'boundary' | 'dropped';
export type SpeechEventSource = 'server' | 'browser';
export interface SpeechEvent {
  type: SpeechEventType;
  agent_id?: string;     // present iff caller passed one to speakResponse
  utterance: SpeechSynthesisUtterance;
  /** AD-1291: why a 'dropped' event fired. Absent on every other type. A drop
   *  the Captain's tooling cannot observe is the failure this field prevents. */
  reason?: string;
  /** BF-293: which TTS path produced this event. Defaults to 'browser' for
   *  back-compat with any listener that didn't read this field. */
  source?: SpeechEventSource;
  /** BF-767: identity of the ``speakResponse`` call that produced this event
   *  (its AD-1071 generation token, also returned by ``speakResponse``). A
   *  consumer that must know whether an 'end' belongs to ITS utterance has to
   *  compare this, not ``agent_id``: superseding an utterance emits a terminal
   *  'end' carrying the SAME agent_id as the reply that replaced it.
   *  Granularity is per ``speakResponse`` CALL — under AD-1071 sentence
   *  pipelining (default-off) every sentence of one reply shares this id.
   *  Absent only on events from a build/mock that predates this field. */
  utterance_id?: number;
  /** BF-918 M5 (#1626, R12): on an 'end' only, and only from AD-1071 pipelining.
   *  `false`: this sentence has ended and more of the same utterance will play.
   *  `true`: nothing more of it will play (its last sentence, or it was stopped).
   *  Absent on every other utterance's 'end', which is always its last. The
   *  arbiter's wait for an entry ignores an 'end' whose `final` is `false`. */
  final?: boolean;
  /** AD-1378 S2-H (#1935): on a server-path 'start' only, this sentence's expected playing time in ms
   *  (the synthesizer's duration at the profile's rate). Absent when unknown. */
  expected_ms?: number;
}
type SpeechListener = (e: SpeechEvent) => void;

const _speechListeners = new Set<SpeechListener>();

/** AD-718: Subscribe to TTS playback lifecycle events. Returns unsubscribe fn. */
export function onSpeechEvent(fn: SpeechListener): () => void {
  _speechListeners.add(fn);
  return () => { _speechListeners.delete(fn); };
}

function _fire(e: SpeechEvent): void {
  noteSpeechEvent(e); // BF-1148: first, so every listener reads the new state
  // Tier-2 log-and-degrade: a buggy listener must not break TTS.
  for (const fn of _speechListeners) {
    try { fn(e); } catch (err) { console.warn('[voice] listener error', err); }
  }
}

/** AD-718: Look up a voice by exact name without mutating the global cache. */
function _resolveVoiceByName(name: string): SpeechSynthesisVoice | null {
  if (!name || !('speechSynthesis' in window)) return null;
  const v = speechSynthesis.getVoices().find(x => x.name === name);
  return v ?? null;
}

/** AD-718e: Resolve a voice that matches the profile's language prefix.
 *  Returns null when no match exists; caller then falls back to
 *  ``findPreferredVoice`` (which prefers en). Empty / undefined language
 *  returns null so the existing AD-718 behaviour is preserved. */
function _resolveVoiceByLanguage(lang: string | undefined): SpeechSynthesisVoice | null {
  if (!lang || !('speechSynthesis' in window)) return null;
  const norm = lang.toLowerCase().split(/[_-]/)[0];
  if (!norm) return null;
  const voices = speechSynthesis.getVoices();
  return voices.find(v => v.lang.toLowerCase().startsWith(norm)) ?? null;
}

function findPreferredVoice(): SpeechSynthesisVoice | null {
  if (cachedVoice) return cachedVoice;
  if (!('speechSynthesis' in window)) return null;
  const voices = speechSynthesis.getVoices();
  if (voices.length === 0) return null;
  voicesLoaded = true;

  // Check user preference first
  const savedName = localStorage.getItem('hxi_voice_name');
  if (savedName) {
    const saved = voices.find(v => v.name === savedName);
    if (saved) {
      cachedVoice = saved;
      return saved;
    }
  }

  // Auto-detect best available (Edge neural first)
  const preferred = voices.find(v =>
    v.lang.startsWith('en') && v.name.includes('Online (Natural)')
  ) || voices.find(v =>
    v.lang.startsWith('en') && v.name.includes('Online')
  ) || voices.find(v =>
    v.lang.startsWith('en') && (
      v.name.includes('Google US English') ||
      v.name.includes('Google UK English') ||
      v.name.includes('Natural') ||
      v.name.includes('Samantha')
    )
  ) || voices.find(v => v.lang.startsWith('en')) || null;

  cachedVoice = preferred;
  return preferred;
}

// Preload voices (some browsers load them async)
if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
  speechSynthesis.addEventListener('voiceschanged', () => {
    cachedVoice = null;
    findPreferredVoice();
  });
}

/** AD-718: agent_id is optional; when provided it is forwarded to listeners
 *  so AD-721 can route mouth animation to the right avatar.
 *  AD-738: try server-streamed Piper TTS first when the cached one-time
 *  status probe reports backend=piper; fall back to SpeechSynthesisUtterance
 *  on any failure. Public surface unchanged — still synchronous, still fires
 *  'start'/'end' events. Default config (backend=browser) takes the fallback
 *  path with ZERO POST traffic per utterance. */

/** AD-738: cached server-feature probe. Populated on first speakResponse call;
 *  invalidated on any non-200 response so a runtime restart with backend=piper
 *  lights up without a browser refresh. */
type TtsStatus = { enabled: boolean; backend: 'browser' | 'piper' | string; sentence_pipelining_enabled: boolean };
let _ttsStatus: TtsStatus | null = null;
let _ttsStatusInflight: Promise<TtsStatus | null> | null = null;

async function _fetchTtsStatus(): Promise<TtsStatus | null> {
  if (_ttsStatus !== null) return _ttsStatus;
  if (_ttsStatusInflight !== null) return _ttsStatusInflight;
  _ttsStatusInflight = (async () => {
    try {
      const resp = await fetch('/api/avatars/tts/status', { method: 'GET' });
      if (!resp.ok) {
        _ttsStatus = { enabled: false, backend: 'browser', sentence_pipelining_enabled: false };
        return _ttsStatus;
      }
      const data = await resp.json();
      _ttsStatus = {
        enabled: !!(data && data.enabled),
        backend: (data && typeof data.backend === 'string') ? data.backend : 'browser',
        // AD-1071: default-OFF when the field is absent (older runtime).
        sentence_pipelining_enabled: !!(data && data.sentence_pipelining_enabled),
      };
      return _ttsStatus;
    } catch {
      _ttsStatus = { enabled: false, backend: 'browser', sentence_pipelining_enabled: false };
      return _ttsStatus;
    } finally {
      _ttsStatusInflight = null;
    }
  })();
  return _ttsStatusInflight;
}

/** AD-738: invalidate cache on any failure during the POST path so a runtime
 *  config change (browser → piper or vice versa) is picked up without refresh. */
function _invalidateTtsStatus(): void { _ttsStatus = null; }

/** AD-972: prewarm the one-time TTS backend probe so the FIRST meeting
 *  utterance is not gated on the ``/api/avatars/tts/status`` round-trip. The
 *  probe is cached (and inflight-deduped) by ``_fetchTtsStatus``, so this is
 *  idempotent and safe to call whenever a meeting opens. Fire-and-forget;
 *  never throws. */
export function prewarmTts(): void {
  try { void _fetchTtsStatus(); } catch { /* Tier-2: prewarm is best-effort */ }
}

/** AD-738: TEST-ONLY hook to reset the module-level probe cache between tests.
 *  AD-738a (Wave 158): gated behind ``import.meta.env.MODE === 'test'``.
 *  Vitest sets MODE='test' at module load. Production builds (``vite build``)
 *  set MODE='production' so this becomes a no-op — accidental production
 *  callers cannot reset the cache and disturb the zero-HTTP-per-utterance
 *  guarantee. The function is still exported so existing test imports
 *  resolve without a binding error. */
export function _resetTtsStatusForTests(): void {
  if (import.meta.env.MODE !== 'test') return;
  _ttsStatus = null;
  _ttsStatusInflight = null;
  _activeAudio = null;
  _activeUtteranceId = null;
  _activeOwner = null;
  _pendingFirstSound = null;
  _wakeFirstSoundGates();
  _dispatchStartedAt = null;
  _sentenceEndedAt = null;
  _endSentenceQueueWait = null;
}

/** AD-738: track the active <audio> so a second speakResponse cancels the first. */
let _activeAudio: HTMLAudioElement | null = null;

/** AD-1071: monotonic generation token. Each speakResponse call bumps it; the
 *  sentence-pipelining queue stops as soon as its captured generation is stale,
 *  so a newer reply cancels the in-flight one cleanly. Byte-identical for the
 *  default single-call path, which never reads it.
 *  BF-767: the same token is now PUBLISHED as ``SpeechEvent.utterance_id`` and
 *  returned by ``speakResponse``, so a consumer can tell its own utterance's
 *  'end' from the superseded one's. Read-only reuse — the pipelining predicate
 *  is unchanged. */
let _speakGeneration = 0;

/** AD-1291: the id of the entry that currently OWNS the device, or null when
 *  nothing is playing. Distinct from `_speakGeneration`, which now advances at
 *  ENQUEUE and so no longer answers "is this utterance still current". */
let _activeUtteranceId: number | null = null;

/** BF-1027 (#1961, review round 2): the surface (`owner`) whose utterance holds the device, set and cleared with
 *  `_activeUtteranceId`. The queue lets go of an entry when its join timer fires while that utterance's audio or
 *  synthesis can still be running, so `stopSpeakingFor` reads the device's owner here, not the queue. */
let _activeOwner: string | null = null;

/** BF-918 (#1626): sentences synthesized ahead of the one playing under AD-1071
 *  pipelining. BF-930 (#1668): three (was one), so a stall of one sentence's synthesis
 *  or storage no longer than the audio already held (up to three sentences, about
 *  10-14 s) is not heard; a longer stall still pauses. A stop discards what was
 *  prepared and not played: up to four sentences while the first waits for the start
 *  buffer (that sentence and three ahead), and up to three ahead while a sentence
 *  plays, each with its stored WAV and any viseme request it started. */
const TTS_PREFETCH_LOOKAHEAD = 3;

/** BF-930 (#1668): audio the queue holds before the first sentence plays. A first
 *  sentence at least this long plays at once, as before; a shorter one waits for the
 *  next (at most TTS_PREFETCH_LOOKAHEAD more syntheses). */
const TTS_START_BUFFER_MS = 3000;

/** BF-930: `startWhen` of the AD-1071 queue. It counts how long each ready sentence
 *  plays (`playMs`, at the profile's rate). A sentence of unknown duration (0 or
 *  missing) or one whose preparation failed (`null`) counts as a full buffer, so it
 *  starts exactly as before. */
function _startBufferFilled(ready: Array<PreparedSpeech | null>): boolean {
  let held = 0;
  for (const prepared of ready) {
    held += prepared !== null && prepared.playMs > 0 ? prepared.playMs : TTS_START_BUFFER_MS;
  }
  return held >= TTS_START_BUFFER_MS;
}

/** BF-930 A1: the <audio> playbackRate for a profile rate: 0.95 when unset, clamped to
 *  [0.25, 4.0]. The play half sets it; the start buffer divides durations by it. */
function _playbackRate(rate: number | undefined): number {
  return Math.max(0.25, Math.min(4.0, rate ?? 0.95));
}

/** BF-918 (review round 1, D7a): the `dropped` reason of a dispatched utterance that
 *  lost the device (a stop, or a newer dispatch) before any of its audio started.
 *  It emitted no 'start', so it emits no 'end' (BF-655 pairs them); AD-1291's
 *  'dropped' is its terminal event, and the arbiter's wait ends on it. */
const CANCELLED_BEFORE_AUDIO = 'cancelled-before-audio';

/** BF-918 M5 (#1626, R12): ends the arbiter's wait for the entry whose AD-1071
 *  sentence queue is running, or null. `stopSpeaking` calls it: a queue stopped
 *  between two sentences fires no 'end' (nothing is playing) and can still be
 *  awaiting the next sentence's synthesis, which must not hold the next utterance. */
let _endSentenceQueueWait: (() => void) | null = null;

/** BF-918 M5: the `final` field of a pipelined sentence's 'end'; nothing for any other
 *  utterance. Read when the 'end' fires: if a stop or a newer dispatch has taken the
 *  device by then, nothing more of this utterance will play. */
function _finalField(last: boolean | undefined, utterance_id: number | undefined): { final?: boolean } {
  if (last === undefined) return {};
  return { final: last || _activeUtteranceId !== utterance_id };
}

/** BF-918 (#1626): User Timing measures for the live acceptance.
 *  `bf918:first-audio` runs from an utterance's dispatch to its audio actually
 *  playing; `bf918:sentence-gap` from one sentence's `ended` to the next
 *  sentence's `playing` in the same reply. Diagnostic only, capped, never thrown. */
const VOICE_MEASURE_CAP = 1000;
let _dispatchStartedAt: { id: number; at: number } | null = null;
let _sentenceEndedAt: { id: number; at: number } | null = null;

function _voiceNow(): number {
  return typeof performance !== 'undefined' ? performance.now() : Date.now();
}

function _recordVoiceMeasure(name: string, start: number): void {
  try {
    if (typeof performance === 'undefined' || typeof performance.measure !== 'function') return;
    if (performance.getEntriesByName(name, 'measure').length >= VOICE_MEASURE_CAP) {
      performance.clearMeasures(name);
    }
    performance.measure(name, { start, end: performance.now() });
  } catch { /* Tier-2: timing is diagnostic only */ }
}

function _notePlaying(utterance_id: number): void {
  if (_dispatchStartedAt !== null && _dispatchStartedAt.id === utterance_id) {
    _recordVoiceMeasure('bf918:first-audio', _dispatchStartedAt.at);
    _dispatchStartedAt = null;
  }
  if (_sentenceEndedAt !== null && _sentenceEndedAt.id === utterance_id) {
    _recordVoiceMeasure('bf918:sentence-gap', _sentenceEndedAt.at);
  }
  _sentenceEndedAt = null;
}

/** BF-283 (2026-05-13): expose the active audio's playback position so the
 *  CrewVRM viseme sampler can anchor to the audio clock instead of wall
 *  clock. ``audio.currentTime`` already accounts for ``playbackRate``, so
 *  AD-735 volume / AD-737 emotion rate modulation never drift the visemes.
 *  Returns ``null`` when no Piper-backed audio is playing — caller falls
 *  back to its wall-clock path (used by the heuristic schedule). */
export function getActiveAudioTimeMs(): number | null {
  if (_activeAudio === null) return null;
  try {
    return _activeAudio.currentTime * 1000;
  } catch {
    return null;
  }
}

/** BF-767: returns the utterance id this call will stamp on its own
 *  ``SpeechEvent``s, or ``undefined`` when no TTS engine exists at all and
 *  nothing will ever be spoken.
 *
 *  AD-1291 (BF-858): this is now an ENQUEUE. Seven producers share one audio
 *  device and used to cancel one another on arrival; because voice.ts emits the
 *  terminal 'end' carrying the SUPERSEDED id (BF-767) and the BF-764 drain
 *  correlates on exactly that id, a foreign cancel did not merely truncate the
 *  current utterance -- it RESOLVED the drain and advanced it, launching the
 *  next utterance on top of the interloper. A mutual-cancellation cascade, with
 *  BF-764's own correlation guard as the propagation mechanism.
 *
 *  The contract that keeps every existing consumer working:
 *
 *      id at enqueue, audio at dispatch, events at audio.
 *
 *  The id is still minted and returned SYNCHRONOUSLY, because the BF-764 drain
 *  and BF-290 both capture it and correlate before awaiting. `'start'`/`'end'`
 *  still fire only when audio actually plays, because `wakeWord` and the BF-300
 *  PTT gate use them to gate the MICROPHONE -- emitting 'start' at enqueue time
 *  would mute the Captain while the room is silent. And `undefined` still means
 *  only "no engine exists"; a queued utterance returns a real id. */
export function speakResponse(
  text: string,
  profile?: VoiceProfile,
  agent_id?: string,
  emotion?: string,
  speechClass: SpeechClass = 'narration',
  owner?: string,
): number | undefined {
  if (!('speechSynthesis' in window) && typeof Audio !== 'function') return undefined;

  const id = ++_speakGeneration;
  const state = speechQueueState();

  // The ONLY non-FIFO rule, and it reads a caller-DECLARED class rather than
  // anything about the text: interactive pre-empts narration, FIFO within a
  // class. A narration is by construction narrating text already on screen, so
  // dropping it loses the audio rendition and not the content -- and speaking
  // it AFTER the live turn would narrate stale text as though it were current,
  // which actively misleads about ordering. An interactive utterance is never
  // dropped BY PRE-EMPTION, because nothing else carries it. `flushSpeechQueue`
  // (barge-in, unmount) still clears either class -- that is the Captain or the
  // UI saying stop, not the arbiter ranking utterances -- and every drop on
  // every path fires an observable `dropped` event.
  if (speechClass === 'interactive') {
    for (let i = state.entries.length - 1; i >= 0; i -= 1) {
      const queued = state.entries[i];
      if (queued.speechClass === 'narration' && queued.started === false) {
        state.entries.splice(i, 1);
        _fireDropped(queued, 'preempted-by-interactive');
      }
    }
  }

  state.entries.push({ id, text, profile, agent_id, owner, emotion, speechClass, started: false });
  // Synchronous up to its first real await, so `_playNow` still runs inside
  // this call on an idle queue -- the pre-AD-738 synchronous side-effect
  // contract that callers and tests depend on.
  void _drainSpeechQueue();
  return id;
}

/** AD-1291: every drop is observable. A drop the Captain's tooling cannot see
 *  is the failure mode the `dropped` event exists to prevent. There is no real
 *  `SpeechSynthesisUtterance` for something that never reached the device, so
 *  this carries the text and nothing else -- the same shape the BF-767
 *  no-engine path already emits. */
function _fireDropped(entry: SpeechQueueEntry, reason: string): void {
  _fire({
    type: 'dropped',
    agent_id: entry.agent_id,
    utterance: { text: entry.text } as unknown as SpeechSynthesisUtterance,
    reason,
    utterance_id: entry.id,
  });
}

/** AD-1291: play entries one at a time, awaiting each terminal 'end' before
 *  dispatching the next. Re-entrant-safe: a second caller sees `draining` and
 *  returns, because the running loop picks up whatever it enqueued. */
async function _drainSpeechQueue(): Promise<void> {
  const state = speechQueueState();
  if (state.draining) return;
  state.draining = true;
  try {
    for (;;) {
      if (state.abandoned) return;
      // AD-1378 S2-H: hold before dispatch, so a held entry is still unstarted (flushable, droppable
      // by barge-in) and no join timer runs. Not held: no await, so the idle-queue path stays synchronous.
      const held = speechHoldReleased();
      if (held !== null) { await held; continue; }
      const entry = state.entries[0];
      if (entry === undefined) return;
      entry.started = true;
      await _awaitEntry(state, entry);
      // Re-locate rather than shift(): a flush may have spliced entries out
      // from under us while this one was in flight.
      const index = state.entries.indexOf(entry);
      if (index !== -1) state.entries.splice(index, 1);
    }
  } finally {
    state.draining = false;
  }
}

/** AD-1378 UH2 r1b: the join timer of one dispatched entry, which the first-sound gate suspends while the
 *  entry waits for a hold to end and re-arms in full when it passes. Keyed by entry id; deleted in `done`. */
interface JoinControl { suspend: () => void; resume: () => void }
const _joinControls = new Map<number, JoinControl>();

/** AD-1378 UH2 r1b: wakes every utterance waiting in a first-sound gate so it re-checks that it still
 *  owns the device. A stop, a takeover and the test reset call it; a hold's release wakes the gate itself. */
const _gateWakers = new Set<() => void>();

function _wakeFirstSoundGates(): void {
  if (_gateWakers.size === 0) return;
  const wakers = [..._gateWakers];
  _gateWakers.clear();
  for (const wake of wakers) wake();
}

/** AD-1378 UH2 r2b: test seam for the gate's cleanup invariant (no waker or join control outlives its utterance). */
export function _firstSoundGateCountsForTests(): { wakers: number; joins: number } {
  return { wakers: _gateWakers.size, joins: _joinControls.size };
}

/** AD-1378 UH2 r2b: the hold-pause of the first server sentence that is still pending, or null. A hold taken
 *  while that sentence has called `play()` but not made its first sound (not paused, media clock at 0)
 *  pauses it; the first-sound gate then owns its completion (`_playPreparedSpeech`). No media event is proof
 *  of onset: it is cleared only when a hold reads the clock advanced on a playing element, and when the
 *  sentence settles. */
let _pendingFirstSound: (() => void) | null = null;

// Registered once at module load; speechHold.ts calls it only when a hold is taken, never on a renewal.
onSpeechHoldTaken(() => { if (_pendingFirstSound !== null) _pendingFirstSound(); });

/** AD-1378 UH2 r3: the first-sound gate only waits; it decides nothing. It returns when no hold is live or the
 *  utterance lost the device. Callers never keep what it implies: each reads `_firstSoundClearance` in the same
 *  synchronous turn as its first-sound side effect, and enters the gate again on 'wait'. Callers await it only
 *  when a hold is active, so the no-hold path gains no await. The entry's join timer is suspended while it waits
 *  (again on every entry, in the same turn), and the measure of first audio is not taken for a held utterance. */
async function _awaitFirstSoundGate(utterance_id: number): Promise<void> {
  if (_activeUtteranceId !== utterance_id) return;
  if (_dispatchStartedAt !== null && _dispatchStartedAt.id === utterance_id) _dispatchStartedAt = null;
  const control = _joinControls.get(utterance_id);
  control?.suspend();
  for (;;) {
    const released = speechHoldReleased();
    if (released === null) break;
    let wake!: () => void;
    const woken = new Promise<void>((resolve) => { wake = resolve; });
    _gateWakers.add(wake);
    await Promise.race([released, woken]);
    _gateWakers.delete(wake);
    if (_activeUtteranceId !== utterance_id) return;
  }
  control?.resume();
}

/** AD-1378 UH2 r3: may this utterance make its first sound now? 'lost' when it no longer owns the device, 'wait'
 *  while a hold is live, else 'go'. Read from the live hold and the live ownership, never cached: a first-sound
 *  side effect runs only in the same synchronous turn as the read that allows it ('go' for `play()` and `speak()`,
 *  'lost' for a terminal the gate settles). */
function _firstSoundClearance(utterance_id: number): 'go' | 'wait' | 'lost' {
  if (_activeUtteranceId !== utterance_id) return 'lost';
  return isSpeechPlaybackHeld() ? 'wait' : 'go';
}

/** AD-1291: dispatch ONE entry and resolve when its terminal 'end' arrives.
 *  Carries both BF-764 guards verbatim in intent -- a wedged queue turns an
 *  audio-quality defect into a silence defect, which is strictly worse than
 *  the overlap being fixed. */
function _awaitEntry(state: SpeechQueueState, entry: SpeechQueueEntry): Promise<void> {
  return new Promise<void>((resolve) => {
    let settled = false;
    let suspended = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const done = (): void => {
      if (settled) return;
      settled = true;
      if (timer !== undefined) clearTimeout(timer);
      _joinControls.delete(entry.id);
      if (state.settleActive === done) state.settleActive = null;
      // Deliberately does NOT clear `_activeUtteranceId`. Under AD-1071
      // pipelining every SENTENCE of one reply fires an 'end' carrying the
      // reply's shared id (BF-767), so clearing it here made the first
      // sentence's 'end' fail `runPrefetchQueue`'s shouldContinue and silence
      // the rest of the reply. The token is handed over by the next
      // `_playNow` and cleared by `stopSpeaking`; a finished entry's id can
      // never be re-matched because ids are monotonic.
      try { unsub(); } catch { /* Tier-2 */ }
      resolve();
    };
    // Subscribe BEFORE dispatching: the browser path fires its terminal 'end'
    // synchronously, and a listener armed afterwards would miss it and wait out
    // the join timeout. BF-767 measured that exact ordering.
    const unsub = onSpeechEvent((event) => {
      // BF-918 (#1626, review round 1): or its own 'dropped'. A dispatched entry that
      // lost the device before any of its audio started emits no 'start' and so no
      // 'end'; `_playNow` fires 'dropped' for it (D7a). Nothing else drops a started
      // entry: pre-emption and `flushSpeechQueue` skip them.
      if (event.type !== 'end' && event.type !== 'dropped') return;
      if (event.utterance_id !== entry.id) return;
      // BF-918 M5 (#1626, R12): under AD-1071 pipelining every sentence fires an 'end'
      // with the reply's id (BF-767). Only the reply's last ends the wait: ending it
      // on the first let the next entry's `_playNow` take the device and cut the rest.
      // Each earlier 'end' re-arms GUARD 2, which then bounds the silence between two
      // events of this entry, not the length of the whole reply.
      if (event.type === 'end' && event.final === false) {
        if (timer !== undefined && !suspended) { clearTimeout(timer); timer = setTimeout(done, SPEECH_JOIN_TIMEOUT_MS); }
        return;
      }
      done();
    });
    state.settleActive = done;
    // The first-sound gate suspends GUARD 2 while this entry waits for a hold, and re-arms it in full.
    _joinControls.set(entry.id, {
      suspend: () => {
        suspended = true;
        if (timer !== undefined) { clearTimeout(timer); timer = undefined; }
      },
      resume: () => {
        suspended = false;
        if (timer !== undefined) clearTimeout(timer);
        timer = undefined;
        if (!settled) timer = setTimeout(done, SPEECH_JOIN_TIMEOUT_MS);
      },
    });
    // GUARD 1: no engine on this path, so nothing will ever emit an 'end'.
    // Without this the queue wedges on entry one (the BF-290 shape).
    if (!_playNow(entry, done)) { done(); return; }
    // GUARD 2: a lost 'end' must not strand every later entry. Skipped when the
    // dispatch already settled synchronously, so a normal fast path arms no
    // timer at all.
    if (!settled && !suspended) timer = setTimeout(done, SPEECH_JOIN_TIMEOUT_MS);
  });
}

/** AD-1291: drop every queued-but-unstarted entry, each with an observable
 *  reason. The IN-FLIGHT entry is deliberately left alone -- stopping audio is
 *  `stopSpeaking`'s job, and its consumers must still receive that utterance's
 *  own terminal event: 'end' once its audio started, or BF-918's 'dropped'
 *  (`cancelled-before-audio`, D7a) from `_playNow` when it lost the device first.
 *
 *  `owner` scopes the flush to one SURFACE: an unmounting tab must drop its
 *  OWN backlog without silencing whatever another surface is queueing. It is
 *  deliberately not `agent_id` -- one surface produces utterances attributed to
 *  several speakers (a room's per-agent fan-out replies all land in one host
 *  tab), so an agent-keyed flush missed exactly the entries a group surface had
 *  queued and let them keep talking after it unmounted (#1340). An `undefined`
 *  owner still means EVERY queued entry, which is what barge-in wants: that is
 *  the Captain saying stop, not one surface tidying up after itself. */
export function flushSpeechQueue(reason: string, owner?: string): void {
  const state = speechQueueState();
  for (let i = state.entries.length - 1; i >= 0; i -= 1) {
    const entry = state.entries[i];
    if (entry.started) continue;
    if (owner !== undefined && entry.owner !== owner) continue;
    state.entries.splice(i, 1);
    _fireDropped(entry, reason);
  }
}

/** AD-1291: the device work for ONE entry, extracted from the old
 *  `speakResponse` body unchanged apart from taking its id rather than minting
 *  one. Returns false when no engine exists on this path, which is GUARD 1's
 *  signal that no 'end' is ever coming. BF-918 M5: `endWait` ends the arbiter's wait
 *  for this entry; only a stop of its AD-1071 sentence queue calls it. */
function _playNow(entry: SpeechQueueEntry, endWait: () => void): boolean {
  const { text, profile, agent_id, emotion } = entry;
  const utterance_id = entry.id;
  // Re-checked at DISPATCH, not just at enqueue: the queue introduces a gap in
  // which the engine can disappear, and this is the boundary that must not
  // assume the enqueue-time check still holds.
  if (!('speechSynthesis' in window) && typeof Audio !== 'function') return false;

  // Cancel any in-flight audio from a prior call (server path or browser path).
  // The arbiter has normally already awaited the previous entry's 'end', so
  // this is a no-op; it still matters when GUARD 2 fired, or when something
  // outside the arbiter (barge-in) left audio playing.
  if ('speechSynthesis' in window) {
    speechSynthesis.cancel();
  }
  if (_activeAudio !== null) {
    try { _activeAudio.pause(); } catch { /* ignore */ }
    _activeAudio = null;
  }
  noteSpeechStopped(); // BF-1148: what played is cancelled, also where no 'end' comes

  // AD-1071 / AD-1291: the pipelining predicate asks "do I still own the
  // device", not "is my id the newest". Under the arbiter `_speakGeneration`
  // advances at ENQUEUE, so the old `myGen === _speakGeneration` test would
  // have let a merely QUEUED reply truncate the sentence queue of the one
  // actually playing.
  _activeUtteranceId = utterance_id;
  _activeOwner = entry.owner ?? null;
  _wakeFirstSoundGates();
  // BF-918: first audio is measured from here, where the device becomes this utterance's.
  _dispatchStartedAt = { id: utterance_id, at: _voiceNow() };
  _sentenceEndedAt = null;

  // Fast synchronous path: if fetch is unavailable OR the cached probe
  // already says "browser" (AD-738g: any other backend is a server one), run
  // the browser fallback synchronously.
  if (typeof (globalThis as any).fetch !== 'function') {
    _ttsStatus = { enabled: false, backend: 'browser', sentence_pipelining_enabled: false };
    _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id);
    return true;
  }
  if (_ttsStatus !== null && (!_ttsStatus.enabled || _ttsStatus.backend === 'browser')) {
    _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id);
    return true;
  }

  void (async () => {
    // ZERO-HTTP guarantee for default config (Captain decision #9):
    // probe once, cache, and skip the POST entirely when backend == "browser"
    // (AD-738g: piper and kokoro both take the server path, as the server's gate does).
    const status = await _fetchTtsStatus();
    // BF-918 (review round 1, D7a): each await between dispatch and audio re-checks
    // that this utterance still owns the device. Stopped during the probe: speak nothing.
    if (_activeUtteranceId !== utterance_id) { _fireDropped(entry, CANCELLED_BEFORE_AUDIO); return; }
    if (status === null || !status.enabled || status.backend === 'browser') {
      // AD-1378 UH2 r1b, G1: a hold that began during the probe keeps this utterance's first sound back. UH2 r2b: the
      // ownership recheck follows the await with nothing in between, so a stop that lands as the gate passes is seen.
      if (isSpeechPlaybackHeld()) {
        let clearance: 'go' | 'wait' | 'lost';
        do {
          await _awaitFirstSoundGate(utterance_id);
          clearance = _firstSoundClearance(utterance_id);
        } while (clearance === 'wait');
        if (clearance === 'lost') { _fireDropped(entry, CANCELLED_BEFORE_AUDIO); return; }
      }
      _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id);
      return;
    }
    // AD-1071: sentence-chunked pipelining (DEFAULT-OFF). When enabled AND the
    // reply has >1 sentence, synthesize + play sentences SEQUENTIALLY so the
    // first audio starts after only the FIRST sentence is synthesized (cutting
    // time-to-first-audio). When OFF (default) OR single-sentence, fall through
    // to the byte-identical single-call path below.
    // BF-918 (#1626): sentence N+1 is synthesized while sentence N plays (it used to
    // start only once N had ended, so every boundary cost a whole synthesis).
    // Playback stays strictly ordered; a stop drops what was prepared, unplayed.
    if (status.sentence_pipelining_enabled) {
      const sentences = splitIntoSentences(text);
      if (sentences.length > 1) {
        const last = sentences.length - 1;
        // BF-918 M5 (#1626, R12): each sentence's 'end' says whether it is the reply's
        // last (`final`), and while this queue runs a stop ends the arbiter's wait.
        _endSentenceQueueWait = endWait;
        let played = 0;
        // The first sentence was cancelled at the first-sound gate (or lost the device before any 'start'): it counts
        // as played to the queue runner, but nothing sounded, so the utterance is dropped like one stopped before its audio.
        let gateCancelled = false;
        try {
          played = await runPrefetchQueue<PreparedSpeech>(
            sentences,
            (sentence) => _prepareServerSpeech(sentence, profile, emotion, agent_id),
            // The play promise is returned as it is for every sentence: wrapping it would add a microtask at the boundary.
            (prepared, sentence, index) => _playPreparedSpeech(
              prepared, sentence, profile, agent_id, emotion, utterance_id, index === last, index === 0,
              index === 0 ? () => { gateCancelled = true; } : undefined,
            ) as unknown as Promise<void>,
            () => _activeUtteranceId === utterance_id,
            TTS_PREFETCH_LOOKAHEAD,
            _discardPreparedSpeech,
            _startBufferFilled,
          );
        } finally {
          if (_endSentenceQueueWait === endWait) _endSentenceQueueWait = null;
        }
        // BF-918 (review round 1, D7a): stopped before its first sentence played. No
        // 'start' fired, so no 'end' will: 'dropped' ends this utterance for the arbiter.
        if (played === 0 || gateCancelled) _fireDropped(entry, CANCELLED_BEFORE_AUDIO);
        return;
      }
    }
    // Single-call path (default): one TTS POST for the whole reply. BF-918 (review
    // round 1, D7a): `false` means it lost the device before its audio started.
    if (!(await _synthesizeAndPlay(text, profile, agent_id, emotion, utterance_id))) _fireDropped(entry, CANCELLED_BEFORE_AUDIO);
  })();
  return true;
}

/** BF-918 (#1626): one server-synthesized utterance, ready to play. Its <audio> is
 *  made at prepare time, so the browser fetches the WAV while the previous sentence
 *  still plays; nothing listens to it until `_playPreparedSpeech`, so one that is
 *  discarded fires no event. `visemes`: the frames that came with the audio (a
 *  server without BF-918 ignores `defer_visemes`). `deferredVisemes`: the request
 *  for them, made at prepare time, when the server deferred them. */
interface PreparedSpeech {
  audio: HTMLAudioElement;
  visemes: LipSyncFrame[] | null;
  deferredVisemes: Promise<LipSyncFrame[]> | null;
  /** BF-930 A1: how long it plays: the server's `duration_ms` divided by the profile's
   *  playback rate (`_playbackRate`); 0 when the duration is absent or not a positive
   *  number. Emotional modulation at play time can change the rate (a stated limit). */
  playMs: number;
}

/** AD-738 / AD-1071: synthesize ONE utterance via the server Piper backend, play
 *  it, and resolve when playback ENDS. The default single-call path (the full
 *  reply) uses it; the pipelined path drives the same two halves through
 *  `runPrefetchQueue`. Honest-degrade: on any failure the browser speaks THIS
 *  utterance instead. BF-918 (review round 1, D7a): resolves `false`, having
 *  started nothing, when the utterance lost the device (a stop, or a newer
 *  dispatch) while it synthesized: its audio is discarded unplayed, and a failed
 *  synthesis does not fall back to the browser. `true` otherwise. */
async function _synthesizeAndPlay(
  text: string,
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  emotion: string | undefined,
  utterance_id: number,
): Promise<boolean> {
  const prepared = await _prepareServerSpeech(text, profile, emotion, agent_id);
  if (_activeUtteranceId !== utterance_id) { _discardPreparedSpeech(prepared); return false; }
  return await _playPreparedSpeech(prepared, text, profile, agent_id, emotion, utterance_id, undefined, true);
}

/** BF-918: the network half. POST the text and make (but do not play) its <audio>.
 *  Resolves `null` on any failure, which the play half turns into the browser
 *  fallback for this utterance. Never rejects. */
async function _prepareServerSpeech(
  text: string,
  profile: VoiceProfile | undefined,
  emotion: string | undefined,
  agent_id: string | undefined,
): Promise<PreparedSpeech | null> {
  try {
    // AD-738e-1: pass v1 emotion name (resolved server-side) so the TTS
    // endpoint can apply per-emotion prosody. Omit when undefined — server
    // falls back to defaults. BF-291 / AD-738f: pass per-agent voice_name
    // when set; the server backend resolves it (Piper: a model under
    // tts.voices_dir, default tools/piper/voices/, else tts.voice_model;
    // Kokoro: a catalogue id, else the role's or the ship's voice, AD-738f S2).
    // BF-918: ask for the visemes
    // separately (POST /api/avatars/lipsync), so first audio does not wait for
    // rhubarb.
    const _body: { text: string; defer_visemes: boolean; emotion?: string; voice_name?: string; agent_id?: string } = {
      text,
      defer_visemes: true,
    };
    if (typeof emotion === 'string' && emotion.length > 0) {
      _body.emotion = emotion;
    }
    if (profile && typeof profile.voice_name === 'string' && profile.voice_name.length > 0) {
      _body.voice_name = profile.voice_name;
    }
    // AD-738f (#1868): the speaking crew member's id; the server resolves it to a role for a
    // per-role voice (Kokoro) and ignores an id it does not know.
    if (typeof agent_id === 'string' && agent_id.length > 0) {
      _body.agent_id = agent_id;
    }
    const resp = await fetch('/api/avatars/tts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(_body),
    });
    if (!resp.ok) {
      _invalidateTtsStatus();
      return null;
    }
    const data = await resp.json();
    if (
      !data ||
      data.backend === 'disabled' ||
      typeof data.audio_attachment_id !== 'string' ||
      data.audio_attachment_id.length !== 64
    ) {
      // Server flipped to disabled — invalidate so the next call re-probes.
      _invalidateTtsStatus();
      return null;
    }
    const deferred = data.visemes_deferred === true;
    return {
      audio: new Audio(`/api/chat/attachments/${data.audio_attachment_id}`),
      visemes: deferred ? null : (Array.isArray(data.visemes) ? data.visemes : []),
      deferredVisemes: deferred ? _fetchDeferredVisemes(data.audio_attachment_id) : null,
      playMs: typeof data.duration_ms === 'number' && Number.isFinite(data.duration_ms) && data.duration_ms > 0
        ? data.duration_ms / _playbackRate(profile?.rate)
        : 0,
    };
  } catch {
    _invalidateTtsStatus();
    return null;
  }
}

/** BF-918: the visemes the server deferred. Resolves `[]` on any failure, and the
 *  avatar keeps its heuristic schedule for that utterance (AD-721b). Never rejects. */
async function _fetchDeferredVisemes(attachmentId: string): Promise<LipSyncFrame[]> {
  try {
    const resp = await fetch('/api/avatars/lipsync', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ attachment_id: attachmentId }),
    });
    if (!resp.ok) return [];
    const data = await resp.json();
    return data && data.backend === 'rhubarb' && Array.isArray(data.frames) ? data.frames : [];
  } catch {
    return [];
  }
}

/** BF-918: the device half. Play a prepared utterance and resolve when it ENDS;
 *  `null` (its preparation failed) speaks it through the browser instead, as
 *  before. Each call fires its own balanced 'start'/'end' and injects its own
 *  visemes. BF-918 M5: `last` is set only by the AD-1071 queue (is this the reply's
 *  last sentence); it gives this sentence's 'end' its `final` field. AD-1378 UH2 r1b: `first` is set for an
 *  utterance's first sentence, the only one a hold gates (`_awaitFirstSoundGate`). Resolves `false`, with
 *  the prepared audio discarded and nothing sounded, when that gate was cancelled by a stop or a takeover;
 *  `true` otherwise. */
async function _playPreparedSpeech(
  prepared: PreparedSpeech | null,
  text: string,
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  emotion: string | undefined,
  utterance_id: number,
  last?: boolean,
  first = false,
  onUnsounded?: () => void,
): Promise<boolean> {
  if (first && isSpeechPlaybackHeld()) {
    // UH2 r3: the clearance read follows the await with nothing in between, and nothing awaits between a 'go' and the
    // first sound below (the executor of the promise that calls `play()` runs synchronously).
    let clearance: 'go' | 'wait' | 'lost';
    do {
      await _awaitFirstSoundGate(utterance_id);
      clearance = _firstSoundClearance(utterance_id);
    } while (clearance === 'wait');
    if (clearance === 'lost') {
      _discardPreparedSpeech(prepared);
      onUnsounded?.();
      return false;
    }
  }
  if (prepared === null) {
    _sentenceEndedAt = null; // a browser-spoken sentence is not a gap between two server ones
    _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id, last);
    return true;
  }
  const { audio, visemes, deferredVisemes } = prepared;
  try {
    // Build a synthetic utterance object so existing 'start'/'end' listeners
    // (AD-718 / AD-721) keep firing the same shape. agent_id propagates.
    const synth = new SpeechSynthesisUtterance(text);
    _activeAudio = audio;
    const effective = _resolveEffectiveProfile(profile, agent_id);
    // #1910 E: the intent's volume reaches server audio here. Its rate does not: the server voice
    // owns the speed of what it synthesized (Kokoro applies the rule's rate, Piper its AD-738e-1
    // length scale), and applying it again would double it. playbackRate stays the profile's.
    const voiced = emotion ? _resolveEffectiveProfile(profile, agent_id, emotion) : effective;
    audio.volume = Math.max(0, Math.min(1, voiced.volume ?? 0.8));
    audio.playbackRate = _playbackRate(effective.rate);
    try { (audio as any).preservesPitch = false; } catch { /* not supported */ }
    return await new Promise<boolean>((resolve) => {
      let _settled = false;
      let _playEventSeen = false;
      // UH2 r2b: the first-sound gate owns this sentence's completion while it is G3-waiting (play() was refused
      // before any 'play') or held-paused (a hold paused it before its first sound). The element's 'error'/'ended'
      // are recorded in `gateFailed`, not settled, and its 'pause' is the gate's own.
      let gateOwned = false;
      let gateFailed = false;
      let pauseOwed = 0;
      let attempt = 0;
      // BF-655: fireEnd=false is now used ONLY by the play()-reject path below,
      // where the 'play' event never fired so no 'start' was emitted — firing
      // no 'end' there keeps start/end balanced. Every path that DID emit
      // 'start' (ended / error / pause) fires exactly one terminal 'end'.
      // `sounded=false` says nothing was emitted: the caller's `onUnsounded` runs before the promise resolves.
      const _finish = (fireEnd: boolean, sounded = true) => {
        if (_settled) return;
        _settled = true;
        if (_pendingFirstSound === holdIfPending) _pendingFirstSound = null;
        if (_activeAudio === audio) _activeAudio = null;
        if (fireEnd) _fire({ type: 'end', agent_id, utterance: synth, source: 'server', utterance_id, ..._finalField(last, utterance_id) });
        if (!sounded) onUnsounded?.();
        resolve(sounded);
      };
      // Held-paused or G3 gate lost the device: `end` iff its `start` was emitted, else nothing was emitted. UH2 r3
      // (F2): a settlement the gate owns invalidates every earlier `play()` attempt, so a rejection that arrives later
      // (a pause()'s AbortError can follow the 'error' and the release) produces no event and no browser speech.
      const settleUnsounded = (): void => {
        attempt += 1;
        if (_playEventSeen) _finish(true); else _finish(false, false);
      };
      const startPlay = (): void => {
        attempt += 1;
        const mine = attempt;
        audio.play().then(undefined, () => onPlayRejected(mine));
      };
      // UH2 r3 (F1): the gate only waits, and this step decides, in the same synchronous turn as the side effect it
      // allows. 'wait' (a hold was taken again) enters the gate again with `gateOwned` still set; only 'go' or 'lost'
      // gives the element back, and then `onGo` or `onLost` runs at once.
      const afterGate = (onGo: () => void, onLost: () => void): void => {
        const step = (): void => {
          const clearance = _firstSoundClearance(utterance_id);
          if (clearance === 'wait') { void _awaitFirstSoundGate(utterance_id).then(step); return; }
          gateOwned = false;
          if (clearance === 'lost') onLost(); else onGo();
        };
        void _awaitFirstSoundGate(utterance_id).then(step);
      };
      // A hold was taken while this first sentence has called play() but not made its first sound: pause it, and
      // the first-sound gate owns its completion until the hold ends.
      const holdIfPending = (): void => {
        if (_settled || gateOwned || _activeUtteranceId !== utterance_id || _activeAudio !== audio || audio.paused) return;
        if (audio.currentTime !== 0) {
          if (typeof audio.currentTime === 'number' && audio.currentTime > 0 && _pendingFirstSound === holdIfPending) _pendingFirstSound = null;
          return;
        }
        gateOwned = true;
        pauseOwed += 1;
        try { audio.pause(); } catch { pauseOwed -= 1; }
        afterGate(resumeAfterHold, lostWhileHeldPaused);
      };
      const lostWhileHeldPaused = (): void => {
        _discardPreparedSpeech(prepared);
        settleUnsounded();
      };
      const resumeAfterHold = (): void => {
        if (_activeAudio !== audio) {
          lostWhileHeldPaused();
          return;
        }
        if (gateFailed) {
          settleUnsounded();
          return;
        }
        try {
          startPlay();
        } catch (err) {
          console.warn('[voice] AD-1378: re-play after the speech hold failed', err);
          settleUnsounded();
        }
      };
      audio.addEventListener('play', () => {
        if (_playEventSeen || _settled) return;
        _playEventSeen = true;
        _fire({
          type: 'start', agent_id, utterance: synth, source: 'server', utterance_id,
          ...(prepared.playMs > 0 ? { expected_ms: prepared.playMs } : {}),
        });
      });
      audio.addEventListener('playing', () => {
        _notePlaying(utterance_id);
      });
      audio.addEventListener('ended', () => {
        if (gateOwned) { gateFailed = true; return; }
        _sentenceEndedAt = { id: utterance_id, at: _voiceNow() };
        _finish(true);
      });
      audio.addEventListener('error', () => {
        if (gateOwned) { gateFailed = true; return; }
        _finish(true);
      });
      // BF-655 (refines AD-1071): a newer speakResponse, or a barge-in (BF-918),
      // pauses _activeAudio to end this utterance. Fire the terminal 'end' (same
      // agent_id, source:'server'): the utterance is genuinely over, so the
      // modulation icon, avatar head-bob and PTT gate MUST reset. The _settled
      // guard above makes this a no-op if 'ended'/'error' already ran, so there is
      // no double-'end'. The pipelined queue stops on its own predicate, not this
      // event, and _finish still resolve()s. UH2 r2b: the gate's own pause() (one 'pause' event per
      // `pauseOwed`, which can arrive after a quick release and re-play) and any 'pause' while it owns the
      // completion are not a stop.
      audio.addEventListener('pause', () => {
        if (pauseOwed > 0) { pauseOwed -= 1; return; }
        if (gateOwned) return;
        _finish(true);
      });
      // AD-738: feed visemes directly to useLipSyncCapture via the injection setter.
      if (visemes !== null) {
        if (visemes.length > 0) {
          try {
            injectLipSyncFrames(visemes, agent_id);
          } catch {
            // ignore — visemes are best-effort
          }
        }
      } else if (deferredVisemes !== null) {
        // BF-918: until these arrive the avatar animates on the browser's
        // heuristic schedule (CrewVRM builds it at 'start'). Rhubarb's frames are
        // timed from the audio's start and sampled on its clock (BF-283), so late
        // frames still line up. Frames for a sentence that has ended, or been
        // replaced, are dropped.
        void deferredVisemes.then((frames) => {
          if (_settled || _activeAudio !== audio || frames.length === 0) return;
          try {
            injectLipSyncFrames(frames, agent_id);
          } catch {
            // ignore — visemes are best-effort
          }
        });
      }
      const onPlayRejected = (mine: number): void => {
        // The gate's own pause() aborts the pending play(), and a re-play supersedes the attempt it replaced: neither is a refusal.
        if (gateOwned || mine !== attempt) return;
        // BF-918 (review round 1): pausing a play() that has not started playback
        // rejects it (AbortError) AFTER the 'pause' listener above fired this
        // utterance's one terminal 'end'. A stop or a newer dispatch did that, so it
        // was cancelled, not failed: speak nothing in its place.
        if (_activeUtteranceId !== utterance_id) { _finish(false); return; }
        // A re-play after a held-pause was refused: its `start` stands, so this ends like an error after start.
        if (mine > 1 && _playEventSeen) {
          console.warn('[voice] AD-1378: re-play after the speech hold was refused');
          _finish(true);
          return;
        }
        // play() rejected — fall back to browser for THIS utterance, resolve.
        if (_activeAudio === audio) _activeAudio = null;
        // AD-1378 UH2 r1b, G3: a first play() that was rejected before any 'play' event sounded nothing,
        // so the fallback is this utterance's first sound and a hold keeps it back too. UH2 r2b: the gate then
        // owns the completion (an 'error' meanwhile is recorded, not settled).
        if (first && !_playEventSeen && isSpeechPlaybackHeld()) {
          gateOwned = true;
          afterGate(
            () => {
              _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id, last);
              _finish(false);
            },
            () => {
              _discardPreparedSpeech(prepared);
              _finish(false, false);
            },
          );
          return;
        }
        _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id, last);
        _finish(false);
      };
      startPlay();
      if (first) _pendingFirstSound = holdIfPending;
    });
  } catch {
    _invalidateTtsStatus();
    _speakBrowserFallback(text, profile, agent_id, emotion, utterance_id, last);
    return true;
  }
}

/** BF-918: drop a prepared utterance that will never play (its reply was stopped). */
function _discardPreparedSpeech(prepared: PreparedSpeech | null): void {
  if (prepared === null) return;
  try {
    prepared.audio.removeAttribute('src');
    prepared.audio.load();
  } catch { /* best effort: an unplayed element holds no listener and fires no event */ }
}

/** AD-738: factor out per-agent modulation resolution so both server and
 *  fallback paths apply AD-735 volume + AD-737 emotion modulation. #1910 A: `intent`
 *  is the reply's intent name (the queue entry's `emotion`); each caller decides which
 *  of the modulated values its path applies. */
function _resolveEffectiveProfile(
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  intent?: string,
): VoiceProfile {
  let effective: VoiceProfile = profile ?? {};
  if (agent_id) {
    try {
      const store = useStore.getState();
      // deriveAgentSignals takes a structurally-typed slice of the store;
      // cast through unknown because HXIState's NotificationView type is
      // a wider/branded shape than the helper's structural { tier? } guard.
      const signals = deriveAgentSignals(agent_id, store as unknown as Parameters<typeof deriveAgentSignals>[1]);
      effective = applyEmotionalModulation(
        {
          voice_name: profile?.voice_name,
          pitch: profile?.pitch ?? 0.9,
          rate: profile?.rate ?? 0.95,
          volume: profile?.volume ?? 0.8,
        },
        signals,
        intent,
      );
    } catch {
      /* fall through with unmodulated profile */
    }
  }
  return effective;
}

/** AD-738: fallback path — the pre-AD-738 SpeechSynthesisUtterance flow. */
function _speakBrowserFallback(
  text: string,
  profile: VoiceProfile | undefined,
  agent_id: string | undefined,
  emotion: string | undefined,
  utterance_id?: number,
  last?: boolean,
): void {
  if (!('speechSynthesis' in window)) {
    // BF-767 (review): this path used to return in silence, and the caller had
    // already been handed an ``utterance_id``. Correlating on that id turned a
    // silent no-op into a turn that waits forever -- before the id existed a
    // stray same-agent ``end`` could still unstick it, so narrowing the match
    // narrowed the rescue too. An id is a promise that an ``end`` follows, so
    // pay it here rather than leave the promise unkept.
    //
    // Reachable when ``speechSynthesis`` is absent but ``Audio`` is present:
    // ``speakResponse``'s own guard proceeds if EITHER exists. I could not
    // reproduce that browser shape -- the control in my probe failed, so I am
    // not claiming a measurement -- but the contract is wrong either way and
    // this makes it true on every path, sync and async alike.
    // ``utterance`` is required on SpeechEvent and there is no engine to build
    // a real one from, so this carries the text and nothing else. Every
    // in-tree listener reads ``type`` / ``agent_id`` / ``utterance_id``;
    // ``useLipSyncCapture`` and ``wakeWord`` act on 'end' by stopping and by
    // re-arming the mic, which is correct here -- nothing is going to play.
    _fire({
      type: 'end',
      agent_id,
      utterance: { text } as unknown as SpeechSynthesisUtterance,
      source: 'browser',
      utterance_id,
      ..._finalField(last, utterance_id),
    });
    return;
  }
  const utterance = new SpeechSynthesisUtterance(text);
  // #1910 A: the browser speaks the reply's whole intent rule (rate, pitch and volume).
  const effective = _resolveEffectiveProfile(profile, agent_id, emotion);
  utterance.rate = effective.rate ?? 0.95;
  utterance.pitch = effective.pitch ?? 0.9;
  utterance.volume = effective.volume ?? 0.8;
  const named = profile?.voice_name ? _resolveVoiceByName(profile.voice_name) : null;
  // AD-718e: prefer the profile's language family over the en fallback
  // before degrading to ``findPreferredVoice`` (which still prefers en).
  const langMatch = !named ? _resolveVoiceByLanguage(profile?.language) : null;
  const voice = named ?? langMatch ?? findPreferredVoice();
  if (voice) utterance.voice = voice;
  utterance.onstart = () => _fire({ type: 'start', agent_id, utterance, source: 'browser', utterance_id });
  // BF-655: onend and onerror share a single-settle guard so exactly one
  // terminal 'end' fires, whichever resolves first. speechSynthesis.cancel()
  // (a newer reply superseding this one) makes many browsers fire onerror
  // ('interrupted' / 'canceled'), NOT onend — without this the PTT gate,
  // modulation icon, and head-bob would latch forever. General onend flakiness
  // (long text, backgrounded tab) is the same class.
  let _ended = false;
  const _fireBrowserEnd = () => {
    if (_ended) return;
    _ended = true;
    _fire({ type: 'end', agent_id, utterance, source: 'browser', utterance_id, ..._finalField(last, utterance_id) });
  };
  utterance.onend = _fireBrowserEnd;
  utterance.onerror = _fireBrowserEnd;
  // 'boundary' reserved for AD-721b phoneme work; not wired in v1.
  speechSynthesis.speak(utterance);
}

/** AD-1291: stopping the current utterance must ALSO empty the backlog.
 *
 *  This is a regression the arbiter would otherwise introduce, in the seam
 *  between the new queue and an existing consumer. Before the queue, barge-in
 *  stopped the utterance and nothing followed it. With a queue, cancelling the
 *  current one would immediately dispatch the next -- so the Captain gets
 *  talked over by a backlog at the exact moment they try to speak.
 *
 *  Wired here rather than at each caller on purpose: every barge-in path
 *  already funnels through this function (`conversationController`'s
 *  `_onVadSpeechStart` calls it via `_stopSpeaking`), so one seam covers them
 *  all and no future caller can forget it. `wakeWord.ts` needs no change -- its
 *  speech subscription only sets the `_bargedIn` suppression flag and never
 *  cancels anything. */
export function stopSpeaking(): void {
  flushSpeechQueue('barge-in');
  _stopActiveUtterance();
}

/** BF-1027 (#1961, review round 1): stop ONE surface's speech. Its queued entries are dropped (with `reason`),
 *  and the utterance now playing is stopped only when that surface queued it, even after the queue let go of it
 *  at its join timeout (review round 2). A tab that loses a live call to
 *  another tab calls it, so the call's audio stops here at once (a long reply is one entry of many sentences)
 *  without silencing another surface (the Ship's Computer, a sibling profile) that is queued or speaking.
 *  `stopSpeaking` stays the Captain's stop of everything. */
export function stopSpeakingFor(owner: string, reason: string): void {
  flushSpeechQueue(reason, owner);
  if (_activeOwner === owner) _stopActiveUtterance();
}

/** AD-1291 / BF-918: stop the utterance now playing and the sentence queue feeding it: the device half of
 *  `stopSpeaking`, shared with `stopSpeakingFor` since BF-1027. */
function _stopActiveUtterance(): void {
  // Also ends any AD-1071 sentence queue still feeding the device: without
  // this, cancelling the current utterance would let its remaining sentences
  // keep synthesizing over the Captain.
  _activeUtteranceId = null;
  _activeOwner = null; // BF-1027 R2: a stopped device has no owner
  _wakeFirstSoundGates();
  if ('speechSynthesis' in window) {
    speechSynthesis.cancel();
  }
  // BF-918 (#1626): the server path too. Its <audio> used to play on after a
  // barge-in (only the browser engine was cancelled). Pausing fires that
  // utterance's one terminal 'end' (BF-655), and the sentence queue, whose
  // predicate is already false, stops and drops what it had prepared.
  if (_activeAudio !== null) {
    try { _activeAudio.pause(); } catch { /* BF-918: barge-in silences server audio too */ }
    _activeAudio = null;
  }
  noteSpeechStopped(); // BF-1148: nothing plays now, also where no 'end' comes
  // BF-918 M5 (#1626, R12): a sentence queue stopped between two sentences fires no
  // 'end' (nothing is playing) and can still be awaiting the next sentence's
  // synthesis; end the arbiter's wait for it now. After a pause above, that sentence's
  // 'end' (final) may come before or after this call, because a real audio element
  // delivers 'pause' asynchronously: the wait's `done` is idempotent, so the later is a no-op.
  const endWait = _endSentenceQueueWait;
  _endSentenceQueueWait = null;
  if (endWait !== null) endWait();
}

export function getAvailableVoices(): SpeechSynthesisVoice[] {
  if (!('speechSynthesis' in window)) return [];
  return speechSynthesis.getVoices().filter(v => v.lang.startsWith('en'));
}

/** BF-291 / AD-738f: one installed Piper voice from GET /api/avatars/tts/voices. */
export interface PiperVoiceEntry {
  name: string;
  lang: string;
  voice: string;
  quality: string;
  size_mb: number;
}

/** AD-738f S2 (#1868): one Kokoro voice the server can speak, with its licence. */
export interface KokoroVoiceEntry {
  name: string;
  lang: string;
  gender: 'female' | 'male';
  grade: string;
  license: string;
}

/** AD-738f S2 (#1868): the server's voice list for the profile picker. `null` when the server
 *  offers none the picker can use: a backend other than `piper` or `kokoro`, Kokoro with server
 *  TTS off or with no valid voice, a Piper answer that lists no voice, a failed request, or an
 *  answer that cannot be read as an object; the picker then lists browser voices. A Piper answer
 *  is BF-291's, as before: it does not depend on `enabled`, and a list of only nameless entries
 *  is an empty list, not `null`. */
export type ServerVoiceCatalogue =
  | { backend: 'piper'; voices: PiperVoiceEntry[] }
  | {
      backend: 'kokoro';
      voices: KokoroVoiceEntry[];
      current: string;
      roleVoices: Record<string, string>;
      licenseNote: string;
      gradeNote: string;
    };

const KOKORO_VOICE_ID = /^[ab][fm]_[a-z]+$/;

function _isKokoroEntry(v: unknown): v is KokoroVoiceEntry {
  if (typeof v !== 'object' || v === null) return false;
  const e = v as Record<string, unknown>;
  return typeof e.name === 'string' && KOKORO_VOICE_ID.test(e.name)
    && (e.lang === 'en-US' || e.lang === 'en-GB')
    && (e.gender === 'female' || e.gender === 'male')
    && typeof e.grade === 'string' && /^[A-F][+-]?$/.test(e.grade)
    && typeof e.license === 'string' && e.license.length > 0 && e.license.length <= 64;
}

function _catalogueNote(v: unknown): string {
  return typeof v === 'string' && v.length <= 600 ? v : '';
}

/** BF-291 / AD-738f S2: one GET of the server's voice list (as before S2). Tier-2
 *  log-and-degrade: never throws. Piper's branch is BF-291's unchanged. */
export async function getServerVoiceCatalogue(): Promise<ServerVoiceCatalogue | null> {
  if (typeof fetch !== 'function') return null;
  try {
    const resp = await fetch('/api/avatars/tts/voices', { method: 'GET' });
    if (!resp.ok) return null;
    const data = await resp.json();
    if (!data || typeof data !== 'object') return null;
    const voices: unknown[] = Array.isArray(data.voices) ? data.voices : [];
    if (data.backend === 'piper') {
      if (voices.length === 0) return null;
      return {
        backend: 'piper',
        voices: voices.filter((v: unknown): v is PiperVoiceEntry =>
          typeof v === 'object' && v !== null && typeof (v as PiperVoiceEntry).name === 'string'),
      };
    }
    if (data.backend !== 'kokoro' || data.enabled !== true) return null;
    const kokoro = voices.filter(_isKokoroEntry).map(v => ({
      name: v.name, lang: v.lang, gender: v.gender, grade: v.grade, license: v.license,
    }));
    if (kokoro.length === 0) return null;
    const roleVoices: Record<string, string> = {};
    const roles = data.role_voices;
    if (roles && typeof roles === 'object' && !Array.isArray(roles)) {
      for (const [role, voice] of Object.entries(roles as Record<string, unknown>)) {
        if (typeof voice === 'string' && KOKORO_VOICE_ID.test(voice)) roleVoices[role] = voice;
      }
    }
    const current = typeof data.current === 'string' && KOKORO_VOICE_ID.test(data.current) ? data.current : '';
    return {
      backend: 'kokoro', voices: kokoro, current, roleVoices,
      licenseNote: _catalogueNote(data.license_note), gradeNote: _catalogueNote(data.grade_note),
    };
  } catch {
    return null;
  }
}

export function setPreferredVoiceName(name: string | null): void {
  cachedVoice = null;
  if (name) {
    localStorage.setItem('hxi_voice_name', name);
  } else {
    localStorage.removeItem('hxi_voice_name');
  }
}

export function getCurrentVoiceName(): string {
  const voice = findPreferredVoice();
  return voice?.name || 'Default';
}

/** AD-718: Strip markdown formatting for cleaner TTS playback.
 *
 *  BF-929 (#1667): a paragraph break is a pause, and the text marks it with a period, but only when the
 *  paragraph does not already end a sentence. A paragraph that ends in ``.``, ``!`` or ``?`` (optionally
 *  followed by closing quotes or brackets) keeps its own mark and gets one space: the unconditional period
 *  made ``end.`` into ``end..``, which Piper reads aloud as "dot" (and ``?`` into ``?.``). Trailing spaces
 *  before the break and a run of blank lines are one pause. An ellipsis and a decimal are left as they are.
 *  A run of two or more spaces or tabs that no break follows is matched whole by the expression's second
 *  alternative and returned unchanged: that keeps the scan from restarting inside the run, which costs time
 *  quadratic in its length, and this text is stripped on the page's own thread. */
export function stripMarkdownForSpeech(text: string): string {
  return text
    .replace(/\*\*(.+?)\*\*/g, '$1')
    .replace(/\*(.+?)\*/g, '$1')
    .replace(/#{1,6}\s/g, '')
    .replace(/[-•]\s/g, '')
    .replace(/---+/g, '')
    .replace(/`(.+?)`/g, '$1')
    .replace(/\[(.+?)\]\(.+?\)/g, '$1')
    .replace(/([.!?]["')\]}\u201d\u2019\u00bb]*)?(?:[ \t]*\n{2,}|[ \t]{2,})/g, (whole: string, end?: string) => (!whole.includes('\n') ? whole : end ? `${end} ` : '. '))
    .trim();
}
