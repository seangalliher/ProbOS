# BF-1025 slice 2b-2 -- speaking over the agent in a 1:1 call stops it, each barge-in episode logs one line, and the HXI reads `conversation_barge_in_enabled` (#1959)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Status:** ready to build on the scratch tree `73d738983`: the final 2b-1 candidate `45fd53bf0` merged with BF-1090's tip `f5fb43c23` (which holds `origin/main` `f83a0eaf1`), the tree the 2b-1 + BF-1090 batch will have. If the batch's review moves an anchor line, re-anchor mechanically; ask the Architect only if a design point moves.
**Dependencies:** the 2b-1 + BF-1090 batch merges first (2b-1 and this slice both change `conversationController.ts` and `ProfileChatTab.tsx`). No file is shared with #1964 slice 4 (`transformersStt.ts`).
**Estimated tests:** §4.
**Save as:** `prompts/bf-1025-s2b2-auto-barge-in.md`

## 0. Scope

**In scope (UI only):**
- automatic barge-in in a 1:1 call;
- one console line per detector episode;
- both arms read `cognitive.conversation_barge_in_enabled`.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`.
- `transformersStt.ts`, `useMeetingVoice.ts`, `IntentSurface.tsx`, `voice.ts`, `voiceActivity.ts`, `conversationTuning.ts`.
- The detector's default thresholds, `canListen`, `replyActive`, `HELD_TURN_QUIET_MS`, BF-1088's hold, the release time, 2b-1's pause and cue.
- 2b-3 (calibration), 2b-4 (group-call barge-in), 2c and 2b-5 (server logging).

## 1. Problem (anchors in tree `73d738983`)

1. **A call never listens for barge-in.**
   - The AD-760 detector attaches only when the controller enters `agent_speaking` (`conversationController.ts:280-281`). That state is set only on the 1:1 fetch path (`:609`); the call path goes from submit straight to `_enterSilencePending` (`:572-586`).
   - While Ezri speaks in the Captain's 1:1 video call, the call's echo gate (`ProfileChatTab.tsx:2449`) drops what he says. Only a press stops her (slice 2a).
2. **Barge-in is logged nowhere.** `bargeInDetector.ts` has no console call. The controller's three console calls (`:415`, `:486`, `:505`) are not about barge-in.
3. **`cognitive.conversation_barge_in_enabled` is not read by the HXI.** It is in the `/api/config` snapshot (`config.py:508`, `routers/config.py:234-239`), but neither arm passes `bargeInEnabled` (`ProfileChatTab.tsx:2433-2472`, `:2510-2673`).

## 2. Solution (the rule is stated here only; every other mention refers to this section)

1. **The report.** `OpenMicCapture.agentSpeaking(playing: boolean)`.
   - It acts only for a **call arm** (`submitTranscript` given) that owns the controller. It records `playing` for that arm and syncs the detector:
     - the detector is attached when `playing` is true and the arm's capture is tapped (`_vadUnsub !== null`, which exists only once the mic lease is granted);
     - otherwise it is detached.
   - `_wireSubscriptionsAndListen` syncs once more at its end, so a report made in `onCapture` (before the lease) is applied when the capture is tapped.
   - A 1:1 chat arm ignores the report: its detector still follows `agent_speaking`.
   - The recorded value is cleared at every teardown, so a new arm never inherits it.
   - Repeated `true` keeps one detector. `false` with none attached does nothing.
2. **A fire on the call path.**
   - The controller detaches the detector (which logs the episode), then calls `ArmOptions.onBargeIn`.
   - It never calls `restart()`: that would drop the Captain's utterance in progress (slice 2a).
   - A throw from `onBargeIn` is caught by the detector's Tier-2 catch, after the detach.
   - Controller state and held speech do not change.
   - The view's next `true` attaches a fresh detector, which has no cooldown.
3. **The setting.**
   - `conversationBargeInEnabled()` returns `snapshot.config.cognitive.conversation_barge_in_enabled !== false`, so it is on when the field or the snapshot is missing (the config default is true).
   - Both arms read it at each arm, the same way the release time is read, and pass it as `bargeInEnabled`.
   - When it is false, no detector attaches on either path.
   - **This changes one behaviour of the 1:1 chat path:** it used to attach whatever the setting said.
4. **The view.**
   - It reports `oneToOneCallSpeech = ttsActive && meetingParticipantIds.length < 2`:
     - from an effect on that value;
     - and when the call arm starts, through a ref read in its `onCapture`, so an arm made mid-reply listens too.
   - `ttsActive` is BF-300's gate, so the detector listens while that gate is closed, and the view's report ends wherever that gate opens. **This bullet is the rule for when the view's report ends; every other mention refers here.** The controller's teardown also detaches the detector and clears the recorded report, without opening the view's gate (§2.1; `conversationController.ts:897`, `:923`).
     - **Playback comes in chunks,** each with its own `'start'` (`voice.ts:1016` for a server voice, `:1208` for the browser's) and its own `'end'`. With AD-1071 sentence pipelining on (`tts.sentence_pipelining_enabled`, default false, `experience.py:1134`) and a reply that `splitIntoSentences` cuts into more than one piece (`voice.ts:716-718`), each piece is a chunk (`:728-735`); some failures of a server piece have the browser speak it as that same chunk (among them `:912-915`, `:1093`, `:1103`, `:1111`); others end the piece with no browser speech, among them an audio `'error'` after it started (`:1028-1030`). `splitIntoSentences` cuts at sentence ends with no limit on a piece's length, and a reply of more than 40 pieces has its 40th and later pieces joined into one last piece (`voiceChunking.ts:40-71`). Otherwise the whole reply is one chunk: pipelining off, a reply of one sentence (the single-call path, `voice.ts:752`), or a browser voice for the whole reply (`:676-684`, `:694-706`).
     - **Among the openings of the gate:** its last chunk's `'end'` (an `'end'` without `final: false`, `ProfileChatTab.tsx:794-801`); BF-655's ceiling, 45 s after a chunk's `'start'` with no `'end'` (`:367`, `:761-776`), which each `'start'` re-arms; and BF-918's gap, 5 s after a chunk's non-final `'end'` with no next `'start'` (`:375`, `:777-793`). The barge-in stop opens it too (below), and so does the view's effect cleanup when the agent changes or the view unmounts (`ProfileChatTab.tsx:804-820`).
     - So a chunk that plays longer than 45 s (a long reply played as one chunk, one long sentence, or the joined last piece) ends the report while it still plays: that episode's line reads `missed` unless it fired, and her voice passes the echo gate, as it does today (§9). A gap over 5 s ends the report between chunks; the next `'start'` makes a new report and a new episode with its own line (the note under §12's steps).
     - A report of its own that the two timers do not clear is rejected: the detector would listen while the echo gate lets her voice in, and a report stranded by a missed `'end'` would leave a detector attached with nothing playing, whose fire calls `stopSpeaking()`, which flushes the whole speech queue (`voice.ts:1241-1244`).
   - A group call reports `false` (2b-4).
   - `onBargeIn` is `stopSpeechForBargeIn`: `stopSpeaking()`, then `openSpeechGate()`. `openSpeechGate()` clears BF-300's watchdog and sets `ttsActiveRef`/`ttsActive` to false. It runs at once because a stop between two sentences sends no `'end'` (BF-918 R25).
   - `openSpeechGate` is factored out of `stopSpeechThenPress`'s `press()`, which calls it at the same point as before.
   - No press follows a barge-in: the open mic is already listening. The utterance then passes `canListen`; with `replyActive` false and no earlier speech held, it goes at once. Speech he gave while her answer was pending and that is still held takes the barge-in words with it, and both go after the quiet window: BF-1088's rule (`conversationController.ts:617-623`, `:704-711`, `:776-778`), pinned by `past_the_bound_held_text_goes_and_later_speech_joins_it` (`conversationController.heldTurn.bf1088.test.ts:238-259`) and unchanged here (§0).
5. **The episode record.**
   - `BargeInOptions.onEpisode?(episode)` is called once, at the first disarm, inside a Tier-2 catch that warns once per page (`[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.`, its second argument the observer's own thrown value, passed as it is: the text is fixed and holds no audio, no transcript and no agent id, and the record handed to the observer is numbers and one boolean (the diagnostic is kept, as 2b-1's warnings keep theirs: `voiceActivity.ts:144`, `conversationTuning.ts:38`, `conversationController.ts:479`); `_resetBargeInDetectorForTests` clears the flag), with `BargeInEpisode`:

     | Field | What it holds |
     |---|---|
     | `fired` | whether `onBargeIn` fired |
     | `frames` | frames that carried a score |
     | `framesOverFloor` | of those, frames at or above the floor |
     | `peakScore` | highest score of any frame |
     | `peakScoreOverFloor` | highest score of a frame at or above the floor (0 when none) |
     | `peakDbfs` | highest RMS dBFS, held at -120 or above (-120 when none came or every frame was quieter) |
     | `onsetsCancelled` | onsets cut by a frame under the floor or by a falling score |

   - The frame and peak accounting in `onFrame` comes before the cooldown's return, so a frame inside a cooldown reaches it like any other: `frames`, `peakScore` and `peakDbfs` take it, and `framesOverFloor` and `peakScoreOverFloor` take it when it is at or above the floor. The onset and release logic ignores it: no onset builds, and none is cancelled, inside a cooldown. A cooldown starts only at a cancelled onset, and a disarm ends it.
   - The controller logs one `console.info` line per episode: `BF-1025 barge-in path=<call|chat> outcome=<fired|missed> frames=… frames_over_floor=… peak_score=… peak_score_over_floor=… peak_dbfs=… onsets_cancelled=… onset=… floor_db=… debounce_frames=…`. Scores are printed with 2 decimals and dBFS with 1.
   - **Privacy:** numbers and the two enum words only; no audio, no transcript, no agent id (AD-733c-7).
6. **Margins.**
   - A fire needs 8 consecutive frames of 30 ms (240 ms) at or above the floor with score ≥ 0.80. A frame under the floor or a score below 0.80 during the onset cancels it and starts a 500 ms cooldown; after that, 8 fresh frames are needed.
   - A reply that starts during his utterance attaches at its `'start'`. It fires only if 8 qualifying frames reach the detector after the attach (about 240 ms of his speech): a count of frames, not a timed boundary.
   - A reply that ends before a fire logs `missed`. A disarm, a re-arm or a pre-emption logs the episode at teardown.

**Rejected:**
- Restarting the capture on a fire: it drops his utterance.
- The controller calling `stopSpeaking` on the call path: the view owns the gate and BF-300's watchdog.
- Writing the console line inside the detector: the detector does not know the path (2b-5 posts the same record). Its one console call is the warning of a failed `onEpisode` (§2.5).
- `endGroupSpeech` in the barge-in stop: a 1:1 call has no group batch (2b-4).
- Per-threshold config fields: the values depend on mic and room (2b-3, per browser).
- Resume after a false interruption: `voice.ts` would need pause and resume.

## 3. The change

### 3.1 `ui/src/audio/bargeInDetector.ts`

**BD-E1**
```
<<<<<<< SEARCH
  /** Fires once per onset transition (``below`` → ``above``). */
  onBargeIn: () => void;
}
=======
  /** Fires once per onset transition (``below`` → ``above``). */
  onBargeIn: () => void;
  /** BF-1025 S2b-2 (#1959): called once, at the first disarm, with what this detector saw. A throw is Tier-2. */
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
  /** Highest RMS dBFS of any scored frame; -120 when none came. */
  peakDbfs: number;
  /** Onsets that began and were cancelled before ``debounceFrames``: by a frame under the floor or a falling score. */
  onsetsCancelled: number;
}
>>>>>>> REPLACE
```

**BD-E2**
```
<<<<<<< SEARCH
  const state: InternalState = {
    phase: 'below',
    onsetCount: 0,
    releaseCount: 0,
    cooldownUntil: 0,
    unsub: null,
  };
=======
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
>>>>>>> REPLACE
```

**BD-E3**
```
<<<<<<< SEARCH
      if (typeof score !== 'number') return;

      const now = Date.now();
      if (now < state.cooldownUntil) {
        // Suppression window after a cancelled onset.
        return;
      }

      if (state.phase === 'below') {
        // Amplitude floor guards against high-score low-RMS frames
        // (steady noise, fan, HVAC).
        const db = _rmsDbfs(frame);
        if (db < opts.amplitudeFloorDb) {
          // Cancel any partial onset that was building.
          if (state.onsetCount > 0) {
            state.onsetCount = 0;
            state.cooldownUntil = now + opts.cooldownMs;
          }
          return;
        }
        if (score >= opts.onsetConfidence) {
          state.onsetCount += 1;
          if (state.onsetCount >= opts.debounceFrames) {
            state.phase = 'above';
            state.onsetCount = 0;
            state.releaseCount = 0;
            try { opts.onBargeIn(); } catch { /* Tier-2 */ }
          }
        } else if (state.onsetCount > 0) {
          // Probability dropped before sustained-onset completed —
          // cancel and enter cooldown.
          state.onsetCount = 0;
          state.cooldownUntil = now + opts.cooldownMs;
        }
=======
      if (typeof score !== 'number') return;

      // BF-1025 S2b-2 (#1959): the episode counts every scored frame, those inside a cooldown too.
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
            try { opts.onBargeIn(); } catch { /* Tier-2 */ }
          }
        } else if (state.onsetCount > 0) {
          // Probability dropped before sustained-onset completed —
          // cancel and enter cooldown.
          state.onsetCount = 0;
          state.cooldownUntil = now + opts.cooldownMs;
          episode.onsetsCancelled += 1; // the score fell before the onset completed
        }
>>>>>>> REPLACE
```

**BD-E4**
```
<<<<<<< SEARCH
  state.unsub = subscribePcm(handler);
  return (): void => {
    if (state.unsub) {
      try { state.unsub(); } catch { /* Tier-2 */ }
      state.unsub = null;
    }
=======
  state.unsub = subscribePcm(handler);
  return (): void => {
    if (state.unsub) {
      try { state.unsub(); } catch { /* Tier-2 */ }
      state.unsub = null;
      // BF-1025 S2b-2 (#1959): one episode per detector, at its first disarm.
      try { opts.onEpisode?.({ ...episode }); } catch { /* Tier-2 */ }
    }
>>>>>>> REPLACE
```

### 3.2 `ui/src/audio/conversationController.ts`

**CC-E0**
```
<<<<<<< SEARCH
 *   (call path: speech while the agent's turn is pending is held and sent as the next turn; BF-1088)
=======
 *   (call path: speech while the agent's turn is pending is held and sent as the next turn; BF-1088)
 *   (call path: while the view reports the reply playing, the AD-760 detector listens; a fire stops the reply; BF-1025 S2b-2)
>>>>>>> REPLACE
```

**CC-E1**
```
<<<<<<< SEARCH
import { attachBargeInDetector as _attachBargeInDetector } from './bargeInDetector';
=======
import { attachBargeInDetector as _attachBargeInDetector, type BargeInEpisode } from './bargeInDetector';
>>>>>>> REPLACE
```

**CC-E2**
```
<<<<<<< SEARCH
   *  an earlier restart failed, or when the capture could not start again; after a failed restart the arm captures
   *  nothing until it ends. */
  restart(): boolean;
}
=======
   *  an earlier restart failed, or when the capture could not start again; after a failed restart the arm captures
   *  nothing until it ends. */
  restart(): boolean;
  /** BF-1025 S2b-2 (#1959): the view reports whether the agent's reply is playing. For a call arm (``submitTranscript``
   *  given) that owns the controller, ``true`` attaches the AD-760 detector once the capture is tapped, unless
   *  ``bargeInEnabled`` is false, and ``false`` detaches it. A fire detaches it and calls ``ArmOptions.onBargeIn``; the
   *  next ``true`` attaches it again. Ignored by an arm that does not own the controller and by a 1:1 chat arm, whose
   *  detector follows ``agent_speaking``. */
  agentSpeaking(playing: boolean): void;
}
>>>>>>> REPLACE
```

**CC-E3**
```
<<<<<<< SEARCH
  onPause?: (pausing: boolean) => void;
  /** Defaults; tests override. */
  silenceTimeoutMs?: number;
  bargeInEnabled?: boolean;
=======
  onPause?: (pausing: boolean) => void;
  /** BF-1025 S2b-2 (#1959): a call arm's detector fired (``OpenMicCapture.agentSpeaking``): the Captain spoke over the
   *  reply. The view stops the speech. The capture is not restarted, so his utterance in progress is kept. A throw is
   *  caught by the detector (Tier-2), after the detector has detached. */
  onBargeIn?: () => void;
  /** Defaults; tests override. */
  silenceTimeoutMs?: number;
  /** ``cognitive.conversation_barge_in_enabled`` (the view reads it at each arm); ``false`` attaches no detector. */
  bargeInEnabled?: boolean;
>>>>>>> REPLACE
```

**CC-E4**
```
<<<<<<< SEARCH
let _opts: ArmOptions | null = null;
let _bargeInDisarm: (() => void) | null = null;
=======
let _opts: ArmOptions | null = null;
let _bargeInDisarm: (() => void) | null = null;
let _agentPlaying = false; // BF-1025 S2b-2: the call arm's view reports the agent's reply playing (agentSpeaking)
>>>>>>> REPLACE
```

**CC-E5a**
```
<<<<<<< SEARCH
function _attachBargeInForAgentSpeaking(owner: ControllerOwner): boolean {
  if (!_owns(owner)) return false;
=======
/** AD-760: attach the detector for this owner unless one listens or ``bargeInEnabled`` is false. ``path`` names the arm
 *  in the episode line: ``chat`` (``agent_speaking``) or ``call`` (BF-1025 S2b-2, ``OpenMicCapture.agentSpeaking``). */
function _attachBargeIn(owner: ControllerOwner, path: 'call' | 'chat', onBargeIn: () => void): boolean {
  if (!_owns(owner)) return false;
>>>>>>> REPLACE
```

**CC-E5b**
```
<<<<<<< SEARCH
    cooldownMs,
    onBargeIn: () => {
      // SRP: detector fires the user-spoke event; the controller's
      // existing _onVadSpeechStart branch handles state transition +
      // _stopSpeaking + silence-timer cancel.
      _onVadSpeechStart(owner);
    },
  });
=======
    cooldownMs,
    onBargeIn,
    onEpisode: (episode) => _logBargeInEpisode(path, episode, { onset, floorDb: amplitudeFloorDb, debounceFrames }),
  });
