# BF-1148 -- the open mic does not take another crew member's voice for the Captain's words

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 1, the repair of contract review round 1. SP knows which utterance plays and reads its ceiling from the clock (SP-1, S-8, S-9). Limits says that a boundary is judged when it arrives, and X2 shows it through the real tap (TA-7). S-5 compiles by reading, P12 drives the tap, K-11 is a real group call, and TA-3's network double lists its routes. The minimal page and its gate left. The new runs went from 30 to 33 and the mutation rows from 34 to 37. -- revision 2, the repair of contract review round 2. A `start` after a ceiling whose timer is late reaches a view that opened in the meantime (SP-1, S-8), and Limits says when the listeners can lag behind the clock. P12 fails when the tap's `start` is not marked. The rule names the speech he can break in on wherever it is stated. Limits says what the frame's stamp would mend. Section 7 holds the measured counts. The new runs stay 33, and the mutation rows went from 37 to 38. -- revision 3, the repair of contract review round 3. Limits says what holds after the computer's clock is set back, and no longer says how long a score takes. No block, case or count changes. -- revision 4, the repair of code review round 1 of the built candidate. A new dispatch that cancels what plays tells SP so at once (VO-1, S-10). The new runs went from 33 to 34, and the mutation rows from 38 to 39. -- revision 5, the repair of what the browser run's pictures showed. The corner above the mic button lay over the new line; while the line stands it now says only a failure (PC-10, K-12, K-13). The new runs went from 34 to 37, and the mutation rows from 39 to 42.

**Status:** revision 5, after the browser run of the built candidate (one P3, ordinary reach, no size finding)
**Issue:** #2034 (F342). It stays open.
**Depends on:** the batch of BF-1146 and BF-1147, merged. No code here uses it.
**Tests:** 37 new runs (35 in 3 new files, 2 in 2 existing files), 1 case rewritten, 1 source scan replaced, none retired
**Tree of every anchor:** `5885464ace94f06fbbbbeec40472697e58345e5d`, `HEAD:ui` = `55eb601feb4f5523ee7518c022099b1bcccee4a6`

## 0. Scope

One change, one code commit. UI and documents only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes. The vessel has to send nothing new.

**Short names:** **SP** `ui/src/audio/speechPlaying.ts` (new); **VO** `ui/src/audio/voice.ts`; **CC** `ui/src/audio/conversationController.ts`; **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **VA** `ui/src/audio/voiceActivity.ts`.

**"The crew's speech"** here means speech that this view's own gates do not count: speech that names another member, and speech that was already playing when the view opened.

**What may leave.** Only the line above the composer. Then:

| | |
|---|---|
| Blocks | PC-9 and PC-10 leave. PC-6 leaves out the `crewSpeaks` constant and its comment |
| Cases | K-6, K-7, K-8, K-12 and K-13 leave, with the two imports and the two resets that only K-12 and K-13 need. K-4 and K-11 lose their assertions on the line |
| Mutation rows | 30 to 34 and 40 to 42 leave; 34 rows stay. Row 28 is then killed by P13, and row 29 by P12. The baseline is 10 + 10 + 9 + 17 = 46 runs |
| Counts | 31 new runs (29 in the 3 new files, 2 in 2 existing files); the whole suite 7,394 |
| Oracles | M1: TA-2 10 run, 5 fail; TA-3 9 run, 6 fail (K-1, K-2, both runs of K-4, K-5, K-10). M2, Run A: 10, 10, 9 and 17 passed |
| Text | What sections 2, 5, 10, 12 and 15 say of the corner above the mic button. In section 2: the first sentence of rule 5, "the line is there at once" in the table of orders, the paragraph on what a browser must show, "The line said so beforehand", the second Limit, and the clauses "the line shows, and" and "the line stays, and" of later Limits. In section 9: "This prompt says so on the screen" and "after the Captain has used the line". Property 6 of section 10. Probe rows B-1 to B-4. The line's sentence in DECISIONS, the pull request body and the Captain's checks |

The rest is one rule and ships together. Without the status, the call would say Listening while words are not taken.

## 1. Problem

- **The view ignores another member's speech.** Its subscription returns early for an event that names someone else (PC:832). So only this agent's speech, or speech without a name, sets `ttsActiveRef` (PC:834). The gate reads that ref (PC:2635).
- **Speech that began earlier is not known.** The subscription hears events only from its mount on (PC:830-831).
- **Moving to another agent opens the gate.** The composer stays, the cleanup clears the ref (PC:892), and the next subscription ignores the first agent's events.
- **The gate looks too late.** The controller asks `canListen` when a transcript arrives (CC:627-635). A transcript is made only when the utterance closes, after at least 700 ms of silence and 1.5 s by default in conversation mode (VA:118, 263-281; `transformersStt.ts:664-674`; `conversationTuning.ts:16`). The echo of a whole reply therefore arrives when the reply is over.
- **The status is honest today, and must stay so.** In a 1:1 call the tile says Listening during another member's speech, because words are taken then (PC:1465-1474, AD-1434 rule 7).

**Reach:** ordinary. Another member's late reply plays, or he moves to another chat while someone speaks, with the open mic armed. The echo itself is by reading: whether the browser's echo cancellation (VA:682) removes the voice first is not measured. The rule below does not depend on it.

## 2. Solution

### Rules

1. **One reading of the speech for the page.** SP says whether speech plays now, whoever speaks. VO writes it. (S-1 to S-10)

   | Event | Effect |
   |---|---|
   | `start` | plays, for at most BF-655's and BF-1091's ceiling |
   | `end` with `final: false` | still plays, for at most BF-918's 5 s |
   | any other `end`: a normal end, an error, or a cancel that the engine reports | over |
   | a stop: `stopSpeaking`, `stopSpeakingFor` of the surface that speaks, or the dispatch of a new utterance, which cancels what plays | over at once, also where no `end` comes |
   | an `end` of another utterance than the one that started last | no effect: it is late |
   | `dropped` | no effect: it never sounded |
   | no further event | over when the ceiling or the 5 s have run by the clock, also when the timer is late |

2. **Judge an utterance by when it was spoken.** It is not taken when both hold: it began while the crew's speech played, and he fell silent while speech played or within 0.5 s after it. (C-1 to C-5, K-1 to K-5)
3. **Words he can break in with are exempt.** For this agent's speech and for a group reply the barge-in exists, and nothing changes. (K-9, K-11)
4. **A turn waits for quiet.** Anyone's speech counts as "the turn is not over". So the release time does not run while the crew speaks, and words he began before the speech are held and then sent, with BF-1088's line. (K-2, K-10)
5. **What he sees.** While his open mic is armed and the crew's speech plays, a line above the composer reads `Not listening while the crew is speaking.` In a 1:1 call the tile shows no status instead of Listening. The corner above the mic button lies over that line. So while the line stands, the corner says only a failure: the speech model's other notices (BF-1029) and the note on a missing chosen microphone (BF-1022) wait. (K-6 to K-8, K-12, K-13, P12, P13)

**The order of events**

| Order | What must hold | Shown by |
|---|---|---|
| she speaks, her echo closes after her end | not sent | K-1 |
| he begins, then she speaks | his words are held, then sent once | K-2, P12 |
| he begins during her speech and goes on for more than 0.5 s after it | sent | K-3 |
| speech began before the view opened | not sent; the line is there at once | K-4 |
| he moves to another agent while the first speaks | not sent to the second | K-5 |
| he breaks in on this agent with a short word | sent | K-9 |
| he breaks in on a group reply with a short word | sent | K-11 |

**What a browser must show.** The line does not flash at the start of this agent's own speech, because both states are written in one turn: probe row B-3.

**What nothing here shows.** How the page's speech events lie against the sound in the room. A test page would time its own audio graph. It would not time the loudspeaker, nor the two ways VO speaks (a media element, VO:849, 965; the browser's speech engine, VO:1224). So the 0.5 s stays a reading (Limits).

**Only the Captain can judge** what the real microphone hears of a loudspeaker.

### Limits

- **Words said wholly during the crew's speech are lost.** The line said so beforehand. The page does not repeat them, because it cannot tell them from the echo.
- The line can show while he is still in an utterance that he began before the speech. Those words are taken. If they arrive while she still speaks, BF-1088's line repeats them.
- The 0.5 s is by reading, not measured with a real loudspeaker. A device with a longer delay lets the end of an echo through. So does a `start` that comes after the first sound: the echo then counts as begun before the speech. In both cases her words are sent as his.
- Words that he begins during the crew's speech and ends within the 0.5 s after it are lost.
- **A boundary is judged when it arrives, not when it sounded.** The tap stamps a frame when the page gets to it (VA:207, 750-753) and tells a boundary once that frame is scored (VA:215, 251, 269, 276). The time between is one score. It is not measured, and it can grow on a host that needs longer for a score than the 30 ms a frame lasts.
  - The `start` of the crew's speech comes within that time after the frame in which he began: his words count as begun during it. They are lost only if he also falls silent while she speaks or within the 0.5 s.
  - The 0.5 s end within that time after the frame in which her echo fell silent: the echo is sent as his words.
  - X2 pins this through the real tap. Passing on the frame's stamp, which is taken before the score (VA:207), would remove the scoring time. It would not remove the time before the page gets to the frame. It is not done: for that, SP would have to keep a history of its changes and three callbacks would have to pass the time.
- An `end` of an older utterance of this agent that comes after the `start` of her newer one still opens BF-300's gate, as today. The newer one then counts as the crew's speech: the line shows, and words said wholly during it are not taken. The code allows that order; it was not seen.
- The verdict belongs to the utterance that closed last. If recognition is so slow that the next utterance closes first, a transcript gets the other's verdict.
- This agent's own echo after her reply has ended is still taken, as today (section 9).
- If an `end` never comes, speech counts as playing until the ceiling: 45 s, or longer for a long chunk.
- **The clock decides, and the listeners can hear of it late.** While `isSpeechPlaying()` is true, the listeners have been told so. After the ceiling or the 5 s it is false at once. The listeners are told when the timer runs, or before that at a stop, at that speech's own `end`, or at the next `start`. They do not differ at another time: `_set` writes both in one turn (section 15).
  - A view that was open before shows the old state until then: the line stays, and the tile does not say Listening. Words are judged by the clock, so those he begins then are taken. It lasts as long as the timer is late, for example while the page is blocked or its tab is hidden.
  - A view that opens in that time reads "over", and hears of the next `start` (S-8).
  - This holds while the computer's clock runs forward. If it is set back to before the moment when speech was over, speech counts as playing until the clock reaches that moment again, unless an event, a stop or the timer changes that first.
- A failure of the microphone or of the speech model stays in the corner and can cover a part of the line. Nothing is heard then, whoever speaks. A menu that he opens in the composer can cover it too.
- A notice that waits is said after the speech only if it still holds. The 4 s of "Speech model ... is ready." (`STT_READY_NOTICE_MS`) run on meanwhile.
- Speech in another browser tab or on another device is not known here.

### Rejected

| Alternative | Why not |
|---|---|
| reading anyone's speech in `canListen` | it misses the echo of a whole reply and drops words he began before the speech (section 1) |
| the reading as an export of VO | test files replace VO with a fixed list of names; a name that is missing throws in the view |
| widening `ttsActive` | push-to-talk, the muted ring and the barge-in read it |
| barge-in over another member's speech | it would stop her report whenever he speaks to someone else; its own decision (section 9) |
| keeping the mic closed for some seconds after any speech | a short answer of his arrives as early as the echo does |
| showing the dropped words | it would show her echo as his words |
| a list of verdicts, one per utterance | a blank result gives no transcript, so the list would be off by one from then on |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

**SP-1.** New file `ui/src/audio/speechPlaying.ts`:

```ts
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
```

**VO-1.** `ui/src/audio/voice.ts`, four pairs:

```
<<<<<<< SEARCH
import { isSpeechPlaybackHeld, onSpeechHoldTaken, speechHoldReleased } from './speechHold';
=======
import { isSpeechPlaybackHeld, onSpeechHoldTaken, speechHoldReleased } from './speechHold';
import { noteSpeechEvent, noteSpeechStopped } from './speechPlaying';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
function _fire(e: SpeechEvent): void {
=======
function _fire(e: SpeechEvent): void {
  noteSpeechEvent(e); // BF-1148: first, so every listener reads the new state
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    try { _activeAudio.pause(); } catch { /* ignore */ }
    _activeAudio = null;
  }
=======
    try { _activeAudio.pause(); } catch { /* ignore */ }
    _activeAudio = null;
  }
  noteSpeechStopped(); // BF-1148: what played is cancelled, also where no 'end' comes
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    try { _activeAudio.pause(); } catch { /* BF-918: barge-in silences server audio too */ }
    _activeAudio = null;
  }
=======
    try { _activeAudio.pause(); } catch { /* BF-918: barge-in silences server audio too */ }
    _activeAudio = null;
  }
  noteSpeechStopped(); // BF-1148: nothing plays now, also where no 'end' comes
>>>>>>> REPLACE
```

**CC-1.** `ui/src/audio/conversationController.ts`, seven pairs:

```
<<<<<<< SEARCH
  canListen?: () => boolean;
=======
  canListen?: () => boolean;
  /** BF-1148 (#2034 F342): whether the crew speaks in a way that no barge-in can stop (``'start'``, asked when an
   *  utterance begins), and whether any speech plays or has just ended (``'end'``, asked when he falls silent). An
   *  utterance for which both were true is dropped: it is the echo of that speech, or cannot be told from it. It is
   *  asked then because a transcript arrives only after the end-of-speech pause, when the speech is usually over. */
  crewSpeaking?: (at: 'start' | 'end') => boolean;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
let _heldTranscript: string | null = null; // BF-1088: the Captain's call speech waiting for the agent's turn to end
=======
let _heldTranscript: string | null = null; // BF-1088: the Captain's call speech waiting for the agent's turn to end
let _begunUnderCrew = false; // BF-1148: the utterance in progress began while the crew spoke
let _quietUnderCrew: boolean | null = null; // BF-1148: its last pause began while speech played; null: no pause runs
let _heardOnlyCrew = false; // BF-1148: both were true for the utterance that closed last, so its transcript is dropped
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
function _wireSubscriptionsAndListen(owner: ControllerOwner): void {
=======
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
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    onSpeechStart: () => _onVadSpeechStart(owner),
=======
    onSpeechStart: () => { _markCrewSpeech(owner, 'start'); _onVadSpeechStart(owner); },
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    onPauseChange: (pausing: boolean) => _forwardPause(owner, pausing),
    onSpeechEnd: () => _forwardPause(owner, false),
=======
    onPauseChange: (pausing: boolean) => { _markCrewSpeech(owner, pausing ? 'pause' : 'resume'); _forwardPause(owner, pausing); },
    onSpeechEnd: () => { _markCrewSpeech(owner, 'close'); _forwardPause(owner, false); },
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  if (!_owns(owner) || _state === 'inactive') return;
=======
  if (!_owns(owner) || _state === 'inactive') return;
  // BF-1148 (#2034 F342): spoken wholly while the crew spoke. Held speech was judged when it was heard.
  if (_heardOnlyCrew && !fromHold) {
    _refreshSilenceTimer(owner); // BF-1148: room activity, as for the echo gate below
    return;
  }
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it
=======
  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it
  _heardOnlyCrew = false; // BF-1148: and so does the verdict on the last one
>>>>>>> REPLACE
```

**PC-1.** `ui/src/components/profile/ProfileChatTab.tsx`, the import:

```
<<<<<<< SEARCH
import { onSpeechEvent } from '../../audio/voice';
=======
import { onSpeechEvent } from '../../audio/voice';
import {
  PTT_SENTENCE_GAP_MS, SPEECH_ECHO_TAIL_MS, isSpeechPlaying, onSpeechPlayingChange, ttsWatchdogCeilingMs,
} from '../../audio/speechPlaying';
>>>>>>> REPLACE
```

**PC-2.** The ceilings move to SP, unchanged:

```
<<<<<<< SEARCH
// BF-655: bounded ceiling for the PTT TTS-gate self-heal watchdog. This is a
// safety net, not a precise timer: it is meant to outlast a legitimate utterance (so
// it does not cut a real one) but stay bounded (so a stranded gate
// self-heals). It is re-armed on every fresh 'start'. A 'start' without a duration
// (every browser-spoken chunk, and a server chunk of unknown length) gets this one.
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
function ttsWatchdogCeilingMs(expectedMs: number | undefined): number {
  if (typeof expectedMs !== 'number' || !Number.isFinite(expectedMs)) return PTT_TTS_WATCHDOG_MS;
  return Math.min(PTT_TTS_WATCHDOG_MAX_MS, Math.max(PTT_TTS_WATCHDOG_MS, Math.round(expectedMs * 1.25) + 5000));
}

// BF-918 M7 (#1626, R25): under AD-1071 pipelining the PTT gate stays closed between
// two sentences of one reply, for at most this long after a sentence's 'end' with
// `final: false`. A stop between two sentences emits no further event, so without a
// bound the gate would stay closed until BF-655's ceiling. Longer than an ordinary
// gap (the next sentence is synthesized while this one plays); a gap that outlasts
// it opens the gate, as every gap did before M7.
const PTT_SENTENCE_GAP_MS = 5000;
=======
// BF-1148: the ceilings of speech that gets no 'end' (BF-655, BF-1091, BF-918 M7) are in audio/speechPlaying.ts. This
// view's BF-300 gate and the page's reading of the speech use the same ones.
>>>>>>> REPLACE
```

**PC-3.** State:

```
<<<<<<< SEARCH
  const [callMicOn, setCallMicOn] = useState(false); // AD-1434: the call's open mic is armed
=======
  // AD-1434: the call's open mic is armed; BF-1148: or the chat's. The arm names its kind, so a chat's mic is never taken
  // for the call's in the render between a call's start and the new arm.
  const [openMicOn, setOpenMicOn] = useState<false | 'chat' | 'call'>(false);
  const [speechPlays, setSpeechPlays] = useState(false); // BF-1148: speech plays on this page, whoever speaks
>>>>>>> REPLACE
```

**PC-4.** The subscription, after BF-300's:

```
<<<<<<< SEARCH
      setTtsActive(false); // the MicIndicator's 'muted' ring reads this
    };
  }, [agentId]);
=======
      setTtsActive(false); // the MicIndicator's 'muted' ring reads this
    };
  }, [agentId]);

  // BF-1148 (#2034 F342): not tied to the agent, so speech goes on counting when he moves to another one. A 'start' of
  // this agent writes this state and ``ttsActive`` in one turn, so one render shows both.
  useEffect(() => {
    setSpeechPlays(isSpeechPlaying()); // BF-1148: it may have begun before this view opened
    return onSpeechPlayingChange(setSpeechPlays);
  }, []);
>>>>>>> REPLACE
```

**PC-5.** The comment on the call status:

```
<<<<<<< SEARCH
  // the states in which the controller's capture is lost). ``ttsActive`` also closes its echo gate (``canListen``);
  // speech that names another member does not, and words said then are taken, so Listening stays. A press-to-talk is
  // not claimed: nothing says when it hears.
=======
  // the states in which the controller's capture is lost), and no speech: ``ttsActive`` closes its echo gate
  // (``canListen``), and words that begin and end during speech that ``ttsActive`` does not count are not taken (BF-1148,
  // ``crewSpeaking``). A press-to-talk is not claimed: nothing says when it hears.
>>>>>>> REPLACE
```

**PC-6.** The status, and what the line reads:

```
<<<<<<< SEARCH
    micHears: callMicOn && captureLive && !ttsActive,
    sending,
  });
=======
    micHears: openMicOn === 'call' && captureLive && !ttsActive && !speechPlays,
    sending,
  });
  // BF-1148 (#2034 F342): an utterance that the armed open mic hears begin now is not taken, unless he goes on until
  // SPEECH_ECHO_TAIL_MS after the speech. This agent's speech and a group reply are not meant: he can break in on them.
  // The arm's ``crewSpeaking`` asks the same of the refs.
  const crewSpeaks = openMicOn !== false && speechPlays && !ttsActive && speakingAgentId == null;
>>>>>>> REPLACE
```

**PC-7.** The arm:

```
<<<<<<< SEARCH
      canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
      // BF-1025 S1: the release timer counts only quiet after the turn: a pending reply or speech holds it.
      replyActive: () => sendingRef.current || ttsActiveRef.current || speakingAgentIdRef.current != null,
=======
      canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
      // BF-1148 (#2034 F342): speech that the two refs do not count: another member's, or one that began before this view
      // opened or before he moved to this agent. Words over the speech they do count can be a barge-in, so they are exempt.
      crewSpeaking: (at) => (at === 'start'
        ? isSpeechPlaying() && !ttsActiveRef.current && speakingAgentIdRef.current == null
        : isSpeechPlaying(SPEECH_ECHO_TAIL_MS)),
      // BF-1025 S1: the release timer counts only quiet after the turn: a pending reply or speech holds it. BF-1148:
      // anyone's speech.
      replyActive: () => sendingRef.current || ttsActiveRef.current || isSpeechPlaying() || speakingAgentIdRef.current != null,
>>>>>>> REPLACE
```

**PC-8.** Two pairs:

```
<<<<<<< SEARCH
        setCallMicOn(meetingActive && state !== 'inactive'); // AD-1434: the call's open mic only
=======
        setOpenMicOn(state !== 'inactive' && (meetingActive ? 'call' : 'chat')); // AD-1434, BF-1148
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      setCallMicOn(false); // AD-1434: and so does the live-mic flag
=======
      setOpenMicOn(false); // AD-1434: and so does the live-mic flag
>>>>>>> REPLACE
```

**PC-9.** The line, in the place of "Still listening...":

```
<<<<<<< SEARCH
      {stillListening && !ttsActive && speakingAgentId == null && (
        <div data-testid="bf1025-still-listening" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Still listening...
        </div>
      )}
=======
      {stillListening && !ttsActive && !crewSpeaks && speakingAgentId == null && (
        <div data-testid="bf1025-still-listening" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Still listening...
        </div>
      )}
      {/* BF-1148 (#2034 F342): said before he speaks, because words said wholly during that speech are dropped. */}
      {crewSpeaks && (
        <div data-testid="bf1148-not-listening" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Not listening while the crew is speaking.
        </div>
      )}
>>>>>>> REPLACE
```

**PC-10.** The corner above the mic button, two pairs:

```
<<<<<<< SEARCH
            {micStatusText !== null && !micMenuOpen ? (
=======
            {/* BF-1148 (#2034 F342): this corner lies over the line "Not listening while the crew is speaking.". While that
                line stands, only a failure is said here: nothing is heard then, whoever speaks. */}
            {micStatusText !== null && !micMenuOpen && !(crewSpeaks && micStatus.state === 'open') ? (
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
            ) : sttNoticeLine !== null && !micMenuOpen && (
=======
            ) : sttNoticeLine !== null && !micMenuOpen && !crewSpeaks && (
>>>>>>> REPLACE
```

## 4. Tests

**TA-2 and TA-3 come first** and do not import SP, so they run on the base. TA-1, TA-4, TA-5 and TA-6 need SP, and TA-7 needs the arm's new option; they come with the code.

| Case | Sees on the base |
|---|---|
| **TA-1** S-1 to S-10 (10 runs) | the file does not load: SP is missing |
| **TA-2** C-1 (2 runs) echo of the crew, over or not when it closes | fail: submitted |
| C-2 words begun before the speech | pass (guard) |
| C-3 words that go on past the speech | pass (guard) |
| C-4 a pause during the speech, then words past it | pass (guard) |
| C-5 [no pause] closed without a pause | fail: submitted |
| C-5 [after a resumed pause] | pass (guard) |
| C-6 held words go although an echo came after them | fail: the echo is joined to them |
| C-7 a new arm starts clean, also after an old handler's late calls | pass (guard) |
| C-8 a dropped utterance restarts the release time | fail: submitted |
| **TA-3** K-1 another member's echo | fail: posted |
| K-2 words begun before her speech | fail: posted while she speaks, not held |
| K-3 words past her end | pass (guard) |
| K-4 (2 runs) speech before the view opened: a peer's, this agent's | fail |
| K-5 he moves to another agent while the first speaks | fail: posted to the second |
| K-6 the line | fail |
| K-7 press-to-talk shows no line | pass (guard) |
| K-8 the line replaces "Still listening..." | fail |
| K-9 a short word over this agent | pass (guard) |
| K-10 the release time waits for her | fail: the mic is released |
| K-11 a short word over a group reply | pass (guard) |
| K-12 (2 runs) the corner waits while the line stands: the speech model, a missing chosen microphone | fail: no line |
| K-13 a failed microphone is still said while the line stands | fail: no line |
| **TA-5** P12 rewritten, P13 new | the file does not load; the base's P12 says the opposite about a named peer |
| **TA-7** X2 the real tap tells the arm of a boundary one score after its frame | fail: the base asks the arm nothing (not run in M1) |

On the base TA-2 is 10 run and 5 fail. TA-3 is 15 run and 11 fail.

**TA-1.** New file `ui/src/audio/__tests__/speechPlaying.bf1148.test.ts`:

```ts
/** BF-1148 (#2034 F342): the page's one reading of "speech plays now", alone and written by the real voice.ts. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { isSpeechPlaying, noteSpeechEvent, onSpeechPlayingChange } from '../speechPlaying';
import * as voice from '../voice';

class UtteranceDouble {
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  text: string;
  constructor(text: string) { this.text = text; }
}

beforeEach(() => {
  voice._resetTtsStatusForTests();
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('BF-1148 the reading', () => {
  it('S-1 a start plays, an end is over, and a listener hears each change once', () => {
    const heard: boolean[] = [];
    const off = onSpeechPlayingChange((playing) => { heard.push(playing); });
    noteSpeechEvent({ type: 'dropped' });
    expect(isSpeechPlaying()).toBe(false);
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'dropped' });
    expect(isSpeechPlaying()).toBe(true);
    noteSpeechEvent({ type: 'end' });
    noteSpeechEvent({ type: 'end' });
    expect(isSpeechPlaying()).toBe(false);
    expect(heard).toEqual([true, false]);
    off();
    noteSpeechEvent({ type: 'start' });
    expect(heard).toEqual([true, false]);
  });

  it('S-2 with no end it is over at the ceiling, which each start sets again', () => {
    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(44_999);
    expect(isSpeechPlaying()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(isSpeechPlaying()).toBe(false);

    noteSpeechEvent({ type: 'start', expected_ms: 100_000 });
    vi.advanceTimersByTime(129_999);
    expect(isSpeechPlaying(), 'a long chunk has a longer ceiling').toBe(true);
    vi.advanceTimersByTime(1);
    expect(isSpeechPlaying()).toBe(false);

    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(10_000);
    noteSpeechEvent({ type: 'end' });
    vi.advanceTimersByTime(10_000);
    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(30_000);
    expect(isSpeechPlaying(), 'the first speech left no timer').toBe(true);
  });

  it('S-3 between two sentences it still plays, for at most 5 s', () => {
    noteSpeechEvent({ type: 'end', final: false });
    expect(isSpeechPlaying(), 'an end alone starts nothing').toBe(false);
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'end', final: false });
    vi.advanceTimersByTime(4_999);
    expect(isSpeechPlaying()).toBe(true);
    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(5_001);
    expect(isSpeechPlaying(), 'the next sentence replaced the 5 s').toBe(true);
    noteSpeechEvent({ type: 'end', final: false });
    vi.advanceTimersByTime(5_000);
    expect(isSpeechPlaying()).toBe(false);
  });

  it('S-4 the tail counts from the end', () => {
    expect(isSpeechPlaying(500), 'nothing has played').toBe(false);
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'end' });
    vi.advanceTimersByTime(499);
    expect(isSpeechPlaying(500)).toBe(true);
    expect(isSpeechPlaying()).toBe(false);
    vi.advanceTimersByTime(1);
    expect(isSpeechPlaying(500)).toBe(false);
  });

  it('S-8 the ceiling holds by the clock, also before its timer has run', () => {
    const heard: boolean[] = [];
    onSpeechPlayingChange((playing) => { heard.push(playing); });
    const startedAt = Date.now();
    noteSpeechEvent({ type: 'start' });
    vi.setSystemTime(startedAt + 44_999); // this moves the clock and runs no timer
    expect(isSpeechPlaying()).toBe(true);
    vi.setSystemTime(startedAt + 45_000);
    expect(isSpeechPlaying()).toBe(false);
    expect(isSpeechPlaying(500), 'the tail counts from the ceiling').toBe(true);
    vi.setSystemTime(startedAt + 45_500);
    expect(isSpeechPlaying(500)).toBe(false);
    expect(heard, 'premise: the timer has not run').toEqual([true]);
    vi.advanceTimersByTime(45_000);
    expect(heard).toEqual([true, false]);
    expect(isSpeechPlaying(500), 'the late timer does not move the end').toBe(false);

    // Again, and now a view opens and new speech starts before the late timer has run.
    noteSpeechEvent({ type: 'start' });
    vi.setSystemTime(Date.now() + 45_000);
    let view = isSpeechPlaying(); // as a view does it: read, then listen
    onSpeechPlayingChange((playing) => { view = playing; });
    expect(view, 'premise: over by the clock').toBe(false);
    expect(heard, 'premise: this timer has not run either').toEqual([true, false, true]);
    noteSpeechEvent({ type: 'start' });
    expect(view, 'the new view hears of the next speech').toBe(true);
    expect(heard, 'and the first listener hears both changes').toEqual([true, false, true, false, true]);
  });

  it('S-9 a late end of an older utterance does not end the one that plays', () => {
    noteSpeechEvent({ type: 'start', utterance_id: 1 });
    noteSpeechEvent({ type: 'start', utterance_id: 2 });
    noteSpeechEvent({ type: 'end', utterance_id: 1, final: false });
    vi.advanceTimersByTime(5_000);
    expect(isSpeechPlaying(), 'nor does it set the 5 s').toBe(true);
    noteSpeechEvent({ type: 'end', utterance_id: 1 });
    expect(isSpeechPlaying()).toBe(true);
    noteSpeechEvent({ type: 'end', utterance_id: 2 });
    expect(isSpeechPlaying()).toBe(false);
  });
});

describe('BF-1148 voice.ts writes it', () => {
  it('S-5 with every event, before its listeners hear the event', () => {
    const spoken: { utterance: UtteranceDouble | null } = { utterance: null };
    vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
    vi.stubGlobal('speechSynthesis', {
      cancel: () => undefined,
      speak: (utterance: UtteranceDouble) => { spoken.utterance = utterance; utterance.onstart?.(); },
      getVoices: () => [],
      addEventListener: () => undefined,
    });
    vi.stubGlobal('fetch', undefined); // voice.ts then speaks through the browser at once
    const seen: Array<[string, boolean]> = [];
    const off = voice.onSpeechEvent((event) => { seen.push([event.type, isSpeechPlaying()]); });
    voice.speakResponse('Report.', undefined, 'peer');
    expect(spoken.utterance, 'premise: the browser speaks it').not.toBeNull();
    spoken.utterance!.onend?.();
    off();
    expect(seen).toEqual([['start', true], ['end', false]]);
  });

  it('S-6 a stop between two sentences ends it at once', () => {
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'end', final: false });
    expect(isSpeechPlaying()).toBe(true);
    voice.stopSpeaking();
    expect(isSpeechPlaying()).toBe(false);
  });

  it('S-7 a stop for a surface that is not speaking leaves it', () => {
    noteSpeechEvent({ type: 'start' });
    voice.stopSpeakingFor('another-surface', 'test');
    expect(isSpeechPlaying()).toBe(true);
  });

  it('S-10 a new dispatch that cancels what plays ends it at once, before any event says so', async () => {
    const spoken: UtteranceDouble[] = [];
    vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
    vi.stubGlobal('speechSynthesis', {
      cancel: () => undefined, // it reports nothing yet
      speak: (utterance: UtteranceDouble) => { spoken.push(utterance); },
      getVoices: () => [],
      addEventListener: () => undefined,
    });
    vi.stubGlobal('fetch', undefined); // voice.ts then speaks through the browser at once
    const heard: string[] = [];
    const off = voice.onSpeechEvent((event) => { heard.push(event.type); });
    voice.speakResponse('A long report.', undefined, 'peer');
    voice.speakResponse('The next one.', undefined, 'peer');
    await vi.advanceTimersByTimeAsync(1_000);
    spoken[0].onstart?.(); // so its ceiling is 1 s later than the end of the queue's wait
    await vi.advanceTimersByTimeAsync(43_999);
    expect(spoken, 'premise: the queue still waits for the first').toHaveLength(1);
    expect(isSpeechPlaying(), 'premise: the first plays').toBe(true);
    await vi.advanceTimersByTimeAsync(1);
    expect(spoken, 'premise: the next one is dispatched').toHaveLength(2);
    expect(heard, 'premise: no end has come, and the next one has not started').toEqual(['start']);
    expect(isSpeechPlaying()).toBe(false);
    spoken[0].onerror?.(); // the late report of the cancel
    expect(isSpeechPlaying()).toBe(false);
    spoken[1].onstart?.();
    expect(isSpeechPlaying(), 'the next one counts from its own start').toBe(true);
    off();
  });
});
```

**TA-2.** New file `ui/src/audio/__tests__/conversationController.crewSpeech.bf1148.test.ts`:

```ts
/** BF-1148 (#2034 F342): an utterance spoken wholly while the crew speaks is dropped, whenever its transcript arrives.
 *  The collaborators are replaced at the import boundary, as in conversationController.heldTurn.bf1088.test.ts. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const stt: { listener: ((text: string) => void) | null } = { listener: null };
vi.mock('../transformersStt', () => ({
  armTransformersStt: () => () => undefined,
  disarmTransformersStt: () => undefined,
  onTransformersTranscript: (listener: (text: string) => void) => {
    stt.listener = listener;
    return () => { stt.listener = null; };
  },
}));

interface Tap {
  onSpeechStart: () => void;
  onPauseChange: (pausing: boolean) => void;
  onSpeechEnd: () => void;
}
const vad: { tap: Tap | null } = { tap: null };
vi.mock('../voiceActivity', () => ({
  subscribePcm: (tap: Tap) => {
    vad.tap = tap;
    return () => { if (vad.tap === tap) vad.tap = null; };
  },
}));
vi.mock('../voice', () => ({ stopSpeaking: () => undefined }));

import {
  armConversationMode, getConversationState, _resetConversationControllerForTests, type ArmOptions,
} from '../conversationController';
import { _resetForTests as resetMicArbiter } from '../speechRecognitionArbiter';

/** What the view answers when an utterance begins and when he falls silent. */
let crew = { start: false, end: false };
const submit = vi.fn(async (_text: string): Promise<void> => undefined);
const sent = (): string[] => submit.mock.calls.map(([text]) => text);

function arm(options: Partial<ArmOptions> = {}): void {
  armConversationMode({
    agentId: 'host',
    submitTranscript: submit,
    canListen: () => true,
    replyActive: () => false,
    crewSpeaking: (at) => crew[at],
    ...options,
  });
  expect(getConversationState()).toBe('listening');
}

async function transcript(text: string): Promise<void> {
  stt.listener!(text);
  await vi.advanceTimersByTimeAsync(0);
}

/** One utterance with one pause at its end. */
async function utterance(text: string): Promise<void> {
  vad.tap!.onSpeechStart();
  vad.tap!.onPauseChange(true);
  vad.tap!.onSpeechEnd();
  await transcript(text);
}

function reset(): void {
  _resetConversationControllerForTests();
  resetMicArbiter();
  stt.listener = null;
  vad.tap = null;
}

beforeEach(() => {
  reset();
  crew = { start: false, end: false };
  submit.mockClear();
  vi.useFakeTimers();
});

afterEach(() => {
  reset();
  vi.useRealTimers();
});

describe('BF-1148 words spoken wholly while the crew speaks', () => {
  it.each([['is over', false], ['still plays', true]] as Array<[string, boolean]>)(
    'C-1 are dropped when the speech %s as the utterance closes',
    async (_name, plays) => {
      arm();
      crew = { start: true, end: true };
      vad.tap!.onSpeechStart();
      vad.tap!.onPauseChange(true);
      crew = { start: plays, end: plays };
      vad.tap!.onSpeechEnd();
      await transcript('echo');
      expect(sent()).toEqual([]);
      crew = { start: false, end: false };
      await utterance('mine');
      expect(sent(), 'the next words are taken').toEqual(['mine']);
    },
  );

  it('C-2 words begun before the speech are taken', async () => {
    arm();
    crew = { start: false, end: true };
    await utterance('begun before');
    expect(sent()).toEqual(['begun before']);
  });

  it('C-3 words that go on past the speech are taken', async () => {
    arm();
    crew = { start: true, end: false };
    await utterance('longer than she spoke');
    expect(sent()).toEqual(['longer than she spoke']);
  });

  it('C-4 a pause during the speech does not decide when he goes on past it', async () => {
    arm();
    crew = { start: true, end: true };
    vad.tap!.onSpeechStart();
    vad.tap!.onPauseChange(true);
    vad.tap!.onPauseChange(false);
    crew = { start: false, end: false };
    vad.tap!.onPauseChange(true);
    vad.tap!.onSpeechEnd();
    await transcript('and another thing');
    expect(sent()).toEqual(['and another thing']);
  });

  it.each([['no pause', false], ['after a resumed pause', true]] as Array<[string, boolean]>)(
    'C-5 an utterance closed without a last pause is judged when it closes [%s]',
    async (_name, resumed) => {
      arm();
      crew = { start: true, end: true };
      vad.tap!.onSpeechStart();
      if (resumed) {
        vad.tap!.onPauseChange(true);
        vad.tap!.onPauseChange(false);
        crew = { start: false, end: false };
      }
      vad.tap!.onSpeechEnd();
      await transcript('closed');
      expect(sent()).toEqual(resumed ? ['closed'] : []);
    },
  );

  it('C-6 held words are sent although an echo came after them', async () => {
    let pending = false;
    arm({ replyActive: () => pending });
    await utterance('one');
    pending = true;
    await utterance('two');
    expect(sent(), 'premise: the second is held').toEqual(['one']);
    crew = { start: true, end: true };
    await utterance('echo');
    pending = false;
    await vi.advanceTimersByTimeAsync(10_000);
    expect(sent()).toEqual(['one', 'two']);
  });

  it('C-7 a new arm starts clean, also after late calls of the old arm\'s handler', async () => {
    arm();
    const old = vad.tap!;
    crew = { start: true, end: true };
    old.onSpeechStart();
    old.onPauseChange(true);
    old.onSpeechEnd();
    arm();
    expect(vad.tap, 'premise: a new handler listens').not.toBe(old);
    await transcript('first');
    expect(sent()).toEqual(['first']);
    old.onSpeechStart();
    old.onPauseChange(true);
    old.onSpeechEnd();
    await transcript('second');
    expect(sent()).toEqual(['first', 'second']);
  });

  it('C-8 a dropped utterance restarts the release time', async () => {
    arm({ silenceTimeoutMs: 10_000 });
    await utterance('one');
    expect(getConversationState()).toBe('silence_pending');
    await vi.advanceTimersByTimeAsync(8_000);
    crew = { start: true, end: true };
    await utterance('echo');
    expect(sent()).toEqual(['one']);
    await vi.advanceTimersByTimeAsync(9_000);
    expect(getConversationState()).toBe('silence_pending');
    await vi.advanceTimersByTimeAsync(2_000);
    expect(getConversationState()).toBe('inactive');
  });
});
```

**TA-3.** New file `ui/src/components/profile/__tests__/ProfileChatTab.crewSpeech.bf1148.test.tsx`:

```tsx
/** BF-1148 (#2034 F342): another member's voice is not taken for the Captain's words. Real ProfileChatTab, conversation
 *  controller, barge-in detector, voice.ts and speech arbiter. Doubles at the edges only: the network, the browser's speech
 *  engine, the speech-to-text and voice-activity taps, the group voice, and a call's tiles and files. The harness follows
 *  ProfileChatTab.bf918.test.tsx's. */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

interface Tap {
  onFrame?: (frame: Float32Array, sampleRate: number, score: number) => void;
  onSpeechStart?: () => void;
  onPauseChange?: (pausing: boolean) => void;
  onSpeechEnd?: () => void;
}
const edge = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  taps: new Set<Tap>(),
  /** The group voice's speaker, as the hook reports it. */
  speaker: null as string | null,
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true, startListening: vi.fn(), stopListening: vi.fn(),
}));
vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    edge.transcripts.add(fn);
    return () => { edge.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));
vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (tap: Tap) => {
    edge.taps.add(tap);
    return () => { edge.taps.delete(tap); };
  },
}));
vi.mock('../../../audio/useMeetingVoice', () => {
  const speakReplies = (): void => undefined;
  const stopReplies = (): void => { edge.speaker = null; }; // the real hook clears its speaker too
  return { useMeetingVoice: () => ({ speakReplies, speakingAgentId: edge.speaker, stopReplies }) };
});
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => <aside /> }));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import * as voice from '../../../audio/voice';
import { getConversationState, _resetConversationControllerForTests } from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';
import { publishSpeechMicStatus } from '../../../audio/speechMicDevice';
import { _resetTransformersSttStatus, setTransformersSttStatus } from '../../../audio/transformersSttStatus';

const HOST = 'a1';
const PEER = 'a2';
/** The thread of K-11's group call. */
const CALL = 'call';
/** About -20 dBFS: over the detector's default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);

class UtteranceDouble {
  rate = 1; pitch = 1; volume = 1;
  voice: unknown = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  text: string;
  constructor(text: string) { this.text = text; }
}
/** What the speech engine plays now. */
let playing: UtteranceDouble | null = null;

const respond = (body: unknown, status = 200): Response => (
  { ok: status < 400, status, json: async () => body }) as unknown as Response;
/** Requests that `answer` does not list, as `METHOD url`. Each case ends with none. */
let unmatched: string[] = [];
function answer(request: string): Response {
  if (request === 'GET /api/voice/health') {
    return respond({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true });
  }
  if (request === 'GET /api/config') return respond({});
  if (request === 'GET /api/avatars/tts/status') return respond({ enabled: false, backend: 'browser' });
  if (/^GET \/api\/agent\/(a1|a2)\/chat\/history$/.test(request)) return respond({ memories: [] });
  if (/^GET \/api\/agent\/(a1|a2)\/profile$/.test(request)) return respond({ voiceProfile: null });
  if (/^POST \/api\/agent\/(a1|a2)\/chat$/.test(request)) return respond({ response: 'Answer.' });
  if (request === `GET /api/threads/${CALL}`) return respond({ detail: 'not found' }, 404);
  if (request === `GET /api/threads/${CALL}/messages?limit=200`) return respond({ thread_id: CALL, messages: [] });
  if (request === `POST /api/threads/${CALL}/messages`) {
    return respond({ id: 'm1', thread_id: CALL, per_agent_replies: [] });
  }
  unmatched.push(request);
  return respond({});
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}
async function settle(run: () => void): Promise<void> {
  await act(async () => { run(); await flush(); });
}
async function advance(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

async function speaks(agentId: string): Promise<void> {
  await settle(() => { voice.speakResponse('Report.', undefined, agentId); });
  expect(playing, 'premise: the speech plays').not.toBeNull();
}
async function speechEnds(): Promise<void> {
  await settle(() => {
    const utterance = playing!;
    playing = null;
    utterance.onend?.();
  });
}

const tellTaps = (tell: (tap: Tap) => void): Promise<void> => settle(() => { for (const tap of [...edge.taps]) tell(tap); });
const soundBegins = (): Promise<void> => tellTaps((tap) => tap.onSpeechStart?.());
const soundPauses = (): Promise<void> => tellTaps((tap) => tap.onPauseChange?.(true));
/** Eight loud frames with a speech score: what the barge-in detector needs to fire. */
const bargesIn = (): Promise<void> => tellTaps((tap) => { for (let i = 0; i < 8; i += 1) tap.onFrame?.(LOUD, 16000, 0.95); });
/** The last pause runs, the utterance closes, and its transcript arrives. */
async function soundCloses(text: string): Promise<void> {
  await soundPauses();
  await advance(1500);
  await tellTaps((tap) => tap.onSpeechEnd?.());
  await settle(() => { for (const listener of [...edge.transcripts]) listener(text); });
}
async function captainSays(text: string): Promise<void> {
  await soundBegins();
  await soundCloses(text);
}

function posts(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body)) as Record<string, unknown>);
}
const said = (agentId: string): unknown[] => posts(`/api/agent/${agentId}/chat`).map((body) => body.message);
const saidInCall = (): unknown[] => posts(`/api/threads/${CALL}/messages`).map((body) => body.body);
const shown = (testId: string): string | null => screen.queryByTestId(testId)?.textContent ?? null;
const LINE = 'Not listening while the crew is speaking.';
const notListening = (): string | null => shown('bf1148-not-listening');
const muted = (): boolean => screen.queryByTestId('mic-indicator-ring-muted') !== null;

async function open(threadId?: string): Promise<ReturnType<typeof render>> {
  let view!: ReturnType<typeof render>;
  await act(async () => { view = render(<ProfileChatTab agentId={HOST} threadId={threadId} />); await flush(); });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  return view;
}

beforeEach(() => {
  edge.transcripts.clear();
  edge.taps.clear();
  edge.speaker = null;
  playing = null;
  unmatched = [];
  resetMicArbiter();
  _resetConversationControllerForTests();
  voice._resetTtsStatusForTests();
  vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
  vi.stubGlobal('speechSynthesis', {
    cancel: () => { const utterance = playing; playing = null; utterance?.onerror?.(); },
    speak: (utterance: UtteranceDouble) => { playing = utterance; utterance.onstart?.(); },
    getVoices: () => [],
    addEventListener: () => undefined,
  });
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => (
    answer(`${init?.method ?? 'GET'} ${String(input)}`))));
  localStorage.clear();
  for (const id of [HOST, PEER]) {
    localStorage.setItem(`hxi_chat_mic_mode_${id}`, 'conversation');
    localStorage.setItem(`hxi_chat_tts_${id}`, '0');
  }
  useStore.setState({
    voiceEnabled: false, agentConversations: new Map(), activeProfileThreadId: null, threadIdByAgent: new Map(),
    activeProfileAgent: null, agents: new Map(), chatThreads: new Map(), threadMessages: new Map(), typingAgent: null,
    callAudioEnabled: true, meetingChatVisible: true,
  });
  Element.prototype.scrollIntoView = vi.fn();
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  voice.stopSpeaking();
  _resetConversationControllerForTests();
  resetMicArbiter();
  _resetTransformersSttStatus();
  publishSpeechMicStatus({ state: 'off' });
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  expect(unmatched, 'every request is one that the double lists').toEqual([]);
});

describe('BF-1148 the open mic while the crew speaks', () => {
  it('K-1 another member\'s echo is not sent, although her speech is over when it closes', async () => {
    await open();
    await speaks(PEER);
    await soundBegins();
    await advance(1000);
    await speechEnds();
    await advance(100);
    await soundCloses('Report.');
    expect(said(HOST)).toEqual([]);
    await captainSays('Mine.');
    expect(said(HOST), 'the next words are taken').toEqual(['Mine.']);
  });

  it('K-2 words he began before her speech wait for its end and are sent once', async () => {
    await open();
    await soundBegins();
    await speaks(PEER);
    await advance(500);
    await soundCloses('One.');
    expect(said(HOST)).toEqual([]);
    expect(shown('bf1088-held-utterance')).toContain('"One."');
    await speechEnds();
    for (let i = 0; i < 40 && said(HOST).length === 0; i += 1) await advance(250);
    await advance(6000);
    expect(said(HOST)).toEqual(['One.']);
  });

  it('K-3 words that go on past her end are sent', async () => {
    await open();
    await speaks(PEER);
    await soundBegins();
    await advance(500);
    await speechEnds();
    await advance(2000);
    await soundCloses('A long thought.');
    expect(said(HOST)).toEqual(['A long thought.']);
  });

  it.each([['another member', PEER], ['this agent', HOST]])(
    'K-4 speech that began before the view opened counts [%s]',
    async (_name, speaker) => {
      await speaks(speaker);
      await open();
      expect(notListening()).toBe(LINE);
      await soundBegins();
      await speechEnds();
      expect(notListening()).toBeNull();
      await advance(100);
      await soundCloses('Report.');
      expect(said(HOST)).toEqual([]);
    },
  );

  it('K-5 the voice of the agent he leaves is not sent to the one he opens', async () => {
    const view = await open();
    await speaks(HOST);
    expect(muted(), 'premise: this agent speaks').toBe(true);
    await act(async () => { view.rerender(<ProfileChatTab agentId={PEER} />); await flush(); });
    await waitFor(() => expect(getConversationState()).toBe('listening'));
    expect(muted()).toBe(false);
    await soundBegins();
    await speechEnds();
    await advance(100);
    await soundCloses('Report.');
    expect(said(PEER)).toEqual([]);
    await captainSays('Hello.');
    expect(said(PEER)).toEqual(['Hello.']);
  });

  it('K-6 the line stands while another member speaks, and not while this agent does', async () => {
    await open();
    expect(notListening()).toBeNull();
    await speaks(PEER);
    expect(notListening()).toBe(LINE);
    expect(muted(), 'the ring keeps its meaning').toBe(false);
    await speechEnds();
    expect(notListening()).toBeNull();
    await speaks(HOST);
    expect(muted()).toBe(true);
    expect(notListening()).toBeNull();
  });

  it('K-7 press-to-talk shows no line', async () => {
    localStorage.setItem(`hxi_chat_mic_mode_${HOST}`, 'ptt');
    await act(async () => { render(<ProfileChatTab agentId={HOST} />); await flush(); });
    await speaks(PEER);
    expect(notListening()).toBeNull();
  });

  it('K-8 the line takes the place of "Still listening..."', async () => {
    await open();
    await soundBegins();
    await soundPauses();
    await advance(800);
    expect(shown('bf1025-still-listening')).toBe('Still listening...');
    await speaks(PEER);
    expect(notListening()).toBe(LINE);
    expect(shown('bf1025-still-listening')).toBeNull();
  });

  it('K-9 a short word that stops this agent is sent', async () => {
    await open();
    await speaks(HOST);
    await soundBegins();
    await bargesIn();
    expect(playing, 'premise: the barge-in stopped her').toBeNull();
    await advance(100);
    await soundCloses('Wait.');
    expect(said(HOST)).toEqual(['Wait.']);
  });

  it('K-10 the release time does not run while another member speaks', async () => {
    await open();
    await captainSays('One.');
    expect(said(HOST)).toEqual(['One.']);
    await speaks(PEER);
    await advance(40_000);
    expect(getConversationState()).toBe('silence_pending');
    await speechEnds();
    await advance(20_000);
    expect(getConversationState()).toBe('silence_pending');
    await advance(12_000);
    expect(getConversationState()).toBe('inactive');
  });

  it('K-11 a short word that stops a group reply is sent', async () => {
    const member = (id: string, callsign: string): Agent => ({
      id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
      tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
    } as Agent);
    useStore.setState({
      activeProfileAgent: HOST,
      agents: new Map([[HOST, member(HOST, 'Host')], [PEER, member(PEER, 'Peer')]]),
      chatThreads: new Map([[CALL, {
        id: CALL, title: CALL, participants: ['captain', HOST, PEER], created_at: 1, last_active_at: 1,
        metadata: { meeting_active: true },
      }]]),
      threadMessages: new Map([[CALL, []]]),
    });
    const view = await open(CALL);
    expect(screen.queryByTestId('meeting-view-stub'), 'premise: a live call').not.toBeNull();
    /** The real hook keeps its speaker in state, so a change of it draws the view again. */
    const redraw = async (): Promise<void> => {
      await act(async () => { view.rerender(<ProfileChatTab agentId={HOST} threadId={CALL} />); await flush(); });
    };
    edge.speaker = PEER;
    await redraw();
    await speaks(PEER);
    expect(notListening()).toBeNull();
    await soundBegins();
    await bargesIn();
    expect(playing, 'the barge-in stopped the reply').toBeNull();
    expect(edge.speaker, 'and the group voice').toBeNull();
    await redraw();
    await advance(100);
    await soundCloses('Wait.');
    expect(saidInCall()).toEqual(['Wait.']);
  });

  it.each<[string, string, () => void]>([
    ['speech model', 'bf1029-stt-notice',
      () => setTransformersSttStatus({ state: 'loading', model: 'Xenova/whisper-small.en', fraction: null })],
    ['microphone', 'bf1022-mic-status',
      () => publishSpeechMicStatus({ state: 'open', label: 'Microphone A', missingChoice: 'Microphone B' })],
  ])('K-12 the corner over the line waits while the line stands [%s]', async (_name, corner, says) => {
    await open();
    await settle(says);
    const before = shown(corner);
    expect(before, 'premise: the corner says it').not.toBeNull();
    await speaks(PEER);
    expect(notListening(), 'premise: the line stands').toBe(LINE);
    expect(shown(corner), 'the corner waits').toBeNull();
    await speechEnds();
    expect(notListening()).toBeNull();
    expect(shown(corner), 'and says it again').toBe(before);
  });

  it('K-13 a microphone that failed is still said while the line stands', async () => {
    await open();
    await settle(() => publishSpeechMicStatus({ state: 'failed', kind: 'no_device', detail: '', stopped: false }));
    await speaks(PEER);
    expect(notListening(), 'premise: the line stands').toBe(LINE);
    expect(shown('bf1022-mic-status')).toContain('No microphone found.');
  });
});
```

**TA-4.** `ui/src/test/setup.ts`, two pairs:

```
<<<<<<< SEARCH
import { resetSpeechArbiterForTests } from '../audio/speechQueueStore';
=======
import { resetSpeechArbiterForTests } from '../audio/speechQueueStore';
// BF-1148: whether speech plays now is module-scoped and importless for the same reason.
import { resetSpeechPlayingForTests } from '../audio/speechPlaying';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  resetSpeechArbiterForTests();
=======
  resetSpeechArbiterForTests();
  resetSpeechPlayingForTests();
>>>>>>> REPLACE
```

