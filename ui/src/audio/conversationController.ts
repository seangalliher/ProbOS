/**
 * AD-747 — ConversationController (always-on natural conversation mode).
 *
 * Wires together five subsystems shipped in prior waves to give the
 * Captain a hands-free duplex with the active DM agent:
 *
 *   - BF-318  speechRecognitionArbiter   (mic lease at PRIORITY_CONVERSATION)
 *   - AD-705a whisperStt                  (VAD-bounded local transcription)
 *   - AD-733c-7-5 voiceActivity           (Silero VAD speech_start/_end)
 *   - voice.ts stopSpeaking               (barge-in)
 *   - WardRoom DM /api/agent/{id}/chat    (transcript submission)
 *
 * State machine:
 *
 *   inactive
 *     → arm + arbiter grant ⇒ listening
 *   listening
 *     → VAD speech_start    ⇒ listening  (no state change; visual cue)
 *     → VAD speech_end +
 *       whisper transcript  ⇒ transcribing
 *   transcribing
 *     → fetch POST          ⇒ submitted
 *   submitted
 *     → agent reply + TTS   ⇒ agent_speaking
 *     → TTS onended         ⇒ silence_pending (30s timer)
 *   agent_speaking
 *     → VAD speech_start +
 *       barge_in_enabled    ⇒ listening   (voice.stopSpeaking() fires)
 *   silence_pending
 *     → 30s expiry          ⇒ inactive   (lease released; wake-word
 *                                          resumes via BF-318 onReleased)
 *     → user speech         ⇒ listening
 *   (call path, ``replyActive`` given: the 30s counts only quiet after the agent's turn; BF-1025 S1)
 *   (call path: speech while the agent's turn is pending is held and sent as the next turn; BF-1088)
 *   (call path: while the view reports the reply playing, the AD-760 detector listens; a fire stops the reply; BF-1025 S2b-2)
 *   (group call: the same while the view reports a crew reply playing, and the episode line reads path=group; BF-1025 S2b-4)
 *
 * A higher-priority mic holder preempts the conversation through the
 * BF-318 priority order. ``onPreempted`` triggers a clean disarm; the
 * caller may re-arm on the next active-agent signal. While an arm listens,
 * ProfileChatTab's mic press opens no capture of its own: it keeps or
 * restarts the arm's through ``OpenMicCapture`` (BF-1025 S2a), unless that
 * restart fails (``_restartCapture``). A press that opens a capture takes a
 * press-to-talk lease, on the browser or the local engine, and its grant
 * preempts a lease this controller holds (BF-1107).
 *
 * Privacy invariant (AD-733c-7): no audio bytes leave the browser.
 * The controller only sees transcript text; the only outgoing payload
 * is the text body of /api/agent/{id}/chat.
 */

import {
  acquire as _arbiterAcquire,
  release as _arbiterRelease,
  PRIORITY_CONVERSATION,
  type Lease,
} from './speechRecognitionArbiter';
import {
  armTransformersStt as armWhisperStt,
  disarmTransformersStt as disarmWhisperStt,
  onTransformersTranscript as _onWhisperTranscript,
} from './transformersStt';
// BF-1029 S3 (#1964): the status store, not the speech module, so no factory mock of that module needs a new name.
import { getTransformersSttStatus, onTransformersSttStatus } from './transformersSttStatus';
import {
  subscribePcm as _subscribePcm,
  type PcmTapHandler,
} from './voiceActivity';
import { stopSpeaking as _stopSpeaking } from './voice';
import { attachBargeInDetector as _attachBargeInDetector, type BargeInEpisode } from './bargeInDetector';
import { CONVERSATION_PAUSE_DEFAULT_MS } from './conversationTuning';
import { crewScopeRefusal, jsonPost, readJson } from '../utils/crewScopeFetch';

export type ConversationState =
  | 'inactive'
  | 'listening'
  | 'transcribing'
  | 'submitted'
  | 'agent_speaking'
  | 'silence_pending';

/** BF-1025 S2a (#1959): an arm's handle to the open mic's capture (``ArmOptions.onCapture``). */
export interface OpenMicCapture {
  /** False when this arm no longer owns the controller or holds no capture, and while a speech-worker failure or a
   *  teardown of the speech module has marked its capture lost (BF-1029 S3's ``_sttCaptureLost``; BF-1112 added the
   *  teardown). The next status with a worker clears the mark, then queues one retap; clearing the mark does not
   *  wait for that retap. */
  live(): boolean;
  /** Drops what the capture has heard (an utterance in progress and every utterance not yet transcribed) and
   *  listens afresh; the arm's transcript and voice-activity subscriptions stay. After a speech-worker failure it
   *  is the explicit arm that starts a new worker (BF-1011). False when this arm does not own the controller, when
   *  an earlier restart failed, or when the capture could not start again; after a failed restart the arm captures
   *  nothing until it ends. */
  restart(): boolean;
  /** BF-1025 S2b-2 (#1959): the view reports whether the agent's reply is playing. For an arm given ``submitTranscript``
   *  that owns the controller, ``true`` attaches the AD-760 detector once the capture is tapped, unless
   *  ``bargeInEnabled`` is false, and ``false`` detaches it. A fire detaches it and calls ``ArmOptions.onBargeIn``; the
   *  next ``true`` attaches it again. Ignored by an arm that does not own the controller and by an arm without
   *  ``submitTranscript``, whose detector follows ``agent_speaking``. BF-1025 S2b-4: ``'group'`` is ``true`` for a crew
   *  reply in a group call, and its episode line reads ``path=group``; BF-1135: ``'chat'`` is ``true`` for a reply in a
   *  1:1 chat outside a call (``path=chat``). A detector keeps the path it attached with until it detaches. */
  agentSpeaking(playing: boolean | 'group' | 'chat'): void;
}