>>>>>>> REPLACE
```

**CC-E5c**
```
<<<<<<< SEARCH
function _detachBargeIn(): void {
  if (_bargeInDisarm !== null) {
    try { _bargeInDisarm(); } catch { /* Tier-2 */ }
    _bargeInDisarm = null;
  }
}
=======
function _detachBargeIn(): void {
  if (_bargeInDisarm !== null) {
    try { _bargeInDisarm(); } catch { /* Tier-2 */ }
    _bargeInDisarm = null;
  }
}

/** BF-1025 S2b-2 (#1959): one console line per detector episode, so the Captain can tune barge-in by ear. Numbers
 *  only: no audio and no words (AD-733c-7). */
function _logBargeInEpisode(
  path: 'call' | 'chat',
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
function _agentSpeaking(owner: ControllerOwner, playing: boolean): void {
  if (!_owns(owner)) return;
  if (owner.opts.submitTranscript === undefined) return; // BF-1025 S2b-2: a 1:1 chat arm's detector follows agent_speaking
  _agentPlaying = playing;
  _syncCallBargeIn(owner);
}

/** BF-1025 S2b-2 (#1959): a call arm's detector listens while its reply is reported playing and its capture is tapped
 *  (the voice-activity subscription exists only once the mic lease is granted). */
function _syncCallBargeIn(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (_agentPlaying && _vadUnsub !== null) {
    _attachBargeIn(owner, 'call', () => _onCallBargeIn(owner));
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
>>>>>>> REPLACE
```

**CC-E6**
```
<<<<<<< SEARCH
  if (next === 'agent_speaking') {
    if (!_attachBargeInForAgentSpeaking(owner)) return false;
  } else if (prev === 'agent_speaking') {
=======
  if (next === 'agent_speaking') {
    // SRP: the detector fires the user-spoke event; _onVadSpeechStart handles the transition, _stopSpeaking and the
    // silence-timer cancel.
    if (!_attachBargeIn(owner, 'chat', () => _onVadSpeechStart(owner))) return false;
  } else if (prev === 'agent_speaking') {
>>>>>>> REPLACE
```

**CC-E7**
```
<<<<<<< SEARCH
    opts.onCapture?.({
      live: () => _owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost,
      restart: () => _restartCapture(owner),
    });
=======
    opts.onCapture?.({
      live: () => _owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost,
      restart: () => _restartCapture(owner),
      agentSpeaking: (playing) => _agentSpeaking(owner, playing),
    });
>>>>>>> REPLACE
```

**CC-E8**
```
<<<<<<< SEARCH
  _vadUnsub = _subscribePcm(vadHandler);
  if (!_owns(owner)) return;
  _setState(owner, 'listening');
}
=======
  _vadUnsub = _subscribePcm(vadHandler);
  if (!_owns(owner)) return;
  _setState(owner, 'listening');
  _syncCallBargeIn(owner); // BF-1025 S2b-2: a reply reported before the capture was tapped
}
>>>>>>> REPLACE
```

**CC-E9**
```
<<<<<<< SEARCH
  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it
  _state = 'inactive';
=======
  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it
  _agentPlaying = false; // BF-1025 S2b-2: a reported reply belongs to the arm that was told
  _state = 'inactive';
>>>>>>> REPLACE
```

### 3.3 `ui/src/components/profile/ProfileChatTab.tsx`

**E1**
```
<<<<<<< SEARCH
  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
}
=======
  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
}

/** BF-1025 S2b-2 (#1959): the Captain's `cognitive.conversation_barge_in_enabled`; on unless the snapshot says false
 *  (the config default is true). Read when the controller is armed, so a change applies at the next arm. */
function conversationBargeInEnabled(): boolean {
  return useSettingsStore.getState().snapshot?.config?.cognitive?.conversation_barge_in_enabled !== false;
}
>>>>>>> REPLACE
```

**E2**
```
<<<<<<< SEARCH
  useEffect(() => () => endGroupSpeech(activeThreadId), [activeThreadId, meetingActive, callAudioEnabled, endGroupSpeech]);
  // BF-1025 S2a: a press while speech plays stops it, then presses again once it has ended.
=======
  useEffect(() => () => endGroupSpeech(activeThreadId), [activeThreadId, meetingActive, callAudioEnabled, endGroupSpeech]);
  // BF-1025 S2b-2 (#1959): nothing of this agent plays now, so BF-300's gate opens and the call's echo gate with it
  // (``canListen`` reads ``ttsActiveRef``), also where no 'end' came. Shared by a press after a stop and a barge-in.
  const openSpeechGate = useCallback((): void => {
    if (ttsWatchdogRef.current !== null) {
      clearTimeout(ttsWatchdogRef.current);
      ttsWatchdogRef.current = null;
    }
    ttsActiveRef.current = false;
    setTtsActive(false);
  }, []);
  // BF-1025 S2b-2 (#1959): the open mic's detector heard the Captain over this agent's reply in a 1:1 call. The open
  // mic is already listening and his utterance is in progress, so no press follows and nothing waits for an 'end'.
  const stopSpeechForBargeIn = useCallback((): void => {
    stopSpeaking(); // BF-1025 S2b-2: the reply stops at once; no press follows
    openSpeechGate(); // BF-1025 S2b-2: a stop between two sentences sends no 'end' (R25)
  }, [openSpeechGate]);
  // BF-1025 S2a: a press while speech plays stops it, then presses again once it has ended.
>>>>>>> REPLACE
```

**E3**
```
<<<<<<< SEARCH
    const press = (): void => {
      cancel();
      if (ttsWatchdogRef.current !== null) {
        clearTimeout(ttsWatchdogRef.current);
        ttsWatchdogRef.current = null;
      }
      ttsActiveRef.current = false; // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came
      setTtsActive(false);
      pressAfterStopRef.current = true;
=======
    const press = (): void => {
      cancel();
      openSpeechGate(); // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came
      pressAfterStopRef.current = true;
>>>>>>> REPLACE
```

**E4**
```
<<<<<<< SEARCH
    endGroupSpeech(activeThreadId);
    stopSpeaking();
  }, [activeThreadId, endGroupSpeech]);
=======
    endGroupSpeech(activeThreadId);
    stopSpeaking();
  }, [activeThreadId, endGroupSpeech, openSpeechGate]);
>>>>>>> REPLACE
```

**E5**
```
<<<<<<< SEARCH
  useEffect(() => {
    sendingRef.current = sending;
  }, [sending]);
=======
  useEffect(() => {
    sendingRef.current = sending;
  }, [sending]);
  // BF-1025 S2b-2 (#1959): the open mic hears whether this agent's reply plays in a call with one crew member (a group
  // call's speech is 2b-4's; a 1:1 chat arm ignores it). The call arm reads the ref when it starts, so an arm made
  // mid-reply listens too.
  const oneToOneCallSpeech = ttsActive && meetingParticipantIds.length < 2;
  const agentSpeakingRef = useRef(false);
  useEffect(() => {
    agentSpeakingRef.current = oneToOneCallSpeech;
    openMicRef.current?.agentSpeaking(oneToOneCallSpeech);
  }, [oneToOneCallSpeech]);
>>>>>>> REPLACE
```

**E6**
```
<<<<<<< SEARCH
    const armAgentId = agentId;
    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time
=======
    const armAgentId = agentId;
    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time
    const bargeInEnabled = conversationBargeInEnabled(); // BF-1025 S2b-2: read at each arm, like the release time
>>>>>>> REPLACE
```

**E7**
```
<<<<<<< SEARCH
      const disposeConversation = armConversationMode({
        agentId: armAgentId,
        onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
=======
      const disposeConversation = armConversationMode({
        agentId: armAgentId,
        onCapture: (capture) => {
          openMicRef.current = capture; // BF-1025 S2a
          capture.agentSpeaking(agentSpeakingRef.current); // BF-1025 S2b-2: an arm made while the reply plays listens too
        },
>>>>>>> REPLACE
```

**E8**
```
<<<<<<< SEARCH
        speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (call)
        onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (call)
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
=======
        speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (call)
        onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (call)
        bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (call)
        onBargeIn: stopSpeechForBargeIn, // BF-1025 S2b-2: the Captain spoke over the reply (call)
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
>>>>>>> REPLACE
```

**E9**
```
<<<<<<< SEARCH
      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (chat)
      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (chat)
      historyProvider: () => {
=======
      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (chat)
      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (chat)
      bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (chat)
      historyProvider: () => {
>>>>>>> REPLACE
```

**E10**
```
<<<<<<< SEARCH
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture, notePause]);
=======
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture, notePause, stopSpeechForBargeIn]);
>>>>>>> REPLACE
```

## 3a. Round-1 repair blocks (review round 1 of `fc278ab36`)

Apply in order to the candidate's files (after §3 and §4). The final files are §3 and §4, then these blocks. `conversationController.ts` and `ProfileChatTab.tsx` do not change. BD-R1 documents F6, BD-R2 is F7 (`:51`), BD-R3 and BD-R4 are F6 (`:183`), T1-R2 and T1-R4 are F6 and F7, T1-R3 is F5 and T2-R1 is F4. The cases' red-first reading is in §4.

### `ui/src/audio/bargeInDetector.ts`

**BD-R1**
```
<<<<<<< SEARCH
  onBargeIn: () => void;
  /** BF-1025 S2b-2 (#1959): called once, at the first disarm, with what this detector saw. A throw is Tier-2. */
  onEpisode?: (episode: BargeInEpisode) => void;
=======
  onBargeIn: () => void;
  /** BF-1025 S2b-2 (#1959): called once, at the first disarm, with what this detector saw. A throw is Tier-2: warned once per page. */
  onEpisode?: (episode: BargeInEpisode) => void;
>>>>>>> REPLACE
```

**BD-R2**
```
<<<<<<< SEARCH
  peakScoreOverFloor: number;
  /** Highest RMS dBFS of any scored frame; -120 when none came. */
  peakDbfs: number;
=======
  peakScoreOverFloor: number;
  /** Highest RMS dBFS of any scored frame, held at -120 or above (``SILENCE_DBFS``, the module's silence): a frame
   *  quieter than that, and an episode with no scored frame, read -120. */
  peakDbfs: number;
>>>>>>> REPLACE
```

**BD-R3**
```
<<<<<<< SEARCH
  const rms = Math.sqrt(sumSq / frame.length);
  if (rms <= 0) return SILENCE_DBFS;
  return 20 * Math.log10(rms);
}
=======
  const rms = Math.sqrt(sumSq / frame.length);
  if (rms <= 0) return SILENCE_DBFS;
  return 20 * Math.log10(rms);
}

/** BF-1025 S2b-2 (#1959): set once an ``onEpisode`` observer has thrown, so the failure is reported once per page. */
let _episodeObserverFailureReported = false;

/** BF-1025 S2b-2 (#1959): log-and-degrade, once per page. The detector is already detached and only that episode's
 *  report is lost; an observer that throws may throw again at every later disarm. The warning carries the error only:
 *  no audio and no words (AD-733c-7). */
function _reportEpisodeObserverFailure(err: unknown): void {
  if (_episodeObserverFailureReported) return;
  _episodeObserverFailureReported = true;
  console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err);
}

/** BF-1025 S2b-2 (#1959): clears the once-per-page report, for test order. */
export function _resetBargeInDetectorForTests(): void {
  _episodeObserverFailureReported = false;
}
>>>>>>> REPLACE
```

**BD-R4**
```
<<<<<<< SEARCH
      state.unsub = null;
      // BF-1025 S2b-2 (#1959): one episode per detector, at its first disarm.
      try { opts.onEpisode?.({ ...episode }); } catch { /* Tier-2 */ }
=======
      state.unsub = null;
      // BF-1025 S2b-2 (#1959): one episode per detector, at its first disarm.
      try { opts.onEpisode?.({ ...episode }); } catch (err) { _reportEpisodeObserverFailure(err); }
>>>>>>> REPLACE
```

### `ui/src/__tests__/BargeInDetector.test.ts`

**T1-R1**
```
<<<<<<< SEARCH
import { attachBargeInDetector, _rmsDbfs } from '../audio/bargeInDetector';

/** Build a frame at a known RMS level (linear amplitude). */
=======
import { attachBargeInDetector, _resetBargeInDetectorForTests, _rmsDbfs } from '../audio/bargeInDetector';

/** Build a frame at a known RMS level (linear amplitude). */
>>>>>>> REPLACE
```

**T1-R2**
```
<<<<<<< SEARCH
    amplitudeFloorDb: -45, cooldownMs: 500,
  };

  // D1: eight frames at about -20 dBFS and score 0.95 fire the detector; then it is disarmed twice.
=======
    amplitudeFloorDb: -45, cooldownMs: 500,
  };

  afterEach(() => {
    vi.restoreAllMocks();
  });

  // D1: eight frames at about -20 dBFS and score 0.95 fire the detector; then it is disarmed twice.
>>>>>>> REPLACE
```

**T1-R3**
```
<<<<<<< SEARCH
  // D2: frames under the floor, an onset cut by a falling score, a cooldown, then an onset cut by a frame under the floor.
  it('D2 an episode with no fire counts frames over the floor, both kinds of cancelled onset, and both peaks', () => {
    vi.useFakeTimers();
    const onBargeIn = vi.fn();
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    const h = captured.handler!;
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.001), 16000, 0.99);
    for (let i = 0; i < 3; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.1), 16000, 0.1);
    vi.advanceTimersByTime(600);
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.001), 16000, 0.99);
    disarm();
    expect(onBargeIn).not.toHaveBeenCalled();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: false,
      frames: 9,
      framesOverFloor: 6,
      peakScore: 0.99,
      peakScoreOverFloor: 0.9,
      peakDbfs: expect.closeTo(-20, 1),
      onsetsCancelled: 2,
    }]]);
  });
=======
  // D2: frames under the floor, an onset cut by a falling score, two louder frames inside its cooldown, then an onset
  // cut by a frame under the floor.
  it('D2 an episode with no fire counts frames over the floor, both kinds of cancelled onset, both peaks, and the frames inside a cooldown', () => {
    vi.useFakeTimers();
    const onBargeIn = vi.fn();
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    const h = captured.handler!;
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.001), 16000, 0.99);
    for (let i = 0; i < 3; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.1), 16000, 0.1);
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(1), 16000, 0.995);
    vi.advanceTimersByTime(600);
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.001), 16000, 0.99);
    disarm();
    expect(onBargeIn).not.toHaveBeenCalled();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: false,
      frames: 11,
      framesOverFloor: 8,
      peakScore: 0.995,
      peakScoreOverFloor: 0.995,
      peakDbfs: expect.closeTo(0, 1),
      onsetsCancelled: 2,
    }]]);
  });
