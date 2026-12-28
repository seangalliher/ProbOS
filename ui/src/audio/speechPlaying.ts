/** BF-1148 (#2034 F342): whether this page plays speech now, whoever speaks. `voice.ts` writes it, with each speech event
 *  and with each stop. There is one audio device per page, so there is one value: it does not depend on which chat is
 *  shown, and a view that opens in the middle of speech reads it as it is.
 *
 *  `isSpeechPlaying()` reads the clock, and it decides. The listeners are told of a change when an event, a stop or the
 *  timer brings it. After a ceiling or a sentence gap whose timer is late, nothing plays and they have not been told,
 *  until that timer, a stop, that speech's 'end' or a 'start'. Such a 'start' tells them "over" and then "plays": a view
 *  that opened in the meantime has read "over", and would otherwise not hear of the new speech.
 *
 *  No imports: tests that replace `voice.ts` with a fixed list of names still get this module, and `test/setup.ts` can
 *  reset it (`conversationTuning.ts` stands alone for the same reason). */

// BF-655: bounded ceiling for speech whose terminal 'end' never comes. This is a safety net, not a precise timer: it is
// meant to outlast a legitimate utterance (so it does not cut a real one) but stay bounded (so a stranded gate
// self-heals). It is re-armed on every fresh 'start'. A 'start' without a duration (every browser-spoken chunk, and a
// server chunk of unknown length) gets this one.
const PTT_TTS_WATCHDOG_MS = 45000;

// BF-1091 (#2034 F251): a server-path 'start' carries `expected_ms` (AD-1378 S2-H, voice.ts), the synthesizer's
// duration at the profile's rate. Emotional modulation at play time can slow the rate to 0.92 of that (the blocked
// rule, modulation_manifest.json), and the first sound can lag the 'start', so such a chunk's ceiling is its expected
// time plus a quarter plus 5 s. It is never shorter than BF-655's 45 s, and never longer than 5 min, so a bad value
// cannot keep the gate closed for long. Above an expected 236 s the cap, not the margin, sets the ceiling, so a
// legitimate chunk that plays longer than 5 min (an 80 s recording at the slowest playback rate, 0.25, expects 320 s)
// frees the gate before it ends. A value that is missing or not a finite number keeps 45 s; zero or a negative one
// gets 45 s through the floor.
const PTT_TTS_WATCHDOG_MAX_MS = 300000;
export function ttsWatchdogCeilingMs(expectedMs: number | undefined): number {
  if (typeof expectedMs !== 'number' || !Number.isFinite(expectedMs)) return PTT_TTS_WATCHDOG_MS;
  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 5000));
}

// BF-918 M7 (#1626, R25): under AD-1071 pipelining the PTT gate stays closed between
// two sentences of one reply, for at most this long after a sentence's 'end' with
// `final: false`. A stop between two sentences emits no further event, so without a
// bound the gate would stay closed until BF-655's ceiling. Longer than an ordinary
// gap (the next sentence is synthesized while this one plays); a gap that outlasts
// it opens the gate, as every gap did before M7.
export const PTT_SENTENCE_GAP_MS = 5000;

/** BF-1148: the last sound of speech can reach the microphone, and its silence the detector, this long after the 'end'.
 *  By reading (output delay plus the detector's frames), not measured with a loudspeaker. */
export const SPEECH_ECHO_TAIL_MS = 500;

let _overAt = Number.NEGATIVE_INFINITY; // while speech plays: its ceiling; afterwards: when it was over
let _utterance: number | undefined; // the utterance that started last (BF-767's id)
let _told = false; // what the listeners heard last
let _timer: ReturnType<typeof setTimeout> | undefined;
const _listeners = new Set<(playing: boolean) => void>();

/** Speech plays for `forMs` more, unless an event says otherwise before that; 0: it is over. */
function _set(forMs: number): void {
  const now = Date.now();
  const playing = forMs > 0;
  clearTimeout(_timer);
  _timer = playing ? setTimeout(() => _set(0), forMs) : undefined;
  _overAt = playing ? now + forMs : Math.min(_overAt, now); // a late timer or a second end does not move the end
  if (playing === _told) return;
  _told = playing;
  for (const listener of [..._listeners]) {
    try {
      listener(playing);
    } catch (err) {
      console.warn('[voice] BF-1148: a listener of the playing speech failed; it missed this change, and the other listeners are still told.', err);
    }
  }
}

/** Written by `voice.ts` for each speech event, before its listeners hear it. 'dropped' speech never sounded, and the late
 *  'end' of an older utterance is not the end of the one that plays. */
export function noteSpeechEvent(event: { type: string; utterance_id?: number; final?: boolean; expected_ms?: number }): void {
  if (event.type === 'start') {
    _utterance = event.utterance_id;
    if (!isSpeechPlaying()) _set(0); // tells "over" first when a ceiling has passed and its timer is late; else no effect
    _set(ttsWatchdogCeilingMs(event.expected_ms));
  } else if (event.type === 'end' && event.utterance_id === _utterance) {
    _set(isSpeechPlaying() && event.final === false ? PTT_SENTENCE_GAP_MS : 0);
  }
}

/** Written by `voice.ts` when it stops the device: a stop between two sentences sends no 'end'. */
export function noteSpeechStopped(): void {
  _set(0);
}

/** Speech plays now, or it was over less than `tailMs` ago. Read from the clock, so the ceiling also holds when its timer
 *  runs late. */
export function isSpeechPlaying(tailMs = 0): boolean {
  return Date.now() < _overAt + tailMs;
}

/** Told when speech begins and when it is over. Returns the unsubscribe function. */
export function onSpeechPlayingChange(listener: (playing: boolean) => void): () => void {
  _listeners.add(listener);
  return () => { _listeners.delete(listener); };
}

/** Test seam (`test/setup.ts`). */
export function resetSpeechPlayingForTests(): void {
  _listeners.clear();
  _set(0);
  _overAt = Number.NEGATIVE_INFINITY;
  _utterance = undefined;
}