export interface ArmOptions {
  agentId: string;
  /** Optional history payload to include with the chat POST.
   *  When omitted, history is the empty list. */
  historyProvider?: () => Array<{ role: string; content: string }>;
  /** Fires whenever the controller transitions state. */
  onStateChange?: (state: ConversationState) => void;
  /** Fires on every transcript before submission (HXI hook for the
   *  transcript-preview pill — forward marker AD-747-10). */
  onTranscript?: (text: string) => void;
  /** Fires when the controller posts a chat reply (HXI hook). */
  onAgentReply?: (text: string) => void;
  /** BF-1102 (#2034 F9): fires with the Captain's words when the route's crew-scope check refuses the built-in chat
   *  POST (`crewScopeRefusal`). The controller then returns to listening, as for any other non-OK answer. */
  onRefused?: (notice: string) => void;
  /** AD-985: submission override. When provided, a completed utterance is
   *  handed to this callback INSTEAD of the built-in 1:1
   *  ``/api/agent/{id}/chat`` POST. BF-1135: the profile chat gives it for a
   *  1:1 chat and for a call, and sends the turn as the composer does. The
   *  replies are spoken by the view, so the controller does NOT manage
   *  ``agent_speaking``/``onAgentReply`` in this mode: after the submit
   *  resolves it goes straight to ``silence_pending`` (mic stays live, gated by
   *  ``canListen``) to await the Captain's next turn. Fire-and-forget is fine —
   *  the controller only awaits the submit's own completion, not the replies. */
  submitTranscript?: (
    text: string,
    history: Array<{ role: string; content: string }>,
  ) => Promise<void>;
  /** AD-985: echo-gate predicate, checked before a transcript is accepted.
   *  Returns ``false`` when the mic must NOT listen right now: the profile
   *  chat returns ``false`` while the meeting voice speaks (AD-922) or this
   *  agent's own TTS plays (BF-300). A dropped echo refreshes the silence
   *  timer (room activity keeps the session alive). When omitted, all
   *  transcripts are accepted. */
  canListen?: () => boolean;
  /** BF-1148 (#2034 F342): whether the crew speaks in a way that no barge-in can stop (``'start'``, asked when an
   *  utterance begins), and whether any speech plays or has just ended (``'end'``, asked when he falls silent). An
   *  utterance for which both were true is dropped: it is the echo of that speech, or cannot be told from it. It is
   *  asked then because a transcript arrives only after the end-of-speech pause, when the speech is usually over. */
  crewSpeaking?: (at: 'start' | 'end') => boolean;
  /** BF-1025 S1 (#1959): the "the agent's turn is not over" signal (a reply is pending or speech is
   *  playing). When given, the release timer counts only quiet time: it disarms after
   *  ``silenceTimeoutMs`` with this false, and trusts it for at most REPLY_HOLD_MAX_MS from
   *  the release period's start. When omitted, the timer runs once, from the moment
   *  ``markAgentReplyComplete`` or the submit starts it. */
  replyActive?: () => boolean;
  /** BF-1088 (#2183): the call path (``submitTranscript`` given) holds an utterance spoken while
   *  ``replyActive`` says the agent's turn is pending, or while an earlier one is held, and submits the
   *  held text as the Captain's next turn at the first release-timer look that finds the turn over and at
   *  least min(HELD_TURN_QUIET_MS, release time) after the quiet clock last restarted: a look that found
   *  the turn pending, a hold, or the release timer's start or refresh (an echo drop refreshes it). This
   *  hears the held text (the utterances so far, joined by one space) on each hold, and ``null`` when
   *  it is submitted. A held text is dropped when the arm ends; this is not called then. */
  onHeldTranscript?: (text: string | null) => void;
  /** BF-1025 S2a (#1959): called once per arm with this arm's ``OpenMicCapture``. An observer that throws does
   *  not stop the arm. */
  onCapture?: (capture: OpenMicCapture) => void;
  /** BF-1025 S2b-1 (#1959): the end-of-speech pause (ms) this arm asks the voice-activity tap for. The tap reads it
   *  at each silent frame of a pause after the first, which only starts the silence clock, so a change applies at
   *  the next such frame without a re-arm; it bounds the value (BF-316's 700 ms floor, the 5 s cap).
   *  CONVERSATION_PAUSE_DEFAULT_MS when omitted, when it throws (reported once per page), or when it returns
   *  anything but a finite number. */
  speechEndHangoverMs?: () => number;
  /** BF-1025 S2b-1 (#1959): ``true`` when a pause in the Captain's speech begins; ``false`` when speech resumes, when
   *  the speech ends and when the voice-activity loop stops, so ``false`` can come with no pause running. Heard
   *  while this arm owns the controller: a speech end or loop stop the tap tells from its copy of the subscribers
   *  after the arm ended is dropped. The tap reports an observer that throws and goes on. */
  onPause?: (pausing: boolean) => void;
  /** BF-1025 S2b-2 (#1959): a call arm's detector fired (``OpenMicCapture.agentSpeaking``): the Captain spoke over the
   *  reply. The view stops the speech. The capture is not restarted, so his utterance in progress is kept. A throw is
   *  caught by the detector (Tier-2), after the detector has detached. */
  onBargeIn?: () => void;
  /** Defaults; tests override. */
  silenceTimeoutMs?: number;
  /** ``cognitive.conversation_barge_in_enabled`` (the view reads it at each arm); ``false`` attaches no detector. */
  bargeInEnabled?: boolean;
  /** AD-760: Schmitt-trigger barge-in detector tuning. All optional;
   *  defaults applied at the controller read site so existing callers
   *  remain source-compatible. See bargeInDetector.ts for semantics. */
  bargeInOnsetConfidence?: number;
  bargeInOffsetConfidence?: number;
  bargeInDebounceMs?: number;
  bargeInReleaseMs?: number;
  bargeInAmplitudeFloorDb?: number;
  bargeInCooldownMs?: number;
}

