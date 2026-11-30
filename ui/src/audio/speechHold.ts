/** AD-1378 S2-H (#1935): the speech hold. While a hearing capture is listening, new utterances wait in the
 *  queue (never dropped), and an utterance dispatched before the hold does not make its first sound
 *  (voice.ts). Bounded: a hold that is not released ends itself after SPEECH_HOLD_MAX_MS (hearing caps a
 *  listen at 60 s, S1 4a) and says so. No imports: voice.ts and hearingLink.ts both depend on it, and
 *  neither depends on the other for it. */
export const SPEECH_HOLD_MAX_MS = 65_000;

interface SpeechHold {
  released: Promise<void>;
  release: () => void;
  timer: ReturnType<typeof setTimeout>;
}

let _speechHold: SpeechHold | null = null;
let _takenListener: (() => void) | null = null;

/** The one consumer of a hold being taken (voice.ts, which pauses a first sentence that is still pending).
 *  One slot: registering again replaces it. It runs only when a hold is created, never on a renewal. */
export function onSpeechHoldTaken(listener: () => void): void {
  _takenListener = listener;
}

function _releaseSpeechHold(): void {
  const hold = _speechHold;
  if (hold === null) return;
  _speechHold = null;
  clearTimeout(hold.timer);
  hold.release();
}

function _armMaxTimer(): ReturnType<typeof setTimeout> {
  return setTimeout(() => {
    console.warn('[voice] AD-1378: speech hold released after 65 s without a listening:false');
    _releaseSpeechHold();
  }, SPEECH_HOLD_MAX_MS);
}

/** Holding while already held keeps the first hold's timer: a hold never outlives SPEECH_HOLD_MAX_MS
 *  because it was asked for again. The utterance already playing is never stopped by a hold. */
export function setSpeechPlaybackHold(held: boolean): void {
  if (!held) {
    _releaseSpeechHold();
    return;
  }
  if (_speechHold !== null) return;
  renewSpeechPlaybackHold();
}

/** A new listen begins: take the hold, or restart the max of the live one. The live hold keeps its
 *  `released` promise, so whoever waits on it keeps waiting. */
export function renewSpeechPlaybackHold(): void {
  if (_speechHold !== null) {
    clearTimeout(_speechHold.timer);
    _speechHold.timer = _armMaxTimer();
    return;
  }
  let release!: () => void;
  const released = new Promise<void>((resolve) => { release = resolve; });
  _speechHold = { released, release, timer: _armMaxTimer() };
  if (_takenListener === null) return;
  try {
    _takenListener();
  } catch (err) {
    console.warn('[voice] AD-1378: the speech-hold taken listener failed; the hold stands', err);
  }
}

export function isSpeechPlaybackHeld(): boolean {
  return _speechHold !== null;
}

/** Settles when the live hold ends; null when there is none. */
export function speechHoldReleased(): Promise<void> | null {
  return _speechHold === null ? null : _speechHold.released;
}

/** Test seam: ends any hold and its timer. */
export function _resetSpeechHoldForTests(): void {
  _releaseSpeechHold();
}