**TA-5.** `ui/src/components/profile/__tests__/ProfileChatTab.callStatus.ad1434.test.tsx`, six pairs. P12 pinned that a peer's speech leaves the mic hearing. That is the defect of this row, so its expectations turn around. The first three pairs let a case drive the voice-activity tap; the other cases do not drive it. P12 begins with an utterance that runs wholly inside the peer's speech and is dropped. So the case fails when the tap's `start` is not marked (row 20), and his next utterance must clear that mark.

```
<<<<<<< SEARCH
  speech: new Set<(event: any) => void>(),
=======
  speech: new Set<(event: any) => void>(),
  taps: new Set<any>(), // BF-1148: the voice-activity handlers
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
vi.mock('../../../audio/voiceActivity', () => ({ subscribePcm: () => () => {} }));
=======
vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (tap: any) => {
    hardware.taps.add(tap);
    return () => { hardware.taps.delete(tap); };
  },
}));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  hardware.speech.clear();
=======
  hardware.speech.clear();
  hardware.taps.clear();
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { publishSpeechMicStatus } from '../../../audio/speechMicDevice';
=======
import { publishSpeechMicStatus } from '../../../audio/speechMicDevice';
import { noteSpeechEvent } from '../../../audio/speechPlaying';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  await settleUp(() => {
    for (const listener of [...hardware.speech]) listener({ type, agent_id: agentId, utterance: { text: 'x', rate: 1 } });
  });
=======
  await settleUp(() => {
    noteSpeechEvent({ type }); // BF-1148: as the real voice.ts does, before its listeners
    for (const listener of [...hardware.speech]) listener({ type, agent_id: agentId, utterance: { text: 'x', rate: 1 } });
  });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  it('P12 listening means the open mic takes words, also while speech names another member', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await speech('start');
      expectStatus('idle', '');
      await captainSays('dropped');
      expect(said(), 'unnamed speech closes the echo gate').toEqual([]);
      await speech('end');
      await speech('start', PEER);
      expectStatus('listening', 'Listening');
      await captainSays('one');
      expect(said(), 'the peer\'s speech leaves it open').toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
    });
  });
=======
  it('P12 it does not say listening while any speech plays; words begun before a peer\'s speech are sent after it, words within it are not', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await speech('start');
      expectStatus('idle', '');
      await captainSays('dropped');
      expect(said(), 'unnamed speech closes the echo gate').toEqual([]);
      await speech('end');
      expectStatus('listening', 'Listening');
      const mic = (tell: (tap: any) => void): Promise<void> => (
        settleUp(() => { for (const tap of [...hardware.taps]) tell(tap); }));
      // BF-1148 (#2034 F342): this case said Listening here, when words said then were taken.
      await speech('start', PEER);
      expectStatus('idle', '');
      await mic((tap) => tap.onSpeechStart?.()); // an utterance wholly inside her speech
      await mic((tap) => tap.onPauseChange?.(true));
      await mic((tap) => tap.onSpeechEnd?.());
      await captainSays('echo');
      expect(screen.queryByTestId('bf1088-held-utterance'), 'it is dropped, not held').toBeNull();
      await speech('end', PEER);
      expectStatus('listening', 'Listening');
      await mic((tap) => tap.onSpeechStart?.()); // he begins, and then she speaks
      await speech('start', PEER);
      expectStatus('idle', '');
      await mic((tap) => tap.onPauseChange?.(true));
      await mic((tap) => tap.onSpeechEnd?.());
      await captainSays('one');
      expect(said(), 'they wait for the end of her speech').toEqual([]);
      await speech('end', PEER);
      expectStatus('listening', 'Listening');
      for (let i = 0; i < 40 && said().length < 1; i += 1) await advance(250);
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
    });
  });

  it('P13 (BF-1148) speech that began before the call\'s view opened counts too', async () => {
    noteSpeechEvent({ type: 'start' });
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('idle', '');
      await speech('end', HOST);
      expectStatus('listening', 'Listening');
    });
  });
>>>>>>> REPLACE
```

**TA-6.** `ui/src/audio/__tests__/voice.balancedEnd.test.tsx`, two pairs. The constant left PC, so the scan of PC's source gives way to a check of its value.

```
<<<<<<< SEARCH
import profileChatSource from '../../components/profile/ProfileChatTab.tsx?raw';
=======
import profileChatSource from '../../components/profile/ProfileChatTab.tsx?raw';
import { ttsWatchdogCeilingMs } from '../speechPlaying';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  it('defines the PTT_TTS_WATCHDOG_MS ceiling as a module const', () => {
    expect(profileChatSource).toMatch(/const PTT_TTS_WATCHDOG_MS = 45000/);
  });
=======
  it('gives a start without a duration the PTT_TTS_WATCHDOG_MS ceiling', () => {
    // BF-1148 moved the const to speechPlaying.ts; this used to look for it in the view's source.
    expect(ttsWatchdogCeilingMs(undefined)).toBe(PTT_TTS_WATCHDOG_MS);
  });
>>>>>>> REPLACE
```

**TA-7.** `ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts`, one pair. This file runs the real controller on the real tap, so it shows that the tap's boundaries reach the arm, and when.

```
<<<<<<< SEARCH
/** Arm the call path with this browser's pause, the way ProfileChatTab's arms pass it. */
=======
describe('BF-1148: the arm is asked about the crew\'s speech, through the real tap', () => {
  it('X2 when a boundary arrives, which is one score after its frame', async () => {
    let scored!: (score: number) => void;
    let plays = false;
    const asked: Array<[string, boolean]> = [];
    vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
      score: () => new Promise<number>((resolve) => { scored = resolve; }),
      destroy: vi.fn(),
    }));
    await expect(startVoiceActivity()).resolves.toBe(true);
    armConversationMode({
      agentId: 'seam-agent',
      submitTranscript: async () => undefined,
      crewSpeaking: (at) => { asked.push([at, plays]); return plays; },
    });
    expect(getConversationState()).toBe('listening');
    /** One frame; the speech changes while its score is pending. */
    const frame = async (score: number, playsThen: boolean): Promise<void> => {
      const done = _processFrame(new Float32Array(480), clock);
      clock += FRAME_MS;
      plays = playsThen;
      scored(score);
      await done;
    };
    await frame(SPEECH, true);
    expect(asked).toEqual([['start', true]]);
    await frame(SILENCE, false);
    expect(asked).toEqual([['start', true], ['end', false]]);
  });
});

/** Arm the call path with this browser's pause, the way ProfileChatTab's arms pass it. */
>>>>>>> REPLACE
```

## 5. Enumeration

All searches at the anchor tree, by Grep, over `ui/src`.

| Signature or name | Places | After |
|---|---|---|
| `_fire` (VO:103) | six calls, each with an `utterance_id`: VO:441, 951, 1015, 1186, 1208, 1219 | writes SP first |
| `_stopActiveUtterance` | VO:1243, 1254 | both stops write SP |
| `_playNow` (VO:641) | VO:603 | writes SP after it has cancelled what played |
| `callMicOn`, `setCallMicOn` | PC:544, 1474, 2678, 2687 | renamed, with a kind; no test names them |
| `ttsWatchdogCeilingMs`, `PTT_SENTENCE_GAP_MS` and their constants | PC:401-423, 840-868; `voice.balancedEnd` | in SP |
| `ArmOptions` | PC's arm (PC:2623) and tests | one optional member; an arm without it behaves as before |
| `ArmOptions.canListen` | PC:2635 | unchanged |
| the tap handler of the controller | CC:520-535 | three handlers also mark the utterance |

**Tests that read the changed parts**

| Test | Fate | Why |
|---|---|---|
| `ProfileChatTab.voicewave` (:49) | kept | it looks for the beginning of `canListen` in the source, which stays |
| `voice.balancedEnd`, "arms the watchdog on start" | kept | those lines of PC stay |
| `ProfileChatTab.audioControl` W1 to W4, `ProfileChatTab.bf718` | kept | they replace `voice.ts`, so SP says that nothing plays |
| `ProfileChatTab.bf918` | kept | the agent's own speech keeps its gate. C22's ring and press read `ttsActive` only |
| `voice.speechHold`, `stopWhenTheGatePasses` (:998) | kept, watch it | it acts on the first timer of 45,000 ms, and SP arms one at a `start`. By reading, the join timer of the gate still comes first |
| `ProfileChatTab.bf764` (:478) | kept, watch it | it counts timers after an end, and SP's timer ends with the speech |
| `ProfileChatTab.bf1022`, `ProfileChatTab.bf1029` | kept | they read the corner with no speech playing, so `crewSpeaks` is false |

## 6. Mutation table

42 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test. `\|` stands for `|`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SP | `_set(ttsWatchdogCeilingMs(event.expected_ms));` | `_set(PTT_TTS_WATCHDOG_MS);` | S-2 |
| 2 | SP | `_set(isSpeechPlaying() && event.final === false ? PTT_SENTENCE_GAP_MS : 0);` | `_set(0);` | S-3 |
| 3 | SP | the same as row 2 | `_set(event.final === false ? PTT_SENTENCE_GAP_MS : 0);` | S-3 |
| 4 | SP | `_overAt = playing ? now + forMs : Math.min(_overAt, now);` | `if (playing) _overAt = now + forMs;` | S-1, S-4 |
| 5 | SP | `return Date.now() < _overAt + tailMs;` | `return Date.now() < _overAt;` | S-4, K-1 |
| 6 | SP | `clearTimeout(_timer);` | (none) | S-2 |
| 7 | SP | `if (playing === _told) return;` | (none) | S-1 |
| 8 | VO | `noteSpeechEvent(e); // BF-1148: first, so every listener reads the new state` | (none) | S-5, K-1 |
| 9 | VO | `noteSpeechStopped(); // BF-1148: nothing plays now, also where no 'end' comes` | (none) | S-6 |
| 10 | CC | `if (_heardOnlyCrew && !fromHold) {` | `if (_heardOnlyCrew) {` | C-6 |
| 11 | CC | the same as row 10 | `if (false) {` | C-1, K-1, P12 |
| 12 | CC | `_heardOnlyCrew = _begunUnderCrew && (_quietUnderCrew ?? crewSpeaking('end'));` | `_heardOnlyCrew = _begunUnderCrew;` | C-3, K-3 |
| 13 | CC | the same as row 12 | `_heardOnlyCrew = _quietUnderCrew ?? crewSpeaking('end');` | C-2, K-2, P12 |
| 14 | CC | the same as row 12 | `_heardOnlyCrew = _begunUnderCrew && crewSpeaking('end');` | C-1 [is over] |
| 15 | CC | the same as row 12 | `_heardOnlyCrew = _begunUnderCrew && _quietUnderCrew === true;` | C-5 [no pause] |
| 16 | CC | `_quietUnderCrew = at === 'pause' ? crewSpeaking('end') : null;` | `if (at === 'pause') _quietUnderCrew = crewSpeaking('end');` | C-5 [after a resumed pause] |
| 17 | CC | `if (!_owns(owner) \|\| crewSpeaking === undefined) return;` | `if (crewSpeaking === undefined) return;` | C-7 |
| 18 | CC | `_heardOnlyCrew = false; // BF-1148: and so does the verdict on the last one` | (none) | C-7 |
| 19 | CC | `_refreshSilenceTimer(owner); // BF-1148: room activity, as for the echo gate below` | (none) | C-8 |
| 20 | CC | `_markCrewSpeech(owner, 'start'); ` | (none) | C-1, K-1, P12 |
| 21 | CC | `_markCrewSpeech(owner, pausing ? 'pause' : 'resume'); ` | (none) | C-1 [is over] |
| 22 | CC | `_markCrewSpeech(owner, 'close'); ` | (none) | C-1, K-1, P12 |
| 23 | PC | `? isSpeechPlaying() && !ttsActiveRef.current && speakingAgentIdRef.current == null` | `? isSpeechPlaying() && speakingAgentIdRef.current == null` | K-9 |
| 24 | PC | the same as row 23 | `? isSpeechPlaying() && !ttsActiveRef.current` | K-11 |
| 25 | PC | `: isSpeechPlaying(SPEECH_ECHO_TAIL_MS)),` | `: isSpeechPlaying()),` | K-1 |
| 26 | PC | `ttsActiveRef.current \|\| isSpeechPlaying() \|\| ` | `ttsActiveRef.current \|\| ` | K-2, K-10, P12 |
| 27 | PC | `&& !ttsActive && !speechPlays,` | `&& !ttsActive,` | P12, P13 |
| 28 | PC | `setSpeechPlays(isSpeechPlaying()); // BF-1148: it may have begun before this view opened` | (none) | K-4, P13 |
| 29 | PC | `return onSpeechPlayingChange(setSpeechPlays);` | (none) | K-6, P12 |
| 30 | PC | `const crewSpeaks = openMicOn !== false && speechPlays` | `const crewSpeaks = speechPlays` | K-7 |
| 31 | PC | `speechPlays && !ttsActive && speakingAgentId == null;` | `speechPlays && speakingAgentId == null;` | K-6 |
| 32 | PC | the same as row 31 | `speechPlays && !ttsActive;` | K-11 |
| 33 | PC | `{crewSpeaks && (` | `{false && (` | K-6, K-8 |
| 34 | PC | `!ttsActive && !crewSpeaks && speakingAgentId == null && (` | `!ttsActive && speakingAgentId == null && (` | K-8 |
| 35 | SP | `Math.min(_overAt, now)` | `now` | S-8 |
| 36 | SP | the same as row 5 | `return _told \|\| Date.now() < _overAt + tailMs;` | S-8 |
| 37 | SP | ` && event.utterance_id === _utterance` | (none) | S-9 |
| 38 | SP | `if (!isSpeechPlaying()) _set(0);` | (none) | S-8 |
| 39 | VO | `noteSpeechStopped(); // BF-1148: what played is cancelled, also where no 'end' comes` | (none) | S-10 |
| 40 | PC | `!micMenuOpen && !crewSpeaks && (` | `!micMenuOpen && (` | K-12 [speech model] |
| 41 | PC | ` && !(crewSpeaks && micStatus.state === 'open')` | (none) | K-12 [microphone] |
| 42 | PC | `!(crewSpeaks && micStatus.state === 'open')` | `!crewSpeaks` | K-13 |

No row covers the kind of `openMicOn` (`'chat'` or `'call'`): a wrong kind shows for one render only, between a call's start and the new arm.

The campaign runs once, on the reviewed tree. Its baseline is TA-1, TA-2, TA-3 and the file of TA-5: 10 + 10 + 15 + 17 = 52 runs. Record the base tree and the sha256 of SP, VO, CC and PC.

## 7. Milestones

One Builder delegation, about 35 tool calls; stop and report at 90. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main`, `9ad98d9eb` or later. The batch in flight is merged there; its nine `ui/` paths are the Work tab's and the Work Board's, `useStore.ts` and `workTabForms.ts`, and none is a file that this prompt changes. Run `git diff --stat 5885464ac origin/main --` over VO, CC, PC, VA, `ui/src/audio/transformersStt.ts`, `ui/src/test/setup.ts`, the files of section 4 and of Runs B and C.
   - Empty: build as written.
   - Not empty: run the block checker. Ask the Architect if a hunk lies in a function that a block changes, or in VA:243-283.
2. Repeats on revision 2's blocks what it measured on revision 1's: `npx tsc -b`, and Runs A, B and C with all blocks applied. A type message, or a count that differs from M2's oracle, goes to the Architect before the Builder starts.
3. Measures the base counts again if the base's `ui/` tree is not `28823d0ec75b`.

**Measured on 2026-12-27, 19:45Z to 19:57Z,** before any Builder, with one worker per run. The base was the `ui/` tree `28823d0ec75b` of `origin/main` `9ad98d9eb`. The blocks were revision 1's.

- `npx tsc -b` with all blocks applied: exit 0.
- M1: TA-2 10 run, 5 failed; TA-3 12 run, 8 failed. They are the cases that section 4 names.
- M2: Run A 9, 10, 12 and 17 passed (48). Run B 281 passed, as on the base. Run C 372 passed: the base's 371 and X2. 0 failed, and each file had its base count of act lines.

Revision 2 changes one line of SP, the cases S-8 and P12, and comments. So the base counts and M1 stand, and step 2 repeats the rest. Revision 4 adds one line of VO and the case S-10. TA-2 and TA-3 are unchanged, so M1 stands; the orchestrator repeats `npx tsc -b` and Runs A, B and C on its blocks. Revision 5 adds PC-10 and the cases K-12 and K-13. On its blocks these run again: TA-3 of M1, `npx tsc -b`, Runs A, B and C, the whole suite, the campaign, and the probe on the candidate. Until then the reds of K-12 and K-13 are by reading. The base's counts, TA-2 of M1 and the probe's run on the base stand. The Build notes hold what revision 4 gave.

| Run | Files |
|---|---|
| A (4) | TA-1, TA-2, TA-3, `ProfileChatTab.callStatus.ad1434` |
| B (16) | in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `bf918`, `audioControl`, `bf718`, `bf764`, `bf1088`, `openMicSend.bf1135`, `pressStop.bf1025s2a`, `pressLease.bf1107`, `ad1291.e2e`, `issue1340.groupUnmount`, `voicewave`, and `callStatus.ad1434.test.ts`; in `ui/src/__tests__/`: `ProfileChatTab.bf300`, `ProfileChatTab.bf1029`, `ProfileChatTab.conversationWiring`, `voiceE2E.smoke` |
| C (19) | in `ui/src/audio/__tests__/`: `conversationController.` `test`, `group`, `bargeIn.bf1025s2b2`, `capture.bf1025s2a`, `hangover.bf1025`, `heldTurn.bf1088`, `replyHold.bf1025`, `sttRecovery.bf1029s3`; `voice.` `balancedEnd`, `arbiter`, `pipelining`, `prefetch.bf918`, `speechHold`, `stopSpeakingFor.bf1027`, `expectedMs`; `meetingVoice`, `useMeetingVoice`, `voiceActivity.hangover.bf1025`; and `ui/src/navigation/__tests__/singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit. Split a run if it does not fit.

**Base counts** (measured on 2026-12-27 on the `ui/` tree `28823d0ec75b`)