// Module state (single active controller per browser session).
let _state: ConversationState = 'inactive';
let _agentId: string | null = null;
let _lease: Lease | null = null;
let _whisperUnsubArmed: (() => void) | null = null;
let _transcriptUnsub: (() => void) | null = null;
let _vadUnsub: (() => void) | null = null;
let _silenceTimer: ReturnType<typeof setTimeout> | null = null;
let _replyHoldSince = 0; // BF-1025 S1: Date.now() of the Captain's last submitted turn (call path)
let _idleSince = 0; // BF-1025 S1: Date.now() when the call last had a pending reply or speech
let _heldTranscript: string | null = null; // BF-1088: the Captain's call speech waiting for the agent's turn to end
let _begunUnderCrew = false; // BF-1148: the utterance in progress began while the crew spoke
let _quietUnderCrew: boolean | null = null; // BF-1148: its last pause began while speech played; null: no pause runs
let _heardOnlyCrew = false; // BF-1148: both were true for the utterance that closed last, so its transcript is dropped
let _opts: ArmOptions | null = null;
let _bargeInDisarm: (() => void) | null = null;
let _agentPlaying: boolean | 'group' | 'chat' = false; // BF-1025 S2b-2: the view reports the agent's reply playing (agentSpeaking); S2b-4: 'group'; BF-1135: 'chat'
let _sttStatusUnsub: (() => void) | null = null; // BF-1029 S3: this arm's watch on the speech model's status
let _sttCaptureLost = false; // BF-1029 S3, BF-1112: a speech-worker failure or a teardown cancelled this arm's capture
let _ownershipGeneration = 0;

type ControllerOwner = Readonly<{
  generation: number;
  opts: ArmOptions;
  agentId: string;
}>;

type PendingAcquisition = Readonly<{
  generation: number;
  opts: ArmOptions;
  agentId: string;
  invalidatedGeneration: number;
}>;

type PendingInactiveNotification = Readonly<{
  epoch: number;
  invalidatedGeneration: number;
  opts: ArmOptions;
}>;

let _pendingAcquisition: PendingAcquisition | null = null;
let _inactiveNotificationEpoch = 0;
let _pendingInactiveNotification: PendingInactiveNotification | null = null;
const _stateListeners: Set<(s: ConversationState) => void> = new Set();

// Approximate frame cadence used to translate ms tuning knobs into
// frame counts for the Schmitt detector. voiceActivity emits one
// frame per 30 ms (480 samples @ 16 kHz). Keep in sync with
// ``voiceActivity.FRAME_SAMPLES``.
const _FRAME_MS = 30;

/** BF-1025 S1: how often a call's release timer reads ``replyActive``. */
const REPLY_POLL_MS = 1000;
/** BF-1025 S1: ``replyActive`` keeps a call's open mic for at most this long after the Captain's last
 *  utterance: a turn start of up to 60 s (#1959; BF-932 measured 19-41 s) plus up to 120 s of spoken
 *  reply. A signal stuck true cannot keep the mic open longer than this plus the release time. */
export const REPLY_HOLD_MAX_MS = 180_000;
/** BF-1088 (#2183): held speech goes at the first release-timer look that finds the turn over and at least
 *  this long after the quiet clock last restarted (a look that found the turn pending, a hold, or the timer's
 *  start or refresh; an echo drop refreshes it). ``replyActive`` is false for
 *  a moment between a reply's arrival and its first audio, and between two crew replies (synthesis; BF-918
 *  aims at about 1.5 s to first audio), and a turn sent in that gap would cut the crew's spoken replies
 *  short. Capped at the release time: with a release time above 0, held speech goes before the release. */
export const HELD_TURN_QUIET_MS = 4_000;

function _owns(owner: ControllerOwner): boolean {
  return (
    owner.generation === _ownershipGeneration
    && owner.opts === _opts
    && owner.agentId === _agentId
  );
}

/** BF-1025 S2b-4 (#1959): the arm an episode line names. */
type BargeInPath = 'call' | 'chat' | 'group';

/** AD-760: attach the detector for this owner unless one listens or ``bargeInEnabled`` is false. ``path`` names the arm
 *  in the episode line: ``call`` (BF-1025 S2b-2, ``OpenMicCapture.agentSpeaking(true)``), ``group`` (BF-1025 S2b-4,
 *  ``agentSpeaking('group')``) or ``chat`` (BF-1135, ``agentSpeaking('chat')``; also ``agent_speaking``). */
function _attachBargeIn(owner: ControllerOwner, path: BargeInPath, onBargeIn: () => void): boolean {
  if (!_owns(owner)) return false;
  if (_bargeInDisarm !== null) return true;
  if (owner.opts.bargeInEnabled === false) return true;
  const onset = owner.opts.bargeInOnsetConfidence ?? 0.80;
  const offset = owner.opts.bargeInOffsetConfidence ?? 0.40;
  const debounceMs = owner.opts.bargeInDebounceMs ?? 250;
  const releaseMs = owner.opts.bargeInReleaseMs ?? 100;
  const amplitudeFloorDb = owner.opts.bargeInAmplitudeFloorDb ?? -45;
  const cooldownMs = owner.opts.bargeInCooldownMs ?? 500;
  const debounceFrames = Math.max(1, Math.round(debounceMs / _FRAME_MS));
  const releaseFrames = Math.max(1, Math.round(releaseMs / _FRAME_MS));
  if (!_owns(owner)) return false;
  _bargeInDisarm = _attachBargeInDetector({
    onsetConfidence: onset,
    offsetConfidence: offset,
    debounceFrames,
    releaseFrames,
    amplitudeFloorDb,
    cooldownMs,
    onBargeIn,
    onEpisode: (episode) => _logBargeInEpisode(path, episode, { onset, floorDb: amplitudeFloorDb, debounceFrames }),
  });
  if (_owns(owner)) return true;
  _detachBargeIn();
  return false;
}

function _detachBargeIn(): void {
  if (_bargeInDisarm !== null) {
    try { _bargeInDisarm(); } catch { /* Tier-2 */ }
    _bargeInDisarm = null;
  }
}

