/**
 * AD-760 — Schmitt-trigger barge-in detector.
 *
 * Watches the Silero VAD probability stream (forwarded by
 * ``voiceActivity.subscribePcm`` as the third arg to ``onFrame``) and
 * fires ``onBargeIn`` when the operator interrupts the agent's TTS
 * playback. Uses hysteresis (separate onset/offset thresholds) +
 * sustained-frame debouncing + amplitude floor + per-detector
 * cooldown to suppress false positives from TTS bleed, HVAC, and
 * brief throat noises.
 *
 * Per-detector-instance cooldown is load-bearing — switching agents
 * during a cancelled-onset cooldown must not carry suppression across
 * controllers. (Verified by the cross-detector independence test.)
 */

import { subscribePcm, type PcmTapHandler } from './voiceActivity';

export interface BargeInOptions {
  /** Silero probability above which a frame counts toward onset. */
  onsetConfidence: number;
  /** Silero probability below which a frame counts toward release. */
  offsetConfidence: number;
  /** Sustained-onset frame count needed to fire ``onBargeIn``. */
  debounceFrames: number;
  /** Release frame count needed to return to ``below`` once ``above``. */
  releaseFrames: number;
  /** RMS dBFS floor — frames below this never count toward onset. */
  amplitudeFloorDb: number;
  /** Suppression window after a cancelled onset (ms). Per-instance. */
  cooldownMs: number;
  /** Fires once per onset transition (``below`` → ``above``). */
  onBargeIn: () => void;
  /** BF-1025 S2b-2 (#1959): called once, at the first disarm, with what this detector saw. A throw is Tier-2: warned once per page. */
  onEpisode?: (episode: BargeInEpisode) => void;
}

/** BF-1025 S2b-2 (#1959): what one detector saw between its attach and its first disarm. Numbers only: no audio and
 *  no words (AD-733c-7). */
export interface BargeInEpisode {
  /** ``onBargeIn`` fired at least once. */
  fired: boolean;
  /** Frames that carried a score. */
  frames: number;
  /** Scored frames at or above ``amplitudeFloorDb``. */
  framesOverFloor: number;
  /** Highest score of any scored frame; 0 when none came. */
  peakScore: number;
  /** Highest score of a scored frame at or above the floor; 0 when none came. */
  peakScoreOverFloor: number;
  /** Highest RMS dBFS of any scored frame, held at -120 or above (``SILENCE_DBFS``, the module's silence): a frame
   *  quieter than that, and an episode with no scored frame, read -120. */
  peakDbfs: number;
  /** Onsets that began and were cancelled before ``debounceFrames``: by a frame under the floor or a falling score. */
  onsetsCancelled: number;
}

interface InternalState {
  phase: 'below' | 'above';
  onsetCount: number;
  releaseCount: number;
  cooldownUntil: number; // ms epoch; 0 = no cooldown
  unsub: (() => void) | null;
}

const SILENCE_DBFS = -120;

/** Compute RMS dBFS for a Float32 PCM frame. Empty / silent frames
 *  return -120 dBFS as a stand-in for ``-Infinity`` so callers can
 *  safely compare against ``amplitudeFloorDb``. */
export function _rmsDbfs(frame: Float32Array): number {
  if (frame.length === 0) return SILENCE_DBFS;
  let sumSq = 0;
  for (let i = 0; i < frame.length; i++) {
    const s = frame[i];
    sumSq += s * s;
  }
  const rms = Math.sqrt(sumSq / frame.length);
  if (rms <= 0) return SILENCE_DBFS;
  return 20 * Math.log10(rms);
}

/** BF-1025 S2b-2 (#1959): set once an ``onEpisode`` observer has thrown, so the failure is reported once per page. */
let _episodeObserverFailureReported = false;

/** BF-1025 S2b-2 (#1959): log-and-degrade, once per page. The detector is already detached and only that episode's
 *  report is lost; an observer that throws may throw again at every later disarm. The warning's text is fixed and
 *  holds no audio, no transcript and no agent id; its second argument is the observer's own thrown value, passed as it
 *  is (the record the detector hands the observer is numbers and one boolean). BF-1112 (#2034 F257): the report is
 *  best effort, as BF-1095's arbiter report is: a console that throws is ignored, so the disarm still resets the
 *  detector and returns. */
function _reportEpisodeObserverFailure(err: unknown): void {
  if (_episodeObserverFailureReported) return;
  _episodeObserverFailureReported = true;
  try { console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err); } catch { /* BF-1112: best effort; a console that throws must not stop the disarm */ }
}

/** BF-1091 (#2034 F252): the detector's two other callback failures, each reported once per page like ``onEpisode``'s
 *  (log-and-degrade). The texts are fixed and hold no audio, no transcript and no agent id; the second argument is the
 *  thrown value, passed as it is. BF-1112 (#2034 F257): best effort, like ``onEpisode``'s: a console that throws is
 *  ignored, so the frame handler returns and the disarm still reports the episode. */