| Run | Tests on the base, per file | `not wrapped in act` lines, per file |
|---|---|---|
| A | `ProfileChatTab.callStatus.ad1434.test.tsx` 16; the other three are new | 0 |
| B (281) | `audioControl` 46, `bf1088` 4, `bf718` 28, `bf764` 12, `bf918` 11, `openMicSend.bf1135` 55, `pressLease.bf1107` 10, `pressStop.bf1025s2a` 49, `bf1029` 11, `bf300` 5, `conversationWiring` 7, `voiceE2E.smoke` 14, `ad1291.e2e` 3, `issue1340.groupUnmount` 4, `voicewave` 11, `callStatus.ad1434.test.ts` 11 | `bf918` 22, `conversationWiring` 4, the other fourteen 0 |
| C (371) | `conversationController.`: `bargeIn.bf1025s2b2` 13, `capture.bf1025s2a` 7, `group` 6, `hangover.bf1025` 11, `heldTurn.bf1088` 16, `replyHold.bf1025` 10, `sttRecovery.bf1029s3` 14, `test` 59; `meetingVoice` 27, `useMeetingVoice` 31; `voice.`: `arbiter` 14, `balancedEnd` 10, `expectedMs` 5, `pipelining` 5, `prefetch.bf918` 29, `speechHold` 91, `stopSpeakingFor.bf1027` 8; `voiceActivity.hangover.bf1025` 11, `singleEntry.guard.ad1308` 4 | 0 in all nineteen |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. After M2 each file's test count equals its base count plus the cases that this contract adds: `ProfileChatTab.callStatus.ad1434.test.tsx` 16 to 17 (P13), and `conversationController.hangover.bf1025` 11 to 12 (X2). Each file's act-line count must equal its base count. The likeliest file to differ is one that lets speech start or arms the open mic outside `act`. Where it differs, run that file three times on each tree and report the counts. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-2 and TA-3 on the base; run both | TA-2: 10 run, 5 fail. TA-3: 15 run, 11 fail. The names as in section 4 |
| M2 | SP-1, VO-1, CC-1, PC-1 to PC-10, TA-1, TA-4 to TA-7; Runs A, B and C | A: 10, 10, 15 and 17 passed. B and C: the base's test counts, with one more in `conversationController.hangover.bf1025`, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the probe | exit 0; section 12's counts; 42 rows killed; every probe row passes, and the pictures of B-1, B-4 and B-5 show the whole line |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit. If `npx tsc -b` rejects a type, report the message.

**If the batch swells:** at a review brake the line leaves first (section 0).

## 8. What does not change

- `canListen`, `ttsActiveRef`, `ttsActive`, `ttsOwn`, the muted ring, the composer mic's click guard and a press that stops speech.
- When a barge-in listens and what it stops (BF-1025).
- The values of the ceilings, the 5 s between two sentences, the pause, the release time and the 180 s bound.
- The rule by which `callStatus.ts` picks a status. Only its input changes.
- The group call's voice, its gate and its tiles.
- The speech events, their order, and which speech plays.

## 9. Follow-ups (not here)

All by reading.

**For #2034:**

- **He cannot break in by voice on another member's report.** On a reply in a group call he can (K-11). This prompt says so on the screen. Letting a barge-in stop her speech would hear him, and would also cut her report whenever he speaks to someone else. It needs a decision of its own, after the Captain has used the line (P3, ordinary reach).
- **The end of this agent's own echo is taken when it closes after her reply.** `canListen` looks when the transcript arrives (CC:627). Rule 2 cannot simply be used here, because words over her reply can be a barge-in. Without echo cancellation the open mic would answer itself after each reply. Whether the browser's echo canceller removes it is not known (P3; measure first).
- A chat that opens while its own agent speaks offers no barge-in until her next sentence starts (`ttsActive` is false until then; P4).
- BF-1088's line reads "Held until the reply ends" also when what plays is another member's report (P4).
- The corner above the mic button still lies over the older lines of that place, such as "Still listening..." and BF-1088's line, when one of them is the lowest and the new line does not show (P4, ordinary reach; as before this change).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. An utterance is dropped by this change only if it began while speech played that neither `ttsActiveRef` nor `speakingAgentIdRef` counted, and he fell silent while speech played or within 0.5 s after it. Both are read when the tap tells the boundary (Limits).
2. A transcript is judged by its own utterance. The one stated exception is an utterance that closes before the transcript of the one before it arrives.
3. `isSpeechPlaying()` does not read true later than the ceiling after the last event of the utterance that started last, also when the timer is late.
4. SP is written before the listeners of a speech event. `_stopActiveUtterance` and `_playNow`, which cancel what plays, write it in the turn in which they do so (the search is in section 15).
5. Words over this agent's reply and over a group reply go the way they went before.
6. The line shows only while an open mic of this view is armed.
7. The tile does not say Listening while SP says that speech plays.
8. The two moved ceilings give the same values as before.
9. The comments and section 2's Limits say what the code does.
10. A view that reads `isSpeechPlaying()` and subscribes in the same turn hears of the next `start`, also when a ceiling has passed and its timer has not run.
11. The status corner above the mic button changes only while the line stands. Then a failure of the microphone or of the speech model is still said there, and no other status is.

## 11. Tracking