/** BF-1025 S2b-2 (#1959): one console line per detector episode, so the Captain can tune barge-in by ear. Numbers
 *  only: no audio and no words (AD-733c-7). */
function _logBargeInEpisode(
  path: BargeInPath,
  episode: BargeInEpisode,
  tuning: Readonly<{ onset: number; floorDb: number; debounceFrames: number }>,
): void {
  const fields: Array<[string, string | number]> = [
    ['path', path],
    ['outcome', episode.fired ? 'fired' : 'missed'],
    ['frames', episode.frames],
    ['frames_over_floor', episode.framesOverFloor],
    ['peak_score', episode.peakScore.toFixed(2)],
    ['peak_score_over_floor', episode.peakScoreOverFloor.toFixed(2)],
    ['peak_dbfs', episode.peakDbfs.toFixed(1)],
    ['onsets_cancelled', episode.onsetsCancelled],
    ['onset', tuning.onset],
    ['floor_db', tuning.floorDb],
    ['debounce_frames', tuning.debounceFrames],
  ];
  console.info(['BF-1025 barge-in', ...fields.map(([name, value]) => `${name}=${value}`)].join(' '));
}

/** BF-1025 S2b-2 (#1959): ``OpenMicCapture.agentSpeaking``. */
function _agentSpeaking(owner: ControllerOwner, playing: boolean | 'group' | 'chat'): void {
  if (!_owns(owner)) return;
  if (owner.opts.submitTranscript === undefined) return; // BF-1025 S2b-2: without it the detector follows agent_speaking
  _agentPlaying = playing;
  _syncCallBargeIn(owner);
}

/** BF-1025 S2b-2 (#1959): a call arm's detector listens while its reply is reported playing and its capture is tapped
 *  (the voice-activity subscription exists only once the mic lease is granted). */
function _syncCallBargeIn(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (_agentPlaying && _vadUnsub !== null) {
    _attachBargeIn(owner, _agentPlaying === true ? 'call' : _agentPlaying, () => _onCallBargeIn(owner));
  } else {
    _detachBargeIn(); // BF-1025 S2b-2: the reply ended, or the capture is not tapped yet
  }
}

/** BF-1025 S2b-2 (#1959): the Captain spoke over the reply in a call. The capture is not restarted: that would drop
 *  his utterance in progress (BF-1025 S2a). */
function _onCallBargeIn(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  _detachBargeIn(); // BF-1025 S2b-2: one barge-in per report; the view's next agentSpeaking(true) listens again
  owner.opts.onBargeIn?.(); // a throw is caught by the detector (Tier-2)
}

function _setState(owner: ControllerOwner, next: ConversationState): boolean {
  if (!_owns(owner)) return false;
  if (_state === next) return true;
  const prev = _state;
  _state = next;
  // AD-760: attach/detach Schmitt-trigger barge-in detector on
  // agent_speaking entry/exit. Detector subscribes to the PCM tap and
  // delivers Silero score + RMS-derived dBFS via per-frame onFrame.
  if (next === 'agent_speaking') {
    // SRP: the detector fires the user-spoke event; _onVadSpeechStart handles the transition, _stopSpeaking and the
    // silence-timer cancel.
    if (!_attachBargeIn(owner, 'chat', () => _onVadSpeechStart(owner))) return false;
  } else if (prev === 'agent_speaking') {
    _detachBargeIn();
  }
  if (!_owns(owner)) return false;
  // BF-1088 (#2183): an observer that throws must not leave the transition half done; in a call it left
  // silence_pending with no release-timer looks, and held speech waited for the arm's end.
  try { owner.opts.onStateChange?.(next); } catch { /* Tier-2 */ }
  if (!_owns(owner)) return false;
  for (const l of [..._stateListeners]) {
    if (!_owns(owner)) return false;
    try {
      l(next);
    } catch {
      // Tier-2.
    }
    if (!_owns(owner)) return false;
  }
  return true;
}

export function getConversationState(): ConversationState {
  return _state;
}

export function onConversationState(
  listener: (state: ConversationState) => void,
): () => void {
  _stateListeners.add(listener);
  return () => {
    _stateListeners.delete(listener);
  };
}

/** Arm the controller. Every accepted non-empty arm replaces prior ownership. */
export function armConversationMode(opts: ArmOptions): () => void {
  if (!opts.agentId) {
    // No active agent — no-op. Caller is expected to invoke arm only
    // when a DM thread is active.
    return () => undefined;
  }

  _ownershipGeneration += 1;
  const generation = _ownershipGeneration;
  _pendingAcquisition = null;
  _teardownInvalidatedOwner({
    releaseLease: true,
    notifyInactive: _state !== 'inactive',
    expectedGeneration: generation,
  });
  if (_ownershipGeneration !== generation) return () => undefined;
  _opts = opts;
  _agentId = opts.agentId;
  const owner: ControllerOwner = {
    generation,
    opts,
    agentId: opts.agentId,
  };
  try {
    opts.onCapture?.({
      live: () => _owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost,
      restart: () => _restartCapture(owner),
      agentSpeaking: (playing) => _agentSpeaking(owner, playing),
    });
  } catch {
    // Tier-2: an observer that throws must not stop the arm (BF-1025 S2a).
  }
  const lease = _arbiterAcquire({
    holder: 'conversation',
    priority: PRIORITY_CONVERSATION,
    onAcquired: (grantedLease) => {
      if (!_owns(owner)) {
        if (
          _pendingAcquisition?.generation === owner.generation
          && _pendingAcquisition.opts === owner.opts
          && _pendingAcquisition.agentId === owner.agentId
          && _pendingAcquisition.invalidatedGeneration === _ownershipGeneration
        ) {
          _pendingAcquisition = null;
        }
        _arbiterRelease(grantedLease);
        return;
      }
      _lease = grantedLease;
      _wireSubscriptionsAndListen(owner);
    },
    onPreempted: () => {
      if (!_owns(owner)) return;
      // A higher-priority holder (press-to-talk) grabbed the mic.
      // The arbiter already invalidated this lease, so do not release it.
      _ownershipGeneration += 1;
      const invalidatedGeneration = _ownershipGeneration;
      _pendingAcquisition = null;
      _teardownInvalidatedOwner({
        releaseLease: false,
        notifyInactive: false,
        expectedGeneration: invalidatedGeneration,
      });
      _enqueuePreemptedInactiveNotification(owner.opts, invalidatedGeneration);
    },
  });
  if (lease === null && _owns(owner)) {
    // Queued: invalidate the controller activation while preserving only the
    // exact callback bookkeeping needed to release a later stale grant.
    _ownershipGeneration += 1;
    _pendingAcquisition = {
      generation: owner.generation,
      opts: owner.opts,
      agentId: owner.agentId,
      invalidatedGeneration: _ownershipGeneration,
    };
    _opts = null;
    _agentId = null;
    _lease = null;
    _state = 'inactive';
  }
  return () => {
    if (_owns(owner)) _disarmOwned(owner);
  };
}