>>>>>>> REPLACE
```

**T1-R4**
```
<<<<<<< SEARCH
  // D3: an onEpisode observer that throws.
  it('D3 an onEpisode that throws does not stop the disarm', () => {
    const onEpisode = vi.fn((): void => { throw new Error('observer'); });
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    expect(() => disarm()).not.toThrow();
    expect(onEpisode).toHaveBeenCalledTimes(1);
    expect(captured.unsub).toHaveBeenCalledTimes(1);
  });
});
=======
  // D3: three detectors whose onEpisode observer throws; the once-per-page report is cleared before the third.
  it('D3 an onEpisode that throws does not stop the disarm, and the failure is warned once per page', () => {
    const WARN = '[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.';
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const onEpisode = vi.fn((): void => { throw new Error('observer'); });
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    expect(() => disarm()).not.toThrow();
    expect(onEpisode.mock.results.map((result) => result.type)).toEqual(['throw']);
    expect(captured.unsub).toHaveBeenCalledTimes(1);
    expect(warn.mock.calls).toEqual([[WARN, expect.any(Error)]]);

    attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode })();
    expect(onEpisode).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledTimes(1);

    _resetBargeInDetectorForTests();
    attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode })();
    expect(onEpisode).toHaveBeenCalledTimes(3);
    expect(warn).toHaveBeenCalledTimes(2);
  });

  // D4: one scored frame quieter than -120 dBFS (amplitude 1e-7, about -140 dBFS), then the disarm.
  it('D4 a frame quieter than -120 dBFS reads -120 in the record', () => {
    const quietest = loudFrame(1e-7);
    expect(_rmsDbfs(quietest)).toBeLessThan(-120);
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.handler!.onFrame(quietest, 16000, 0.5);
    disarm();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: false,
      frames: 1,
      framesOverFloor: 0,
      peakScore: 0.5,
      peakScoreOverFloor: 0,
      peakDbfs: -120,
      onsetsCancelled: 0,
    }]]);
  });
});
>>>>>>> REPLACE
```

### `ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts`

**T2-R1**
```
<<<<<<< SEARCH
  it('S8 an onBargeIn that throws leaves the arm listening and the detector detached, and the next report listens again', () => {
    const call = armCall({ onBargeIn: () => { throw new Error('observer'); } });
    call.capture().agentSpeaking(true);
    frames(8, LOUD, 0.95);
    expect({ state: getConversationState(), taps: _taps.size, lines: bargeInLines() })
      .toEqual({ state: 'listening', taps: 1, lines: [FIRED_LINE] });

    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect(bargeInLines()).toEqual([FIRED_LINE, FIRED_LINE]);
  });
=======
  it('S8 an onBargeIn that throws leaves the arm listening and the detector detached, and the next report listens again', () => {
    const onBargeIn = vi.fn((): void => { throw new Error('observer'); });
    const call = armCall({ onBargeIn });
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({
      observer: onBargeIn.mock.results.map((result) => result.type),
      state: getConversationState(),
      taps: _taps.size,
      lines: bargeInLines(),
    }).toEqual({ observer: ['throw'], state: 'listening', taps: 1, lines: [FIRED_LINE] });

    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({ observer: onBargeIn.mock.results.map((result) => result.type), lines: bargeInLines() })
      .toEqual({ observer: ['throw', 'throw'], lines: [FIRED_LINE, FIRED_LINE] });
  });
>>>>>>> REPLACE
```

## 3b. Round-2 repair blocks (review round 2, the delta `fc278ab36..03d8deea8`; these supersede the comment text of §3.1 and §3a named below, and §3a stays as the record of round 1)

Apply in order to candidate 2's `ui/src/audio/bargeInDetector.ts` (`03d8deea8`: §3, §4 and §3a applied). The final file is §3, §4, §3a, then these blocks. The blocks change comments only: every changed line starts, after its white space, with `*` or `//`. No other file changes and no case changes. BD-S1 is N4 (it supersedes BD-R3's helper comment), BD-S2 is N6 (the AD-760 docblock), and BD-S3 is N5 (it supersedes §3.1's accounting comment and matches §2.5).

### `ui/src/audio/bargeInDetector.ts`

**BD-S1**
```
<<<<<<< SEARCH
/** BF-1025 S2b-2 (#1959): log-and-degrade, once per page. The detector is already detached and only that episode's
 *  report is lost; an observer that throws may throw again at every later disarm. The warning carries the error only:
 *  no audio and no words (AD-733c-7). */
function _reportEpisodeObserverFailure(err: unknown): void {
=======
/** BF-1025 S2b-2 (#1959): log-and-degrade, once per page. The detector is already detached and only that episode's
 *  report is lost; an observer that throws may throw again at every later disarm. The warning's text is fixed and
 *  holds no audio, no transcript and no agent id; its second argument is the observer's own thrown value, passed as it
 *  is (the record the detector hands the observer is numbers and one boolean). */
function _reportEpisodeObserverFailure(err: unknown): void {
>>>>>>> REPLACE
```