type DetectorCallbackFailure = 'barge-in' | 'unsubscribe';
const _CALLBACK_FAILURE_WARNINGS: Readonly<Record<DetectorCallbackFailure, string>> = {
  'barge-in': '[voice] BF-1091: a barge-in callback failed after the detector fired; the speech may not have stopped. The episode still records the fire.',
  unsubscribe: '[voice] BF-1091: a barge-in detector could not leave the voice-activity tap; it may go on hearing frames and firing.',
};
const _callbackFailuresReported = new Set<DetectorCallbackFailure>();
function _reportCallbackFailure(which: DetectorCallbackFailure, err: unknown): void {
  if (_callbackFailuresReported.has(which)) return;
  _callbackFailuresReported.add(which);
  try { console.warn(_CALLBACK_FAILURE_WARNINGS[which], err); } catch { /* BF-1112: best effort; a console that throws must not stop the frame handler or the disarm */ }
}

/** BF-1025 S2b-2 (#1959): clears the once-per-page reports, for test order (BF-1091: the two callback reports too). */
export function _resetBargeInDetectorForTests(): void {
  _episodeObserverFailureReported = false;
  _callbackFailuresReported.clear(); // BF-1091 (#2034 F252)
}

/**
 * Attach a Schmitt-trigger barge-in detector to the voice-activity
 * PCM tap. Returns a disarm function that detaches the detector and
 * clears its cooldown.
 *
 * Each detector's phase, onset, release, cooldown and episode state is
 * local to it: two simultaneously-armed detectors share none of it. They
 * do share the module's once-per-page warnings: the ``onEpisode`` flag
 * (``_episodeObserverFailureReported``) and BF-1091's two callback reports
 * (``_callbackFailuresReported``). Once one detector's callback of a kind
 * has thrown, a later detector's failure of that kind is not warned
 * (``_resetBargeInDetectorForTests`` clears all three, for test order).
 */
export function attachBargeInDetector(opts: BargeInOptions): () => void {
  const state: InternalState = {
    phase: 'below',
    onsetCount: 0,
    releaseCount: 0,
    cooldownUntil: 0,
    unsub: null,
  };
  const episode: BargeInEpisode = {
    fired: false,
    frames: 0,
    framesOverFloor: 0,
    peakScore: 0,
    peakScoreOverFloor: 0,
    peakDbfs: SILENCE_DBFS,
    onsetsCancelled: 0,
  };

  const handler: PcmTapHandler = {
    onFrame: (frame: Float32Array, _sr: number, score?: number): void => {
      // Score is the load-bearing signal. If voiceActivity didn't
      // forward it (e.g. pre-AD-760 worklet path), honest-degrade by
      // doing nothing — the controller still has the manual stop
      // affordance.
      if (typeof score !== 'number') return;

      // BF-1025 S2b-2 (#1959): the record's frame and peak accounting comes before the cooldown's return below, so a
      // frame inside a cooldown reaches it like any other frame; the onset and release logic ignores it.
      const db = _rmsDbfs(frame);
      const underFloor = db < opts.amplitudeFloorDb;
      episode.frames += 1;
      if (score > episode.peakScore) episode.peakScore = score;
      if (db > episode.peakDbfs) episode.peakDbfs = db;
      if (!underFloor) {
        episode.framesOverFloor += 1;
        if (score > episode.peakScoreOverFloor) episode.peakScoreOverFloor = score;
      }

      const now = Date.now();
      if (now < state.cooldownUntil) {
        // Suppression window after a cancelled onset.
        return;
      }

      if (state.phase === 'below') {
        // Amplitude floor guards against high-score low-RMS frames
        // (steady noise, fan, HVAC).
        if (underFloor) {
          // Cancel any partial onset that was building.
          if (state.onsetCount > 0) {
            state.onsetCount = 0;
            state.cooldownUntil = now + opts.cooldownMs;
            episode.onsetsCancelled += 1; // a frame under the floor cancelled the onset
          }
          return;
        }
        if (score >= opts.onsetConfidence) {
          state.onsetCount += 1;
          if (state.onsetCount >= opts.debounceFrames) {
            state.phase = 'above';
            state.onsetCount = 0;
            state.releaseCount = 0;
            episode.fired = true;
            try { opts.onBargeIn(); } catch (err) { _reportCallbackFailure('barge-in', err); } // BF-1091 (#2034 F252)
          }
        } else if (state.onsetCount > 0) {
          // Probability dropped before sustained-onset completed —
          // cancel and enter cooldown.
          state.onsetCount = 0;
          state.cooldownUntil = now + opts.cooldownMs;
          episode.onsetsCancelled += 1; // the score fell before the onset completed
        }
      } else {
        // phase === 'above'
        if (score < opts.offsetConfidence) {
          state.releaseCount += 1;
          if (state.releaseCount >= opts.releaseFrames) {
            state.phase = 'below';
            state.releaseCount = 0;
            state.onsetCount = 0;
          }
        } else {
          state.releaseCount = 0;
        }
      }
    },
  };

  state.unsub = subscribePcm(handler);
  return (): void => {
    if (state.unsub) {
      try { state.unsub(); } catch (err) { _reportCallbackFailure('unsubscribe', err); } // BF-1091 (#2034 F252)
      state.unsub = null;
      // BF-1025 S2b-2 (#1959): one episode per detector, at its first disarm.
      try { opts.onEpisode?.({ ...episode }); } catch (err) { _reportEpisodeObserverFailure(err); }
    }
    state.phase = 'below';
    state.onsetCount = 0;
    state.releaseCount = 0;
    state.cooldownUntil = 0;
  };
}