/** BF-1025 S2b-1 (#1959): set once an arm's pause getter has thrown, so the failure is reported once per page and
 *  not at each silent frame. */
let _pauseGetterFailureReported = false;

/** BF-1025 S2b-1 (#1959): the pause this arm asks the tap for: its ``speechEndHangoverMs`` when that returns a
 *  finite number, else CONVERSATION_PAUSE_DEFAULT_MS (conversationTuning.ts). */
function _askedPauseMs(owner: ControllerOwner): number {
  try {
    const value = owner.opts.speechEndHangoverMs?.();
    if (typeof value === 'number' && Number.isFinite(value)) return value;
  } catch (err) {
    // Log-and-degrade, once per page: a pause getter that throws keeps the default pause.
    if (!_pauseGetterFailureReported) {
      _pauseGetterFailureReported = true;
      console.warn('[voice] BF-1025: the pause getter of a conversation arm failed; the arm keeps the default pause.', err);
    }
  }
  return CONVERSATION_PAUSE_DEFAULT_MS;
}

/** BF-1025 S2b-1 (#1959): ``ArmOptions.onPause``, while this arm owns the controller. The tap tells a speech end
 *  and a loop stop from a copy of its subscribers, so a handler removed earlier in that copy is still called. */
function _forwardPause(owner: ControllerOwner, pausing: boolean): void {
  if (_owns(owner)) owner.opts.onPause?.(pausing);
}

/** BF-1148 (#2034 F342): notes when an utterance begins, falls silent, goes on and closes (``ArmOptions.crewSpeaking``).
 *  The verdict stands until the next utterance closes, because one utterance can bring more than one transcript event.
 *  An utterance can close without a pause: a device reopen ends it (BF-1032). */
function _markCrewSpeech(owner: ControllerOwner, at: 'start' | 'pause' | 'resume' | 'close'): void {
  const crewSpeaking = owner.opts.crewSpeaking;
  if (!_owns(owner) || crewSpeaking === undefined) return;
  if (at === 'close') {
    _heardOnlyCrew = _begunUnderCrew && (_quietUnderCrew ?? crewSpeaking('end'));
    return;
  }
  if (at === 'start') _begunUnderCrew = crewSpeaking('start');
  _quietUnderCrew = at === 'pause' ? crewSpeaking('end') : null;
}

function _wireSubscriptionsAndListen(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  // STT.
  _whisperUnsubArmed = armWhisperStt();
  if (!_owns(owner)) return;
  // BF-1029 S3 (#1964), BF-1112: a failed worker or a teardown cancels this capture; the arm taps the next worker.
  _sttStatusUnsub = onTransformersSttStatus(() => _onSttStatus(owner));
  if (!_owns(owner)) return;
  _transcriptUnsub = _onWhisperTranscript((text: string) => {
    if (!_owns(owner)) return;
    void _onTranscript(owner, text);
  });
  if (!_owns(owner)) return;
  // VAD speech_start / speech_end.
  const vadHandler: PcmTapHandler = {
    // The controller doesn't need the raw PCM stream — whisperStt
    // already taps it. We only care about VAD events.
    onFrame: () => undefined,
    onSpeechStart: () => { _markCrewSpeech(owner, 'start'); _onVadSpeechStart(owner); },
    // BF-1025 S1: conversation mode waits for the Captain's pause before ending his turn. S2b-1: the tap reads
    // this at each silent frame of a pause after the first, so a pause picked while armed applies at the next one.
    get speechEndHangoverMs(): number {
      return _askedPauseMs(owner);
    },
    // BF-1025 S2b-1 (#1959): ``ArmOptions.onPause``; the end of speech and a stopped loop end a pause too. The
    // transcript itself still comes from whisperStt's pipeline when the utterance closes.
    onPauseChange: (pausing: boolean) => { _markCrewSpeech(owner, pausing ? 'pause' : 'resume'); _forwardPause(owner, pausing); },
    onSpeechEnd: () => { _markCrewSpeech(owner, 'close'); _forwardPause(owner, false); },
    onLoopStopped: () => _forwardPause(owner, false),
  };
  _vadUnsub = _subscribePcm(vadHandler);
  if (!_owns(owner)) return;
  _setState(owner, 'listening');
  _syncCallBargeIn(owner); // BF-1025 S2b-2: a reply reported before the capture was tapped
}

/** BF-1029 slice 3 (#1964): a failed speech worker cancels every capture, this arm's too (transformersStt's
 *  ``_failWorker``), and the arm went on listening and heard nothing, even after a mic press loaded the model
 *  again. BF-1112 (#2034 F245): a teardown (``terminateTransformersStt``, which publishes ``idle``) cancels every
 *  capture too. So a status with no worker, ``error`` or ``idle``, marks this arm's capture lost. The next status
 *  with a worker (``resolving``, ``loading`` or ``ready``) clears the mark and queues one retap, which taps only
 *  if the status still has a worker when it runs; a status with no worker before then marks the capture lost
 *  again. The arm never starts a worker itself after a failure or a teardown: only an explicit arm retries a
 *  failed model (BF-1011). */