**BD-S2** (the SEARCH holds the file's em dash; copy it from the file. The REPLACE is ASCII.)
```
<<<<<<< SEARCH
 * clears its cooldown.
 *
 * Detector instance state is fully local — two simultaneously-armed
 * detectors share no module-global suppression state.
 */
export function attachBargeInDetector(opts: BargeInOptions): () => void {
=======
 * clears its cooldown.
 *
 * Each detector's phase, onset, release, cooldown and episode state is
 * local to it: two simultaneously-armed detectors share none of it. They
 * do share the module's once-per-page warning flag
 * (``_episodeObserverFailureReported``): once one detector's
 * ``onEpisode`` has thrown, a later detector's failure is not warned
 * (``_resetBargeInDetectorForTests`` clears the flag, for test order).
 */
export function attachBargeInDetector(opts: BargeInOptions): () => void {
>>>>>>> REPLACE
```

**BD-S3**
```
<<<<<<< SEARCH
      if (typeof score !== 'number') return;

      // BF-1025 S2b-2 (#1959): the episode counts every scored frame, those inside a cooldown too.
      const db = _rmsDbfs(frame);
=======
      if (typeof score !== 'number') return;

      // BF-1025 S2b-2 (#1959): the record's frame and peak accounting comes before the cooldown's return below, so a
      // frame inside a cooldown reaches it like any other frame; the onset and release logic ignores it.
      const db = _rmsDbfs(frame);
>>>>>>> REPLACE
```

## 4. Tests (counts stated here and in §6 only)

"The base" means tree `73d738983` with the three test files of this section applied and no production block.

**File T1 (amended):** `ui/src/__tests__/BargeInDetector.test.ts`, 4 new cases: D1 to D3 here, D4 in §3a, which also changes D2 and D3.
```
<<<<<<< SEARCH
  it('returns lower value for quieter frame', () => {
    const f = new Float32Array(480);
    for (let i = 0; i < f.length; i++) f[i] = 0.01;
    const db = _rmsDbfs(f);
    expect(db).toBeLessThan(-30);
    expect(db).toBeGreaterThan(-50);
  });
});
=======
  it('returns lower value for quieter frame', () => {
    const f = new Float32Array(480);
    for (let i = 0; i < f.length; i++) f[i] = 0.01;
    const db = _rmsDbfs(f);
    expect(db).toBeLessThan(-30);
    expect(db).toBeGreaterThan(-50);
  });
});

describe('BF-1025 S2b-2 bargeInDetector -- the episode record', () => {
  const OPTS = {
    onsetConfidence: 0.80, offsetConfidence: 0.40,
    debounceFrames: 8, releaseFrames: 3,
    amplitudeFloorDb: -45, cooldownMs: 500,
  };

  // D1: eight frames at about -20 dBFS and score 0.95 fire the detector; then it is disarmed twice.
  it('D1 the first disarm reports one episode with what the detector saw, and a second disarm reports nothing', () => {
    const onBargeIn = vi.fn();
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    const h = captured.handler!;
    for (let i = 0; i < 8; i++) h.onFrame(loudFrame(0.1), 16000, 0.95);
    expect(onBargeIn).toHaveBeenCalledTimes(1);
    expect(onEpisode).not.toHaveBeenCalled();

    disarm();
    disarm();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: true,
      frames: 8,
      framesOverFloor: 8,
      peakScore: 0.95,
      peakScoreOverFloor: 0.95,
      peakDbfs: expect.closeTo(-20, 1),
      onsetsCancelled: 0,
    }]]);
  });

  // D2: frames under the floor, an onset cut by a falling score, a cooldown, then an onset cut by a frame under the floor.
  it('D2 an episode with no fire counts frames over the floor, both kinds of cancelled onset, and both peaks', () => {
    vi.useFakeTimers();
    const onBargeIn = vi.fn();
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    const h = captured.handler!;
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.001), 16000, 0.99);
    for (let i = 0; i < 3; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.1), 16000, 0.1);
    vi.advanceTimersByTime(600);
    for (let i = 0; i < 2; i++) h.onFrame(loudFrame(0.1), 16000, 0.9);
    h.onFrame(loudFrame(0.001), 16000, 0.99);
    disarm();
    expect(onBargeIn).not.toHaveBeenCalled();
    expect(onEpisode.mock.calls).toEqual([[{
      fired: false,
      frames: 9,
      framesOverFloor: 6,
      peakScore: 0.99,
      peakScoreOverFloor: 0.9,
      peakDbfs: expect.closeTo(-20, 1),
      onsetsCancelled: 2,
    }]]);
  });

  // D3: an onEpisode observer that throws.
  it('D3 an onEpisode that throws does not stop the disarm', () => {
    const onEpisode = vi.fn((): void => { throw new Error('observer'); });
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    expect(() => disarm()).not.toThrow();
    expect(onEpisode).toHaveBeenCalledTimes(1);
    expect(captured.unsub).toHaveBeenCalledTimes(1);
  });
});
>>>>>>> REPLACE
```

**File T2 (new):** `ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts`, 9 cases (§3a changes S8).
```ts
/**
 * BF-1025 slice 2b-2 (#1959): ``OpenMicCapture.agentSpeaking``. A call arm (``submitTranscript`` given) attaches the
 * AD-760 detector while the view reports the agent's reply playing, once its capture is tapped; a fire detaches it and
 * calls ``ArmOptions.onBargeIn`` without restarting the capture. Each detach logs one ``BF-1025 barge-in`` line of
 * numbers.
 *
 * Mocks the speech-to-text module, the voice-activity tap (it keeps its subscribers, so a case sends frames to each)
 * and ``voice.ts`` at the import boundary, as conversationController.capture.bf1025s2a.test.ts does. The detector, the
 * arbiter and the speech-model status module are real.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const _stt: { armed: boolean; arms: number; disarms: number; listener: ((text: string) => void) | null } = {
  armed: false,
  arms: 0,
  disarms: 0,
  listener: null,
};

vi.mock('../transformersStt', () => {
  const disarm = (): void => {
    _stt.disarms += 1;
    _stt.armed = false;
  };
  return {
    armTransformersStt: () => {
      if (_stt.armed) return disarm;
      _stt.arms += 1;
      _stt.armed = true;
      return disarm;
    },
    disarmTransformersStt: disarm,
    onTransformersTranscript: (listener: (text: string) => void) => {
      _stt.listener = listener;
      return () => { _stt.listener = null; };
    },
  };
});

type TapHandler = {
  onFrame?: (frame: Float32Array, sampleRate: number, score?: number) => void;
  onSpeechStart?: () => void;
};

const _taps = new Set<TapHandler>();

vi.mock('../voiceActivity', () => ({
  subscribePcm: (handler: TapHandler) => {
    _taps.add(handler);
    return () => { _taps.delete(handler); };
  },
}));

vi.mock('../voice', () => ({
  stopSpeaking: () => undefined,
}));

// Imports must come AFTER vi.mock declarations.
import {
  armConversationMode,
  disarmConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
  type ArmOptions,
  type OpenMicCapture,
} from '../conversationController';
import {
  acquire,
  PRIORITY_PRESS_TO_TALK,
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';
import { _resetTransformersSttStatus } from '../transformersSttStatus';

const AGENT = 'a1';
/** About -20 dBFS: over the default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
/** About -60 dBFS: under the floor. */
const QUIET = new Float32Array(480).fill(0.001);
const FIRED_LINE = 'BF-1025 barge-in path=call outcome=fired frames=8 frames_over_floor=8 peak_score=0.95'
  + ' peak_score_over_floor=0.95 peak_dbfs=-20.0 onsets_cancelled=0 onset=0.8 floor_db=-45 debounce_frames=8';

let logged: string[] = [];

function _resetAll(): void {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersSttStatus();
  _stt.armed = false;
  _stt.arms = 0;
  _stt.disarms = 0;
  _stt.listener = null;
  _taps.clear();
}

/** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
function frames(count: number, frame: Float32Array, score: number): void {
  for (let i = 0; i < count; i += 1) {
    for (const tap of [..._taps]) tap.onFrame?.(frame, 16000, score);
  }
}

/** The ``BF-1025 barge-in`` lines logged so far. */
function bargeInLines(): string[] {
  return logged.filter((line) => line.startsWith('BF-1025 barge-in '));
}

async function flush(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

type CallExtras = Pick<ArmOptions, 'bargeInEnabled' | 'onBargeIn'>;

/** A call arm that counts its barge-ins; ``capture()`` is the capture it was handed. */
function armCall(extra: CallExtras = {}): { capture: () => OpenMicCapture; bargeIns: () => number } {
  const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);
  const counts = { bargeIns: 0 };
  armConversationMode({
    agentId: AGENT,
    submitTranscript: async () => undefined,
    onCapture,
    onBargeIn: () => { counts.bargeIns += 1; },
    ...extra,
  });
  return {
    capture: () => onCapture.mock.calls[0][0],
    bargeIns: () => counts.bargeIns,
  };
}

beforeEach(() => {
  _resetAll();
  logged = [];
  vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => { logged.push(String(args[0])); });
  vi.useFakeTimers();
});

afterEach(() => {
  _resetAll();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('BF-1025 S2b-2 (#1959): OpenMicCapture.agentSpeaking', () => {
  // S1: a call arm, listening; the view reports the reply playing; then frames at score 0.95 over the floor.
  it('S1 a call arm listens while the reply plays: 8 frames over the floor fire onBargeIn once, detach the detector and log the episode', () => {
    const call = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);

    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(7, LOUD, 0.95);
    expect(call.bargeIns()).toBe(0);

    frames(1, LOUD, 0.95);
    expect({
      bargeIns: call.bargeIns(),
      taps: _taps.size,
      state: getConversationState(),
      sttArms: _stt.arms,
      sttDisarms: _stt.disarms,
      lines: bargeInLines(),
    }).toEqual({ bargeIns: 1, taps: 1, state: 'listening', sttArms: 1, sttDisarms: 0, lines: [FIRED_LINE] });
  });

  // S2: a call arm; the reply plays, frames come under the floor, then the reply ends; then frames over the floor.
  it('S2 agentSpeaking(false) detaches the detector and logs a missed episode with what it saw', () => {
    const call = armCall();
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(5, QUIET, 0.99);

    call.capture().agentSpeaking(false);
    frames(8, LOUD, 0.95);
    expect({ bargeIns: call.bargeIns(), taps: _taps.size, lines: bargeInLines() }).toEqual({
      bargeIns: 0,
      taps: 1,
      lines: ['BF-1025 barge-in path=call outcome=missed frames=5 frames_over_floor=0 peak_score=0.99'
        + ' peak_score_over_floor=0.00 peak_dbfs=-60.0 onsets_cancelled=0 onset=0.8 floor_db=-45 debounce_frames=8'],
    });
  });

  // S3: a call arm with bargeInEnabled false; the reply plays, frames over the floor, the reply ends.
  it('S3 with bargeInEnabled false a call arm attaches no detector and logs nothing', () => {
    const call = armCall({ bargeInEnabled: false });
    expect(getConversationState()).toBe('listening');
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    call.capture().agentSpeaking(false);
    expect({ bargeIns: call.bargeIns(), lines: bargeInLines() }).toEqual({ bargeIns: 0, lines: [] });
  });

  // S4: a 1:1 chat arm (no submitTranscript) told the reply plays; then a turn whose reply enters agent_speaking.
  it('S4 a 1:1 chat arm ignores agentSpeaking, and its agent_speaking detector logs a chat episode', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ response: 'Answer.' }) })));
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);
    armConversationMode({ agentId: AGENT, onCapture, onAgentReply: () => undefined });
    expect(getConversationState()).toBe('listening');
    onCapture.mock.calls[0][0].agentSpeaking(true);
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    expect(bargeInLines()).toEqual([]);

    _stt.listener?.('Hello.');
    await flush();
    expect(getConversationState()).toBe('agent_speaking');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=chat outcome=fired frames=8 /);
  });

  // S5: a call arm told the reply plays is disarmed; a second call arm is made; the first arm's capture is told again.
  it('S5 the arm ending detaches the detector and logs the episode, and neither the next arm nor the old capture attaches one', () => {
    const first = armCall();
    first.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    disarmConversationMode();
    expect(_taps.size).toBe(0);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=call outcome=missed frames=0 /);

    const second = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);
    first.capture().agentSpeaking(true);
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    expect({ first: first.bargeIns(), second: second.bargeIns(), lines: bargeInLines().length })
      .toEqual({ first: 0, second: 0, lines: 1 });
  });

  // S6: a call arm whose onCapture reports the reply playing, before the mic lease is granted and the capture tapped.
  it('S6 a reply reported while the arm is made is listened to once the capture is tapped', () => {
    const counts = { bargeIns: 0 };
    armConversationMode({
      agentId: AGENT,
      submitTranscript: async () => undefined,
      onCapture: (capture) => capture.agentSpeaking(true),
      onBargeIn: () => { counts.bargeIns += 1; },
    });
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect(counts.bargeIns).toBe(1);
  });

  // S7: a press-to-talk lease is held, so a call arm whose onCapture reports the reply playing waits for the mic.
  it('S7 a reply reported while the arm waits for the mic attaches no detector', () => {
    expect(acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK })).not.toBeNull();
    const counts = { bargeIns: 0 };
    armConversationMode({
      agentId: AGENT,
      submitTranscript: async () => undefined,
      onCapture: (capture) => capture.agentSpeaking(true),
      onBargeIn: () => { counts.bargeIns += 1; },
    });
    expect(getConversationState()).toBe('inactive');
    expect(_taps.size).toBe(0);
    frames(8, LOUD, 0.95);
    expect({ bargeIns: counts.bargeIns, lines: bargeInLines() }).toEqual({ bargeIns: 0, lines: [] });
  });

  // S8: a call arm whose onBargeIn throws; the reply plays and the Captain speaks; then the next reply plays.
  it('S8 an onBargeIn that throws leaves the arm listening and the detector detached, and the next report listens again', () => {
    const call = armCall({ onBargeIn: () => { throw new Error('observer'); } });
    call.capture().agentSpeaking(true);
    frames(8, LOUD, 0.95);
    expect({ state: getConversationState(), taps: _taps.size, lines: bargeInLines() })
      .toEqual({ state: 'listening', taps: 1, lines: [FIRED_LINE] });

    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect(bargeInLines()).toEqual([FIRED_LINE, FIRED_LINE]);
  });

  // S9: a call arm; false with nothing attached, true twice, then false.
  it('S9 repeated reports attach one detector, and false with none attached logs nothing', () => {
    const call = armCall();
    call.capture().agentSpeaking(false);
    expect({ taps: _taps.size, lines: bargeInLines() }).toEqual({ taps: 1, lines: [] });
    call.capture().agentSpeaking(true);
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(false);
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
  });
});
```

**File T3 (amended):** `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`: 8 new cases, 9 runs.

T3-a (header):
```
<<<<<<< SEARCH
 *  BF-1025 slice 2b-1: the W cases (the pause setting and the "Still listening..." cue) use the same harness; the
 *  voice-activity mock keeps its subscribers, so a case can tell the open mic's tap handler a pause began or ended.
 */
=======
 *  BF-1025 slice 2b-1: the W cases (the pause setting and the "Still listening..." cue) use the same harness; the
 *  voice-activity mock keeps its subscribers, so a case can tell the open mic's tap handler a pause began or ended.
 *
 *  BF-1025 slice 2b-2: the B cases (barge-in in a 1:1 call) send frames with a Silero score to every subscriber of the
 *  same mock, the real AD-760 detector among them.
 */
>>>>>>> REPLACE
```

T3-b (file end: the last lines of W9):
```
<<<<<<< SEARCH
    meeting.speaking = null;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()?.textContent).toBe(STILL_TEXT);
  });
});
=======
    meeting.speaking = null;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()?.textContent).toBe(STILL_TEXT);
  });
});

describe('BF-1025 S2b-2 barge-in in a 1:1 call', () => {
  /** About -20 dBFS: over the default -45 dB floor. */
  const LOUD = new Float32Array(480).fill(0.1);
  /** About -60 dBFS: under the floor. */
  const QUIET = new Float32Array(480).fill(0.001);
  let logged: string[] = [];

  /** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
  function voiceFrames(count: number, frame: Float32Array, score: number): void {
    act(() => {
      for (let i = 0; i < count; i += 1) {
        for (const handler of [...pcm.handlers]) handler.onFrame?.(frame, 16000, score);
      }
    });
  }

  const bargeInLines = (): string[] => logged.filter((line) => line.startsWith('BF-1025 barge-in '));

  /** A live group call of the lead and a peer, in conversation mode; startup settled. */
  async function mountGroupCallConversation(): Promise<void> {
    seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
    await act(async () => { await flush(); });
  }

  beforeEach(() => {
    logged = [];
    vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => { logged.push(String(args[0])); });
  });

  afterEach(() => {
    vi.mocked(console.info).mockRestore();
  });

  // B1: a 1:1 call in conversation mode; the agent's reply plays and the Captain's utterance has begun.
  it('B1 speaking over the reply in a 1:1 call stops it at once, restarts no capture, and sends his words at once', async () => {
    await mountDm(true, true);
    expect(getConversationState()).toBe('listening');
    const taps = pcm.handlers.size;
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(pcm.handlers.size).toBe(taps + 1);
    heard('Ezri, wait.');

    voiceFrames(8, LOUD, 0.95);
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      muted: muted(),
      taps: pcm.handlers.size,
      arms: legacyArms(),
      disarms: legacyDisarms(),
      jobs: legacyJobs(),
    }).toEqual({ stops: 1, muted: false, taps, arms: 1, disarms: 0, jobs: 1 });
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=call outcome=fired frames=8 /);

    await transcribe();
    expect(chatPosts().map((body) => body.message)).toEqual(['Ezri, wait.']);
  });

  // B2: a 1:1 call; frames over the onset score but under the -45 dB floor while the reply plays; then the reply ends.
  it('B2 speech under the floor does not stop the reply, and the reply\'s end logs a missed episode', async () => {
    await mountDm(true, true);
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    voiceFrames(20, QUIET, 0.99);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    expect(muted()).toBe(true);
    expect(bargeInLines()).toEqual([]);

    act(() => { speech.stop(); });
    expect(muted()).toBe(false);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=call outcome=missed frames=20 frames_over_floor=0 /);
  });

  // B3: a 1:1 call between two sentences of the reply, where no 'end' follows a stop (R25); the Captain speaks.
  it('B3 a barge-in between two sentences opens the echo gate at once, and his words go', async () => {
    await mountDm(true, true);
    agentSpeaks(AGENT_ID);
    sentenceEnds(AGENT_ID);
    expect(muted()).toBe(true);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    expect(muted()).toBe(false);
    await captainSays('Wait.');
    expect(chatPosts().map((body) => body.message)).toEqual(['Wait.']);
  });

  // B4: a 1:1 call; after a barge-in the next reply starts while the Captain is still speaking.
  it('B4 a reply that starts after a barge-in is listened to again and stopped again', async () => {
    await mountDm(true, true);
    agentSpeaks(AGENT_ID);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    expect(muted()).toBe(false);
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(2);
    expect(bargeInLines().filter((line) => line.includes(' outcome=fired '))).toHaveLength(2);
  });

  // B5: cognitive.conversation_barge_in_enabled false in the config snapshot; a 1:1 call; the reply plays, then ends.
  it('B5 with barge-in off in the config, speech over the reply stops nothing and no detector listens', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_barge_in_enabled: false } } } as unknown as ConfigSnapshot,
    });
    await mountDm(true, true);
    const taps = pcm.handlers.size;
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(pcm.handlers.size).toBe(taps);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    act(() => { speech.stop(); });
    expect(bargeInLines()).toEqual([]);
  });

  // B6: a group call of the lead and a peer in conversation mode; the lead's speech plays, then ends.
  it('B6 a group call attaches no detector: speech over the lead stops nothing', async () => {
    await mountGroupCallConversation();
    expect(getConversationState()).toBe('listening');
    const taps = pcm.handlers.size;
    agentSpeaks(AGENT_ID);
    expect(pcm.handlers.size).toBe(taps);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    act(() => { speech.stop(); });
    expect(bargeInLines()).toEqual([]);
  });

  // B7: a 1:1 call in press-to-talk while the reply plays; the Captain picks Conversation mode mid-reply.
  it('B7 an open mic armed while the reply plays listens for barge-in', async () => {
    await mountDm(false, true);
    expect(getConversationState()).toBe('inactive');
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    toggleMicMenu();
    fireEvent.click(screen.getByTestId('profile-chat-mic-mode-conversation'));
    await act(async () => { await flush(); });
    expect(getConversationState()).toBe('listening');
    expect(muted()).toBe(true);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
  });

  // B8: an ordinary 1:1 chat in conversation mode; one turn and its reply (TTS off, so the reply completes at once).
  it.each([['unset', 1], ['false', 0]] as Array<[string, number]>)(
    'B8 the ordinary chat open mic reads conversation_barge_in_enabled at the arm: a reply logs a chat episode unless it is false [%s]',
    async (setting, episodes) => {
      useSettingsStore.setState({
        snapshot: {
          config: { cognitive: setting === 'false' ? { conversation_barge_in_enabled: false } : {} },
        } as unknown as ConfigSnapshot,
      });
      await mountDm(true, false);
      expect(getConversationState()).toBe('listening');
      await captainSays('Hello.');
      await advance(1000);
      expect(chatPosts().map((body) => body.message)).toEqual(['Hello.']);
      expect(getConversationState()).toBe('silence_pending');
      const chatLines = bargeInLines()
        .filter((line) => line.startsWith('BF-1025 barge-in path=chat outcome=missed frames=0 '));
      expect(chatLines).toHaveLength(episodes);
    },
  );
});
>>>>>>> REPLACE
```

**Red-first on the base**

| Case | Base | Why |
|---|---|---|
| D1–D4 | red | the detector ignores `onEpisode`, so the record is never reported (D3 fails first: `_resetBargeInDetectorForTests` is not exported) |
| S1–S6, S8, S9 | red | `agentSpeaking` is not a function (S6: the throw in `onCapture` is caught, so no detector attaches) |
| S7 | green | the throw in `onCapture` is caught and the arm waits for the mic, so nothing attaches on the base either |
| B1, B3, B4, B7 | red | no detector listens in a call, so nothing stops the reply |
| B2 | red | no episode line |
| B5, B6 | green | no detector listens in a call on the base either |
| B8[unset] | red | no episode line |
| B8[false] | green | no episode line on the base either |

Totals: 21 cases, 22 runs; 18 red and 4 green on the base (from the table).

**Red-first on the round-1 candidate `fc278ab36` (§3a's test blocks only)**

| Case | Candidate | Why |
|---|---|---|
| D2 (changed) | green | the candidate already counts cooldown frames |
| D3 (changed) | **red** | `_resetBargeInDetectorForTests` is not a function (Vitest reads a missing named export as undefined); it would also fail on the missing warn |
| D4 (new) | green | the record already starts at -120 and updates only upward |
| S8 (changed) | green | the candidate already calls the observer |

If T1 fails to load as a whole instead of D3 failing alone, that is a hard stop.

## 5. Enumeration (for the reviewer)

- **The detector's production caller:** `rg -n "attachBargeInDetector" ui/src -g '!**/__tests__/**'` → `conversationController.ts:65,246`, `bargeInDetector.ts:69` (the definition).
- **`OpenMicCapture` and the arm:** `rg -l "armConversationMode\(|OpenMicCapture" ui/src -g '!**/__tests__/**'` → `ProfileChatTab.tsx`, `conversationController.ts`.
- **Tests that hand out or call a capture:** `rg -n "onCapture|agentSpeaking" ui/src -g '**/__tests__/**'` → two files:
  - `conversationController.capture.bf1025s2a.test.ts`, which calls `live` and `restart`;
  - `IntentSurface.audioRender.test.tsx:236-237` (BF-1090), which keeps the handle and calls only `live()` (`:252`, `:255`, `:281`, `:284`, `:308`).

  Neither calls `agentSpeaking`. The view's `openMicRef` stays null in the test files that factory-mock the controller (`rg -l "vi\.mock\([^)]*conversationController" ui/src` → 23 files, none of them in the `onCapture` list above).
- **`console.info` spies in real-controller tests:** `rg -n "spyOn\(console, 'info'\)" ui/src` → `bf918:777` and `pressStop:948`, both `.some(...)` over other text. `ad826:134,172` factory-mock the controller.
- **`?raw` scanners of `ProfileChatTab.tsx`:**
  - `voicewave:72-74`: the dependency regex is open at the end, so `stopSpeechForBargeIn` may be appended.
  - `voice.balancedEnd:397-401`: the watchdog regexes still match the BF-300 subscription (`clearTimeout(ttsWatchdogRef.current)` stays at the subscription's cleanup).
  - `audioControl:1068`: `toggleOutputAudio` sits at `:1192` and `:3189`. The new `stopSpeaking()` is in `stopSpeechForBargeIn`, after `endGroupSpeech` (`:1721`), far beyond 500 characters from either.
  - The other four (`ad1075`, `ad1062`, `a2ui`, `threadTranscript`): `rg -n "ttsWatchdog|ttsActive|onCapture|stopSpeaking|sendingRef|notePause|endGroupSpeech|pressAfterStop|armConversationMode|bargeIn"` over them prints nothing.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- Each row runs the file of its named case only; a kill counts only when it comes from that case.
- Record the base tree and each file's sha256; this is the campaign of record.

**Files:** `bid` = `bargeInDetector.ts`; `ctl` = `conversationController.ts`; `chat` = `ProfileChatTab.tsx`. D cases are in T1, S cases in T2, B and P cases in T3.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | bid | `      episode.frames += 1;` | (empty) | D1 |
| R2 | bid | `      if (score > episode.peakScore) episode.peakScore = score;` | (empty) | D1 |
| R3 | bid | `      if (db > episode.peakDbfs) episode.peakDbfs = db;` | (empty) | D1 |
| R4 | bid | `      const underFloor = db < opts.amplitudeFloorDb;` | `      const underFloor = false;` | D2 |
| R5 | bid | `        episode.framesOverFloor += 1;` | (empty) | D1 |
| R6 | bid | `        if (score > episode.peakScoreOverFloor) episode.peakScoreOverFloor = score;` | (empty) | D1 |
| R7 | bid | `            episode.onsetsCancelled += 1; // a frame under the floor cancelled the onset` | (empty) | D2 |
| R8 | bid | `          episode.onsetsCancelled += 1; // the score fell before the onset completed` | (empty) | D2 |
| R9 | bid | `            episode.fired = true;` | (empty) | D1 |
| R10 | bid | `      try { opts.onEpisode?.({ ...episode }); } catch (err) { _reportEpisodeObserverFailure(err); }` | `      opts.onEpisode?.({ ...episode });` | D3 |
| R11 | bid | R10's `old` | (empty) | D1 |
| R12 | ctl | `      agentSpeaking: (playing) => _agentSpeaking(owner, playing),` | `      agentSpeaking: () => undefined,` | S1 |
| R13 | ctl | `  if (owner.opts.submitTranscript === undefined) return; // BF-1025 S2b-2: a 1:1 chat arm's detector follows agent_speaking` | (empty) | S4 |
| R14 | ctl | `  _agentPlaying = playing;` | (empty) | S1 |
| R15 | ctl | `  if (_agentPlaying && _vadUnsub !== null) {` | `  if (_agentPlaying) {` | S7 |
| R16 | ctl | `    _attachBargeIn(owner, 'call', () => _onCallBargeIn(owner));` | (empty) | S1 |
| R17 | ctl | `    _detachBargeIn(); // BF-1025 S2b-2: the reply ended, or the capture is not tapped yet` | (empty) | S2 |
| R18 | ctl | `  _detachBargeIn(); // BF-1025 S2b-2: one barge-in per report; the view's next agentSpeaking(true) listens again` | (empty) | S1 |
| R19 | ctl | `  owner.opts.onBargeIn?.(); // a throw is caught by the detector (Tier-2)` | (empty) | S8 |
| R20 | ctl | `  _syncCallBargeIn(owner); // BF-1025 S2b-2: a reply reported before the capture was tapped` | (empty) | S6 |
| R21 | ctl | `  _agentPlaying = false; // BF-1025 S2b-2: a reported reply belongs to the arm that was told` | (empty) | S5 |
| R22 | ctl | `    if (!_attachBargeIn(owner, 'chat', () => _onVadSpeechStart(owner))) return false;` | `    if (!_attachBargeIn(owner, 'call', () => _onVadSpeechStart(owner))) return false;` | S4 |
| R23 | ctl | `  if (_bargeInDisarm !== null) return true;` | (empty) | S9 |
| R24 | ctl | `    onEpisode: (episode) => _logBargeInEpisode(path, episode, { onset, floorDb: amplitudeFloorDb, debounceFrames }),` | (empty) | S1 |
| R25 | ctl | `    ['outcome', episode.fired ? 'fired' : 'missed'],` | `    ['outcome', episode.fired ? 'missed' : 'fired'],` | S1 |
| R26 | ctl | `    ['frames_over_floor', episode.framesOverFloor],` | `    ['frames_over_floor', episode.frames],` | S2 |
| R27 | ctl | `    ['peak_score_over_floor', episode.peakScoreOverFloor.toFixed(2)],` | `    ['peak_score_over_floor', episode.peakScore.toFixed(2)],` | S2 |
| R28 | ctl | `    ['onset', tuning.onset],` | `    ['onset', tuning.floorDb],` | S1 |
| R29 | ctl | `    ['debounce_frames', tuning.debounceFrames],` | `    ['debounce_frames', tuning.onset],` | S1 |
| R30 | ctl | `  if (owner.opts.bargeInEnabled === false) return true;` | (empty) | S3 |
| R31 | chat | `  return useSettingsStore.getState().snapshot?.config?.cognitive?.conversation_barge_in_enabled !== false;` | `  return useSettingsStore.getState().snapshot?.config?.cognitive?.conversation_barge_in_enabled === true;` | B8[unset] |
| R32 | chat | `    const bargeInEnabled = conversationBargeInEnabled(); // BF-1025 S2b-2: read at each arm, like the release time` | `    const bargeInEnabled = true;` | B5 |
| R33 | chat | `        bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (call)` | (empty) | B5 |
| R34 | chat | `      bargeInEnabled, // BF-1025 S2b-2: cognitive.conversation_barge_in_enabled (chat)` | (empty) | B8[false] |
| R35 | chat | `        onBargeIn: stopSpeechForBargeIn, // BF-1025 S2b-2: the Captain spoke over the reply (call)` | (empty) | B1 |
| R36 | chat | `    stopSpeaking(); // BF-1025 S2b-2: the reply stops at once; no press follows` | (empty) | B1 |
| R37 | chat | `    openSpeechGate(); // BF-1025 S2b-2: a stop between two sentences sends no 'end' (R25)` | (empty) | B3 |
| R38 | chat | `      openSpeechGate(); // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came` | (empty) | P4 |
| R39 | chat | `  const oneToOneCallSpeech = ttsActive && meetingParticipantIds.length < 2;` | `  const oneToOneCallSpeech = ttsActive;` | B6 |
| R40 | chat | `    openMicRef.current?.agentSpeaking(oneToOneCallSpeech);` | (empty) | B1 |
| R41 | chat | `    agentSpeakingRef.current = oneToOneCallSpeech;` | (empty) | B7 |
| R42 | chat | `          capture.agentSpeaking(agentSpeakingRef.current); // BF-1025 S2b-2: an arm made while the reply plays listens too` | (empty) | B7 |
| R43 | bid | `      episode.frames += 1;` | `      if (Date.now() >= state.cooldownUntil) episode.frames += 1;` | D2 |
| R44 | bid | `      if (score > episode.peakScore) episode.peakScore = score;` | `      if (score > episode.peakScore && Date.now() >= state.cooldownUntil) episode.peakScore = score;` | D2 |
| R45 | bid | `      if (db > episode.peakDbfs) episode.peakDbfs = db;` | `      if (db > episode.peakDbfs && Date.now() >= state.cooldownUntil) episode.peakDbfs = db;` | D2 |
| R46 | bid | `        episode.framesOverFloor += 1;` | `        if (Date.now() >= state.cooldownUntil) episode.framesOverFloor += 1;` | D2 |
| R47 | bid | `        if (score > episode.peakScoreOverFloor) episode.peakScoreOverFloor = score;` | `        if (score > episode.peakScoreOverFloor && Date.now() >= state.cooldownUntil) episode.peakScoreOverFloor = score;` | D2 |
| R48 | bid | `  if (_episodeObserverFailureReported) return;` | (empty) | D3 |
| R49 | bid | `  _episodeObserverFailureReported = true;` | (empty) | D3 |
| R50 | bid | `  console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err);` | (empty) | D3 |
| R51 | bid | `  _episodeObserverFailureReported = false;` | (empty) | D3 |
| R52 | bid | R10's `old` | `      try { opts.onEpisode?.({ ...episode }); } catch { /* Tier-2 */ }` | D3 |
| R53 | bid | `    peakDbfs: SILENCE_DBFS,` | `    peakDbfs: -Infinity,` | D4 |

- Totals: 53 rows (22 bid, 19 ctl, 12 chat).
- **Lines with no row** (their text is not a one-line `old` that occurs once):
  - The `_owns` guards in `_agentSpeaking`, `_syncCallBargeIn` and `_onCallBargeIn`: `grep -c -F "  if (!_owns(owner)) return;" ui/src/audio/conversationController.ts` prints 38 on tree `73d738983`; CC-E5c adds three lines of that text (41 after the blocks).
  - The body of `openSpeechGate`: `grep -c -F "    ttsActiveRef.current = false;"` and `grep -c -F "    setTtsActive(false);"` on `ProfileChatTab.tsx` each print 5 on tree `73d738983`; E3 removes one of each and E2 adds one of each (5 and 5 after the blocks). Supplementary probes, recorded in the Build notes:
    - **X1:** remove `ttsActiveRef.current = false;` inside `openSpeechGate` only, run T3, record the failing cases.
    - **X2:** remove `setTtsActive(false);` inside `openSpeechGate` only, run T3, record the failing cases.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run A (audio), 12 files:**
- `src/__tests__/BargeInDetector.test.ts`
- `src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts`
- `src/audio/__tests__/conversationController.test.ts`
- `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`
- `src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts`
- `src/audio/__tests__/conversationController.replyHold.bf1025.test.ts`
- `src/audio/__tests__/conversationController.hangover.bf1025.test.ts`
- `src/audio/__tests__/conversationController.group.test.ts`
- `src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`
- `src/__tests__/conversationSttRecovery.bf1029s3.test.ts`
- `src/__tests__/wakeWord.bargeIn.test.ts`
- `src/__tests__/IntentSurface.audioRender.test.tsx`

**Run B (view), 9 files:**
- `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`
- `src/__tests__/ProfileChatTab.conversationWiring.test.tsx`
- `src/__tests__/ProfileChatTab.bf300.test.tsx`
- `src/audio/__tests__/voice.balancedEnd.test.tsx`

Neither run includes `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`. No `tsc` until after the merge.

| M | Who | Files | Commands | Records |
|---|---|---|---|---|
| M1 | Builder | T1, T2, T3 | Apply them; run the three §4 files. §4's red-first table must hold. A red-listed case that is green, or a green-listed case that is red, is a hard stop. | each case's result |
| M2 | Builder | `bargeInDetector.ts` (BD-E1 to E4), `conversationController.ts` (CC-E0 to E9), `ProfileChatTab.tsx` (E1 to E10) | Run A, then Run B: all green | each run's counts; sha256 of the 3 production files |
| Campaign | orchestrator | none | §6 (guarded, one worker) plus probes X1 and X2 | the campaign of record |
| M1r | Builder | T1, T2 (§3a T1-R1 to T1-R4, T2-R1) | Apply them to the candidate; run T1 and T2. §4's round-1 red-first table must hold, else hard stop. | each case's result |
| M2r | Builder | `bargeInDetector.ts` (§3a BD-R1 to BD-R4) | Run A, then Run B: all green | each run's counts; sha256 of the 3 production files |
| Campaign r | orchestrator | none | the round-1 re-run list below | the campaign of record for those rows |
| M2r2 | Builder | `bargeInDetector.ts` (§3b BD-S1 to BD-S3) | Apply them; check that every changed line starts, after its white space, with `*` or `//`; run Run A | Run A's counts; sha256 of the file |
| Campaign r2 | orchestrator | none | the round-2 re-run list below | the campaign of record for those rows |
| M3 | orchestrator, after merging `origin/main` (tracker conflicts at the top of `PROGRESS.md`, `DECISIONS.md` and the ledger pair) | Build notes, trackers, `docs/research/reference-projects.md` | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:** apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it; do not adapt it. List any judgement made where this prompt is silent. No `git stash`; stage by path; never `git add -A`.
- **What the orchestrator re-runs:** if a production file's sha256 changes after the campaign, rerun only that file's rows. Round 1: the T1 and T2 baselines, R1–R11, R43–R53 and R19 (its killer changed); the ctl and chat rows, X1 and X2 keep the campaign of record. Round 2 (§3b changes comments only, and the file's sha256 changes): the T1 baseline and the bid rows R1–R11 and R43–R53, each `old` first checked to print 1; the rest keep the campaign of record.
- **The console line in existing tests' output:** real-controller tests whose reply ends with no frames print the line on stdout (§5's `console.info` census lists the spies that see it). The Build notes give any count only as a command and its printed output.

## 8. What does not change

- The detector's default thresholds and the ms-to-frames conversion (`conversationController.ts:237-244`).
- `canListen`, `replyActive`, BF-1088's hold and timing, the release time.
- 2b-1's pause and cue, and 2a's press lifecycle (`press()` calls `openSpeechGate` at the point where its four statements stood).
- The end of the Captain's speech, in conversation mode and in press-to-talk. The detector's tap handler sets only `onFrame` (`bargeInDetector.ts:78-132`). The tap's end of speech waits for the longest `speechEndHangoverMs` any subscriber asks, never less than 700 ms (`voiceActivity.ts:118-128`). So an attached detector asks nothing, and the open mic's picked pause and a press capture's 700 ms stay as they are.
- The 1:1 chat path's attach on `agent_speaking` and its stop through `_onVadSpeechStart`. It gains the episode line and honours a false `conversation_barge_in_enabled` (§2.3).
- `transformersStt.ts`, `useMeetingVoice.ts`, `IntentSurface.tsx`, `voice.ts`, `voiceActivity.ts`.

## 9. Follow-ups

**Considered, deferred:**
- Barge-in in a group call: 2b-4 (`useMeetingVoice` needs a batch stop).
- Calibrating the thresholds from the Captain's voice: 2b-3, depending on A1 (§12).
- Posting the episode record to the server: 2c, then 2b-5.
- Resume after a false interruption (a cough stops Ezri for good): needs pause and resume in `voice.ts`.
- A reply that starts too near the end of his utterance for 8 qualifying frames (about 240 ms) to arrive does not fire, and the echo gate drops that utterance, as it does today.
- BF-655's 45 s ceiling ends BF-300's gate, the echo gate and the report while one playback chunk longer than 45 s still plays (§2.4): #2034.
- The detector's silent AD-760 catches (`onBargeIn`, `unsub`): #2034.
- An adaptive interruption model: AD-1389 (#1965).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1025 slice 2b-2 (#1959), UI only. In a 1:1 call in conversation mode, speaking over the agent stops its reply at once and the Captain's words are sent; each barge-in detector episode logs one numbers-only console line; both arms read `cognitive.conversation_barge_in_enabled`. Contract: `prompts/bf-1025-s2b2-auto-barge-in.md`, section 2.
>
> **Verify these properties:**
> 1. A call arm's detector is attached only while the view reports the reply playing, the arm owns the controller, its capture is tapped and `bargeInEnabled` is not false. It is detached on a `false` report, at a fire and at teardown, and a new arm inherits no report (S1–S3, S5–S7, S9).
> 2. A fire detaches the detector first and then calls `onBargeIn`; it never restarts the capture and changes neither the state nor held speech; a throwing observer does not stop the arm (S1, S8, B1).
> 3. A 1:1 chat arm ignores `agentSpeaking`; its `agent_speaking` detector behaves as before and logs `path=chat` (S4, the AD-760 cases in `conversationController.test.ts`).
> 4. The line holds numbers and the two enum words only; the record is reported once per detector, accounts frames inside a cooldown as §2.5 states and holds `peakDbfs` at -120 or above; a throwing `onEpisode` stops no disarm and is warned once per page, with fixed text and the observer's thrown value as the second argument (S1, S2, D1–D4).
> 5. The view reports `ttsActive && meetingParticipantIds.length < 2` on each change and when the call arm starts; the report ends where BF-300's gate opens, its per-chunk timers included (§2.4) (B1, B6, B7).
> 6. The barge-in stop opens BF-300's gate at once, also between two sentences, and his words go with no press, under BF-1088's hold (§2.4); the press path behaves as before (B1, B3, P1–P16).
> 7. Both arms read the setting at each arm; a missing field means on (B5, B8).
>
> **Consumers:** §5's enumeration.
>
> **Live probes.** None.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:**
- Note the entry at the top of `PROGRESS.md` and the first `### ` heading under `## Era V` in `DECISIONS.md` on that day.
- `grep -c -F "### BF-1025 slice 2b-2 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's red-first results, M2's counts, the campaign of record, X1 and X2, and any departures.
2. **`PROGRESS.md`:** a new top entry, dated with the host's local date: `**BF-1025 slice 2b-2 (<date>), #1959 -- speaking over the agent in a 1:1 call stops it and sends the Captain's words; each barge-in episode logs one line; the HXI reads conversation_barge_in_enabled.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - **Remaining on #1959:** A1, then 2b-3 or the Architect's ruling; 2b-4, 2c, 2b-5;
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1025 slice 2b-2 -- speaking over the agent in a 1:1 call stops it, and each barge-in episode logs one line (<date>, #1959)
   - **The rule.** In a 1:1 call in conversation mode the view tells the open mic when the agent's reply plays; the AD-760 detector listens then (8 frames, about 240 ms, at score 0.80 or more over -45 dBFS by default; it listens while BF-300's gate is closed), and a fire stops the reply at once, opens the echo gate and lets the Captain's utterance go as his next turn, with no capture restart. Group calls do not listen yet (2b-4). Both arms read `cognitive.conversation_barge_in_enabled` at each arm (on when missing). Each detector episode logs `BF-1025 barge-in path=... outcome=fired|missed ...` with numbers only.
   - **Why.** #1959: the Captain could not interrupt Ezri in his video call except by pressing the mic, and barge-in decisions were logged nowhere.
   - **Not covered.** Calibration (2b-3), group calls (2b-4), server logging (2c, 2b-5), resume after a false interruption, one playback chunk longer than BF-655's 45 s ceiling (a long reply played as one chunk, or one long sentence; the contract's section 2.4).
   - **Rejected.** Restarting the capture on a fire (drops his utterance); the controller stopping speech on the call path (the view owns the gate); logging inside the detector (it does not know the path); endGroupSpeech in the barge-in stop (no group batch in a 1:1 call); per-threshold config fields (mic- and room-specific: 2b-3).
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`**, Speech and voice: add two rows:
   - `| LiveKit Agents (turn handling, interruptions) | 2026-12-19 | checked | BF-1025 S2b-2 (#1959) Prior Art, prompts/bf-1025-s2b2-auto-barge-in.md section 14: minimum interruption 0.5 s, false-interruption resume 2 s (deferred), interruption metrics per detection (absorbed as one line per episode) |`
   - `| Pipecat (Silero VAD analyzer) | 2026-12-19 | checked | the same section: confidence 0.7, and its advice to profile before changing confidence or volume (absorbed: A1 measures before 2b-3 tunes) |`
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit:** stage by path.
8. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. PR text rules and the live check (the Captain's action A1)

**Title:** no `AD-` or `BF-`, and none of close, fix or resolve: `HXI voice: speaking over the agent in a 1:1 call stops it, and each barge-in episode logs one line`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect:
  - the call arm attaches on the view's report, and only once the capture is tapped;
  - a fire never restarts the capture;
  - the view's report rule, which ends where BF-300's gate opens (§2.4);
  - the record and the line format (numbers only);
  - the setting is read at each arm.
- Review rounds and `Size findings: <n>`.
- The gate label (`bf-1025-s2b2`, or the batch's label), its kind and its worker count.
- The live check below.
- `Refs #1959`, with no closing word. **It closes no issue:** #1959 still has A1, 2b-3 or its ruling, 2b-4, 2c and 2b-5.

**Commit messages** end their prose with `Refs #1959`, before the standard trailers, which stay last.

**Pre-push scan:** the scan of `prompts/bf-1025-s2a-press-stops-speech.md` §12, run over the commits, the title and the body, prints nothing.

**A1, the live check (the Captain's actions, after the merge).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. **The audio loop.** `perception.vad_engagement_enabled` is true in the ship's live configuration. The checked-in `config/system.yaml` sets it under `perception:`. Without it the browser's audio loop never starts (`ui/src/App.tsx:114-124`), and no detector hears anything.
3. **The setting.** `cognitive.conversation_barge_in_enabled` is true (the default; `config/system.yaml:75`). The HXI reads it at each arm, and every step below arms afresh.
4. **The local speech model** is loaded: the mic's tooltip shows it ready. The open mic transcribes with the local model only (Absence row 11). The browser's own recognition (`endOfSpeechGapMs: 1500`, `ProfileChatTab.tsx:3330`) serves press captures, not the open mic. Without the model his words are not sent. The console lines still appear, because the detector reads the audio loop's voice scores (`voiceActivity.ts:212-216`).
5. **TTS and the call.** Start a 1:1 video call with Ezri from her chat's call menu. Call audio is on, and the call plays in this tab, not "in another tab": only the tab that plays the call keeps an open mic (`ProfileChatTab.tsx:2425-2429`). In a call her replies are spoken when call audio is on (the BF-671 policy, `ProfileChatTab.tsx:2486-2488`).
6. **Headphones**, with the BRIO's microphone. On loudspeakers her own voice can reach the mic, and a fire or a miss then says nothing about his voice.
7. **The console.** DevTools (F12) → Console, levels including Info, filter text `BF-1025 barge-in`.
8. **Sentence pipelining.** `tts.sentence_pipelining_enabled: true` with a server voice in the ship's live configuration: the Captain's `D:\ProbOS\config\system.yaml` sets `backend: kokoro` (`:1739`) and `sentence_pipelining_enabled: true` (`:1747`); the checked-in file does not set the field (default false). With the field true, a reply that `splitIntoSentences` cuts into more than one piece plays as several chunks (§2.4); that does not ensure the whole of a long answer is listened to (where the report ends: §2.4).

**Two rules for every step:**
- **Arm afresh, then clear.** Each step starts with the open mic armed afresh: right-click the mic (or press Shift+F10 on it), pick **Press to talk**, then right-click it again and pick **Conversation mode**. Then clear the console (Ctrl+L in the Console panel).
  - *Why arm afresh:* the release time (`cognitive.conversation_silence_timeout_ms`, 30000 in the checked-in `config/system.yaml`) starts when her reply ends, keeps running while he speaks, and is cancelled when his next utterance has been transcribed. An open mic that has already answered can therefore release between steps, and "Open mic off. Press the mic to turn it back on." then shows. A call's open mic armed afresh has no release time running until his first utterance is sent or held (Absence row 12).
  - *Why clear:* lines from earlier replies (the call's greeting among them) would otherwise mix with the step's lines.
  - If "Open mic off" shows during a step, arm afresh and repeat that step.
- **Wait for her answer before the next step.** Wait until Ezri's last answer in the step has shown and finished playing. In a call, ending the arm does not drop a reply on its way: the view's send path fetches and speaks it, and calls no controller function (Absence row 13; `ProfileChatTab.tsx:2330-2382`). A reply that lands after the next step's re-arm plays into that step, and its line would be counted as that step's. In ordinary chat it is the other way round (`conversationController.ts:594`), which is why 2b-1's check put the same wait the other way round.

Steps:
1. Arm afresh and clear the console. Ask Ezri for a long spoken answer in short sentences (for example "In short sentences, tell me the history of the violin in about a minute"), then say nothing until she speaks: words said while her answer is pending are held and would join "Ezri, wait" (§2.4). About three seconds into her speech, say "Ezri, wait" at normal volume without stopping between the words; that lasts well over the 8 frames (about 240 ms) the detector needs. Keep the Console in view while you speak: the reading below needs to know whether a line appeared before you spoke.
   - Expected: she stops within about half a second, and one `outcome=fired` line appears. "Ezri, wait" is sent as his next message, and Ezri answers it.
   - Stay silent while her answer plays. When it ends, that answer's own episode logs `outcome=missed` (more than one line under the note below the steps).
   - Wait until her answer has finished, then copy the step's lines.
2. Do step 1 twice more, each time arming afresh and clearing the console.
3. Arm afresh and clear the console. Ask for another long answer, and stay silent until she finishes. Expected: she is not cut off, and her reply logs `outcome=missed` lines only (one, or more under the note below). Copy the line.
4. Paste every step's lines on #1959, labelled by step.

A reply can log more than one line: each time the report ends and a later chunk starts a new one (among them a chunk over 45 s or a gap over 5 s; §2.4), the ended episode logs its line. Read all the lines of one reply together as that reply's result.

What each result decides:

| Result | Decision |
|---|---|
| Steps 1 and 2 each show `fired` then `missed`, and step 3 shows only `missed` with no stop | The defaults hold. The Architect rules 2b-3 not needed and records the numbers. |
| A step 1 or 2 where she did not stop and the first line is `missed` | Read it with the procedure below. A threshold row (2 to 4) in any step: 2b-3 (calibration) is built, with the thresholds those rows name in scope. Missing input, or inconclusive after the one repeat: no 2b-3 on that step; the Captain pastes the lines and the Architect rules. |
| She stopped during step 3 (a `fired` line while he was silent) | A false fire (room noise or bleed). 2b-3 is built with the floor in scope. |
| No lines at all | Check prerequisites 2, 3, 5 and that the mic shows Conversation mode. If they all hold, report it to the Architect as a defect. |
| In step 1 or 2: she stops but "Ezri, wait" is not sent | If prerequisite 4 holds, a defect in the echo-gate path; report it to the Architect. |
| "Open mic off" during a step | Not a barge-in result: arm afresh and repeat the step. |

**Reading a `missed` line** (a step 1 or 2 where she did not stop). Read the step's first line if it appeared after he said "Ezri, wait". If a line appeared before he spoke, an episode ended before his words, and the line does not show whether a detector listened while he spoke: the step is inconclusive; arm afresh and repeat it. What each field takes is in §2.5; the line prints scores to 2 decimals and dBFS to 1 (`conversationController.ts:295-297`). Go down the rows; the first that matches gives the class.

| Row | First match | Class | What it means | The Captain |
|---|---|---|---|---|
| 1 | `frames=0` | missing input | No scored frame reached the detector while it listened; nothing about his voice or the thresholds. `peak_dbfs=-120.0` and the zero peaks are the empty record. | Check prerequisites 2 and 6, arm afresh and repeat the step once. If it reads row 1 again, paste both lines on #1959 as an input-path defect for the Architect. |
| 2 | `frames_over_floor=0` | threshold: floor | Scored frames came and every one was under `floor_db`; `peak_dbfs` is the loudest one's level, held at -120 or above (§2.5; rounding can print it equal to `floor_db`). `peak_score_over_floor=0.00` is the empty peak. | Paste the line. |
| 3 | `onsets_cancelled` above 0 | threshold: onset length | An onset began (a frame at or above the floor scoring at least `onset`) and was cut before `debounce_frames` frames, by a frame under the floor or a score under `onset`; frames in the 500 ms cooldown after each cut build no onset. | Paste the line. |
| 4 | `peak_score_over_floor` below `onset` as printed (for example `0.79` with the default `onset=0.8`) | threshold: onset score | Frames came at or above the floor and every one scored under `onset`. | Paste the line. |
| 5 | `peak_score_over_floor` printed equal to `onset` | inconclusive | The rounding hides whether the best frame over the floor scored just under `onset` or at or over it. | Arm afresh and repeat the step once, saying "Ezri, wait, please stop" without pausing; paste both lines. |
| 6 | anything else | inconclusive: the episode ended | A frame at or above the floor scored over `onset` and no onset was cut, so an onset was still building when the episode ended at its disarm (§2.4, §2.6) or when scored frames stopped arriving. | Arm afresh and repeat the step once; paste both lines. If it reads row 6 again, paste both lines on #1959 for the Architect; the line does not say when or why the episode ended. |

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists:
   - `ui/src/audio/bargeInDetector.ts`, `conversationController.ts` and `ProfileChatTab.tsx`;
   - the three §4 test files;
   - this prompt, `PROGRESS.md`, `DECISIONS.md`, `docs/research/reference-projects.md` and the ledger pair.
   In a batch, the other item's files are added.
3. M1, M2, M1r, M2r and M2r2 match §4, §3a, §3b and §7; `npx tsc -b` and the whole UI suite pass after the merge. Report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case (rounds 1 and 2: §7's re-run lists on the repaired files), and X1 and X2 are recorded.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1025 slice 2b-2 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label <label> --receipt logs/gates/<label>.receipt.json`.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**External:**
- [LiveKit turn handling](https://docs.livekit.io/reference/agents/turn-handling-options/):
  - It sets a minimum interruption of 0.5 s. **Adapted:** the default of 8 frames (about 240 ms) stays until A1 measures it.
  - It resumes after a false interruption (2 s). **Deferred** (§9).
  - Its [adaptive interruption handling](https://docs.livekit.io/agents/logic/turns/adaptive-interruption-handling/) collects metrics for each barge-in detection. **Absorbed:** one record per episode.
  - The adaptive model itself: deferred to AD-1389 (#1965).
- [Pipecat's Silero VAD analyzer](https://docs.pipecat.ai/api-reference/server/utilities/audio/silero-vad-analyzer.md): confidence 0.7, and its advice not to change confidence or volume without profiling. **Absorbed:** A1 measures before 2b-3 tunes.
- `docs/research/reference-projects.md`, Speech and voice, judged on 2026-12-19: the rows (Kokoro and others, pedalboard, DawDreamer, mir_eval, Windows MIDI Services, librosa) were reviewed 2026-11-29 or 2026-12-04 at a 180-day interval. None is overdue and none bears on barge-in. LiveKit Agents and Pipecat are added (§11, step 5).

**Internal:** AD-760 (the detector), AD-747 (the controller), AD-985 (the call arm), BF-300 and BF-655 (the gate and its watchdog), BF-918 R25 (no `'end'` after a stop between sentences), BF-1025 S1 (`replyActive`), S2a (the press stop, no restart), S2b-1 (`_forwardPause`'s owner check, the pattern the new delivery functions follow), BF-1088 (the hold), AD-733c-7 (no audio leaves the browser).

**Blind spots settled:**
1. A report made before the mic lease is granted (S6, S7).
2. A re-arm mid-reply (B7).
3. A replaced arm inheriting a report (S5).
4. A stop between sentences leaving the gate shut (B3).
5. A group call cut off by a 1:1 rule (B6).
6. The config switch (B5, B8).
7. Loudspeaker bleed: echo cancellation is on (`voiceActivity.ts:668`), the switch turns barge-in off, and A1 uses headphones.
8. The detector changing when his speech ends: it asks no hangover (§8).
9. A playback chunk longer than BF-655's 45 s ceiling, or a gap over 5 s between chunks (§2.4, §9).
10. Speech already held when he barges in (§2.4).

## 15. Verified Against Codebase (2026-12-19, base: scratch `73d738983` = final 2b-1 candidate `45fd53bf0` + BF-1090 tip `f5fb43c23`, which holds `origin/main` `f83a0eaf1`)

```
ui/src/audio/bargeInDetector.ts
  :17 subscribePcm import; :19-34 BargeInOptions (:33 onBargeIn); :36-42 InternalState; :44 SILENCE_DBFS = -120; :49-59 _rmsDbfs
  :69 attachBargeInDetector; :70-76 state; :78-132 the tap handler (onFrame only); :84 score check; :86-90 cooldown
  :95-103 floor cancel; :104-111 onset/fire (:110 Tier-2); :112-117 score-drop cancel; :134-144 subscribe and disarm
ui/src/audio/conversationController.ts
  :34 call-path header line; :54-57 the speech-model import (armWhisperStt); :65 detector import; :77-87 OpenMicCapture (:86 restart)
  :138 onCapture; :139-149 2b-1's speechEndHangoverMs and onPause; :150-152 defaults comment, silenceTimeoutMs, bargeInEnabled
  :170 _vadUnsub; :175-176 _opts, _bargeInDisarm; :209 _FRAME_MS = 30; :216 REPLY_HOLD_MAX_MS = 180_000
  :233-263 _attachBargeInForAgentSpeaking (:235 one detector; :236 bargeInEnabled false; defaults :237-244; onBargeIn :253-258)
  :265-270 _detachBargeIn; :280-283 attach/detach on agent_speaking
  :323-330 every arm tears the last one down first; :339-346 onCapture before :347 _arbiterAcquire; :381-395 queued lease
  :403 _pauseGetterFailureReported; :407-419 _askedPauseMs (:415 its once-per-page warn); :423-425 _forwardPause (2b-1 R1)
  :427-460 _wireSubscriptionsAndListen (:430 armWhisperStt; :453-455 the _forwardPause forwarders; :457 _vadUnsub; :459 listening)
  :486, :505 the retap and restart warns; :511-530 _onVadSpeechStart; :554-558 BF-1088 hold
  :572-586 call path returns after _enterSilencePending; :594 the 1:1 fetch path drops a reply of an ended arm; :609 agent_speaking
  :643, :672, :730 the other _enterSilencePending callers; :679-722 _enterSilencePending (replyActive holds the quiet clock)
  :832 teardown detaches the detector; :857-858 teardown _heldTranscript, _state; :868-881 _resetConversationControllerForTests (:880)
ui/src/components/profile/ProfileChatTab.tsx
  :3 useSettingsStore import; :9 stopSpeaking import; :32-34 controller imports; :152-158 conversationSilenceTimeoutMs
  :361 PTT_TTS_WATCHDOG_MS = 45000; :369 PTT_SENTENCE_GAP_MS = 5000
  :463-464 ttsActiveRef, ttsActive; :470 ttsWatchdogRef; :550 openMicRef; :557 pauseSaveFailed (2b-1 R1); :558-569 notePause
  :602 speakingAgentIdRef; :604 sendingRef; :731-734 menu effect (:733 setPauseSaveFailed(false))
  :752-814 BF-300 speech subscription (:754 this agent only; :771-787 sentence gap)
  :1156-1162 isCallLiveNow; :1192 toggleOutputAudio; :1356-1358 meetingParticipantIds (crew only); :1368-1373 speakingAgentId and sending mirrors
  :1721-1727 endGroupSpeech; :1728 its cleanup effect; :1730-1767 stopSpeechThenPress (:1738-1752 press)
  :1909-2389 sendText (:2330-2382 the reply is shown and spoken; :2375-2387 speakResponse then setSending(false))
  :2403-2411 arm head; :2425-2429 BF-1027 call in another tab; :2433-2435 call arm head
  :2449 canListen; :2451 replyActive; :2457-2460 submitTranscript; :2463-2466 2b-1 lines, onStateChange (call)
  :2486-2488 BF-671 output policy; :2510-2516 armOpts head (chat); :2673 armOpts end; :2675 chat arm; :2687 deps
  :2970 still-listening cue; :3189 onClick={toggleOutputAudio}; :3330 endOfSpeechGapMs: 1500 (press captures' browser fallback)
  :3622 mic-mode menu; :3641, :3672 mic-mode test ids (ptt, conversation); :3673-3677 Conversation pick; :3717-3718 refused pause pick keeps the menu open; :3742-3750 its notice
ui/src/audio/voiceActivity.ts  :118 SILENCE_HANGOVER_MS = 700; :121-128 _speechEndHangoverMs (longest any subscriber asks); :212-222 frame fan-out (Tier-2); :668 echoCancellation true; :895-903 subscribePcm (no loop start)
ui/src/audio/speechRecognitionArbiter.ts  :29 PRIORITY_PRESS_TO_TALK; :40 onAcquired optional; :83 acquire; :134 _resetForTests
ui/src/App.tsx  :114-124 VAD loop only when perception.vad_engagement_enabled
ui/src/store/useSettingsStore.ts  :26 config: Record<string, any>
src/probos/config.py  :317 CognitiveConfig; :508 conversation_barge_in_enabled = True
src/probos/routers/config.py  :231-239 GET /api/config returns {"config": model_dump(...)}
config/system.yaml  :74 conversation_silence_timeout_ms: 30000; :75 conversation_barge_in_enabled: true; :1804 vad_engagement_enabled: true
ui/package.json  vitest 4.1.12; react ^19.0.0
ui/src/__tests__/BargeInDetector.test.ts  :8-21 captured handler mock; :26-30 loudFrame(amplitude); :217-224 file end
ui/src/__tests__/IntentSurface.audioRender.test.tsx  :236-239 keeps the OpenMicCapture of a real call arm (BF-1090); :252, :255, :281, :284, :308 live()
ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts  :40-96 the mock pattern T2 follows
ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
  :8-10 header; :104-142 speech bus (stop emits only while playing); :146-156 pcm mock keeps handlers
  :199-205 meeting-voice double (a speaker only when meetingActive; 2b-1 R1); :242-245 ids; :277-292 mkAgent (isCrew)
  :395-402 mountDm; :404-409 mountGroupCall; :425-446 agentSpeaks, sentenceEnds, heard, transcribe, captainSays
  :469-475 legacy counters, muted; :483-487 openMicTap (filters on onSpeechStart); :494-496 toggleMicMenu; :498-537 hooks
  :598-620 P4 (muted false at 500 ms); :948 console.info spy; :1084-1104 W7; :1106-1134 W8; :1136-1162 W9; :1163 file end
```

### Round-1 repair, verified (2026-12-19, candidate `fc278ab36`)

```
ui/src/audio/bargeInDetector.ts  :34 onEpisode doc; :51 peakDbfs doc; :77-80 _rmsDbfs tail; :104 peakDbfs: SILENCE_DBFS; :116-131 accounting before the cooldown return; :181-183 the disarm's silent catch
ui/src/audio/conversationController.ts  :269 onEpisode -> _logBargeInEpisode; :295-297 toFixed; :617-623 hold while _heldTranscript !== null; :704-711 _holdTranscript; :776-778 send after the quiet window; :327-331 _onCallBargeIn
ui/src/components/profile/ProfileChatTab.tsx  :367 PTT_TTS_WATCHDOG_MS = 45000; :761-776 'start' re-arms it; :777-793 sentence gap; :1383 the report; :1744-1753 openSpeechGate; :2481 replyActive
ui/src/audio/voice.ts  :716-740 pipelined queue (_playPreparedSpeech per sentence); :752 single-call path; :887 _playPreparedSpeech; :1016 its 'start'; :1208 browser 'start'; :1241-1244 stopSpeaking flushes the queue
src/probos/config_models/experience.py  :1134 sentence_pipelining_enabled: bool = False
D:\ProbOS\config\system.yaml (the Captain's)  :1739 backend: kokoro; :1747 sentence_pipelining_enabled: true
ui/src/__tests__/BargeInDetector.test.ts  :23 import; :26-30 loudFrame; :227-231 OPTS; :256-280 D2; :282-290 D3
ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts  :111-128 armCall (extra overrides onBargeIn); :268-280 S8
ui/src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts  :238-259 later speech joins held text
```

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| R1 | The repair's names do not exist yet | `rg -c "_resetBargeInDetectorForTests\|_reportEpisodeObserverFailure\|_episodeObserverFailureReported\|episode observer failed" ui` | nothing | yes |
| R2 | The checked-in config leaves pipelining at its default | `rg -n "sentence_pipelining_enabled" config/system.yaml` | nothing | yes |

### Round-2 repair, verified (2026-12-19, candidate 2 `03d8deea8`; the round-1 table above stays, labelled to its candidate)

```
ui/src/audio/bargeInDetector.ts  :40-56 the record (six numbers, one boolean); :84 the flag; :86-93 the helper (:92 console.warn(<fixed text>, err)); :105-106 "fully local"; :109-124 state and episode; :132 unscored frame returns; :134-143 accounting; :146-149 cooldown return; :154-160 and :172-177 cancels; :201 the onEpisode catch; :206 cooldownUntil = 0. After §3b, measured with git show <candidate>:ui/src/audio/bargeInDetector.ts | rg -n "function _reportEpisodeObserverFailure|export function attachBargeInDetector|const state|const db|cooldownUntil = 0|onEpisode\?\." on candidates 2 and 3: :89→:90, :108→:113, :109→:114, :135→:141, :201→:207, :206→:212
ui/src/audio/conversationController.ts  :252 onset 0.80; :257 cooldown 500; :269 onEpisode -> _logBargeInEpisode; :295-297 toFixed; :479 warn with err
ui/src/audio/voiceActivity.ts  :144 warn with err
ui/src/audio/conversationTuning.ts  :38, :56 warn with err
ui/src/audio/voice.ts  :676-684 and :694-706 whole-reply browser voice; :716-718 pipelining only past one piece; :728-735 per-piece play; :752 single-call path; :912-915, :1093, :1103, :1111 browser voice for that piece; :1016 server 'start'; :1208 browser 'start'; :1219 browser 'end' with final
ui/src/audio/voiceChunking.ts  :40 maxChunks = 40; :64 one piece; :65-68 the 40th and later pieces joined
ui/src/components/profile/ProfileChatTab.tsx  :367 45000; :375 5000; :761-776 'start' arms the ceiling; :777-793 non-final 'end' starts the gap; :794-801 final 'end'
ui/src/__tests__/BargeInDetector.test.ts  :260-286 D2; :288-308 D3 (:298 [WARN, expect.any(Error)])
ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts  :268-287 S8
```

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| R3 | One module-level `let` in the detector | `rg -n "^let " ui/src/audio/bargeInDetector.ts` | `:84` | yes |
| R4 | A cooldown starts only at a cancelled onset; a disarm ends it | `rg -n "cooldownUntil = " ui/src/audio/bargeInDetector.ts` | `:158`, `:176`, `:206` | yes |
| R5 | One production `onEpisode` observer | `rg -n "onEpisode" ui/src -g '!**/__tests__/**'` | `bargeInDetector.ts:35,83,201`; `conversationController.ts:269` | yes |
| R6 | The detector's one console call | `rg -n "console\." ui/src/audio/bargeInDetector.ts` | `:92` | yes |

### Absence Verified (2026-12-19, tree `73d738983`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | None of the new names exists yet | `rg -n "agentSpeaking\|_agentPlaying\|_syncCallBargeIn\|_onCallBargeIn\|BargeInEpisode\|onEpisode\|conversationBargeInEnabled\|openSpeechGate\|stopSpeechForBargeIn\|BF-1025 barge-in\|oneToOneCallSpeech\|_logBargeInEpisode\|_attachBargeIn\(" ui -g '!node_modules'` | nothing | yes |
| 2 | Outside the 2a capture test and BF-1090's IntentSurface.audioRender test, no test receives a capture, and neither calls `agentSpeaking` | `rg -n "onCapture\|agentSpeaking\|onBargeIn" ui/src` | `ProfileChatTab.tsx:2435,2513`; `conversationController.ts:76,138,253,340`; `bargeInDetector.ts:6,24,33,110`; `capture.bf1025s2a` test lines; `IntentSurface.audioRender.test.tsx:237`; `BargeInDetector.test.ts` (the detector's own `onBargeIn` option) | yes |
| 3 | No test mocks the detector module | `rg -n "vi\.mock\([^)]*bargeInDetector" ui/src` | nothing | yes |
| 4 | The detector's only production caller is the controller | `rg -n "attachBargeInDetector\|_attachBargeInForAgentSpeaking\|'agent_speaking'\)" ui/src -g '!**/__tests__/**'` | `conversationController.ts:65,233,246,280,281,282,513,609,671`; `bargeInDetector.ts:69` | yes; `:609` is the 1:1 fetch path |
| 5 | Only `ProfileChatTab` arms the controller | `rg -l "armConversationMode\(\|OpenMicCapture" ui/src -g '!**/__tests__/**'` | `ProfileChatTab.tsx`, `conversationController.ts` | yes |
| 6 | Barge-in is not logged today | `rg -n "console\." ui/src/audio/conversationController.ts ui/src/audio/bargeInDetector.ts` | `conversationController.ts:415,486,505` (`console.warn`: the pause getter, retap, restart) | yes |
| 7 | No real-controller test counts `console.info` calls | `rg -n "spyOn\(console, 'info'\)" ui/src` | `ad826:134,172` (controller factory-mocked); `bf918:777`, `pressStop:948` (`.some` on other text) | yes |
| 8 | The view reads no barge-in setting today | `rg -n "conversation_barge_in_enabled" ui/src` | nothing | yes |
| 9 | `?raw` scanners of the changed files | `rg -n "(ProfileChatTab\|conversationController\|bargeInDetector)(\.tsx?)?\?raw" ui/src` | 7 files, all `ProfileChatTab.tsx?raw`; the strings that touch changed regions are listed in §5 | yes |
| 10 | No existing test counts the view mock's tap handlers | `rg -n "handlers\.size\|pcm\.handlers" ui/src -g '**/__tests__/**'` | `pressStop:484` (filters on `onSpeechStart`), `:509` (clear); the 2a capture test's own mock (`:228,236,303`); `transformersStt.bf301` (its own tap mock, for a module this slice does not change); `voiceE2E.*` (controller factory-mocked) | yes |
| 11 | The open mic transcribes with the local model only | `rg -n "armWhisperStt\|startListening\|speechInput" ui/src/audio/conversationController.ts` | `:54` (import of `armTransformersStt as armWhisperStt`), `:430,484,499` (arms); no `startListening`, no `speechInput` | yes |
| 12 | A call arm's release timer starts only after a submit or a hold | `rg -n "_enterSilencePending\(" ui/src/audio/conversationController.ts` | `:585` (after a submit), `:643` (a hold), `:672` (`markAgentReplyComplete`, only from `agent_speaking`, which only the 1:1 fetch path sets: row 4), `:679` (definition), `:730` (refresh, only in `silence_pending` with a timer running) | yes |
| 13 | The view's send path calls no controller function, so ending an arm does not drop a call reply on its way | `grep -n "armConversationMode\|markAgentReplyComplete" ui/src/components/profile/ProfileChatTab.tsx` (`disarmConversationMode` matches the first name) | `:32-34` (imports), `:748-749` (comment), `:2409,2420,2427,2433,2495,2530,2531,2567,2577,2606,2625,2675`: all after `sendText` ends at `:2389` (it starts at `:1909`) | yes |

Sources:
- [LiveKit turn-handling options](https://docs.livekit.io/reference/agents/turn-handling-options/)
- [LiveKit adaptive interruption handling](https://docs.livekit.io/agents/logic/turns/adaptive-interruption-handling/)
- [LiveKit turn-taking tuning](https://docs.livekit.io/agents/logic/turns/tuning/)
- [Pipecat Silero VAD analyzer](https://docs.pipecat.ai/api-reference/server/utilities/audio/silero-vad-analyzer.md)

## Build notes

Written at M3 on 2026-12-19 from the tree at `b5ed500ed` (branch `fix/bf-1025-s2b2-auto-barge-in-20261219`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree.

### What was built

- `a8d0e301a` BF-1025 slice 2b-2: the build prompt (speaking over the agent in a 1:1 call stops it, each barge-in episode logs one line, and the HXI reads conversation_barge_in_enabled)
- `91a969a51` BF-1025 slice 2b-2, M1: the three test files (red first on the base)
- `fc278ab36` BF-1025 slice 2b-2, M2: the production blocks (the detector's episode record, the controller's report from the view and its episode line, the view's report and stop)
- `4aeed5320` BF-1025 slice 2b-2: the contract takes the Architect's ruling on review round 1 (section 3a's repair blocks, rows R43 to R53, the 45 s limit and the live check's hints)
- `5517c6672` BF-1025 slice 2b-2, R1 tests: D2 with frames inside a cooldown, D3 with the once-per-page warning, the new D4, and S8 with a spy (the test blocks of section 3a)
- `03d8deea8` BF-1025 slice 2b-2, R1 production: a failed onEpisode observer is warned once per page, and two doc lines of bargeInDetector.ts (blocks BD-R1 to BD-R4 of section 3a)
- `62c02546e` BF-1025 slice 2b-2: the contract takes the Architect's ruling on review round 2 (section 3b's three comment blocks, section 2.4's playback chunks, the procedure for reading a missed line)
- `bfebeefba` BF-1025 slice 2b-2, R2 production: three comment-only blocks of bargeInDetector.ts say what the code does (blocks BD-S1 to BD-S3 of section 3b)
- `db0fc618a` BF-1025 slice 2b-2: the contract takes the Architect's round-three ruling (rescope: nine pairs for R3-1 to R3-6, the contract only, no fourth review round)

The base of this change is `4c2ec981d` (BF-1090's tip merged into slice 2b-1's reviewed head), so the lists below show this change's own files. `git diff --name-status 4c2ec981d b5ed500ed -- ui`, at `b5ed500ed`:

```
M	ui/src/__tests__/BargeInDetector.test.ts
A	ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts
M	ui/src/audio/bargeInDetector.ts
M	ui/src/audio/conversationController.ts
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

`git diff --numstat 4c2ec981d b5ed500ed -- ui`, at `b5ed500ed`:

```
105	1	ui/src/__tests__/BargeInDetector.test.ts
301	0	ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts
73	4	ui/src/audio/bargeInDetector.ts
75	9	ui/src/audio/conversationController.ts
42	9	ui/src/components/profile/ProfileChatTab.tsx
172	0	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

The six files are the contract's blocks, in three stages. The orchestrator's script `check_blocks_bf1025s2b2_r1.py` (not in the repository) applied sections 3 and 4 to the base's files (candidate 1), then section 3a (the round-1 repair: candidate 2) and section 3b (the round-2 repair, three comment blocks: candidate 3), asserting that each SEARCH occurs once at its step and that each `old` line of section 6 occurs once in the final text. The sha256 of each file at the three candidates (from `git archive <commit> <path>`, which applies the working-tree line endings, by the orchestrator's script `stage_hashes_s2b2.py`, not in the repository; the same values hold at `b5ed500ed`, whose `ui` tree is `64120aef72a6c41d328ac07e10b92d794fe13362`):

| File | Candidate 1 (M1 and M2) | Candidate 2 (R1) | Candidate 3 (R2) |
|---|---|---|---|
| `bargeInDetector.ts` | `951916DB6021D21E99655CF5FC60DC2EA705BF69C5251F35D6D1DCC136B54702` | `58603335635582A28C86E88AC730760D61A0D9FD47187B67BC64E4010990E586` | `E39BC68E6D3DF3C5F2CBE9324569339D4AC565F74A6F51129EC3885331A6C8AF` |
| `conversationController.ts` | `522BA3C0A733A77D8E09B705F097071C66265F7FB4EC77C8851543A332B16E7A` | same | same |
| `ProfileChatTab.tsx` | `480231C49DF60A18305CBBEA59628B800A2C1E1B63A0601711CB3B20AEBCAC65` | same | same |
| `BargeInDetector.test.ts` | `CAB571BD1017D59B2038C0856F4B65370A90867BE459D43147E205DF14A96243` | `132F6B715AB4D1DBFD316D00F6502FC81E63DD561FB165D2E0F79D929FA2D73B` | same |
| `conversationController.bargeIn.bf1025s2b2.test.ts` | `18A7612FFFDAD251A93547168FE2417A7FC82B6C2318E8D771B8379592CB689B` | `73BBF627FA84A65E84498FD7C12C0B01562BEAC2CF1BCF6D893257393B0FA930` | same |
| `ProfileChatTab.pressStop.bf1025s2a.test.tsx` | `63F28E8477F8ACA5C3B70335F00A97C9B65E58AB250696FF3BA9F7A42F3DB8E7` | same | same |

Candidate 1 is `fc278ab36` (M1 `91a969a51`, M2 `fc278ab36`), candidate 2 is `03d8deea8` (R1 tests `5517c6672`, R1 production `03d8deea8`) and candidate 3 is `bfebeefba` (R2: three comment blocks, whose 16 changed lines all start, after their white space, with `*` or `//`). The contract's commits `4aeed5320`, `62c02546e` and `db0fc618a` change no code.

### Red first (M1), the focused sets (M2) and the repairs (R1, R2)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines and the ids of the failing cases, read from the saved logs by the orchestrator's script `redfirst_s2b2.py`, not in the repository):

| Run (label) | What was run | `Test Files` | `Tests` | Red cases |
|---|---|---|---|---|
| `m1-2b2-baseA` | Run A (the audio and recovery files of the contract's section 7 that exist before this change: 11 of its 12) on the unedited tree | 11 passed (11) | 147 passed (147) | none |
| `m1-2b2-baseB` | Run B (the nine view files of section 7) on the unedited tree | 9 passed (9) | 148 passed (148) | none |
| `m1-2b2-red` | M1: the three test files of section 4 with the tests applied and no production block | 3 failed (3) | 17 failed, 48 passed (65) | B1, B2, B3, B4, B7, B8, D1, D2, D3, S1, S2, S3, S4, S5, S6, S8, S9 |
| `m2-2b2-runA` | M2: Run A with the production blocks (candidate 1, `fc278ab36`) | 12 passed (12) | 159 passed (159) | none |
| `m2-2b2-runB` | M2: Run B with the production blocks (candidate 1) | 9 passed (9) | 157 passed (157) | none |
| `r1-2b2-red` | M1r: the repair's test blocks (T1-R1 to T1-R4, T2-R1) on candidate 1, no production block (the two files T1 and T2) | 1 failed, 1 passed (2) | 1 failed, 22 passed (23) | D3 |
| `r1-2b2-runA` | M2r: Run A with the repair's production blocks (candidate 2, `03d8deea8`) | 12 passed (12) | 160 passed (160) | none |
| `r1-2b2-runB` | M2r: Run B (candidate 2) | 9 passed (9) | 157 passed (157) | none |
| `r2-2b2-runA` | M2r2: Run A with the round-2 comment blocks (candidate 3, `bfebeefba`) | 12 passed (12) | 160 passed (160) | none |

The 17 red cases of `m1-2b2-red` are the cases that section 4's red-first table lists for the tests as they stood at M1 (D4 came with the repair); S7, B5, B6 and B8[false] were green, as the table says, and all 44 existing cases stayed green. The first failing assertion of each red case, from the Builder's report: D1 and D2 `expected [] to deeply equal [ ... ]` (the detector never reported an episode); D3 `expected "vi.fn()" to be called 1 times, but got 0 times`; S1 to S5, S8 and S9 `TypeError: ... agentSpeaking is not a function`; S6 `expected 1 to be 2`; B1 `expected 1 to be 2`; B2 and B8[unset] `expected [] to have a length of 1 but got +0` (no episode line); B3, B4 and B7 `expected "vi.fn()" to be called 1 times, but got 0 times` (nothing stopped the reply). The repair's red-first run `r1-2b2-red` (the repair's test blocks on candidate 1, no production block) has D3 red alone (`_resetBargeInDetectorForTests` is not a function) and D2, D4 and S8 green, as section 4's second table says.

Console lines in the existing tests' output, as commands and their printed output (section 7's rule; the Builder's own report said 51 and 156, which review round 1 found to be wrong): `rg -c "BF-1025 barge-in path=" m2-2b2-runA-20261219-142023.out.txt` prints 17 and `rg -c "BF-1025 barge-in path=" m2-2b2-runB-20261219-142057.out.txt` prints 52; the logs of R1's runs (`r1-2b2-runA-20261219-154539.out.txt`, `r1-2b2-runB-20261219-154614.out.txt`) print 17 and 52 and the log of R2's Run A (`r2-2b2-runA-20261219-163643.out.txt`) prints 17.

### Campaign of record

Each run is `tools/run_bf1025s2b2_rows.py` (the orchestrator's script, not in the repository) calling the guarded wrapper once on the test file of the row's named case, with the row's scratch edit (section 6) applied to its production file; the script asserts the sha256 of the three production files before it starts, and each scratch edit was reverted by restoring the file's bytes and comparing the sha256. A kill counts only when it comes from the case the row names. The baseline runs the three test files of section 4. The record of the 54 runs merges three campaigns by the rule of section 7 (a production file whose sha256 changed has its rows re-run; the other rows keep the campaign of record), by the orchestrator's script `campaign_s2b2_final.py` (not in the repository), and the last column names the candidate each run was made on: the baseline and the 22 rows that mutate `bargeInDetector.ts` (R1 to R11 and R43 to R53) on candidate 3, R19 on candidate 2 (its named case S8 changed in round 1), and R12 to R42 except R19 on candidate 1 (`conversationController.ts` and `ProfileChatTab.tsx` have the same sha256 at all three candidates, as does the view's test file; the controller's test file changed in round 1 in S8 only).

| Run | File | Named case | `Tests` line | Cases that failed (named case in bold) | Tree |
|---|---|---|---|---|---|
| BASE | none | - | 66 passed (66) | none | `bfebeefba` |
| R1 | bargeInDetector.ts | D1 | 3 failed, 11 passed (14) | **D1**, D2, D4 | `bfebeefba` |
| R2 | bargeInDetector.ts | D1 | 3 failed, 11 passed (14) | **D1**, D2, D4 | `bfebeefba` |
| R3 | bargeInDetector.ts | D1 | 2 failed, 12 passed (14) | **D1**, D2 | `bfebeefba` |
| R4 | bargeInDetector.ts | D2 | 3 failed, 11 passed (14) | **D2**, D4 | `bfebeefba` |
| R5 | bargeInDetector.ts | D1 | 2 failed, 12 passed (14) | **D1**, D2 | `bfebeefba` |
| R6 | bargeInDetector.ts | D1 | 2 failed, 12 passed (14) | **D1**, D2 | `bfebeefba` |
| R7 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R8 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R9 | bargeInDetector.ts | D1 | 1 failed, 13 passed (14) | **D1** | `bfebeefba` |
| R10 | bargeInDetector.ts | D3 | 1 failed, 13 passed (14) | **D3** | `bfebeefba` |
| R11 | bargeInDetector.ts | D1 | 4 failed, 10 passed (14) | **D1**, D2, D3, D4 | `bfebeefba` |
| R12 | conversationController.ts | S1 | 6 failed, 3 passed (9) | **S1**, S2, S5, S6, S8, S9 | `fc278ab36` |
| R13 | conversationController.ts | S4 | 1 failed, 8 passed (9) | **S4** | `fc278ab36` |
| R14 | conversationController.ts | S1 | 6 failed, 3 passed (9) | **S1**, S2, S5, S6, S8, S9 | `fc278ab36` |
| R15 | conversationController.ts | S7 | 1 failed, 8 passed (9) | **S7** | `fc278ab36` |
| R16 | conversationController.ts | S1 | 6 failed, 3 passed (9) | **S1**, S2, S5, S6, S8, S9 | `fc278ab36` |
| R17 | conversationController.ts | S2 | 2 failed, 7 passed (9) | **S2**, S9 | `fc278ab36` |
| R18 | conversationController.ts | S1 | 2 failed, 7 passed (9) | **S1**, S8 | `fc278ab36` |
| R19 | conversationController.ts | S8 | 3 failed, 6 passed (9) | S1, S6, **S8** | `03d8deea8` |
| R20 | conversationController.ts | S6 | 1 failed, 8 passed (9) | **S6** | `fc278ab36` |
| R21 | conversationController.ts | S5 | 2 failed, 7 passed (9) | **S5**, S9 | `fc278ab36` |
| R22 | conversationController.ts | S4 | 1 failed, 8 passed (9) | **S4** | `fc278ab36` |
| R23 | conversationController.ts | S9 | 1 failed, 8 passed (9) | **S9** | `fc278ab36` |
| R24 | conversationController.ts | S1 | 6 failed, 3 passed (9) | **S1**, S2, S4, S5, S8, S9 | `fc278ab36` |
| R25 | conversationController.ts | S1 | 5 failed, 4 passed (9) | **S1**, S2, S4, S5, S8 | `fc278ab36` |
| R26 | conversationController.ts | S2 | 1 failed, 8 passed (9) | **S2** | `fc278ab36` |
| R27 | conversationController.ts | S2 | 1 failed, 8 passed (9) | **S2** | `fc278ab36` |
| R28 | conversationController.ts | S1 | 3 failed, 6 passed (9) | **S1**, S2, S8 | `fc278ab36` |
| R29 | conversationController.ts | S1 | 3 failed, 6 passed (9) | **S1**, S2, S8 | `fc278ab36` |
| R30 | conversationController.ts | S3 | 1 failed, 8 passed (9) | **S3** | `fc278ab36` |
| R31 | ProfileChatTab.tsx | B8[unset] | 6 failed, 37 passed (43) | B1, B2, B3, B4, B7, **B8** | `fc278ab36` |
| R32 | ProfileChatTab.tsx | B5 | 2 failed, 41 passed (43) | **B5**, B8 | `fc278ab36` |
| R33 | ProfileChatTab.tsx | B5 | 1 failed, 42 passed (43) | **B5** | `fc278ab36` |
| R34 | ProfileChatTab.tsx | B8[false] | 1 failed, 42 passed (43) | **B8** | `fc278ab36` |
| R35 | ProfileChatTab.tsx | B1 | 4 failed, 39 passed (43) | **B1**, B3, B4, B7 | `fc278ab36` |
| R36 | ProfileChatTab.tsx | B1 | 4 failed, 39 passed (43) | **B1**, B3, B4, B7 | `fc278ab36` |
| R37 | ProfileChatTab.tsx | B3 | 1 failed, 42 passed (43) | **B3** | `fc278ab36` |
| R38 | ProfileChatTab.tsx | P4 | 1 failed, 42 passed (43) | **P4** | `fc278ab36` |
| R39 | ProfileChatTab.tsx | B6 | 1 failed, 42 passed (43) | **B6** | `fc278ab36` |
| R40 | ProfileChatTab.tsx | B1 | 4 failed, 39 passed (43) | **B1**, B2, B3, B4 | `fc278ab36` |
| R41 | ProfileChatTab.tsx | B7 | 1 failed, 42 passed (43) | **B7** | `fc278ab36` |
| R42 | ProfileChatTab.tsx | B7 | 1 failed, 42 passed (43) | **B7** | `fc278ab36` |
| R43 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R44 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R45 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R46 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R47 | bargeInDetector.ts | D2 | 1 failed, 13 passed (14) | **D2** | `bfebeefba` |
| R48 | bargeInDetector.ts | D3 | 1 failed, 13 passed (14) | **D3** | `bfebeefba` |
| R49 | bargeInDetector.ts | D3 | 1 failed, 13 passed (14) | **D3** | `bfebeefba` |
| R50 | bargeInDetector.ts | D3 | 1 failed, 13 passed (14) | **D3** | `bfebeefba` |
| R51 | bargeInDetector.ts | D3 | 1 failed, 13 passed (14) | **D3** | `bfebeefba` |
| R52 | bargeInDetector.ts | D3 | 1 failed, 13 passed (14) | **D3** | `bfebeefba` |
| R53 | bargeInDetector.ts | D4 | 1 failed, 13 passed (14) | **D4** | `bfebeefba` |

Restore failures: 0 (each run restored the file's bytes and compared the sha256).

### Supplementary probes

Section 6 names two supplementary probes for the body of `openSpeechGate` (no row pins its lines): X1 removes `ttsActiveRef.current = false;` and X2 removes `setTtsActive(false);`, each inside `openSpeechGate` only, and runs T3, the view's test file, to record the failing cases. They were run by the orchestrator's script `run_probes_s2b2.py` (not in the repository: the same guarded wrapper, the scratch edit, restored by bytes and checked by sha256) on candidate 1; the two files they touch have the same sha256 at all three candidates (table above). The probes are not rows of the campaign of record.

| Probe | Scratch edit | `Tests` line | Cases that failed |
|---|---|---|---|
| X1 | `ttsActiveRef.current = false;` removed inside `openSpeechGate` only | 2 failed, 41 passed (43) | B3, P4 |
| X2 | `setTtsActive(false);` removed inside `openSpeechGate` only | 2 failed, 41 passed (43) | B3, P4 |

### Type check and the whole UI suite

`npx tsc -b`, through the guarded wrapper, at `b5ed500ed` (`ui` tree `64120aef72a6c41d328ac07e10b92d794fe13362`): exit 0 in 24.3 s through the guarded wrapper with no gate running (peak tree memory 1,394 MB); the same command on the tree of `db0fc618a` (the same `ui` tree), while a gate was running, exited 0 in 37.1 s

The whole UI suite (`npx vitest run --maxWorkers=2 --cache=false` through the capped runner), on the tree of `db0fc618a` (the last commit before the merge of `origin/main`; its `ui` tree, `64120aef72a6c41d328ac07e10b92d794fe13362`, is the one of `b5ed500ed`): `Test Files` 561 passed (561), `Tests` 6698 passed | 1 skipped (6699), exit 0 in 626.8 s (vitest's own `Duration` 621.63 s; 900 s wall limit, 2 workers) with a peak tree memory of 2,554 MB (6 MB under the 2,560 MB cap), and the operator's archive file unchanged by the run (BF-1089's check). The batch's suite (560 files, 6676 tests, peak 2,534 MB) was run on 12-19 on the batch merge; this slice adds one test file and 22 cases.

### Review

Round 1 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the whole candidate 1, a read-only review that ran no test, 28 minutes) returned NOT READY with `Size findings: 0` and nine findings; the Architect ruled on every finding in a read-only consult (`Design: holds`; no decision for the Captain). The repair is the contract's commit `4aeed5320` (section 3a and the amendments), R1's tests `5517c6672` and R1's production `03d8deea8`.

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| F1 | P2 | The report ends at BF-655's 45 s ceiling even while speech continues | The rule is kept (a separate report was rejected) and stated once, in section 2.4, with BF-918's 5 s gap; the limit is recorded for #2034 (F-a) |
| F2 | P2, introduced by the contract's claim | `replyActive === false` does not guarantee immediate delivery (BF-1088's hold) | Section 2.4: held speech joins the barge-in words and both go after the quiet window |
| F3 | P2 | The live-check fields could not name the blocking threshold | Section 12's hints (round 1), then a six-row first-match procedure (round 2, N2 and N3) |
| F4 | P2, a test defect | S8 did not prove that its throwing observer ran | S8 uses a spy that throws and asserts its results |
| F5 | P2 | No assertion covered frames inside a cooldown | D2 sends two frames inside its cooldown |
| F6 | P2, injected-only | The Tier-2 catch around `onEpisode` was silent | One warning per page, a test hook, and D3; the other silent AD-760 catches (`onBargeIn`, `unsub`) are recorded for #2034 (F-b) |
| F7 | P3 | `peakDbfs` was not always the highest level (it starts at -120) | The doc line says it is held at -120 or above; D4 |
| F8 | P3, introduced by the contract's claim | The 240 ms cutoff is a frame count, not a timed boundary | Section 2.6 says 8 qualifying frames after the attach |
| F9 | P3, not a code regression | The console-line counts in the orchestrator's review brief contradicted the saved outputs | Corrected; the counts are given above as commands |

Round 2 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta from candidate 1 to candidate 2, 24 minutes) returned NOT READY with `Size findings: 0`: six findings and one evidence correction, all about the text and comments that round 1's repair added, none about what the code does (D2's and D3's traces and all 53 rows held). The Architect ruled in a read-only consult (`Design: holds`; no decision for the Captain). The repair is the contract's commit `62c02546e` (section 3b, the amendments to sections 2.4, 2.5 and 7 to 15) and R2 `bfebeefba` (three comment blocks).

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| N1 | P2 | Pipelining does not guarantee that a minute-long answer stays monitored | Section 2.4 states, once and per playback chunk, when the report ends; prerequisite 8 and A1 refer to it |
| N2 | P2 | The hints read the line with conditions it does not have | Section 12's hints are a six-row first-match procedure, each row with what the record means and what the Captain does |
| N3 | P2 | A zero-input miss still decided that 2b-3 is built | Only a threshold row builds 2b-3; missing input or an inconclusive line goes to the Architect after one repeat |
| N4 | P2, injected-only | The warning's content-free claim was not enforced | The warning keeps passing the thrown value, and the claim says what the code guarantees (fixed text; the record handed to the observer is numbers and one boolean) |
| N5 | P3 | "Every field counts each scored frame" was false | Section 2.5 and a comment say which fields take a frame inside a cooldown |
| N6 | P3, injected-only | The docblock denied the module-global warning flag | The docblock names the flag as shared |
| E1 | P3, evidence | The brief's "every section 15 anchor holds on candidate 2" was false | Section 15 labels the candidate-1 table and adds a candidate-2 table |

Round 3 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta from candidate 2 to candidate 3, 18 minutes) returned NOT READY with `Size findings: 0`: six findings (three P2, three P3), all in the contract's prose that round 2's repair added; the code, the three comment blocks and section 2.5 held, N3 to N6 were resolved, and no shared contract changed. At the round-three brake the Architect decided, in a read-only consult (`Design: holds`; nothing for the Captain), to **rescope with no fourth review round**: the code and tests land as candidate 3, and the contract takes nine edits that only narrow or delete wording (commit `db0fc618a`; the orchestrator's check found each old text once, each new text once, only the contract changed and the detector's sha256 unchanged).

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| R3-1 | P2 | Prerequisite 8 still promised that a long answer stays listened to | The promise is deleted: a reply cut into several pieces plays as several chunks, which does not ensure the whole answer is listened to |
| R3-2 | P2 | The procedure asserted timing the record does not hold ("began again", "ended while he spoke") | A line before his words means an episode ended, and the record does not show whether a detector listened while he spoke; row 6 asks for both lines |
| R3-3 | P2 | Not every playback failure invokes the browser fallback | Section 2.4 says some failures have the browser speak the piece and others (an audio `'error'` after the start) end it with no browser speech |
| R3-4 | P3 | The "sole" report-end rule omitted the view's cleanup and the controller's teardown | The rule is the view's report; the cleanup is named as a further opening of the gate and the teardown as a further end of the episode |
| R3-5 | P3 | Row 2 read the clamped peak as the loudest level | Row 2 says the peak is held at -120 or above |
| R3-6 | P3 | The cumulative anchor shifts of section 15 were wrong | The six measured pairs and the command that prints them |

### Departures

1. The M1 and M2 Builder reported 51 and 156 console lines in Run A and Run B; the saved logs hold 17 and 52 (the commands above). Review round 1 found it (F9) and the orchestrator's brief was corrected.
2. The guarded wrapper's refusals, during gates, read `refused: only N MB of physical memory is free (limit 6,144 MB)` (an exception), not a line starting `REFUSED`; the Builders waited 60 s and retried, and the orchestrator's script treats both forms as a refusal.
3. The comments `(R25)` in `ProfileChatTab.tsx` and the pressStop test mean BF-918's R25 (section 2.4 and the existing file say so), and section 6 also has a row R25; the text was applied unchanged.
4. Two readings of the brake ruling's text (commit `db0fc618a`): prerequisite 8 says "With the field true" where the ruling says "With it", and the census command of section 15 is written with `rg -n` where the ruling says `grep -n -E` (grep is not on the host).
5. The campaign of record merges runs on three candidates by the rule of section 7 (the last column of the table).

### Findings recorded

1. Run A and Run B of section 7 pass on candidate 3 (the Builders' runs above: Run A 12 files and 160 cases at R2; Run B 9 files and 157 cases at R1, which R2 does not touch); the broad gate is reported in the pull request.
2. Filed on #2034 as checklist items with their evidence and a duplicate search: **F251** (comment 7880667906), BF-655's 45 s ceiling ends BF-300's gate, the echo gate and the report while a playback chunk longer than 45 s still plays (section 2.4, section 9; a candidate fix reads `expected_ms` from the `'start'` event); **F252** (comment 7880668781), the detector's silent AD-760 catches around `onBargeIn` and `unsub`; **F253** (comment 7880669285), a browser-spoken piece of a pipelined reply is not awaited (`_playPreparedSpeech` returns right after `_speakBrowserFallback`, `voice.ts:914-915`, `:1103-1104`, `:1111-1112`; the queue starts the next piece as soon as the previous one resolves, `voiceChunking.ts:80`), existing code that review round 3 found, a hypothesis from reading, to be reproduced first.
3. For slice 2c: the episode record has no end reason and no timestamp, so a `missed` line cannot say when or why its episode ended; consider adding an end reason when the record is posted.