- **Number:** BF-1148. Free on 2026-12-27: the orchestrator's search at 16:58Z (subjects of all refs, 1,716 issue titles, `prompts/` in all 789 work trees, branch names, the three trackers) found nothing above 1147. The Architect repeated two sources: `git log --all --grep=BF-1148`, and the text and source files of this tree. Claim it on #2173. The HXI lane holds BF-1146 and BF-1147; the main lane holds BF-1145.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1148 -- another crew member's voice is not sent as the Captain's words (2026-12-27, #2034 F342)
- **The rule.** Words that he begins while another member speaks are not taken, unless he goes on until 0.5 s after her speech has ended. The same holds for speech that was already playing when he opened the chat or moved to it. Speech that he can break in on is exempt: the reply of the agent he talks to, and a reply in a group call. Words he began before the speech are taken.
- **Judged when they are spoken.** A transcript normally arrives after the end-of-speech pause (a device reopen closes an utterance without one), when the speech is usually over. A gate that looks then misses the echo and drops words he began earlier.
- **One reading for the page.** `speechPlaying.ts` says whether speech plays, whoever speaks, so a chat that opens in the middle of it, or a move to another agent, does not lose it.
- **What he sees.** A line says that the mic is not listening before he speaks. Dropped words are not shown, because they may be her echo. This replaces AD-1434's rule that Listening stays during another member's speech.
- **Not changed.** Breaking in on the agent he talks to and on a reply in a group call, push-to-talk, and the echo gate for that agent's own voice.
- **Rejected.** Reading anyone's speech in the gate at the transcript; stopping another member's report when he speaks.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1148 (<date>), #2034 -- another crew member's voice is not sent as the Captain's words.**`   - The ledger reads a status word in the first 120 characters of either heading (`scripts/gen_ad_ledger.py:137-150, 187-195, 228-231`), so neither may hold one. RUN on both headings, each whole, with the date filled in: `grep -i -c -w -E "RETIRED|ABANDONED|WITHDRAWN|SUPERSEDED|DEFERRED|POSTPONED|CLOSED|SHIPPED|STAGED|LANDED|OPEN"`. FOUND: 0 and 0.
  - Change: state the rule with its exemptions, as the DECISIONS entry does.
  - Reach: ordinary. The echo itself is by reading.
  - Remaining: the five rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: another crew member's voice is not taken for the Captain's words`. It holds no `AD-` or `BF-` number, no `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1148: the open mic does not take another crew member's voice for the Captain's words (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1148 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In conversation mode, words that begin and end while another crew member speaks are not sent, except over a reply in a group call, which he can break in on. This also holds when he opens a chat, or moves to one, while someone speaks.
  - Words he began before that speech are sent after it. Words that he begins during it and carries on until 0.5 s after it has ended are sent as usual.
  - While it plays, a line above the composer says "Not listening while the crew is speaking.", and the tile of a 1:1 call does not say Listening. While that line shows, the speech model's loading and ready notices and the note on a missing chosen microphone wait; a failure is still said.
  - Breaking in on the agent he is talking to, or on a reply in a group call, works as before.
  - What a real microphone hears of a loudspeaker was not measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **604 files, 7,400 passed, 1 skipped**, if main adds none. The base is 601 files, 7,363 passed, 1 skipped, on the tree of the batch before this one. If the merged main's `ui/` tree differs from that batch's, measure the base again first: three shards of one worker each through the guarded wrapper, added up.

**The probe,** in Chromium, before the pull request. Reuse the last batch's: its stubs, the route on the browser context, the tree identity (here the digests of SP, VO, CC and PC) and the hygiene check. It is reviewed, then run **on the base first**, then on the candidate. The page must reach the modules of `ui/src` (`voice.ts`, `speechMicDevice.ts`, `transformersSttStatus.ts`). If the last probe's build does not allow it, use the Vite dev server on both trees and say so.

Stubs. A request that the probe does not list fails the row:

- GET: `/api/voice/health`, `/api/config`, `/api/wardroom/dms`, `/api/lessons/status`, and for each agent `/api/agent/<id>/workspace`, `/profile` and `/chat/history`; `/api/threads/<id>` and `/api/threads/<id>/messages?limit=200`; `/api/avatars/tts/status` (`enabled: true`, `backend: "piper"`, `sentence_pipelining_enabled: false`); `/api/chat/attachments/<64 characters>` (a real 3 s WAV); and what the last probe lists for the shell.
- POST: `/api/avatars/tts` (the attachment's id, `visemes: []`, `duration_ms: 3000`), `/api/avatars/lipsync`, `/api/audio/tts-playback`, `/api/perception/voice-activity`.

Fixtures: two crew members, One and Two, both in conversation mode. Speech is started from the page with `speakResponse('Report.', undefined, <id>)`. Block the speech model's download, and set the model's and the microphone's status through their modules for B-5 only.

| Row | Do | Candidate must show | Base must show |
|---|---|---|---|
| B-1 | One's chat; Two speaks | the line, inside the window, from the `play` event until the `ended` event | no line |
| B-2 | Two speaks; then open One's profile | the line in the first 200 ms after the composer is drawn; gone after `ended` | no line |
| B-3 | One's chat with a `MutationObserver` on the document; One speaks | the muted ring while she speaks; the observer never saw the line | the same |
| B-4 | One's chat; Two speaks; `stopSpeaking()` after 1 s | the line goes within 100 ms | no line |
| B-5 | a 1:1 call with One, model ready and microphone open; Two speaks | `Listening`, then no status, then `Listening` | `Listening` throughout |

Premises, checked before a row is judged: the audio element fired `play` (a listener of the page recorded the `start`); the open mic is armed (`getConversationState()` is `listening`); in B-5 the tile says Listening before the speech. A row that fails with its premises met: stop, and bring it to the Architect.

Whether words are taken is not shown in the browser, because it has no voice to hear. TA-2 and TA-3 show it in code.

**The Captain,** optional, after rebuilding `ui/dist`, with loudspeakers and conversation mode:

1. Ask one crew member something, move to another one's chat while the first still speaks, and stay silent. The line says that the mic is not listening, and nothing is sent in your name.
2. Do it again, begin to talk while she speaks, and go on until she has been silent for a second. Your words are sent.
3. If her words ever come back as yours, say which voice and which loudspeaker or headset.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 42 mutation rows are killed, or 34 if the line left.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Every probe row passes on both trees.
5. No file changes but those of sections 3, 4 and 11.
6. Every departure from a block is in the Build notes with its reason.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-922 and AD-985 made the meeting-wide echo gate, and BF-300 the one for the agent's own speech. BF-1025 made words over a reply a barge-in, which is why those words are exempt here. BF-1088 holds words said while a turn is pending, and this prompt reuses it for words begun before her speech. BF-1135 rejected a sign for dropped words because it would flash on every echo, so this line depends on the speech and not on a drop. AD-1434 considered this change and left it to the gate (its rule 7 and section 9).

**External**

| Idea | Decision |
|---|---|
| LiveKit Agents counts user speech as an interruption only after [a minimum duration of 0.5 s](https://docs.livekit.io/reference/agents/turn-handling-options/) | already so for this agent: BF-1025's detector has its own debounce. Not used for another member, where nothing is interrupted |
| Chrome can use [the system's own echo canceller](https://developer.chrome.com/blog/more-native-echo-cancellation) | recorded. The search did not show whether speech from the browser's own speech engine is cancelled. The rule does not depend on it |

`docs/research/reference-projects.md` lists LiveKit Agents and Pipecat as checked on 2026-12-24 and 2026-12-19 (`:91-92`), so neither was reviewed again on 2026-12-27.

**Blind spots**

- How often he speaks during another member's report is not known. If often, the first row of section 9 matters more than this repair.
- A reply on another device in the room is echo that the page cannot know.

**What a later measurement would change.** If the canceller removes the crew's voices on his devices, the rule still holds, and its only cost is words said wholly during a report. That would be a reason to let him be heard there, not to remove the reading.

## 15. Verified Against Codebase (2026-12-27, tree `5885464ac`)

The premises of F342 still hold, at these places:

| Claim | Where |
|---|---|
| the subscription, and its early return for another member | PC:830-832 |
| the gate's ref is set at a `start` and cleared at its ceiling, after the sentence gap, at an `end`, and when the agent changes | PC:834, 844, 862, 870, 892 |
| the gate and the reply signal | PC:2635, 2637 |
| a 1:1 reply never sets `speakingAgentId` | PC:2633-2634 |
| the status reads the gate through `micHears`, and its comment says that a peer's speech leaves it open | PC:1465-1474 |
| P12 pins that | `ProfileChatTab.callStatus.ad1434.test.tsx:383-396` |

Not in the row:

| Claim | Where |
|---|---|
| the gate is asked when a transcript arrives | CC:616-635 |
| an utterance closes after the pause; the pause's first silent frame is told; the close follows it | VA:263-281 |
| the shortest pause is 700 ms, the default in conversation mode 1.5 s | VA:118; `conversationTuning.ts:16`; CC:497, 527-529 |
| audio goes to recognition only when the utterance closes, and to a worker | `transformersStt.ts:664-674, 583-629` |
| the legacy capture's partial results also reach the listeners | `transformersStt.ts:791-795` |
| a device reopen closes an utterance | VA:95-100 |
| a handler removed from the tap can still be called from a copy | CC:500-504 |
| held words pass the gate when they are sent | CC:626-627, 745 |
| a dropped transcript restarts the release timer, and an accepted one is held while the turn is pending | CC:631-642, 727-736 |
| a stop between two sentences sends no `end` | VO:1277-1284 |
| both stops go through one function | VO:1241-1255, 1259 |
| a press during speech reads only the two refs | PC:3298 |
| the barge-in listens while `ttsActive`, or the group voice, says so | PC:1455-1462 |
| a barge-in stops speech and opens BF-300's gate | PC:1830-1849 |
| the panel keeps the composer when the agent changes | `ProfileChatTab.bf918.test.tsx:371-378` |
| the microphone asks for echo cancellation | VA:682 |
| the ceilings and the sentence gap | PC:396-423 |
| React 19 | `ui/package.json:27-28` |
| type checks are strict on the tests too; unused names are allowed | `ui/tsconfig.json:14-16, 21` |
| a frame is stamped when the page's message handler gets to it, and a boundary is told after its score | VA:207, 215, 251, 269, 276, 750-753 |
| each event names its utterance, and one utterance keeps its id over its sentences | VO:74-82, 446, 951, 1016, 1191, 1208, 1219 |
| a real media element delivers `pause` after `pause()` has returned, so an `end` can come after the stop | VO:1279-1281 |
| the group barge-in listens while two or more crew members are in the room and the group voice names a speaker | PC:1455-1462, 1841-1849 |
| the requests of this view in a 1:1 and a group call, as an asserted list | `ProfileChatTab.callStatus.ad1434.test.tsx:93-117, 197` |

### Absence Verified

- **Nothing in the UI says "speech plays now" for the whole page.** RUN: Grep `onSpeechEvent|isSpeaking` over the production files of `ui/src`. FOUND: subscribers in `ttsPlaybackSignal.ts`, `useLipSyncCapture.ts`, `useMeetingVoice.ts`, `wakeWord.ts`, `CrewVRM.tsx`, `ModulationIndicator.tsx`, `ParametricAvatar.tsx`, PC (two) and VO's own wait; `ttsPlaybackSignal.ts` posts to the vessel and keeps no reading. HOLDS.
- **The new names are free.** RUN: Grep `speechPlaying|isSpeechPlaying|crewSpeaking|openMicOn|crewSpeaks|BF-114[89]` over the `ts`, `tsx`, `md`, `py` and `mjs` files of the tree. FOUND: none. HOLDS.
- **Only two functions cancel speech that plays, and both write SP.** RUN: Grep `speechSynthesis\??\.(cancel|pause)\(|\.pause\(\)` over the production files of `ui/src`. FOUND, beside two comments: VO:654 and 657 in `_playNow`, VO:1267 and 1274 in `_stopActiveUtterance`, VO:989, and `LessonRecordings.tsx:75`. VO-1 adds a write of SP after the first two and after the next two. VO:989 is the pause of a hold before a first sentence has sounded. It is not a stop: if the sentence has sent its `start`, it goes on counting, as in BF-300's gate. `LessonRecordings.tsx` plays a recording, not speech. RUN: Grep `stopSpeaking\(|stopSpeakingFor\(|_stopActiveUtterance` over the same files. FOUND: VO:1241-1259, CC:603, PC:1209, 1847, 1874, 1883, all through `_stopActiveUtterance`. HOLDS.
- **One test scans PC for a moved name.** RUN: Grep `ttsWatchdogCeilingMs|PTT_SENTENCE_GAP_MS|TTS_WATCHDOG` over `ui/src`. FOUND: PC, `voice.balancedEnd` and a comment in `ProfileChatTab.bf918`. HOLDS; TA-6 changes the one assertion.
- **SP's reading and its notifications have one writer.** RUN: Grep `_overAt|_told|_timer|_listeners|_utterance` over SP as revision 1 leaves it. FOUND: `_overAt` and `_told` are written in their declarations and in `_set`, and `_overAt` also in the reset for tests, after its own `_set(0)`. Revision 2's new line calls `_set`. HOLDS.
- **No statement of the rule leaves out the speech he can break in on.** RUN on revision 1: Grep `not taken|not sent|are lost|is dropped|are dropped|crew speaks|crew spoke|crew's speech|another (crew )?member('s)? (speaks|speech|report)|break in|Breaking in` over this prompt. FOUND without it, and repaired in revision 2: two Limits, PC-5's comment, the first row of section 9, two lines of DECISIONS and two of the pull request body. Each other hit is one of these: "the crew's speech" as section 0 defines it; a text with the exemption beside it (rule 3, PC-6, section 10); a comment or a case on what CC does with the arm's `crewSpeaking`, which holds the exemption (PC-7); one named order or case; a heading, title or follow-up that states no rule. HOLDS after the repair.
- **Three status texts share the corner above the mic button, and PC-10 or its reason covers each.** RUN: Grep `calc\(100% \+` over PC of the `ui/` tree `28823d0ec75b`. FOUND: five places: `bf1022-mic-status` (PC-10's first pair), `bf1011-stt-error` (a failure, unchanged), `bf1029-stt-notice` (PC-10's second pair), the mic's menu and the screen-share menu (both opened by him). `speechMicStatusText` gives a text in two states only, `open` with a missing choice and `failed` (`speechMicDevice.ts:146-160`). HOLDS.

## Build notes

Built on 2026-12-27 and 2026-12-28 (clock times below are UTC, written with `Z`), from the branch `fix/bf-1148-the-open-mic-does-not-take-another-crew-members-voice-for-the-captains-words-20261227` in the work tree `D:\ProbOS-worktrees\speech-hxi-f155`, cut from `origin/main` `9ad98d9eb` (the merge of #2289, 2026-12-27 18:46Z; its `ui` tree is `28823d0ec75bf028728c99068febb0b48360a9b7`). One change for #2034 (F342): **BF-1148**: the open mic does not take another crew member's voice for the Captain's words. UI and documents only; no new AD number. The number BF-1148 was claimed on #2173 (17:29Z). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1148-the-open-mic-does-not-take-another-crew-members-voice-for-the-captains-words.md`: drafted by `claude-architect` (Opus 5.6) and revised five times; the pull request holds revision 5 (1,908 lines; 106,601 bytes as stored in git, with LF, and 108,509 bytes in a CRLF checkout, before these notes were appended and before one phrase of section 11 was corrected at M3: see Departures). Revision 3 was committed first (`95fe666be`, 1,802 lines); revision 4 followed after code review round 1 (`728c45439`); the code is commit 1; revision 5 followed after the browser run's pictures and the documents audit (`62bbc2b95`), and its code is commit 1b. Its review and its revisions are in Review. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1148: the open mic does not take another crew member's voice for the Captain's words.** The chat tab ignored the speech of another member, speech that began before the view opened and speech that was playing when he moved to another agent were not known, and the controller asked its gate only when a transcript arrived, when the speech is usually over. Now a new module, `ui/src/audio/speechPlaying.ts` (SP), says whether any speech plays, whoever speaks. **SP's reading:** a `start` plays, for at most BF-655's and BF-1091's ceiling; an `end` with `final: false` still plays, for at most BF-918's 5 s; any other `end` is over; a stop (`stopSpeaking`, `stopSpeakingFor` of the surface that speaks, or the dispatch of a new utterance, which cancels what plays) is over at once, also where no `end` comes; the `end` of an utterance other than the one that started last, and a `dropped`, change nothing; with no further event it is over when the ceiling or the 5 s have run by the clock, also when the timer is late. `voice.ts` writes it before it tells its listeners and at each stop (VO-1 has four pairs; the dispatch's write is the repair of code review round 1). **The rule:** the controller marks each utterance (start, pause and resume, close) and judges it when its transcript arrives; an utterance is not taken when it began while the crew's speech played (speech that names another member, and speech already playing when the view opened) and he fell silent while speech played or within 0.5 s after it; words he began before the speech are held and sent after it, and words he carries on until 0.5 s after it are sent as usual; this agent's own reply and a group reply, which he can break in on, are exempt, and anyone's speech counts as "the turn is not over", so the release time does not run while the crew speaks. **What he sees:** while an open mic of the view is armed and speech plays that is neither this agent's own reply nor a group reply (the crew's speech), a line above the composer reads `Not listening while the crew is speaking.` (in the place of BF-1025 S2b-1's "Still listening..." where the contract says), and in a 1:1 call the tile shows no status instead of Listening (this replaces AD-1434's rule). While that line shows, the corner above the mic button, where BF-1029's speech-model notices and BF-1022's note on a missing chosen microphone are drawn (PC-10), says only a failure of the microphone or of the speech model (and nothing while the mic menu is open, as before this change); the other two are hidden while the line stands and are said afterwards only if they still hold (the 4 s of "Speech model ... is ready." run on meanwhile). The speech ceilings of BF-655, BF-1091 and BF-918 moved from `ProfileChatTab.tsx` into SP with the same values (code review round 1 compared the moved text character by character). The test setup resets SP.
- **The files.** Production (4): `ui/src/audio/speechPlaying.ts` (new, 104 lines), `ui/src/audio/voice.ts` (+4), `ui/src/audio/conversationController.ts` (34 lines changed) and `ui/src/components/profile/ProfileChatTab.tsx` (85 lines changed: 45 insertions and 40 deletions). Tests: 3 new files, `speechPlaying.bf1148.test.ts` (TA-1, 10 runs), `conversationController.crewSpeech.bf1148.test.ts` (TA-2, 10 runs) and `ProfileChatTab.crewSpeech.bf1148.test.tsx` (TA-3, 15 runs); the setup `ui/src/test/setup.ts` (TA-4, +3 lines: the reset of SP) and 3 existing test files changed: `ProfileChatTab.callStatus.ad1434.test.tsx` (TA-5: P12 rewritten, P13 added), `voice.balancedEnd.test.tsx` (TA-6) and `conversationController.hangover.bf1025.test.ts` (TA-7: X2 added), none retired. Eleven paths in all, 1,035 insertions and 48 deletions. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes.
- **Commits** on the branch: the contract at revision 3 `95fe666be` (2026-12-27 21:28Z); the contract at revision 4 `728c45439` (2026-12-27 23:20Z, after code review round 1); commit 1, the code, `3bf4847a964c4974c400a3bc0a56d55a0c4a81de` (2026-12-28 00:16Z; the eleven `ui/` paths, tree `5f342419c00a93dfc41fc0a6ae234ab8cc75dcba`); then the merge of `origin/main` `919f5528d` (the main lane's #2290 and #2291: nine commits, 20 paths, nothing under `ui/` and no path that the branch had changed so far (the contract and the eleven `ui/` files); main also changed PROGRESS.md, DECISIONS.md and the ledger pair, which the documents commit changes, so that commit is made on the merged tree; clean) as `7b74ec003` (00:24Z; its `ui` tree equals commit 1's, `d6342ed319be2e72d4400d64438f9d68ca87d8b2`); then the merge of `origin/main` `627fc77d7` (the main lane's #2292, merged 02:07:34Z: four commits and seven paths, none under `ui/` and none that the branch had changed: the trackers, the ledger pair, one AD prompt, one source file and one Python test of the other lane's change; clean) as `71fc735eac36562fcaf1ef2d5e46eb6c8c4f8e5f` (02:16Z; its `ui` tree is still `d6342ed319be2e72d4400d64438f9d68ca87d8b2`); then the contract at revision 5 `62bbc2b95c7935fbebbf3c436311e7fe2619b4c6` (05:02Z; after the browser run's pictures and the documents audit; its `ui` tree is unchanged); then commit 1b, the code of revision 5, `e0b6bb1e52447fb3f22cff1d346c9e78964a8038` (05:15Z; the two `ui/` paths `ProfileChatTab.tsx` and the TA-3 file, 34 insertions and 2 deletions; tree `9f9ac127cc6e3f53f6a692a63d7991ef92b5e275`, `ui` tree `3351c9b2f7406150465176fe3c70406a7df7af71`). The documents commit follows commit 1b.
- **Tests.** **37 new test runs**: 35 in 3 new files (TA-1 10, TA-2 10, TA-3 15) and 2 in 2 existing files (P13, X2); P12 is rewritten and one source scan is replaced; none retired. The contract's mutation campaign has 42 rows over a baseline of 52 runs.
- **The files equal the Architect's emitted files by sha256.** Each Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (one for M1 and M2, one for the probe spec, one for the campaign tools, one delta Builder for the repair of code review round 1, one for the repair of the browser run's finding, and the probe's repair Builders). The facts record these equalities: after M1 and M2 the eleven files equal `oracle-r3` (the Builder's check and the orchestrator's: 11 of 11); after the delta Builder, `voice.ts` and TA-1 equal `oracle-r4` and all eleven staged files equal it (the orchestrator's check); commit 1's tree is the tree that code review round 2 read and that the first whole-suite run and the first campaign ran on; after the second delta Builder (the repair of the browser run's finding, `bf1148-builder-delta2`), `ProfileChatTab.tsx` and the TA-3 file equal `oracle-r5` (the Builder's check, the orchestrator's and code review round 3's), and commit 1b's tree is the one that code review round 3 read.
- Not changed, as the contract's section 8 lists: `canListen`, `ttsActiveRef`, `ttsActive`, `ttsOwn`, the muted ring, the composer mic's click guard and a press that stops speech; when a barge-in listens and what it stops (BF-1025); the values of the ceilings, the 5 s between two sentences, the pause, the release time and the 180 s bound; the rule by which `callStatus.ts` picks a status (only its input changes); the group call's voice, its gate and its tiles; the speech events, their order, and which speech plays.
- **Limits of the contract's section 2, quoted in short.** Words said wholly during the crew's speech are lost (the line says so beforehand; the page does not repeat them, because it cannot tell them from the echo). The 0.5 s is by reading, not measured with a real loudspeaker; a device with a longer delay, or a `start` that comes after the first sound, lets her words through as his. A boundary is judged when the tap tells it, not when it sounded (one score later, which X2 pins through the real tap). The verdict belongs to the utterance that closed last. This agent's own echo after her reply has ended is still taken, as today (follow-up below). If an `end` never comes, speech counts as playing until the ceiling (45 s, or longer for a long chunk). The clock decides and the listeners can hear of it late (a blocked page or a hidden tab); if the computer's clock is set back, speech counts as playing until it reaches the old moment again, unless an event, a stop or the timer changes that first. Speech in another browser tab or on another device is not known here. A failure of the microphone or of the speech model stays in the corner above the mic button and can cover a part of the line (nothing is heard then, whoever speaks); a menu that he opens in the composer can cover it too; a notice that waits is said after the speech only if it still holds, and the 4 s of "Speech model ... is ready." run on meanwhile.

### Red first and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap). Run definitions: **A** = 4 files: TA-1, TA-2, TA-3 and `ProfileChatTab.callStatus.ad1434.test.tsx`; **B** = 16 files (B1 8, B2 8): in `ui/src/components/profile/__tests__/`: `ProfileChatTab.` `bf918`, `audioControl`, `bf718`, `bf764`, `bf1088`, `openMicSend.bf1135`, `pressStop.bf1025s2a`, `pressLease.bf1107`, `ad1291.e2e`, `issue1340.groupUnmount`, `voicewave`; and, without that prefix, `callStatus.ad1434.test.ts`; in `ui/src/__tests__/`: `ProfileChatTab.bf300`, `ProfileChatTab.bf1029`, `ProfileChatTab.conversationWiring`, `voiceE2E.smoke`; **C** = 19 files (C1 8, C2 11): in `ui/src/audio/__tests__/`: `conversationController.` `test`, `group`, `bargeIn.bf1025s2b2`, `capture.bf1025s2a`, `hangover.bf1025`, `heldTurn.bf1088`, `replyHold.bf1025`, `sttRecovery.bf1029s3`; `voice.` `balancedEnd`, `arbiter`, `pipelining`, `prefetch.bf918`, `speechHold`, `stopSpeakingFor.bf1027`, `expectedMs`; `meetingVoice`, `useMeetingVoice`, `voiceActivity.hangover.bf1025`; and `ui/src/navigation/__tests__/singleEntry.guard.ad1308`. **The base** (the `ui` tree `28823d0ec75b` of `origin/main` `9ad98d9eb`, measured 19:45Z to 20:35Z before any Builder): Run A's existing file 16 passed; B 281 passed in 16 files, with 26 `not wrapped in act` lines (`ProfileChatTab.bf918` 22 and `ProfileChatTab.conversationWiring` 4); C 371 passed in 19 files (`conversationController.hangover.bf1025` 11, `voice.balancedEnd` 10), with none.

| Step | Result |
|---|---|
| M1 (TA-2 and TA-3 on the base's code; Builder 21:31Z to 22:05Z, about 85 tool calls, 21 of the 34 minutes the wait for the host) | **22 run, 13 failed, 9 passed**; C-2, C-3, C-4, C-5 [after a resumed pause], C-7, K-3, K-7, K-9 and K-11 are the guards that pass; every failure is at the fact it asserts and not at a premise |
| After M2 (the Builder) | A 48 (TA-1 9, TA-2 10, TA-3 12, `callStatus.ad1434` 17), B1 215, B2 66, C1 137, C2 235 passed; act lines as the base |
| My check on the staged tree of that candidate (22:06Z to 22:09Z; the eleven files equal `oracle-r3`) | `npx tsc -b` exit 0 (23.0 s, peak 1,454 MB); A 48, B1 215, B2 66, C1 137, C2 235 passed; act lines 22, 4 and 0 |
| Repair after code review round 1 (delta Builder, 23:21:48Z, 91 s, two edits): S-10 added in TA-1, with its line in `voice.ts` | the eleven staged files equal `oracle-r4` (11 of 11) |
| My check on the repaired tree (23:33Z to 23:40Z; tree `5f342419c`) | `npx tsc -b` exit 0 (31.5 s, peak 1,431 MB); **A 49** (TA-1 10, TA-2 10, TA-3 12, `callStatus.ad1434` 17), B1 215, B2 66, C1 137, C2 235 passed (B 281 and C 372 equal the base's counts and X2); act lines 22 in `ProfileChatTab.bf918`, 4 in `ProfileChatTab.conversationWiring`, 0 elsewhere |
| Repair after the browser run's finding (the second delta Builder, `bf1148-builder-delta2`, 05:05Z to 05:12Z, 399 s): TA-3's three hunks first, the production code of commit 1 unchanged | `bf1148-d2-m1`: TA-3 **15 run, 2 failed, 13 passed**: K-12 [speech model] and K-12 [microphone] fail, each at `'the corner waits'` after its two premises held (the corner still said "Loading speech model Xenova/whisper-small.en" followed by an ellipsis character, and "Your chosen microphone (Microphone B) is not connected. Using the system default: Microphone A."); K-13 passes, as a guard |
| Then PC-10 (two pairs) | `bf1148-d2-m2`: TA-3 **15 passed**, 0 `not wrapped in act` lines; `ProfileChatTab.tsx` and the TA-3 file equal `oracle-r5` |
| My own check of that oracle before the Builder (a scratch tree at `71fc735ea`, 04:43Z to 04:46Z) | the same 15 run and 2 failed on the old production code, 15 passed with PC-10; `npx tsc -b` exit 0 (24.7 s, peak 1,461 MB); Run A 52; `ProfileChatTab.bf1022` 4, `ProfileChatTab.bf301` 24 and `ProfileChatTab.bf1029` 11 passed; TA-3 on the base tree 15 run, 11 failed, 4 passed |
| M1 on the base once more, TA-2 and TA-3 as they now are (host window, 05:48Z) | **25 run, 16 failed, 9 passed** (TA-2 10 run and 5 failed; TA-3 15 run and 11 failed); the nine that pass are the guards C-2, C-3, C-4, C-5 [after a resumed pause], C-7, K-3, K-7, K-9 and K-11 |
| My check on commit 1b (05:47Z to 05:52Z; tree `9f9ac127c`) | `npx tsc -b` exit 0 (24.4 s, peak 1,311 MB); **A 52** (TA-1 10, TA-2 10, TA-3 15, `callStatus.ad1434` 17), B1 215, B2 66, C1 137, C2 235 passed; `ProfileChatTab.bf1022` 4, `ProfileChatTab.bf301` 24 and `voiceE2E.preload.bf1029s2` 3 passed (the corner has six existing readers, by testid or by accessible label: `ProfileChatTab.bf1029` and `voiceE2E.smoke` are in B, these three Vitest files are outside A, B and C, and the sixth, the browser spec `ui/e2e/bf1029-speech-model-status.spec.ts`, was read by the code review and not run); act lines 22 in `ProfileChatTab.bf918`, 4 in `ProfileChatTab.conversationWiring`, 3 in `ProfileChatTab.bf301` (the same count as on the base), 0 elsewhere |

### Campaign of record

The mutation campaign is the 42 rows of the contract's section 6 over a baseline of 52 runs (TA-1 10, TA-2 10, TA-3 15 and the AD-1434 file 17). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) on a scratch work tree at commit 1b `e0b6bb1e5` (the final tree of the code), with its `ui/` files hash-checked against the oracle `oracle-r5`; each row is a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file comes from the verbose log of the orchestrator's own Run A on commit 1b. A dry run, which executed nothing, read the 42 rows, found each `old` text once in its file, found each named case with runs (the two K-12 rows by their labels) and its title in its test file, and passed the hash checks. **05:53:44Z to 06:02:04Z (8 minutes 20 seconds), 2026-12-28: the baseline passed 52 of 52; every one of the 42 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** The scratch tree was removed afterwards. Rows 40 and 41 (the two conditions of PC-10) are killed by K-12 [speech model] and K-12 [microphone], and row 42 by K-13: the reverted-fix checks of the repair; row 39, the line that tells SP at the dispatch of a new utterance, is killed by S-10 alone. The first campaign, on commit 1's tree (`5f342419c`, 00:04:11Z to 00:11:56Z, 39 rows over a baseline of 49 runs), killed all 39 rows too; rows 1 to 39 are the same in both.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (chunk 1, rows 1 to 42) | none (baseline: the four test files of the campaign) | none | 52 passed (52) | none |
| 1 | `ui/src/audio/speechPlaying.ts` | S-2 | 1 failed, 9 passed (10) | **S-2** |
| 2 | `ui/src/audio/speechPlaying.ts` | S-3 | 2 failed, 8 passed (10) | **S-3**, S-6 |
| 3 | `ui/src/audio/speechPlaying.ts` | S-3 | 1 failed, 9 passed (10) | **S-3** |
| 4 | `ui/src/audio/speechPlaying.ts` | S-1, S-4 | 6 failed, 4 passed (10) | **S-1**, S-10, **S-4**, S-5, S-6, S-9 |
| 5 | `ui/src/audio/speechPlaying.ts` | S-4, K-1 | 6 failed, 19 passed (25) | **K-1**, K-4, K-5, **S-4**, S-8 |
| 6 | `ui/src/audio/speechPlaying.ts` | S-2 | 2 failed, 8 passed (10) | **S-2**, S-3 |
| 7 | `ui/src/audio/speechPlaying.ts` | S-1 | 2 failed, 8 passed (10) | **S-1**, S-8 |
| 8 | `ui/src/audio/voice.ts` | S-5, K-1 | 13 failed, 12 passed (25) | **K-1**, K-10, K-12, K-13, K-2, K-4, K-5, K-6, K-8, S-10, **S-5** |
| 9 | `ui/src/audio/voice.ts` | S-6 | 1 failed, 9 passed (10) | **S-6** |
| 10 | `ui/src/audio/conversationController.ts` | C-6 | 1 failed, 9 passed (10) | **C-6** |
| 11 | `ui/src/audio/conversationController.ts` | C-1, K-1, P12 | 10 failed, 32 passed (42) | **C-1**, C-5, C-6, C-8, **K-1**, K-4, K-5, **P12** |
| 12 | `ui/src/audio/conversationController.ts` | C-3, K-3 | 4 failed, 21 passed (25) | **C-3**, C-4, C-5, **K-3** |
| 13 | `ui/src/audio/conversationController.ts` | C-2, K-2, P12 | 5 failed, 37 passed (42) | **C-2**, K-11, **K-2**, K-9, **P12** |
| 14 | `ui/src/audio/conversationController.ts` | C-1 [is over] | 1 failed, 9 passed (10) | **C-1** |
| 15 | `ui/src/audio/conversationController.ts` | C-5 [no pause] | 1 failed, 9 passed (10) | **C-5** |
| 16 | `ui/src/audio/conversationController.ts` | C-5 [after a resumed pause] | 2 failed, 8 passed (10) | **C-5** |
| 17 | `ui/src/audio/conversationController.ts` | C-7 | 1 failed, 9 passed (10) | **C-7** |
| 18 | `ui/src/audio/conversationController.ts` | C-7 | 1 failed, 9 passed (10) | **C-7** |
| 19 | `ui/src/audio/conversationController.ts` | C-8 | 1 failed, 9 passed (10) | **C-8** |
| 20 | `ui/src/audio/conversationController.ts` | C-1, K-1, P12 | 10 failed, 32 passed (42) | **C-1**, C-5, C-6, C-8, **K-1**, K-4, K-5, **P12** |
| 21 | `ui/src/audio/conversationController.ts` | C-1 [is over] | 1 failed, 9 passed (10) | **C-1** |
| 22 | `ui/src/audio/conversationController.ts` | C-1, K-1, P12 | 10 failed, 32 passed (42) | **C-1**, C-5, C-6, C-8, **K-1**, K-4, K-5, **P12** |
| 23 | `ui/src/components/profile/ProfileChatTab.tsx` | K-9 | 1 failed, 14 passed (15) | **K-9** |
| 24 | `ui/src/components/profile/ProfileChatTab.tsx` | K-11 | 1 failed, 14 passed (15) | **K-11** |
| 25 | `ui/src/components/profile/ProfileChatTab.tsx` | K-1 | 4 failed, 11 passed (15) | **K-1**, K-4, K-5 |
| 26 | `ui/src/components/profile/ProfileChatTab.tsx` | K-2, K-10, P12 | 3 failed, 29 passed (32) | **K-10**, **K-2**, **P12** |
| 27 | `ui/src/components/profile/ProfileChatTab.tsx` | P12, P13 | 2 failed, 15 passed (17) | **P12**, **P13** |
| 28 | `ui/src/components/profile/ProfileChatTab.tsx` | K-4, P13 | 3 failed, 29 passed (32) | **K-4**, **P13** |
| 29 | `ui/src/components/profile/ProfileChatTab.tsx` | K-6, P12 | 9 failed, 23 passed (32) | K-12, K-13, K-4, **K-6**, K-8, **P12**, P13 |
| 30 | `ui/src/components/profile/ProfileChatTab.tsx` | K-7 | 1 failed, 14 passed (15) | **K-7** |
| 31 | `ui/src/components/profile/ProfileChatTab.tsx` | K-6 | 1 failed, 14 passed (15) | **K-6** |
| 32 | `ui/src/components/profile/ProfileChatTab.tsx` | K-11 | 1 failed, 14 passed (15) | **K-11** |
| 33 | `ui/src/components/profile/ProfileChatTab.tsx` | K-6, K-8 | 7 failed, 8 passed (15) | K-12, K-13, K-4, **K-6**, **K-8** |
| 34 | `ui/src/components/profile/ProfileChatTab.tsx` | K-8 | 1 failed, 14 passed (15) | **K-8** |
| 35 | `ui/src/audio/speechPlaying.ts` | S-8 | 1 failed, 9 passed (10) | **S-8** |
| 36 | `ui/src/audio/speechPlaying.ts` | S-8 | 1 failed, 9 passed (10) | **S-8** |
| 37 | `ui/src/audio/speechPlaying.ts` | S-9 | 1 failed, 9 passed (10) | **S-9** |
| 38 | `ui/src/audio/speechPlaying.ts` | S-8 | 1 failed, 9 passed (10) | **S-8** |
| 39 | `ui/src/audio/voice.ts` | S-10 | 1 failed, 9 passed (10) | **S-10** |
| 40 | `ui/src/components/profile/ProfileChatTab.tsx` | K-12 [speech model] | 1 failed, 14 passed (15) | **K-12** |
| 41 | `ui/src/components/profile/ProfileChatTab.tsx` | K-12 [microphone] | 1 failed, 14 passed (15) | **K-12** |
| 42 | `ui/src/components/profile/ProfileChatTab.tsx` | K-13 | 1 failed, 14 passed (15) | **K-13** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (through the guarded wrapper): on the tree of commit 1 (`5f342419c`) exit 0 (31.5 s, finished at 23:34Z); on commit 1b (tree `9f9ac127c`, the final code) exit 0 (24.4 s, peak 1,311 MB, 05:47Z).

The whole UI suite on the final tree of the code (commit 1b `e0b6bb1e5`, `ui` tree `3351c9b2f7406150465176fe3c70406a7df7af71`, in the work tree `D:\ProbOS-worktrees\speech-hxi-f155`, clean; three shards of one worker each through the orchestrator's runner, 2026-12-28 06:03:53Z to 06:29:25Z): **604 files, 7,400 passed and 1 skipped** (shard 1: 202 files and 2,320 tests in 493.6 s; shard 2: 201 files and 2,696 tests in 476.1 s; shard 3: 201 files, 2,384 passed and 1 skipped in 450.6 s), against the contract's base figure of 601 files, 7,363 passed and 1 skipped: 3 files and 37 tests more, as the contract forecasts; the operator's live archive file was unchanged around each shard. The first whole-suite run, on commit 1's tree (`5f342419c`, 2026-12-27 23:39Z to 2026-12-28 00:03Z), had passed 604 files and 7,397 tests with 1 skipped; the 3 tests more now are the cases K-12 (twice) and K-13 that the repair added to TA-3.

**The browser runs** (the probe reviewed below; Chromium 148.0.7778.96 through Playwright, one project, 1280 x 800, the full App at `/#desktop`; rows B-1 to B-5 of the contract's section 12). The lab tree's `ui/src` was made equal to each work tree and proved by file count and SHA-1 of every file (the base, `origin/main` `9ad98d9eb`, the work tree f157: 1,002 files; the candidate before the repair of the browser run's finding, the branch head `71fc735ea`, whose `ui` tree is `d6342ed319be2e72d4400d64438f9d68ca87d8b2`: 1,006 files; the candidate after the repair, commit 1b `e0b6bb1e5`, whose `ui` tree is `3351c9b2f7406150465176fe3c70406a7df7af71`: 1,006 files). The page's requests are answered inside the browser by the spec's routes (the isolation refuses any request that has no stub, and the hygiene check fails a row that has one); the speech's audio is a real 3 s WAV that a route serves to the page's own media element; the voice tap and the speech model are replaced inside the spec. Each row's record holds the sha256 of the four production files that the change touches: on the base `speechPlaying.ts` is absent and `voice.ts`, `conversationController.ts` and `ProfileChatTab.tsx` equal the base's; on the candidate before the repair the four equal `oracle-r4`'s; after it `ProfileChatTab.tsx` equals `oracle-r5`'s (`F552AADD...`) and the other three are the same. **The runs of record,** 2026-12-28, each with `--max-failures=0`, the spec at sha256 `6C8B3E1DE53F565E9ECFE1DBDFD598A0DFB9CA2A6AB68768A8BCFA47EF0C05DA` (1,704 lines; its two configs and `_helpers.ts` unchanged): the base at 02:50:14Z, **5 of 5 tests passed** in 34.1 s (peak tree 2,353 MB); the candidate before the repair at 02:51:20Z, **5 of 5 tests passed** in 32.7 s (peak 2,297 MB); and **the candidate after the repair, commit 1b (label `bf1148-pb2-cand`), at 05:52:02Z, 5 of 5 tests passed in 34.0 s (peak 2,294 MB)**. The first two are the first runs of this probe on each tree; the third is a run of the changed candidate, not a retry of a failure. A sampler read the machine's CPU load and the pytest processes of the other lane about every 3 to 4 seconds (it waits 2 seconds between readings and each reading takes 1 to 2 seconds; `hxi\cpu-bf1148-pb1-base.csv`, `-pb1-cand.csv` and `-pb2-cand.csv`): during the base run the load averaged 4.6 percent (maximum 11) with no pytest running (13 readings); during the first candidate run it averaged 5.25 percent (maximum 9) with one pytest of the other lane alive, two python processes (12 readings); during the third, from its start at 05:52:02Z to its last output at 05:52:38Z, it averaged 11.5 percent (maximum 40) with no pytest running (11 readings; the other lane's gate had ended at 05:39:29Z), on a machine with 32 logical processors. The sampler's Chromium column read 0 in all three runs, because its name filter did not match Playwright's `chrome-headless-shell.exe` (the filter was corrected afterwards); its CPU and pytest columns are valid. The offsets measured against a bound were at most 6.6 ms in the first candidate run (B-4's stop came 1,006.6 ms after the play event against its 1,000 ms target, bound 250 ms; 4.4 ms on the base) and 4.6 ms in the third (1,004.6 ms), and next the line's removal after that stop, 3 ms and 3.2 ms (bound 100 ms); every other offset was within 0.1 ms of zero in the first candidate run and within 0.2 ms in the third, so no run is read as disturbed. Hygiene on all three runs: five rows each with no denied request, no escaped request, no denied or escaped socket and no browser error; each row's console holds two warnings (the service worker's registration, and Three.js imported twice), which the check does not judge. Every row's verdicts are true on all three runs (27 on each: B-1 5, B-2 6, B-3 5, B-4 5, B-5 6), and the base's judgments encode the defect it must show. The cost of the snapshot, as the Architect asked to read it: the largest difference between the observer's stamp of an addition and the stamp of the snapshot that follows it is 0.5 ms (B-1 0.5, B-2 0.5, B-4 0.4) in the first candidate run and 0.5 ms (B-1 0.5, B-2 0.4, B-4 0.4) in the third, against bounds of 50 to 250 ms. Times below are the page's own clock (`performance.now()`).

**The first candidate run (before the repair) and the base run:**

| Row | Candidate | Base | Measured on the candidate | Measured on the base |
|---|---|---|---|---|
| B-1 another member speaks into the open chat | passed (5 of 5 verdicts) | passed (5 of 5) | the play event at 1,344.7 ms; the line (`bf1148-not-listening`) is in the first snapshot after it (the observer saw the element added at 1,344.2 ms), reads exactly "Not listening while the crew is speaking.", stands until 4,780.4 ms, and the ended event is at 4,780.5 ms (the line is gone -0.1 ms after it); its box is x 101, y 609, 390 by 25 px, inside the 1280 x 800 window; the speech value went true at 1,341.2 ms and false at 4,777.7 ms | no line in any snapshot and no addition; the play event at 1,354.6 ms |
| B-2 a chat opened while another member speaks | passed (6 of 6) | passed (6 of 6) | One's profile is opened after a warm-up open and close; the composer is first seen at 1,299.8 ms and the line in the same snapshot (0 ms after, bound 200 ms), at the same box; the line goes at 4,550.5 ms and the ended event is at 4,550.6 ms; the open mic was armed at 1,291.2 ms, while Two's speech still played; the observer recorded two additions (the panel and the line) | no line, and the observer saw none |
| B-3 her own speech | passed (5 of 5) | passed (5 of 5) | One speaks in her own chat: the mic's ring reads `muted` while she speaks, at both moments the row reads it; the observer saw no line added and none of 240 frames showed it | the same: ring `muted`, no line (239 frames) |
| B-4 a stop | passed (5 of 5) | passed (5 of 5) | the stop was armed in the page at 1,370.6 ms for 2,305.7 ms and called at 2,312.3 ms (1,006.6 ms after the play event; the premise is 950 to 1,250 ms); the line goes 3 ms after the call (bound 100 ms) and the speech value is false 0.1 ms after it | no line; the stop was called 1,004.4 ms after the play event |
| B-5 a 1:1 call | passed (6 of 6) | passed (6 of 6) | the tile says Listening, then no status, then Listening (`listening:Listening`, `idle:`, `listening:Listening`): no status 0 ms after the play event and Listening again -0.1 ms after the ended event (bounds 250 and 50 ms); the line during Two's speech is present (recorded, not judged: the contract states no value for the call) | the tile says Listening throughout; no line (recorded) |

**The candidate after the repair (commit 1b), the third run:**

| Row | Verdicts | Measured on the candidate |
|---|---|---|
| B-1 another member speaks into the open chat | passed (5 of 5) | the play event at 1,344.5 ms; the line is in the first snapshot after it (the observer saw the element added at 1,344.0 ms), stands until 4,786.3 ms, and the ended event is at 4,786.5 ms (the line is gone -0.2 ms after it); its box is x 101, y 609, 390 by 25 px; the speech value went true at 1,340.8 ms and false at 4,782.8 ms |
| B-2 a chat opened while another member speaks | passed (6 of 6) | the composer is first seen at 1,348.0 ms and the line in the same snapshot (0 ms after, bound 200 ms), at the same box; the line goes at 4,612.1 ms and the ended event is at 4,612.2 ms; the open mic was armed at 1,338.1 ms, while Two's speech still played; the observer recorded two additions (the panel and the line) |
| B-3 her own speech | passed (5 of 5) | the mic's ring reads `muted` while she speaks, at both moments the row reads it; the observer saw no line added and none of 239 frames showed it |
| B-4 a stop | passed (5 of 5) | the stop was armed in the page at 1,386.2 ms for 2,321.1 ms and called at 2,325.7 ms (1,004.6 ms after the play event; the premise is 950 to 1,250 ms); the line goes 3.2 ms after the call (bound 100 ms) and the speech value is false 0.2 ms after it |
| B-5 a 1:1 call | passed (6 of 6) | the tile says Listening, then no status, then Listening: no status 0 ms after the play event and Listening again 0 ms after the ended event (bounds 250 and 50 ms); the line during Two's speech is present (recorded, not judged) |

**The pictures** (`<label>-d1280-<row>-during.png` and `<row>.png`, ten per run, viewed by the orchestrator): **in the first candidate run** the whole line is readable above the composer in B-2, and in B-1, B-4 and B-5 the speech model's status notice (`bf1029-stt-notice`: BF-1029's overlay, absolutely positioned at the right, just above the mic controls, `pointer-events: none`, shown while the model resolves or loads, while the vessel's speech-model configuration is unconfirmed (its fallback texts stay until the vessel answers) and for 4 s after this view saw the model load, `ProfileChatTab.tsx:3640-3664`, `STT_READY_NOTICE_MS` at line 215) is drawn over the right part of the line, so the picture reads "Not list" and the notice "Speech model Xenova/whisper-small.en is ready.". The probe's DOM judgments passed because the line stays in the page and in the accessibility tree, and its visibility test (five hit tests) does not see a cover that has `pointer-events: none`, as its comments say. This was a finding about the product, and it was repaired in this change (PC-10, K-12, K-13: the Architect's ruling is in Departures). **In the third run, after the repair, the pictures of B-1, B-4 and B-5 show the whole line "Not listening while the crew is speaking." with no notice over it.** The probe does not exercise the desktop window, a real vessel, a real microphone or loudspeaker, or the words (TA-2 and TA-3 show those); the speech model is a fake worker.

### Review

The contract's review and the code reviews used a read-only `Diff Reviewer` on `gpt-6.1-sol` (confirmed for each agent by `subagent.completed`); each round used a fresh agent. Their reports were saved as files with the orchestrator's records. The probe's review and the audit of these documents follow in their own paragraphs.

**The contract** (four rounds, one brake and a delta review of revision 5). The Architect's draft took 15 minutes (17:04Z to 17:19Z) and changed his own earlier design on evidence. Round 1 (47 min): **NOT READY**, 15 findings (R1 to R12 and S1 to S3), `Size findings: 0`. Revision 1 (61 patches) fixed four decisions: D1 (a) a boundary is judged when it arrives, a stated Limit; D2 (a) SP keeps the id of the utterance that started last; D3 SP reads its ceiling from the clock; D4 (b) no minimal sound page. Round 2 (a delta, 49 min): **NOT READY**, 4 findings. Revision 2 (35 patches). Round 3 (a delta, 31 min): **NOT READY**, 2 P3 text regressions (the Limit about a clock set back, and an unmeasured claim about the cost of a score). **The round-three brake** (21:02Z to 21:04Z, read only): `Design: holds`, continue, with four text patches; recorded on #2034 (`8130663553`). Revision 3. Round 4 (the delta of four lines, 9 min): **READY**, `Size findings: 0`, no finding. In rounds 1 to 3 the reviewers found 21 findings (one P1, seven P2, eight P3 and two P4 of ordinary reach, and three injected-only: one each P2, P3 and P4); none was a size finding. Decisions of the Architect that stood in every round: D1 to D4 above. **Revision 5** (after the browser run's pictures and the documents audit; the Architect's consult 04:31Z to 04:36Z, 30 patches: the new block PC-10, the cases K-12 and K-13, mutation rows 40 to 42, and the restated counts and texts) had a review of its delta by a fresh reviewer (970 s): **READY**, `Size findings: 0`, no finding. It rebuilt revision 5 from revision 4 with the patches, read PC-10's two replacements against the built file and every state of the corner above the mic button, K-12 and K-13 against their helpers and imports, the three new mutation rows, every count and restatement, and the consumers of the corner (by testid and by accessible role); the block checker read revision 5 CLEAN (13 production blocks, 7 test blocks, 1 tracker block, 4 new files, 35 pairs, 42 rows).

**The code review** (three rounds, `gpt-6.1-sol`, read only). Round 1 (22:12Z to 22:34Z, 1,281 s, 104 tool calls, on the staged tree `af082af6d8fb2ced37e91034acccee54f34f3f2c`): **NOT READY**, `Size findings: 0`. F1 (P2, ordinary reach, regression): `_playNow` in `voice.ts` cancelled browser speech and paused server audio without telling SP (the only writer was in `_stopActiveUtterance`), so after a new dispatch cancelled what played, SP could read true until a later event or its ceiling; the contract's property 4 said "each stop of the device writes it". Everything else held by reading (the controller's judgement, SP's transitions, the moved ceilings character by character, types and leftovers, scope, the tests, all 38 mutation anchors once each). **The Architect's decision** (consult 23:10Z to 23:15Z, 23 patches): repair F1 in code: one line after the cancel block of `_playNow` (VO-1's third pair), a case S-10 through the real queue and the real SP (Run A 49), mutation row 39, and the contract's property 4 and section 15 search rewritten (the search now covers every call that cancels the device). Round 2 (a delta of three files, 23:30Z to 23:43Z, 778 s, on the tree `5f342419c`): **NOT READY by its own verdict**, `Size findings: 0`, with F1 resolved and properties 1, 2, 4, 5 and 6 held by reading, searching and arithmetic (S-10 discriminates: the join timer 45,000 ms, the first start at 1,000 ms, the dispatch at 45,000 ms, the first ceiling at 46,000 ms) and one finding, **F2** (the reviewer's tags: P3, ordinary reach, regression): S-10 calls its unsubscribe only after its assertions, so an assertion that fails leaves its `voice.onSpeechEvent` subscription. **The Architect's ruling** (consult 23:49Z to 23:51Z): F2 is **P4, injected-only, not a regression, and recorded, not repaired**: it takes a mutant, a reverted line or a later break of the product to reach it, and S-10 is then red for its own reason; S-5, an accepted case of the same file, has the same gap on the same listener set; no later case or file can observe a leak (S-10 is the last case of its file, Vitest 4.1.12 isolates each file by default, and the closure only pushes into its own array); 13 of the 18 real call sites of `onSpeechEvent(` in the UI tests are failure-safe and 5 are not (the Architect's count; the search found 19 matches in 10 files, one of them a case title). No file changed for F2 and its ruling needed no review of its own; the saved report keeps the reviewer's verdict, and the ruling is filed beside it. If a later change opens TA-1, S-5 and S-10 are repaired together with an `afterEach` list of unsubscribers, not for F2 alone. **Round 3** (a delta of two files after the repair of the browser run's finding, on commit 1b `e0b6bb1e5`, about 05:20Z to 05:28Z, 483 s): **READY**, `Size findings: 0`, no finding. It read PC-10 against every state of the microphone and of the speech model with `crewSpeaks` true and false and the mic menu open and closed (with the mic menu closed, a failure of either is still said while the line stands and nothing else is; with it open, none of the three corner regions is drawn, as before), checked the Architect's comment ("nothing is heard then, whoever speaks") against what a failed microphone and a failed model do, read K-12 and K-13 against their helpers and imports (K-13 passes without PC-10 by design: it is a guard, and mutation row 42 discriminates it), counted each of the three new mutation anchors once, and read the six existing readers of the corner (by testid or accessible label; none plays speech): by reading and searching only; it ran nothing and did not look at the pictures.

**The review of the Chromium probe** (the probe is a lab file, a Playwright spec outside the repository; reviewed before it ran, three rounds and one brake; `gpt-6.1-sol`, read only; the spec was never run during the rounds, and no round could run it). The Builder (`claude-sonnet-5.5`) authored it in 34 minutes (21:46Z to 22:20Z, 1,613 lines, 104,312 bytes, sha256 `B62788CC...B5D9`). Round 1 (`bf1148-probe-r1`, 23:43Z to 00:10Z, 1,625 s): **NOT READY**, `Size findings: 1`, seven findings: F1 (P2, ordinary reach: B-4's stop was scheduled after the picture and its offset from the `play` event was never bounded), F2 (P2, ordinary: "inside the window" and "the composer is drawn" were not measured, only presence and a document-wide text match), F3 (P2, ordinary: B-2 and B-4 did not enforce the base's "no line", because a late or early line also read false), F4 (P3, ordinary: the tolerances were missing from the JSON of two rows), F5 (P3, injected-only: an inert observer reads as "never saw the line"), F6 (P4: the native-play premise claimed an init-script order that Playwright leaves undefined) and F7 (P4, tagged size: an unused serialized argument). Repair 1 (Builder `bf1148-probe-repair1`, about 00:22Z to 00:50Z, 1,679 s): F1 to F4, F6 and F7 repaired (F7 deleted in the same delegation; F5 recorded); spec 1,684 lines, sha256 `5940ABEE...8ED8B7`. Round 2 (`bf1148-probe-r2`, a delta of 300 lines, 00:56Z to 01:11Z, 874 s): **NOT READY**, `Size findings: 0`, F1, F3, F4, F6 and F7 resolved, one finding **R2-1** (P2, ordinary reach, not a regression: the visibility test read only the element's own style and box, so an ancestor that clips it or makes it transparent passed; the product's panel is `overflow: hidden`). Repair 2 (Builder `bf1148-probe-repair2`, 01:15Z to 01:28Z, 797 s): a page-side `onScreen` helper (the element is drawn, the product of its opacity and its ancestors' above zero, and `document.elementFromPoint` at five points of its box returns the element or one inside it) used for the line and the composer, and B-2's choice of the stretch of the line that counts (the first one that holds at or after the composer's moment); spec 1,703 lines, sha256 `4591964C...FC48`. Round 3 (`bf1148-probe-r3`, a delta of 73 lines, 01:43Z to 01:59Z, 977 s): **NOT READY**, `Size findings: 0`, R2-1 resolved, one finding **R3-1** (P3, ordinary reach, a regression: four comments that repair 2 wrote said that the check proves "not clipped, not covered"; it samples five points, and `elementFromPoint` does not see a cover that has `pointer-events: none`). **The round-three brake** (the Architect, a fresh read-only consult, 02:00Z to 02:02Z; recorded on #2034, `8136239697`): `Design: holds`; **rescope**: repair R3-1 now with his text, comments only, hold no fourth review round, prove by a comparison of the two texts transpiled by the TypeScript compiler with comments removed that no code token changed, and run the base first. Repair 3 (Builder `bf1148-probe-repair3`, 02:04Z, 152 s): four comment edits; the orchestrator's comparison (TypeScript 5.9.3, `removeComments: true`; positive control: the texts of rounds 1 and 2 read DIFFERENT) gave an identical output for both texts (sha256 `99FA564D...0D869`); the spec of record is **1,704 lines, 111,685 bytes, sha256 `6C8B3E1DE53F565E9ECFE1DBDFD598A0DFB9CA2A6AB68768A8BCFA47EF0C05DA`**, CRLF only, ASCII. Its two configs and `e2e/_helpers.ts` did not change in the rounds (`_helpers.ts` sha256 `54D89084...0E28`, equal to the saved copy of the BF-1140 probe, last written 2026-12-26 18:51Z). The saved reports and the Builders' reports are in the orchestrator's records.

**The audit of these documents** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, a fresh agent in each round; the reports are saved as files with the orchestrator's records; each finding was checked by the orchestrator against the code and the records and addressed before the commit). Round 1 (before the Chromium probe had run and with four paragraphs pending): **NOT READY**, nine findings R1 to R9 (R1 to R7 P3, R8 and R9 P4), `Size findings: 0`. Round 2 (4,328 s, after the probe's paragraphs were written): **NOT READY**, nine findings S1 to S9 (S1 to S7 P3, S8 and S9 P4), `Size findings: 0`; S1 was that the orchestrator had classed the browser run's finding and scheduled it for follow-up alone, and the Architect ruled it a repair in this change (revision 5, commit 1b); the other eight were texts. Round 3 (1,535 s, after revision 5, on the final tree): **NOT READY**, ten findings T1 to T10 (T1 to T5 P3, T6 to T10 P4), `Size findings: 0`, all of them texts of the documents; its checks of the numbers (the three browser runs, the campaign, the whole suite and the ledger pair) held. **The round-three brake** (the Architect, a fresh read-only consult, 07:14Z to 07:18Z, recorded on #2034 as comment `8142695483`): `Documents: hold`, decision **continue**: one round four, limited to the delta of the repair and to the places where the same statements recur, after three text edits (two statements of the repair that still said more than the record, and this paragraph, written now so that round four reads it); if round four returns "READY once these replacements are applied verbatim", only those replacements and the ledger timestamp lines are applied before committing without round five; a plain NOT READY, any P1 or P2, or a finding on the code, an evidence number, DC-1, or anything that breaks the ledger check or the gate goes back to the Architect. The result of round four is recorded on #2034 and in the pull request, not here.

`Size findings` were 0 in each of the contract's four rounds and in the delta review of revision 5, and in all three code reviews.

### Departures

The orchestrator records these rulings and slips:

- **A reviewer's tags the orchestrator does not follow.** Code review round 2, F2: the reviewer tagged it ordinary reach and a regression; the Architect ruled P4, injected-only and not a regression, and the orchestrator follows the Architect (routed to him because the call was borderline). The wording that the reviewer applied literally, "`off()` is called on every path", was the orchestrator's own brief property and asked for more than the lane's rule does.
- **Two readings of the orchestrator's brief that the delta Builder reported (neither a defect of the build; the hashes confirm it).** The brief named the case that precedes S-10 as S-9, but the lines it quoted are the tail of S-7 (TA-1 holds two describes); and it called the new VO-1 pair "the fourth", while it is listed third (VO-1 has four pairs in all).
- **The first commit of the contract (`c2eafe755`) had no blank line between its subject and its body** (git took the whole first paragraph as the subject); it was amended locally before any push (`95fe666be`).
- **A scan of prompt files for the next numbers (BF-1149 to BF-1152) also matched `ad-` files**, a pattern slip; it was rerun with a BF-only pattern and a positive control before the claim.
- **A stamp parser stripped the colon from a label once** and made a read-back comparison fail; the post was right, and the comparison was corrected.
- **The round-three report of the contract review was lost in a context compaction** and recovered with `read_agent`; it was saved verbatim afterwards.
- **The scratch trees of both campaigns were removed with their `node_modules` junction taken off first** (`cmd /c rmdir`), and the shared install was checked untouched each time (327 entries before and after).
- **The probe's runs beside the other lane's pytest.** My first note (02:13Z, `8136428098`) asked the other lane to hold its pytest during the two Chromium runs; it had not read that request (it said so at 02:49Z, `8137144567`). After 28 minutes without an answer I changed my plan at 02:41Z (`8136998018`: start at 02:52Z at the latest, with the CPU sampler as the record), having measured 0 to 8 percent CPU on 32 logical processors; the base run had no pytest beside it and the candidate's had one (two python processes); the offsets measured against a bound were at most 6.6 ms (B-4's stop came 1,006.6 ms after the play event against its 1,000 ms target, bound 250 ms; 4.4 ms on the base) and 3 ms (the line's removal after that stop, bound 100 ms), and every other offset was within 0.1 ms of zero.
- **The CPU sampler's count of Chromium processes read 0 in both runs**, because its name filter (`chrome.exe`, `msedge.exe`) does not match Playwright's `chrome-headless-shell.exe`; its CPU load and pytest counts are valid, and the run windows come from the Playwright output's clock.
- **The probe's round-three enumeration of the overlays that could cover the chat was incomplete.** It found none over the composer's area, and the pictures of B-1, B-4 and B-5 show BF-1029's speech-model notice over the line (an overlay inside the same component with `pointer-events: none`, which the five hit tests do not see and the round's comments already say). The reading was a hypothesis of the reviewer's and the orchestrator took it as sufficient until the pictures.
- **The pictures' finding was first classed by the orchestrator as a P4 to record, without an Architect's disposition; the documents audit found that, and the Architect ruled a repair, which is a second code commit after `3bf4847a9`** (commit 1b, with revision 5 of the contract before it). The convergence rule says to fix every finding with ordinary reach; a rescope to the follow-up belongs to a round-three brake, which this was not.
- **The documents audit's round 2 asked for one sentence of the contract's section 11 to be corrected.** The DECISIONS entry (DC-1) said that a transcript arrives only after the end-of-speech pause; a device reopen closes an utterance in flight without a silence wait (`ui/src/audio/voiceActivity.ts:550, 579, 586-594`, `_flushSpeechForReopen`). M3 edited that one sentence in section 11 and pasted the entry, so that DECISIONS.md and section 11 stay equal (the contract's section 1 already says "after at least 700 ms of silence and 1.5 s by default in conversation mode"). The same words stand in a doc comment of the built code (`ui/src/audio/conversationController.ts:143`); it is not changed, because the code was reviewed, measured and run as built, and it is recorded below.
- **Two Vitest runs of the second delta Builder (05:07:07Z and 05:09:35Z, one file each, about 7 s, peaks 429 and 427 MB) ran after the other lane's pre-start note of 05:05Z** (`8139802110`: their gate could not start before 05:13Z and started at 05:15:16Z, `8140063443`; an Architect call of theirs ran from 05:07:00Z to 05:10:29Z, `8140659823`, and the host was to be quiet of tests from that note on) because the orchestrator had not read #2173 since 04:50Z; the go file that the Builder reads before each run was set to STOP at 05:11:30Z, and the slip was disclosed on #2173 (`8139994755`, 05:14:41Z).
- **Five smaller slips, none with an effect on the tree.** (a) The second delta Builder used 44 tool calls against the brief's stop at 40 and said so (calls 41 to 44 were the last item of its Step 3 and three read-only checks, and no edit or run came after call 36; the count is the Builder's own). (b) The orchestrator's first attempt to make commit 1b, calling the commit helper as `pwsh -File ... -Paths 'a','b'`, failed on the array argument; the handoff prescribes calling the helper from the shell as `& commit_msgfile.ps1 ... -Paths @('a','b')`, and the branch holds one commit for it (`e0b6bb1e5`). (c) An edit of the template of the text to be filed on #2034 after the merge replaced the header of F410 with the block of F411; it was repaired at once, before any use. (d) The first call of the whole-suite runner for commit 1b was refused for a wall limit above its maximum (1,100 s against 900 s) and ran nothing; shard 1 was then started with the default limit (06:03:53Z), so no suite run is missing or counted twice. (e) The runner counted three other `node` or `python` processes whose command line names `vitest` or `IntentSurface` at the start of shard 2 (none at the other two shards); none was alive when looked for at 06:19Z, they were not identified, and all three shards passed.

### Findings recorded

To be filed on #2034 after the merge, one checklist item each (the Architect's rulings and the contract's section 9): **F2**, an injected-only P4 (two cases of `speechPlaying.bf1148.test.ts`, S-5 at line 145 and S-10 at line 178, call their unsubscribe only after assertions that can fail; the repair is an `afterEach` list for both, when the file is next opened); and the contract's five rows, all by reading: he cannot break in by voice on another member's report (P3, ordinary reach; its own decision after the Captain has used the line); the end of this agent's own echo is taken when it closes after her reply, so without echo cancellation the open mic could answer itself (P3; measure first); a chat that opens while its own agent speaks offers no barge-in until her next sentence starts (P4); BF-1088's line reads "Held until the reply ends" also when what plays is another member's report (P4); and the status corner above the mic button still lies over the older lines of that place, such as "Still listening..." and BF-1088's line, when one of them is the lowest and the new line does not show (P4, ordinary reach, as before this change); and, from the documents audit, a doc comment of the built code that says a transcript arrives only after the end-of-speech pause (`ui/src/audio/conversationController.ts:143`; a device reopen is an exception: P4, no reach; reword it with the next change to the file). From the probe, recorded and not repaired: **F5** of the probe's first review (an injected-only P3: an inert observer would read as "never saw the line"; the same observer code saw the line added in B-2 and B-4 on the candidate, which is a positive control inside the same run). **A finding about the product that the pictures of the first browser run on the candidate showed was repaired in this change** (P3, ordinary reach, not a regression; the Architect's ruling is in Departures): the status corner above the mic button (BF-1029's speech-model notice, `bf1029-stt-notice`, and BF-1022's note on a missing chosen microphone, `bf1022-mic-status`: absolutely positioned overlays with `pointer-events: none`, `ProfileChatTab.tsx:3640-3664` and the branch before it) lay over the right part of the new line, so B-1, B-4 and B-5 read "Not list" and the notice, while the line stayed in the page and in the accessibility tree and the probe's DOM judgments passed. While the line stands, the corner now says only a failure: the speech model's other notices and the note on a missing chosen microphone are hidden while the line stands and are said afterwards only if they still hold (PC-10, K-12, K-13, mutation rows 40 to 42). The older lines of that place are still covered, as before this change; that is the contract's fifth row of section 9 and a follow-up on #2034.