function _onSttStatus(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  const state = getTransformersSttStatus().state;
  if (state === 'error' || state === 'idle') {
    _sttCaptureLost = true;
    return;
  }
  if (!_sttCaptureLost) return;
  _sttCaptureLost = false; // at most one tap per lost capture
  // A new worker's status is published from inside its session start (transformersStt.ts ``_createSession`` or
  // ``_startInit``, before its queue flush), so this arm taps after that start returns.
  queueMicrotask(() => _retapAfterFailure(owner));
}

function _retapAfterFailure(owner: ControllerOwner): void {
  const state = getTransformersSttStatus().state;
  if (!_owns(owner) || state === 'error' || state === 'idle') return;
  try {
    _whisperUnsubArmed = armWhisperStt();
  } catch {
    console.warn('Conversation mode could not tap the restarted speech model; switching the mic mode arms it again.');
  }
}

/** BF-1025 S2a (#1959): ``OpenMicCapture.restart``. Cancelling the speech-to-text module's legacy capture settles
 *  its jobs (``transformersStt.ts`` ``_cancelCapture``), so no transcript of audio heard before the restart arrives.
 *  After a speech-worker failure the capture is already cancelled and no worker is resident, so the arm below starts
 *  one, and the ``loading`` or ``resolving`` status it publishes clears ``_sttCaptureLost`` (``_onSttStatus``). */
function _restartCapture(owner: ControllerOwner): boolean {
  if (!_owns(owner) || _whisperUnsubArmed === null) return false;
  disarmWhisperStt();
  _whisperUnsubArmed = null;
  try {
    _whisperUnsubArmed = armWhisperStt();
  } catch {
    // Tier-2: ``live()`` now reads false, so mic presses open a capture of their own until the arm ends. The arm also
    // stops watching the speech model's status, so slice 3's retap cannot tap the legacy capture beside one of them.
    _sttStatusUnsub?.(); // BF-1025 S2a: no retap after a failed restart
    _sttStatusUnsub = null;
    console.warn('Open mic capture could not restart; mic presses open a capture of their own until the arm ends.');
    return false;
  }
  return true;
}

function _onVadSpeechStart(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (_state === 'agent_speaking') {
    // Barge-in: user spoke over the agent's TTS reply.
    const bargeOn = owner.opts.bargeInEnabled !== false;
    if (bargeOn) {
      if (!_owns(owner)) return;
      try {
        _stopSpeaking();
      } catch {
        // Tier-2.
      }
      if (!_owns(owner)) return;
      _cancelSilenceTimer(owner);
      if (!_owns(owner)) return;
      _setState(owner, 'listening');
    }
  }
  // In other states VAD speech_start is informational only.
}

async function _onTranscript(owner: ControllerOwner, text: string, fromHold = false): Promise<void> {
  if (!_owns(owner)) return;
  const trimmed = (text || '').trim();
  if (!trimmed) return;
  if (!_owns(owner) || _state === 'inactive') return;
  // BF-1148 (#2034 F342): spoken wholly while the crew spoke. Held speech was judged when it was heard.
  if (_heardOnlyCrew && !fromHold) {
    _refreshSilenceTimer(owner); // BF-1148: room activity, as for the echo gate below
    return;
  }
  // AD-985: meeting-wide echo gate. When a crew member is mid-TTS the mic must
  // not transcribe their speech, so drop the transcript. A dropped echo is
  // ROOM ACTIVITY, so refresh the silence timer to keep the session alive
  // through a long crew turn (otherwise a >30s crew discussion would release
  // the mic mid-meeting). The 1:1 path passes no canListen and is unaffected.
  // BF-1088: held speech passed this gate when it was heard, so it is not gated again when it is sent.
  if (owner.opts.canListen && !fromHold) {
    if (!_owns(owner)) return;
    const canListen = owner.opts.canListen();
    if (!_owns(owner)) return;
    if (!canListen) {
      _refreshSilenceTimer(owner);
      return;
    }
  }
  // BF-1088 (#2183): in a call, speech while the agent's turn is pending, or behind speech already held,
  // waits and goes as the next turn: the send path drops a turn while a reply is pending.
  if (!fromHold && owner.opts.submitTranscript !== undefined
    && (_heldTranscript !== null || _turnPending(owner, Date.now()))) {
    _holdTranscript(owner, trimmed);
    return;
  }
  if (!_owns(owner)) return;
  _cancelSilenceTimer(owner);
  if (!_owns(owner)) return;
  // BF-1088 (#2183): a preview observer that throws must not lose the turn. It runs after the release timer is
  // cancelled, so a throw also left silence_pending with no looks for speech held later.
  try { owner.opts.onTranscript?.(trimmed); } catch { /* Tier-2 */ }
  if (!_owns(owner)) return;
  if (!_setState(owner, 'transcribing')) return;
  if (!_owns(owner)) return;
  const history = owner.opts.historyProvider?.() ?? [];
  if (!_owns(owner)) return;
  if (!_setState(owner, 'submitted')) return;
  if (!_owns(owner)) return;
  if (owner.opts.submitTranscript) {
    try {
      await owner.opts.submitTranscript(trimmed, history);
      if (!_owns(owner)) return;
    } catch {
      if (!_owns(owner)) return;
      // BF-1088: speech held while this submit was in flight has already started the release timer's looks,
      // which send it; returning to listening would stop them and strand it.
      if (_heldTranscript !== null) return;
      _setState(owner, 'listening');
      return;
    }
    if (!_owns(owner)) return;
    _enterSilencePending(owner);
    return;
  }
  try {
    const resp = await jsonPost(`/api/agent/${owner.agentId}/chat`, { message: trimmed, history }); // BF-1102: the page's crew-scope token
    if (!_owns(owner)) return;
    if (!resp.ok) {
      // BF-1102 (#2034 F9): only a 401 or 403 is read; every other non-OK answer returns to listening as before.
      if (resp.status === 401 || resp.status === 403) {
        const refusal = crewScopeRefusal(resp.status, await readJson(resp));
        if (!_owns(owner)) return;
        if (refusal !== null) {
          try { owner.opts.onRefused?.(refusal); } catch (err) { console.warn('[voice] BF-1102: the crew-scope refusal notice of a conversation arm failed; the refusal is not shown.', err); }
          if (!_owns(owner)) return;
        }
      }
      _setState(owner, 'listening');
      return;
    }
    const json = await resp.json();
    if (!_owns(owner)) return;
    const replyText = String(json?.response ?? json?.reply ?? json?.message ?? '');
    if (!replyText) {
      _setState(owner, 'listening');
      return;
    }
    // Hand off to agent_speaking BEFORE the callback so the caller's muted
    // path may synchronously invoke markAgentReplyComplete(). That completed
    // silence_pending state is authoritative and must survive callback return.
    if (!_setState(owner, 'agent_speaking')) return;
    if (!_owns(owner)) return;
    owner.opts.onAgentReply?.(replyText);
    // The caller's audible TTS path is expected
    // to invoke ``markAgentReplyComplete()`` when the speech finishes
    // (or immediately when TTS is disabled, in which case the
    // controller proceeds straight to silence_pending).
  } catch {
    if (!_owns(owner)) return;
    // Network error — fall back to listening so the operator can
    // try again. Honest-degrade per Tier-2.
    _setState(owner, 'listening');
  }
}

/** BF-1088 (#2183): the call's "the agent's turn is not over" signal. While the release timer runs it is
 *  trusted for at most REPLY_HOLD_MAX_MS after the Captain's last submitted turn; a predicate that throws
 *  counts as over (Tier-2: it cannot hold speech or the mic). */
function _turnPending(owner: ControllerOwner, now: number): boolean {
  const replyActive = owner.opts.replyActive;
  if (replyActive === undefined) return false;
  if (_state === 'silence_pending' && now - _replyHoldSince >= REPLY_HOLD_MAX_MS) return false;
  try {
    return replyActive() === true;
  } catch {
    return false;
  }
}

/** BF-1088: hold an utterance until the agent's turn is over; the release timer's looks send it. */
function _holdTranscript(owner: ControllerOwner, text: string): void {
  if (!_owns(owner)) return;
  _heldTranscript = _heldTranscript === null ? text : `${_heldTranscript} ${text}`;
  const held = _heldTranscript;
  if (_state !== 'silence_pending') _enterSilencePending(owner);
  if (!_owns(owner)) return;
  _idleSince = Date.now(); // the held utterance shows the turn is pending now
  _notifyHeld(owner, held);
}

/** BF-1088: send the held text as the Captain's next turn. */
function _sendHeld(owner: ControllerOwner): void {
  const text = _heldTranscript;
  if (text === null) return;
  _heldTranscript = null; // taken: it is sent once
  _notifyHeld(owner, null);
  if (!_owns(owner)) return;
  void _onTranscript(owner, text, true);
}

function _notifyHeld(owner: ControllerOwner, text: string | null): void {
  try {
    owner.opts.onHeldTranscript?.(text);
  } catch {
    // Tier-2: a display callback that throws must not lose or block the held turn.
  }
}

/** Signal that the agent's TTS reply has finished. Starts the
 *  silence-pending timer; expiry disarms the controller. */
export function markAgentReplyComplete(): void {
  const owner = _currentOwner();
  if (owner === null || _state !== 'agent_speaking') return;
  _enterSilencePending(owner);
}

/** Enter ``silence_pending`` and start the release timer. Shared by the 1:1 reply-complete path
 *  (markAgentReplyComplete) and the AD-985 call path (after a submit). On expiry the controller
 *  disarms; the BF-318 ``onReleased`` then lets wake-word resume. ``refresh`` (a dropped echo) keeps
 *  the call path's hold bound. */
function _enterSilencePending(owner: ControllerOwner, refresh = false): void {
  if (!_owns(owner)) return;
  if (!_setState(owner, 'silence_pending')) return;
  if (!_owns(owner)) return;
  _cancelSilenceTimer(owner);
  if (!_owns(owner)) return;
  const timeoutMs = owner.opts.silenceTimeoutMs ?? 30000;
  const replyActive = owner.opts.replyActive;
  if (replyActive === undefined) {
    _silenceTimer = setTimeout(() => {
      if (!_owns(owner)) return;
      _silenceTimer = null;
      if (_state === 'silence_pending') _disarmOwned(owner);
    }, timeoutMs);
    return;
  }
  // BF-1025 S1 (#1959): in a call the release timer counts only quiet after the agent's turn: a
  // pending reply or speech resets the quiet clock, for at most REPLY_HOLD_MAX_MS after the turn.
  const enteredAt = Date.now();
  if (!refresh) _replyHoldSince = enteredAt;
  _idleSince = enteredAt;
  const tick = (): void => {
    if (!_owns(owner)) return;
    _silenceTimer = null;
    if (_state !== 'silence_pending') return;
    const now = Date.now();
    const active = _turnPending(owner, now); // BF-1088: the hold uses the same reading
    if (!_owns(owner)) return;
    if (active) _idleSince = now;
    // BF-1088 (#2183): held speech goes before the release check, at a look that finds the turn over once
    // min(HELD_TURN_QUIET_MS, timeoutMs) has passed since _idleSince (the last pending look, hold, or timer
    // start or refresh).
    if (!active && _heldTranscript !== null && now - _idleSince >= Math.min(HELD_TURN_QUIET_MS, timeoutMs)) {
      _sendHeld(owner);
      return;
    }
    if (now - _idleSince >= timeoutMs) {
      _disarmOwned(owner);
      return;
    }
    _silenceTimer = setTimeout(tick, REPLY_POLL_MS); // next look
  };
  _silenceTimer = setTimeout(tick, REPLY_POLL_MS); // first look
}

/** AD-985: restart the silence timer if (and only if) one is pending, so room
 *  activity (a dropped crew-TTS echo) keeps an open meeting mic alive. No-op
 *  when not in ``silence_pending`` (e.g. mid-listen) — there is no timer to
 *  refresh and the controller is already live. */
function _refreshSilenceTimer(owner: ControllerOwner): void {
  if (!_owns(owner) || _state !== 'silence_pending' || _silenceTimer === null) return;
  _enterSilencePending(owner, true);
}

function _cancelSilenceTimer(owner?: ControllerOwner): void {
  if (owner && !_owns(owner)) return;
  if (_silenceTimer !== null) {
    clearTimeout(_silenceTimer);
    _silenceTimer = null;
  }
}

export function disarmConversationMode(): void {
  const owner = _currentOwner();
  if (owner === null) {
    if (_pendingAcquisition !== null) _ownershipGeneration += 1;
    _pendingAcquisition = null;
    return;
  }
  _disarmOwned(owner);
}

function _currentOwner(): ControllerOwner | null {
  if (_opts === null || _agentId === null) return null;
  return { generation: _ownershipGeneration, opts: _opts, agentId: _agentId };
}

function _disarmOwned(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  _ownershipGeneration += 1;
  const invalidatedGeneration = _ownershipGeneration;
  _pendingAcquisition = null;
  _teardownInvalidatedOwner({
    releaseLease: true,
    notifyInactive: true,
    expectedGeneration: invalidatedGeneration,
  });
}

function _notifyInactive(opts: ArmOptions | null, expectedGeneration: number): void {
  if (_ownershipGeneration !== expectedGeneration) return;
  opts?.onStateChange?.('inactive');
  if (_ownershipGeneration !== expectedGeneration) return;
  for (const listener of [..._stateListeners]) {
    if (_ownershipGeneration !== expectedGeneration) return;
    try { listener('inactive'); } catch { /* Tier-2 */ }
    if (_ownershipGeneration !== expectedGeneration) return;
  }
}

function _enqueuePreemptedInactiveNotification(
  opts: ArmOptions,
  invalidatedGeneration: number,
): void {
  _inactiveNotificationEpoch += 1;
  const job: PendingInactiveNotification = {
    epoch: _inactiveNotificationEpoch,
    invalidatedGeneration,
    opts,
  };
  _pendingInactiveNotification = job;
  queueMicrotask(() => {
    if (
      _pendingInactiveNotification !== job
      || job.epoch !== _inactiveNotificationEpoch
    ) return;
    _pendingInactiveNotification = null;
    if (job.opts.onStateChange) {
      job.opts.onStateChange('inactive');
      if (
        job.epoch !== _inactiveNotificationEpoch
        || _ownershipGeneration !== job.invalidatedGeneration
      ) return;
    }
    for (const listener of [..._stateListeners]) {
      if (
        job.epoch !== _inactiveNotificationEpoch
      ) return;
      try { listener('inactive'); } catch { /* Tier-2 */ }
      if (_ownershipGeneration !== job.invalidatedGeneration) return;
    }
  });
}

function _teardownInvalidatedOwner(options: {
  releaseLease: boolean;
  notifyInactive: boolean;
  expectedGeneration: number;
}): void {
  const oldOpts = _opts;
  const oldLease = _lease;
  const shouldNotifyInactive = options.notifyInactive && _state !== 'inactive';
  const hadControllerResources = (
    oldOpts !== null
    || oldLease !== null
    || _whisperUnsubArmed !== null
    || _transcriptUnsub !== null
    || _vadUnsub !== null
    || _bargeInDisarm !== null
    || _silenceTimer !== null
    || _state !== 'inactive'
  );
  _cancelSilenceTimer();
  _detachBargeIn();
  if (_whisperUnsubArmed) {
    try { _whisperUnsubArmed(); } catch { /* Tier-2 */ }
    _whisperUnsubArmed = null;
  } else if (hadControllerResources) {
    // Defensive: disarm whisper module-level state in case armWhisperStt
    // was idempotent and returned a no-op disarm.
    try { disarmWhisperStt(); } catch { /* Tier-2 */ }
  }
  if (_transcriptUnsub) {
    try { _transcriptUnsub(); } catch { /* Tier-2 */ }
    _transcriptUnsub = null;
  }
  if (_vadUnsub) {
    try { _vadUnsub(); } catch { /* Tier-2 */ }
    _vadUnsub = null;
  }
  if (_sttStatusUnsub) {
    try { _sttStatusUnsub(); } catch { /* Tier-2 */ }
    _sttStatusUnsub = null;
  }
  _sttCaptureLost = false; // BF-1029 S3: a failure seen by this arm is not the next arm's
  _opts = null;
  _agentId = null;
  _lease = null;
  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it
  _heardOnlyCrew = false; // BF-1148: and so does the verdict on the last one
  _agentPlaying = false; // BF-1025 S2b-2: a reported reply belongs to the arm that was told
  _state = 'inactive';
  if (options.releaseLease && oldLease !== null) {
    _arbiterRelease(oldLease);
  }
  if (shouldNotifyInactive) {
    _notifyInactive(oldOpts, options.expectedGeneration);
  }
}

/** Test seam — full module reset. */
export function _resetConversationControllerForTests(): void {
  _ownershipGeneration += 1;
  _inactiveNotificationEpoch += 1;
  _pendingInactiveNotification = null;
  const invalidatedGeneration = _ownershipGeneration;
  _pendingAcquisition = null;
  _teardownInvalidatedOwner({
    releaseLease: true,
    notifyInactive: false,
    expectedGeneration: invalidatedGeneration,
  });
  _stateListeners.clear();
  _pauseGetterFailureReported = false; // BF-1025 S2b-1: the once-per-page report, for test order
}
