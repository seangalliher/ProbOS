# BF-1025 slice 2b-1 -- conversation mode's pause before sending is a per-browser setting, and a long pause says "Still listening..." (#1959)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Status:** ready to build on `origin/main` `cf1ffd30b`.
**Dependencies:** none. It shares no file with BF-1090 (`IntentSurface.tsx`) or with #1964 slice 4 (`transformersStt.ts`).
**Estimated tests:** §4.
**Save as:** `prompts/bf-1025-s2b1-conversation-pause.md`

## 0. Scope

**In scope (UI only):** the conversation-mode pause as a per-browser setting picked in the mic-mode menu, and the "Still listening..." cue.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`.
- `transformersStt.ts`, `IntentSurface.tsx`, `bargeInDetector.ts`, `useMeetingVoice.ts`, `voice.ts`.
- BF-316's 700 ms floor, the 5 s cap, BF-1088's hold and timing, the release time, `canListen`, `replyActive`.
- 2b-2 (automatic barge-in in calls), 2b-3 (calibration), 2b-4 (group-call barge-in), 2c and 2b-5 (server logging).

## 1. Problem (anchors in tree `cf1ffd30b`)

1. Slice 1 fixed conversation mode's pause at 1.5 s: `conversationController.ts:201`, passed to the tap at `:412`. Lesson pauses run longer, and the right value depends on the speaker, the microphone and the room. Nothing lets the Captain choose it.
2. While he pauses to think, nothing shows that the open mic is still waiting for the rest of his turn. The existing cues (`ProfileChatTab.tsx:2916-2927`) say nothing about a pause.

## 2. Solution (the rule is stated here only; every other mention refers to this section)

1. **The setting.** `ui/src/audio/conversationTuning.ts` (new, no imports):
   - holds `CONVERSATION_PAUSE_DEFAULT_MS = 1500`, `CONVERSATION_PAUSE_CHOICES_MS = [1000, 1500, 2000, 2500, 3000]` and the `localStorage` key `hxi_conversation_pause_ms`;
   - `getConversationPauseMs()` returns the stored value when it equals `String(ms)` of a choice, and the default otherwise, including when storage throws or does not exist;
   - `setConversationPauseMs(ms)` stores a choice and returns `true`; for anything else, or when the write throws, it returns `false` and stores nothing.
   - It has no imports because the `ProfileChatTab` tests that factory-mock the controller (Absence Verified, row 6) must still get the real default. So the default moves here from the controller, and `CONVERSATION_SPEECH_END_HANGOVER_MS` is removed.
2. **Margins.** Every choice lies inside the tap's bounds (700 ms floor, 5000 ms cap; `voiceActivity.ts:112-121`). The cue's 700 ms delay is below every choice, so a cue shows for 300 to 2300 ms of a full pause before the turn ends.
3. **The arm.** `ArmOptions.speechEndHangoverMs?: () => number`.
   - The controller's tap handler exposes `speechEndHangoverMs` as a getter that calls it. The tap reads it at each silent frame of a pause after the first, which only starts the silence clock (`voiceActivity.ts:225-227` in `cf1ffd30b`), so a pick applies at the next such frame without a re-arm.
   - If the getter is absent, throws or returns a non-finite value, the controller asks for `CONVERSATION_PAUSE_DEFAULT_MS`.
   - **A change mid-pause** is measured against the running pause at the next frame: if the pause has already run longer than the new value, the turn ends at that frame.
   - Press-to-talk does not arm the controller, so its local capture keeps the tap's 700 ms (the browser recognition fallback keeps a gap of its own).
4. **The pause events.** `PcmTapHandler.onPauseChange?(pausing, now)`:
   - `true` at the frame that starts the silence clock;
   - `false` at the frame of speech that resumes before the hangover runs out;
   - nothing at the end of speech (`onSpeechEnd` says that) or at a loop stop (`onLoopStopped` says that).
   - The tap's catch keeps a throwing observer from stopping the other subscribers or the speech boundaries, and reports it as §2.7 states.
   - The controller forwards these as `ArmOptions.onPause?(pausing)`, and also sends `false` from its `onSpeechEnd` and `onLoopStopped`, while the arm owns the controller (§2.7). So `false` can arrive when no pause is running.
5. **The cue.**
   - The view shows `Still listening...` (`data-testid="bf1025-still-listening"`, `role="status"`, styled like the existing cues) once `onPause(true)` has stood for `STILL_LISTENING_AFTER_MS` (700) with no `false` since.
   - It is not shown while `ttsActive` is true or `speakingAgentId` is set.
   - It clears on `onPause(false)`, when the controller tells the arm `'inactive'`, and in both arms' cleanup.
   - The cleanup line covers BF-918's R21, where the `'inactive'` notice is merged into a later one and never reaches the arm.
6. **The control.**
   - In Conversation mode, the mic-mode menu shows a `role="group"` named `Pause before sending`. It holds one `menuitemradio` button per choice, labelled `1 s`, `1.5 s`, `2 s`, `2.5 s` and `3 s`, with `data-testid="profile-chat-pause-<ms>"`.
   - The checked value is re-read from storage each time the menu opens.
   - A pick that is stored closes the menu (a refused one: §2.7). It is not in the arm effect's dependencies, so it never re-arms.
7. **Failures (review round 1).**
   - A pick the browser refuses to store (`setConversationPauseMs` returns `false`) keeps the menu open with the stored pick still checked, and the menu shows `Could not save the pause: this browser refused to store it.` (`role="alert"`, `data-testid="profile-chat-pause-save-failed"`) until it next closes or opens.
   - Each new catch reports with a `console.warn` line tagged `[voice] BF-1025:`. A refused write is reported at each refusal (a click). Unreadable storage, a throwing pause getter and a throwing pause observer are each reported once per page, because they run at each silent frame or each pause.
   - The controller forwards `onPause` while the arm owns the controller and drops it after. The tap tells a speech end and a loop stop from a copy of its subscribers (`voiceActivity.ts:569`, `:808` in `c88657eaa`), so a handler removed earlier in that copy is still called.

**Rejected:**
- A config field: the value belongs to one speaker and room.
- A grace window after the pause: the turn ends at the same moment, and it would add a "held but not pending" state to BF-1088.
- Re-arming on a pick: a re-arm drops held speech.
- A `<select>` inside the `role="menu"` popover: a menu holds menu items.
- Keeping the default in the controller: §2.1.
- Applying a refused pick in memory for the session: a second source of truth beside the storage that the arm's getter reads; the menu's notice tells the Captain instead.
- A tap-level `false` at the end of speech, the reopen flush and the stop: the controller's two forwarders cover those without touching BF-1022's or BF-1032's code.

## 3. The change

### 3.1 New file `ui/src/audio/conversationTuning.ts`

```ts
/**
 * BF-1025 S2b-1 (#1959): conversation mode's pause before sending, a per-browser setting.
 *
 * The pause is how long the Captain may stop speaking before conversation mode ends his turn. The right value
 * depends on the speaker, the microphone and the room, so it lives in this browser's localStorage, not in the
 * ship's configuration. The view passes ``getConversationPauseMs`` to the conversation controller's arms
 * (``ArmOptions.speechEndHangoverMs``); press-to-talk never reads it.
 *
 * No imports: the ProfileChatTab tests that replace the conversation controller with a factory mock still get
 * this module as it is (prompts/bf-1025-s2b1-conversation-pause.md, section 2).
 */

/** The pause when nothing valid is stored. Thinking pauses run 1 to 2 s; 1.5 s is #1959's upper value (BF-1025 S1). */
export const CONVERSATION_PAUSE_DEFAULT_MS = 1500;

/** The pauses the Captain can pick, in ms. Each lies inside the tap's bounds (700 ms floor, 5 s cap). */
export const CONVERSATION_PAUSE_CHOICES_MS: readonly number[] = [1000, 1500, 2000, 2500, 3000];

/** This browser's stored pick. */
export const CONVERSATION_PAUSE_STORAGE_KEY = 'hxi_conversation_pause_ms';

/** The stored pick when it is one of the choices written exactly as ``String(ms)``; otherwise the default. Read on
 *  every call: the controller reads it on each frame of a pause, so a pick applies at the next frame. */
export function getConversationPauseMs(): number {
  let stored: string | null;
  try {
    stored = localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY);
  } catch {
    return CONVERSATION_PAUSE_DEFAULT_MS; // Tier-2: storage that cannot be read, or none, keeps the default pause
  }
  const picked = CONVERSATION_PAUSE_CHOICES_MS.find((ms) => String(ms) === stored);
  return picked ?? CONVERSATION_PAUSE_DEFAULT_MS;
}

/** Stores ``ms`` as this browser's pick. False, with nothing stored, when ``ms`` is not one of the choices or the
 *  storage refuses the write. */
export function setConversationPauseMs(ms: number): boolean {
  if (!CONVERSATION_PAUSE_CHOICES_MS.includes(ms)) return false;
  try {
    localStorage.setItem(CONVERSATION_PAUSE_STORAGE_KEY, String(ms));
    return true;
  } catch {
    return false; // Tier-2: the pick is not kept, and the stored pause stays in force
  }
}
```

### 3.2 `ui/src/audio/voiceActivity.ts`

**VA-E1**
```
<<<<<<< SEARCH
  /** BF-1025 S1 (#1959): the sustained silence (ms) this subscriber needs before ``onSpeechEnd``.
   *  The end of speech is one event for every subscriber, so the tap waits for the longest any
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. */
  speechEndHangoverMs?: number;
=======
  /** BF-1025 S1 (#1959): the sustained silence (ms) this subscriber needs before ``onSpeechEnd``.
   *  The end of speech is one event for every subscriber, so the tap waits for the longest any
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. BF-1025 S2b-1: read
   *  on each frame of a pause, so a getter's change applies at the next frame. */
  speechEndHangoverMs?: number;
  /** BF-1025 S2b-1 (#1959): ``true`` at the frame that starts the silence clock (a pause in speech began);
   *  ``false`` at the frame of speech that resumes before the pause reaches the hangover. A pause that reaches
   *  the hangover ends with ``onSpeechEnd``, and a stopped loop with ``onLoopStopped``: neither tells ``false``. */
  onPauseChange?(pausing: boolean, now: number): void;
>>>>>>> REPLACE
```

**VA-E2**
```
<<<<<<< SEARCH
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
}
=======
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
}

/** BF-1025 S2b-1 (#1959): tells every subscriber that a pause in speech began or ended (``onPauseChange``). */
function _tellPause(loop: LoopState, pausing: boolean, now: number): void {
  for (const handler of _pcmSubscribers) {
    if (_loopStale(loop)) return;
    try {
      handler.onPauseChange?.(pausing, now);
    } catch {
      // Tier-2: an observer of pauses cannot change the speech boundaries.
    }
  }
}
>>>>>>> REPLACE
```

**VA-E3**
```
<<<<<<< SEARCH
      // pass without ending the utterance.
      loop.tapSilenceStartAt = null;
    } else if (!aboveThreshold && loop.tapSpeaking) {
      // BF-316: don't fire onSpeechEnd until the silence has been
      // sustained for SILENCE_HANGOVER_MS. The first sub-threshold
      // frame just starts the clock.
      if (loop.tapSilenceStartAt === null) {
        loop.tapSilenceStartAt = now;
      } else if (now - loop.tapSilenceStartAt >= _speechEndHangoverMs()) {
=======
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
>>>>>>> REPLACE
```
(A handler that stops the loop inside `_tellPause` is caught by the existing `if (_loopStale(loop)) return;` at `:241`.)

### 3.3 `ui/src/audio/conversationController.ts`

**CC-E1**
```
<<<<<<< SEARCH
import { stopSpeaking as _stopSpeaking } from './voice';
import { attachBargeInDetector as _attachBargeInDetector } from './bargeInDetector';
=======
import { stopSpeaking as _stopSpeaking } from './voice';
import { attachBargeInDetector as _attachBargeInDetector } from './bargeInDetector';
import { CONVERSATION_PAUSE_DEFAULT_MS } from './conversationTuning';
>>>>>>> REPLACE
```

**CC-E2**
```
<<<<<<< SEARCH
  /** BF-1025 S2a (#1959): called once per arm with this arm's ``OpenMicCapture``. An observer that throws does
   *  not stop the arm. */
  onCapture?: (capture: OpenMicCapture) => void;
  /** Defaults; tests override. */
=======
  /** BF-1025 S2a (#1959): called once per arm with this arm's ``OpenMicCapture``. An observer that throws does
   *  not stop the arm. */
  onCapture?: (capture: OpenMicCapture) => void;
  /** BF-1025 S2b-1 (#1959): the end-of-speech pause (ms) this arm asks the voice-activity tap for. The tap reads it
   *  on each frame of a pause, so a change applies at the next frame without a re-arm, and bounds it (BF-316's
   *  700 ms floor, the 5 s cap). CONVERSATION_PAUSE_DEFAULT_MS when omitted, when it throws, or when it returns
   *  anything but a finite number. */
  speechEndHangoverMs?: () => number;
  /** BF-1025 S2b-1 (#1959): ``true`` when a pause in the Captain's speech begins; ``false`` when speech resumes, when
   *  the speech ends and when the voice-activity loop stops, so ``false`` can come with no pause running. Heard while
   *  this arm's tap subscription lasts; the tap's Tier-2 catch keeps an observer that throws from stopping it. */
  onPause?: (pausing: boolean) => void;
  /** Defaults; tests override. */
>>>>>>> REPLACE
```

**CC-E3**
```
<<<<<<< SEARCH
/** BF-1025 S1 (#1959): conversation mode ends the Captain's turn after this much silence (BF-316's
 *  700 ms stays for press-to-talk). Thinking pauses run 1 to 2 s; 1.5 s is the issue's upper value. */
export const CONVERSATION_SPEECH_END_HANGOVER_MS = 1500;
/** BF-1025 S1: how often a call's release timer reads ``replyActive``. */
=======
/** BF-1025 S1: how often a call's release timer reads ``replyActive``. */
>>>>>>> REPLACE
```

**CC-E4**
```
<<<<<<< SEARCH
function _wireSubscriptionsAndListen(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  // STT.
=======
/** BF-1025 S2b-1 (#1959): the pause this arm asks the tap for: its ``speechEndHangoverMs`` when that returns a
 *  finite number, else CONVERSATION_PAUSE_DEFAULT_MS (conversationTuning.ts). */
function _askedPauseMs(owner: ControllerOwner): number {
  try {
    const value = owner.opts.speechEndHangoverMs?.();
    if (typeof value === 'number' && Number.isFinite(value)) return value;
  } catch {
    // Tier-2: a pause getter that throws keeps the default pause.
  }
  return CONVERSATION_PAUSE_DEFAULT_MS;
}

function _wireSubscriptionsAndListen(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  // STT.
>>>>>>> REPLACE
```

**CC-E5**
```
<<<<<<< SEARCH
    onSpeechStart: () => _onVadSpeechStart(owner),
    // BF-1025 S1: conversation mode waits 1.5 s of silence before ending the Captain's turn.
    speechEndHangoverMs: CONVERSATION_SPEECH_END_HANGOVER_MS,
    // onSpeechEnd not required — whisperStt's transcription pipeline
    // fires onTranscript when the utterance closes.
  };
=======
    onSpeechStart: () => _onVadSpeechStart(owner),
    // BF-1025 S1: conversation mode waits for the Captain's pause before ending his turn. S2b-1: the tap reads
    // this on each frame of a pause, so a pause picked while armed applies at the next frame.
    get speechEndHangoverMs(): number {
      return _askedPauseMs(owner);
    },
    // BF-1025 S2b-1 (#1959): ``ArmOptions.onPause``; the end of speech and a stopped loop end a pause too. The
    // transcript itself still comes from whisperStt's pipeline when the utterance closes.
    onPauseChange: (pausing: boolean) => owner.opts.onPause?.(pausing),
    onSpeechEnd: () => owner.opts.onPause?.(false),
    onLoopStopped: () => owner.opts.onPause?.(false),
  };
>>>>>>> REPLACE
```
(The SEARCH holds the file's U+2014 em dash in `required — whisperStt`.)

### 3.4 `ui/src/components/profile/ProfileChatTab.tsx`

**E1 (import)**
```
<<<<<<< SEARCH
  type ArmOptions,
  type OpenMicCapture,
} from '../../audio/conversationController';
=======
  type ArmOptions,
  type OpenMicCapture,
} from '../../audio/conversationController';
import {
  CONVERSATION_PAUSE_CHOICES_MS,
  getConversationPauseMs,
  setConversationPauseMs,
} from '../../audio/conversationTuning';
>>>>>>> REPLACE
```

**E2 (constant)**
```
<<<<<<< SEARCH
  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
}
=======
  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
}

/** BF-1025 S2b-1 (#1959): a pause in conversation mode shows "Still listening..." once it has run this long, so the
 *  cue does not flicker between words. Below every pause the mic-mode menu offers (conversationTuning.ts). */
const STILL_LISTENING_AFTER_MS = 700;
>>>>>>> REPLACE
```

**E3 (state and `notePause`)**
```
<<<<<<< SEARCH
  const [openMicEpoch, setOpenMicEpoch] = useState(0); // a press after a release arms the open mic again
=======
  const [openMicEpoch, setOpenMicEpoch] = useState(0); // a press after a release arms the open mic again
  // BF-1025 S2b-1 (#1959): the "Still listening..." cue, and the pause the mic-mode menu shows as picked (section 2).
  const [stillListening, setStillListening] = useState(false);
  const stillListeningTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [pausePickMs, setPausePickMs] = useState(getConversationPauseMs);
  const notePause = useCallback((pausing: boolean): void => {
    if (stillListeningTimerRef.current !== null) {
      clearTimeout(stillListeningTimerRef.current);
      stillListeningTimerRef.current = null;
    }
    setStillListening(false);
    if (!pausing) return;
    stillListeningTimerRef.current = setTimeout(() => {
      stillListeningTimerRef.current = null;
      setStillListening(true);
    }, STILL_LISTENING_AFTER_MS);
  }, []);
>>>>>>> REPLACE
```

**E4 (the menu re-reads the pause when it opens)**
```
<<<<<<< SEARCH
    setOpenMicReleased(false); // BF-1025 S2a: the cue belongs to the agent whose open mic was released (section 2)
  }, [agentId]);
=======
    setOpenMicReleased(false); // BF-1025 S2a: the cue belongs to the agent whose open mic was released (section 2)
  }, [agentId]);

  // BF-1025 S2b-1 (#1959): the mic-mode menu shows this browser's stored pause, read each time it opens.
  useEffect(() => {
    if (micMenuOpen) setPausePickMs(getConversationPauseMs());
  }, [micMenuOpen]);
>>>>>>> REPLACE
```

**E5 (call arm: options and `'inactive'`)**
```
<<<<<<< SEARCH
        onHeldTranscript: (text) => setHeldUtterance(text),
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
=======
        onHeldTranscript: (text) => setHeldUtterance(text),
        speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (call)
        onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (call)
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
          if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (call)
>>>>>>> REPLACE
```

**E6 (call arm cleanup)**
```
<<<<<<< SEARCH
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        disposeConversation();
=======
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (call)
        disposeConversation();
>>>>>>> REPLACE
```

**E7 (1:1 options)**
```
<<<<<<< SEARCH
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
      onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
=======
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
      onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (chat)
      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (chat)
>>>>>>> REPLACE
```

**E8 (1:1 `'inactive'`)**
```
<<<<<<< SEARCH
        if (state === 'inactive') retirePendingReplies();
        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released
=======
        if (state === 'inactive') retirePendingReplies();
        if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (chat)
        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released
>>>>>>> REPLACE
```

**E9 (1:1 cleanup and dependencies)**
```
<<<<<<< SEARCH
      retirePendingReplies();
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture]);
=======
      retirePendingReplies();
      notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (chat)
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture, notePause]);
>>>>>>> REPLACE
```

**E10 (the cue)**
```
<<<<<<< SEARCH
      {/* BF-1025 S2a (#1959): the controller ended the open mic; this view did not. A mic press arms it again. */}
      {openMicReleased && (
=======
      {/* BF-1025 S2b-1 (#1959): a pause in conversation mode has run STILL_LISTENING_AFTER_MS; the open mic waits for the rest of the turn. Not shown while speech plays. */}
      {stillListening && !ttsActive && speakingAgentId == null && (
        <div data-testid="bf1025-still-listening" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Still listening...
        </div>
      )}
      {/* BF-1025 S2a (#1959): the controller ended the open mic; this view did not. A mic press arms it again. */}
      {openMicReleased && (
>>>>>>> REPLACE
```

**E11 (the control)**
```
<<<<<<< SEARCH
                  Conversation mode
                </button>
              </div>
            )}
=======
                  Conversation mode
                </button>
                {micMode === 'conversation' && (
                  <div
                    role="group"
                    aria-label="Pause before sending"
                    style={{ borderTop: '1px solid rgba(240, 176, 96, 0.15)', paddingTop: 4 }}
                  >
                    <div aria-hidden="true" style={{ color: '#8a8a9a', fontSize: 11, padding: '4px 12px' }}>
                      Pause before sending
                    </div>
                    {CONVERSATION_PAUSE_CHOICES_MS.map((ms) => (
                      <button
                        key={ms}
                        type="button"
                        role="menuitemradio"
                        aria-checked={pausePickMs === ms}
                        data-testid={`profile-chat-pause-${ms}`}
                        onClick={() => {
                          setConversationPauseMs(ms);
                          setMicMenuOpen(false);
                        }}
                        style={{
                          width: '100%',
                          display: 'flex',
                          alignItems: 'center',
                          gap: 8,
                          textAlign: 'left',
                          background: 'transparent',
                          border: 'none',
                          color: '#e0dcd4',
                          padding: '6px 12px',
                          cursor: 'pointer',
                          fontSize: 12,
                        }}
                      >
                        <svg width="10" height="10" viewBox="0 0 16 16" fill="none"
                             stroke={pausePickMs === ms ? '#f0b060' : '#444459'}
                             strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M3 8.5L6.5 12 13 4" />
                        </svg>
                        {`${ms / 1000} s`}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
>>>>>>> REPLACE
```

## 3a. Round-1 repair blocks

The Architect's repair of review round 1 (2026-12-19). Apply the blocks in order to the files at `c88657eaa`, the candidate that sections 3 and 4 produce: the test blocks first (milestone R1's first run), then the production blocks.

**T1-R1** (the `voiceActivity.hangover.bf1025` test, F5: V3's title)
```
<<<<<<< SEARCH
  it('V3 the tap reads a subscriber hangover on each frame of a pause', async () => {
=======
  it('V3 the tap reads a subscriber hangover at each silent frame of a pause after the first', async () => {
>>>>>>> REPLACE
```

**T1-R2** (V4)
```
<<<<<<< SEARCH
    asked = 1000;
    await pump(SILENCE, 30); // the frame at 1530 ms, past the new 1000 ms
    expect(asker.ends).toBe(1);
  });
});
=======
    asked = 1000;
    await pump(SILENCE, 30); // the frame at 1530 ms, past the new 1000 ms
    expect(asker.ends).toBe(1);
  });

  // V4: a subscriber whose onPauseChange throws at each of three pause events.
  it('V4 an onPauseChange that throws is reported once, not at each pause', async () => {
    const OBSERVER_FAILED = '[voice] BF-1025: a pause observer of the voice-activity tap failed; the speech boundaries go on.';
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let thrown = 0;
    const thrower = subscribeRecorder();
    thrower.onPauseChange = () => { thrown += 1; throw new Error('a pause observer failed'); };
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    expect(thrown).toBe(3);
    expect(warn.mock.calls.filter(([message]) => message === OBSERVER_FAILED)).toHaveLength(1);
  });
});
>>>>>>> REPLACE
```

**T2-R1** (the `conversationController.hangover.bf1025` test, import)
```
<<<<<<< SEARCH
  getConversationPauseMs,
  setConversationPauseMs,
} from '../conversationTuning';
=======
  getConversationPauseMs,
  setConversationPauseMs,
  _resetConversationTuningForTests,
} from '../conversationTuning';
>>>>>>> REPLACE
```

**T2-R2**
```
<<<<<<< SEARCH
  _resetArbiter();
  localStorage.clear();
  level = SILENCE;
=======
  _resetArbiter();
  localStorage.clear();
  _resetConversationTuningForTests();
  level = SILENCE;
>>>>>>> REPLACE
```

**T2-R3** (K8, K9, K10)
```
<<<<<<< SEARCH
      ends += 1;
      expect(probe.ends, label).toBe(ends);
    }
  });
});
=======
      ends += 1;
      expect(probe.ends, label).toBe(ends);
    }
  });

  // K8: a subscriber that subscribed before the arm disarms the controller when the loop stops, mid-pause.
  it('K8 an arm that ends while a loop stop is told hears no pause end from that stop', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    let disarms = 0;
    const disarmer: PcmTapHandler = {
      onFrame: () => undefined,
      onLoopStopped: () => { disarms += 1; disarmConversationMode(); },
    };
    subscribePcm(disarmer);
    const heard: boolean[] = [];
    armWithPause((pausing) => { heard.push(pausing); });
    expect(_peekPcmSubscriberCount()).toBe(2);
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    expect(heard).toEqual([true]);

    stopVoiceActivity();
    expect(disarms).toBe(1);
    expect(getConversationState()).toBe('inactive');
    expect(_peekPcmSubscriberCount()).toBe(1);
    expect(heard).toEqual([true]);
  });

  // K9: a stored 2 s pause; storage that refuses writes, then storage that cannot be read, each tried three times.
  it('K9 the pause store warns at each refused write and once for unreadable storage', () => {
    const WRITE_REFUSED = '[voice] BF-1025: this browser refused to store the pause before sending; the stored pause stays in force.';
    const READ_FAILED = '[voice] BF-1025: the stored pause before sending could not be read; conversation mode uses the default pause.';
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const said = (text: string): number => warn.mock.calls.filter(([message]) => message === text).length;
    expect(setConversationPauseMs(2000)).toBe(true);
    expect(said(WRITE_REFUSED)).toBe(0);

    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    for (let i = 0; i < 3; i += 1) expect(setConversationPauseMs(3000)).toBe(false);
    expect(said(WRITE_REFUSED)).toBe(3);
    expect(getConversationPauseMs()).toBe(2000);
    expect(said(READ_FAILED)).toBe(0);

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied'); });
    for (let i = 0; i < 3; i += 1) expect(getConversationPauseMs()).toBe(1500);
    expect(said(READ_FAILED)).toBe(1);
  });

  // K10: an arm whose pause getter throws at each silent frame of a 1.5 s pause.
  it('K10 a pause getter that throws is reported once, not at each frame', async () => {
    const GETTER_FAILED = '[voice] BF-1025: the pause getter of a conversation arm failed; the arm keeps the default pause.';
    await expect(startVoiceActivity()).resolves.toBe(true);
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let reads = 0;
    armConversationMode({
      agentId: 'seam-agent',
      submitTranscript: async () => undefined,
      speechEndHangoverMs: () => { reads += 1; throw new Error('the pause store failed'); },
    });
    expect(getConversationState()).toBe('listening');
    const probe = subscribeProbe();
    await pump(SPEECH, 300);
    await pump(SILENCE, 1530); // frames at 0..1500 ms: the speech ends at 1500
    expect(probe.ends).toBe(1);
    expect(reads).toBeGreaterThan(1);
    expect(warn.mock.calls.filter(([message]) => message === GETTER_FAILED)).toHaveLength(1);
  });
});
>>>>>>> REPLACE
```

**T4-R1** (the `ProfileChatTab.pressStop.bf1025s2a` test, F2: the double respects the real hook's gate)
```
<<<<<<< SEARCH
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: meeting.speaking,
  }),
}));
=======
vi.mock('../../../audio/useMeetingVoice', () => ({
  // Like the real hook, no crew member speaks outside an active meeting (useMeetingVoice.ts:121-124 settles such a batch at once).
  useMeetingVoice: (opts: { meetingActive: boolean }) => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: opts.meetingActive ? meeting.speaking : null,
  }),
}));
>>>>>>> REPLACE
```

**T4-R2**
```
<<<<<<< SEARCH
const STILL_TEXT = 'Still listening...';
=======
const STILL_TEXT = 'Still listening...';
const SAVE_FAILED_TEXT = 'Could not save the pause: this browser refused to store it.';
>>>>>>> REPLACE
```

**T4-R3** (W5 keeps its agent half)
```
<<<<<<< SEARCH
  // W5: a shown cue while the agent's speech plays, then a pause while a call's crew member speaks.
  it('W5 the cue is not shown while the agent or a crew member speaks', async () => {
    await mountDm(true, false);
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).not.toBeNull();
    agentSpeaks(AGENT_ID);
    expect(stillCue()).toBeNull();
    act(() => { speech.stop(); });
    expect(stillCue()).not.toBeNull();

    meeting.speaking = PEER_ID;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).toBeNull();
    meeting.speaking = null;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).not.toBeNull();
  });
=======
  // W5: a shown cue in ordinary chat while the agent's speech plays, then after it stops.
  it('W5 the cue is not shown while the agent speaks', async () => {
    await mountDm(true, false);
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).not.toBeNull();
    agentSpeaks(AGENT_ID);
    expect(stillCue()).toBeNull();
    act(() => { speech.stop(); });
    expect(stillCue()).not.toBeNull();
  });
>>>>>>> REPLACE
```

**T4-R4** (W8, W9)
```
<<<<<<< SEARCH
      expect(cue()?.textContent).toBe(CUE_TEXT);
      expect(stillCue()).toBeNull();
    },
  );
});
=======
      expect(cue()?.textContent).toBe(CUE_TEXT);
      expect(stillCue()).toBeNull();
    },
  );

  // W8: an armed open mic in ordinary chat; the browser refuses to store the pause; 3 s picked; the menu closed and opened again.
  it('W8 a pick the browser refuses to store keeps the menu open, the stored pick checked, and says so', async () => {
    await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    expect(openMicTap().speechEndHangoverMs).toBe(1500);
    const storeItem = Storage.prototype.setItem;
    const refuse = vi.spyOn(Storage.prototype, 'setItem').mockImplementation((key: string, value: string) => {
      if (key === PAUSE_KEY) throw new Error('quota');
      storeItem.call(localStorage, key, value);
    });
    try {
      toggleMicMenu();
      fireEvent.click(screen.getByTestId('profile-chat-pause-3000'));
      const menu = screen.getByTestId('profile-chat-mic-mode-menu');
      expect(within(menu).getByRole('alert').textContent).toBe(SAVE_FAILED_TEXT);
      expect(screen.getByTestId('profile-chat-pause-1500').getAttribute('aria-checked')).toBe('true');
      expect(screen.getByTestId('profile-chat-pause-3000').getAttribute('aria-checked')).toBe('false');
      expect(localStorage.getItem(PAUSE_KEY)).toBeNull();
      expect(openMicTap().speechEndHangoverMs).toBe(1500);
      expect(legacyArms()).toBe(1);
    } finally {
      refuse.mockRestore();
    }
    toggleMicMenu();
    expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
    toggleMicMenu();
    expect(screen.getByTestId('profile-chat-mic-mode-menu')).not.toBeNull();
    expect(screen.queryByTestId('profile-chat-pause-save-failed')).toBeNull();
  });

  // W9: a live group call of the lead and a peer in conversation mode; a typed message whose reply batch the meeting voice speaks as the peer, then the batch ends.
  it('W9 in a group call the cue is not shown while a crew member speaks', async () => {
    groupReplies = [{ agent_id: PEER_ID, callsign: 'Peer', text: 'Peer reply.' }];
    mocks.speakMeetingReplies.mockImplementation((replies: GroupReply[], hooks: MeetingHooks) => {
      meeting.speaking = PEER_ID;
      hooks.onUtteranceStart(replies[0]);
    });
    seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
    await act(async () => { await flush(); });
    expect(screen.queryByTestId('meeting-view-stub')).not.toBeNull();
    expect(getConversationState()).toBe('listening');

    sendTyped('Crew report');
    await act(async () => { await flush(); });
    expect(mocks.speakMeetingReplies).toHaveBeenCalledTimes(1);
    expect((mocks.speakMeetingReplies.mock.calls[0][0] as GroupReply[]).map((reply) => reply.agent_id)).toEqual([PEER_ID]);
    expect(meeting.speaking).toBe(PEER_ID);
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).toBeNull();

    meeting.speaking = null;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()?.textContent).toBe(STILL_TEXT);
  });
});
>>>>>>> REPLACE
```

**TUN-R1** (`conversationTuning.ts:6-7`, F5 (i))
```
<<<<<<< SEARCH
 * ship's configuration. The view passes ``getConversationPauseMs`` to the conversation controller's arms
 * (``ArmOptions.speechEndHangoverMs``); press-to-talk never reads it.
=======
 * ship's configuration. The view passes ``getConversationPauseMs`` to the conversation controller's arms
 * (``ArmOptions.speechEndHangoverMs``) and reads it to show the mic-mode menu's pick. Press-to-talk mode arms
 * nothing, so its capture's end of speech stays at BF-316's 700 ms.
>>>>>>> REPLACE
```

**TUN-R2** (`:22-30`, F5 (ii) and F6 for the read)
```
<<<<<<< SEARCH
/** The stored pick when it is one of the choices written exactly as ``String(ms)``; otherwise the default. Read on
 *  every call: the controller reads it on each frame of a pause, so a pick applies at the next frame. */
export function getConversationPauseMs(): number {
  let stored: string | null;
  try {
    stored = localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY);
  } catch {
    return CONVERSATION_PAUSE_DEFAULT_MS; // Tier-2: storage that cannot be read, or none, keeps the default pause
  }
=======
/** Set once the storage has refused a read, so the failure is reported once per page and not at each silent frame. */
let _readFailureReported = false;

/** The stored pick when it is one of the choices written exactly as ``String(ms)``; otherwise the default. Read from
 *  storage on every call: through an arm's getter the tap calls it at each silent frame of a pause after the first,
 *  so a pick applies at the next such frame. */
export function getConversationPauseMs(): number {
  let stored: string | null;
  try {
    stored = localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY);
  } catch (err) {
    // Log-and-degrade, once per page: storage that cannot be read, or none, keeps the default pause.
    if (!_readFailureReported) {
      _readFailureReported = true;
      console.warn('[voice] BF-1025: the stored pause before sending could not be read; conversation mode uses the default pause.', err);
    }
    return CONVERSATION_PAUSE_DEFAULT_MS;
  }
>>>>>>> REPLACE
```

**TUN-R3** (`:42-45`, F6 for the write, plus the test hook)
```
<<<<<<< SEARCH
  } catch {
    return false; // Tier-2: the pick is not kept, and the stored pause stays in force
  }
}
=======
  } catch (err) {
    // Log-and-degrade at each refused write (a click, not a frame): the pick is not kept, the stored pause stays in
    // force, and the mic-mode menu says so.
    console.warn('[voice] BF-1025: this browser refused to store the pause before sending; the stored pause stays in force.', err);
    return false;
  }
}

/** Test hook: forget that a refused read was reported. */
export function _resetConversationTuningForTests(): void {
  _readFailureReported = false;
}
>>>>>>> REPLACE
```

**VA-R1** (`voiceActivity.ts:87-88`, F5 (ii))
```
<<<<<<< SEARCH
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. BF-1025 S2b-1: read
   *  on each frame of a pause, so a getter's change applies at the next frame. */
=======
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. BF-1025 S2b-1: read
   *  at each silent frame of a pause after the first, which only starts the silence clock, so a getter's
   *  change applies at the next such frame. */
>>>>>>> REPLACE
```

**VA-R2** (`:129-139`, F6 for the observer)
```
<<<<<<< SEARCH
/** BF-1025 S2b-1 (#1959): tells every subscriber that a pause in speech began or ended (``onPauseChange``). */
function _tellPause(loop: LoopState, pausing: boolean, now: number): void {
  for (const handler of _pcmSubscribers) {
    if (_loopStale(loop)) return;
    try {
      handler.onPauseChange?.(pausing, now);
    } catch {
      // Tier-2: an observer of pauses cannot change the speech boundaries.
    }
  }
}
=======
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
      // observer that throws would throw at every pause.
      if (!_pauseObserverFailureReported) {
        _pauseObserverFailureReported = true;
        console.warn('[voice] BF-1025: a pause observer of the voice-activity tap failed; the speech boundaries go on.', err);
      }
    }
  }
}
>>>>>>> REPLACE
```

**VA-R3** (`:902-905`)
```
<<<<<<< SEARCH
export function _resetPcmSubscribers(): void {
  _pcmSubscribers.clear();
  if (_state) _state.tapSpeaking = false;
}
=======
export function _resetPcmSubscribers(): void {
  _pcmSubscribers.clear();
  if (_state) _state.tapSpeaking = false;
  _pauseObserverFailureReported = false; // BF-1025 S2b-1: the once-per-page report, for test order
}
>>>>>>> REPLACE
```

**CC-R1** (`conversationController.ts:139-147`, F3 and F5 (ii))
```
<<<<<<< SEARCH
  /** BF-1025 S2b-1 (#1959): the end-of-speech pause (ms) this arm asks the voice-activity tap for. The tap reads it
   *  on each frame of a pause, so a change applies at the next frame without a re-arm, and bounds it (BF-316's
   *  700 ms floor, the 5 s cap). CONVERSATION_PAUSE_DEFAULT_MS when omitted, when it throws, or when it returns
   *  anything but a finite number. */
  speechEndHangoverMs?: () => number;
  /** BF-1025 S2b-1 (#1959): ``true`` when a pause in the Captain's speech begins; ``false`` when speech resumes, when
   *  the speech ends and when the voice-activity loop stops, so ``false`` can come with no pause running. Heard while
   *  this arm's tap subscription lasts; the tap's Tier-2 catch keeps an observer that throws from stopping it. */
  onPause?: (pausing: boolean) => void;
=======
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
>>>>>>> REPLACE
```

**CC-R2** (`:399-409`, F6 for the getter, and F3's helper)
```
<<<<<<< SEARCH
/** BF-1025 S2b-1 (#1959): the pause this arm asks the tap for: its ``speechEndHangoverMs`` when that returns a
 *  finite number, else CONVERSATION_PAUSE_DEFAULT_MS (conversationTuning.ts). */
function _askedPauseMs(owner: ControllerOwner): number {
  try {
    const value = owner.opts.speechEndHangoverMs?.();
    if (typeof value === 'number' && Number.isFinite(value)) return value;
  } catch {
    // Tier-2: a pause getter that throws keeps the default pause.
  }
  return CONVERSATION_PAUSE_DEFAULT_MS;
}
=======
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
>>>>>>> REPLACE
```

**CC-R3** (`:430-440`, F3 and F5 (ii))
```
<<<<<<< SEARCH
    // BF-1025 S1: conversation mode waits for the Captain's pause before ending his turn. S2b-1: the tap reads
    // this on each frame of a pause, so a pause picked while armed applies at the next frame.
    get speechEndHangoverMs(): number {
      return _askedPauseMs(owner);
    },
    // BF-1025 S2b-1 (#1959): ``ArmOptions.onPause``; the end of speech and a stopped loop end a pause too. The
    // transcript itself still comes from whisperStt's pipeline when the utterance closes.
    onPauseChange: (pausing: boolean) => owner.opts.onPause?.(pausing),
    onSpeechEnd: () => owner.opts.onPause?.(false),
    onLoopStopped: () => owner.opts.onPause?.(false),
  };
=======
    // BF-1025 S1: conversation mode waits for the Captain's pause before ending his turn. S2b-1: the tap reads
    // this at each silent frame of a pause after the first, so a pause picked while armed applies at the next one.
    get speechEndHangoverMs(): number {
      return _askedPauseMs(owner);
    },
    // BF-1025 S2b-1 (#1959): ``ArmOptions.onPause``; the end of speech and a stopped loop end a pause too. The
    // transcript itself still comes from whisperStt's pipeline when the utterance closes.
    onPauseChange: (pausing: boolean) => _forwardPause(owner, pausing),
    onSpeechEnd: () => _forwardPause(owner, false),
    onLoopStopped: () => _forwardPause(owner, false),
  };
>>>>>>> REPLACE
```

**CC-R4** (`:860-864`)
```
<<<<<<< SEARCH
    expectedGeneration: invalidatedGeneration,
  });
  _stateListeners.clear();
}
=======
    expectedGeneration: invalidatedGeneration,
  });
  _stateListeners.clear();
  _pauseGetterFailureReported = false; // BF-1025 S2b-1: the once-per-page report, for test order
}
>>>>>>> REPLACE
```

**CH-R1** (`ProfileChatTab.tsx:554`, F1)
```
<<<<<<< SEARCH
  const [pausePickMs, setPausePickMs] = useState(getConversationPauseMs);
=======
  const [pausePickMs, setPausePickMs] = useState(getConversationPauseMs);
  const [pauseSaveFailed, setPauseSaveFailed] = useState(false); // BF-1025 S2b-1: the browser refused the pick (section 2.7)
>>>>>>> REPLACE
```

**CH-R2** (`:729-730`)
```
<<<<<<< SEARCH
    if (micMenuOpen) setPausePickMs(getConversationPauseMs());
  }, [micMenuOpen]);
=======
    if (micMenuOpen) setPausePickMs(getConversationPauseMs());
    setPauseSaveFailed(false); // a refused pick is reported until the menu next closes or opens
  }, [micMenuOpen]);
>>>>>>> REPLACE
```

**CH-R3** (`:3707-3710`)
```
<<<<<<< SEARCH
                        onClick={() => {
                          setConversationPauseMs(ms);
                          setMicMenuOpen(false);
                        }}
=======
                        onClick={() => {
                          // BF-1025 S2b-1 (#1959): a refused save keeps the menu open, with the stored pick checked, and says so.
                          if (setConversationPauseMs(ms)) setMicMenuOpen(false);
                          else setPauseSaveFailed(true);
                        }}
>>>>>>> REPLACE
```

**CH-R4** (`:3730-3734`)
```
<<<<<<< SEARCH
                        {`${ms / 1000} s`}
                      </button>
                    ))}
                  </div>
                )}
=======
                        {`${ms / 1000} s`}
                      </button>
                    ))}
                    {pauseSaveFailed && (
                      <div
                        data-testid="profile-chat-pause-save-failed"
                        role="alert"
                        style={{ color: '#f0b060', fontSize: 11, padding: '4px 12px 6px', whiteSpace: 'normal' }}
                      >
                        Could not save the pause: this browser refused to store it.
                      </div>
                    )}
                  </div>
                )}
>>>>>>> REPLACE
```

**What each file gains, and which review line each block answers:**
- **`conversationTuning.ts`:** the header wording (F5 at `:7`), the read doc and a read catch that warns once per page (F5 at `:23`, F6 at `:28-29`), and a write catch that warns at each refusal plus the test hook (F6 at `:42-43`).
- **`voiceActivity.ts`:** the doc wording (F5 at `:88`), and `_tellPause`'s catch warns once per page (F6 at `:135-136`).
- **`conversationController.ts`:** the option docs (F3 and F5 at `:140` and `:144-147`), `_askedPauseMs` warns once (F6 at `:405-406`), `_forwardPause` plus the three forwarders (F3 at `:437-439`; F5 at `:431`), and the test reset.
- **`ProfileChatTab.tsx`:** a refused pick keeps the menu open and shows the notice (F1 at `:3707-3709`).
- **Tests:** W5 narrowed and W9 added (F2), W8 (F1), K8 (F3), K9, K10 and V4 (F6), and V3's title (F5).

## 3b. Round-2 repair blocks

Review round 2 (2026-12-19, on the candidate `088c9a4f7`) found four P3 findings, none in what the code does: R2-F1 (the live check could still be released during step 4), R2-F2 (a comment and a note said that press-to-talk "arms nothing" and that its end is an unqualified 700 ms), R2-F3 (section 7 required the type check to run when no gate is running, and the saved record says a gate was running) and R2-F4 (a comment said that an observer that throws "would throw at every pause"). R2-F1 and R2-F3 are repaired in this contract's text (sections 7, 11 and 12), and R2-F2 and R2-F4 also touch two comments of production files, which these two blocks repair. Apply them in order to the files at R1 (`61e536137`), the candidate that section 3a produces. They change comment lines only: each line that `git diff` shows added or removed in the two files starts, after its white space, with `*` or `//`.

**TUN-S1** (`conversationTuning.ts:7-8`, R2-F2)
```
<<<<<<< SEARCH
 * (``ArmOptions.speechEndHangoverMs``) and reads it to show the mic-mode menu's pick. Press-to-talk mode arms
 * nothing, so its capture's end of speech stays at BF-316's 700 ms.
=======
 * (``ArmOptions.speechEndHangoverMs``) and reads it to show the mic-mode menu's pick. Press-to-talk mode does not
 * arm the conversation controller, so its local capture does not use the setting: its end of speech stays at
 * BF-316's 700 ms (the browser recognition fallback keeps a gap of its own).
>>>>>>> REPLACE
```

**VA-S1** (`voiceActivity.ts:140-141`, R2-F4)
```
<<<<<<< SEARCH
      // Log-and-degrade, once per page: an observer of pauses cannot change the speech boundaries, and an
      // observer that throws would throw at every pause.
=======
      // Log-and-degrade, once per page: an observer of pauses cannot change the speech boundaries, and an
      // observer that throws may throw again at later pauses.
>>>>>>> REPLACE
```

**What each block answers:** TUN-S1 and the contract's section 2.3 (press-to-talk does not arm the controller, so no subscriber asks the tap for the pause and its local capture keeps the tap's 700 ms; the browser recognition fallback's `endOfSpeechGapMs: 1500` is its own); VA-S1 (the interface `PcmTapHandler.onPauseChange` does not make a throw repeat).

## 4. Tests (counts stated here and in §6 only)

On "the base": every case runs on `cf1ffd30b` plus File P1 (`conversationTuning.ts`) only, which is M1's second run. Before P1 exists, File T2 and File T3 do not load.

**File T1 (amended):** `ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts`, 4 new cases (V4 and V3's title: §3a).

```
<<<<<<< SEARCH
    await pump(SILENCE, 30); // the frame at 720 ms
    expect(plain.ends).toBe(2);
    expect(asker.ends).toBe(0);
  });
});
=======
    await pump(SILENCE, 30); // the frame at 720 ms
    expect(plain.ends).toBe(2);
    expect(asker.ends).toBe(0);
  });
});

describe('BF-1025 S2b-1: the PCM tap tells its subscribers when a pause begins and ends', () => {
  // V1: speech, a 600 ms pause, speech, then silence past the 700 ms hangover.
  it('V1 the tap tells a pause true at its first silent frame and false at the first frame of resumed speech', async () => {
    const heard: Array<[boolean, number]> = [];
    const listener = subscribeRecorder();
    listener.onPauseChange = (pausing, now) => { heard.push([pausing, now]); };
    await pump(SPEECH, 300);
    expect(listener.starts).toBe(1);
    expect(heard).toEqual([]);

    const pauseAt = clock;
    await pump(SILENCE, 600);
    expect(heard).toEqual([[true, pauseAt]]);

    const resumeAt = clock;
    await pump(SPEECH, 300);
    expect(heard).toEqual([[true, pauseAt], [false, resumeAt]]);

    await pump(SILENCE, 750); // frames at 0..720 ms of the pause: the speech ends at 720
    expect(listener.ends).toBe(1);
    expect(heard).toEqual([[true, pauseAt], [false, resumeAt], [true, resumeAt + 300]]);
    expect(listener.frames).toBe(pumped);
  });

  // V2: the first subscriber's onPauseChange throws; a second subscriber listens.
  it('V2 an onPauseChange that throws does not keep the others from hearing the pause or the end of speech', async () => {
    const thrower = subscribeRecorder();
    thrower.onPauseChange = () => { throw new Error('a pause observer failed'); };
    const heard: boolean[] = [];
    const listener = subscribeRecorder();
    listener.onPauseChange = (pausing) => { heard.push(pausing); };
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    await pump(SPEECH, 300);
    await pump(SILENCE, 750);
    expect(heard).toEqual([true, false, true]);
    for (const subscriber of [thrower, listener]) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.starts).toBe(1);
      expect(subscriber.ends).toBe(1);
    }
  });

  // V3: a subscriber whose asked hangover is a getter that changes during a pause.
  it('V3 the tap reads a subscriber hangover on each frame of a pause', async () => {
    let asked = 3000;
    const asker = subscribeRecorder();
    Object.defineProperty(asker, 'speechEndHangoverMs', { get: () => asked });
    await pump(SPEECH, 300);
    await pump(SILENCE, 1530); // frames at 0..1500 ms of the pause
    expect(asker.starts).toBe(1);
    expect(asker.ends).toBe(0);

    asked = 1000;
    await pump(SILENCE, 30); // the frame at 1530 ms, past the new 1000 ms
    expect(asker.ends).toBe(1);
  });
});
>>>>>>> REPLACE
```

**File T2 (amended):** `ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts`, 10 new cases (real controller, real tap, real `conversationTuning`; K8 to K10: §3a).

```
<<<<<<< SEARCH
 * utterance across a one-second pause while the controller is armed, and an end at 700 ms once it
 * is not. Only the STT and the speech output are mocked.
 */
=======
 * utterance across a one-second pause while the controller is armed, and an end at 700 ms once it
 * is not. Only the STT and the speech output are mocked.
 *
 * BF-1025 S2b-1 (#1959): the pause picked in this browser (conversationTuning.ts) reaches the tap through
 * the arm, and the arm hears each pause begin and end.
 */
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  subscribePcm,
  type PcmTapHandler,
} from '../voiceActivity';

const FRAME_MS = 30;
=======
  subscribePcm,
  type PcmTapHandler,
} from '../voiceActivity';
import {
  CONVERSATION_PAUSE_CHOICES_MS,
  CONVERSATION_PAUSE_DEFAULT_MS,
  CONVERSATION_PAUSE_STORAGE_KEY,
  getConversationPauseMs,
  setConversationPauseMs,
} from '../conversationTuning';

const FRAME_MS = 30;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  _resetArbiter();
  level = SILENCE;
=======
  _resetArbiter();
  localStorage.clear();
  level = SILENCE;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  _resetArbiter();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
=======
  _resetArbiter();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    expect(probe.frames).toBe(pumped);
    expect(probe.starts).toBe(2);
    expect(probe.ends).toBe(2);
  });
});
=======
    expect(probe.frames).toBe(pumped);
    expect(probe.starts).toBe(2);
    expect(probe.ends).toBe(2);
  });
});

/** Arm the call path with this browser's pause, the way ProfileChatTab's arms pass it. */
function armWithPause(onPause?: (pausing: boolean) => void): void {
  armConversationMode({
    agentId: 'seam-agent',
    submitTranscript: async () => undefined,
    speechEndHangoverMs: getConversationPauseMs,
    ...(onPause === undefined ? {} : { onPause }),
  });
  expect(getConversationState()).toBe('listening');
}

describe('BF-1025 S2b-1: the picked pause and the pause events, through the real controller and tap', () => {
  // K1: a stored 3 s pause; speech, a 2.5 s pause, speech, then silence.
  it('K1 a stored 3 s pause keeps one utterance across a 2.5 s pause and ends it at 3 s', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(setConversationPauseMs(3000)).toBe(true);
    armWithPause();
    const probe = subscribeProbe();
    expect(_peekPcmSubscriberCount()).toBe(2);

    await pump(SPEECH, 300);
    await pump(SILENCE, 2500); // frames at 0..2490 ms of the pause
    await pump(SPEECH, 300);
    await pump(SILENCE, 3000); // frames at 0..2970 ms: one short of 3000
    expect(probe.frames).toBe(pumped);
    expect(probe.starts).toBe(1);
    expect(probe.ends).toBe(0);

    await pump(SILENCE, 30); // the frame at 3000 ms
    expect(probe.ends).toBe(1);
  });

  // K2: nothing stored, then stored values that are not one of the choices as written.
  it('K2 with no stored pause or a bad one the pause is 1.5 s', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    armWithPause();
    const probe = subscribeProbe();
    let ends = 0;
    for (const stored of [null, 'abc', '1200', '9000', '', '1500.5', ' 2000']) {
      if (stored === null) localStorage.removeItem(CONVERSATION_PAUSE_STORAGE_KEY);
      else localStorage.setItem(CONVERSATION_PAUSE_STORAGE_KEY, stored);
      await pump(SPEECH, 300);
      await pump(SILENCE, 1500); // frames at 0..1470 ms: one short of 1500
      expect(probe.ends, String(stored)).toBe(ends);
      await pump(SILENCE, 30); // the frame at 1500 ms
      ends += 1;
      expect(probe.ends, String(stored)).toBe(ends);
    }
    expect(probe.frames).toBe(pumped);
  });

  // K3: 3 s stored when the pause begins; 1 s is picked 1.5 s into it.
  it('K3 a pause picked while armed applies on the next frame without re-arming', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(setConversationPauseMs(3000)).toBe(true);
    armWithPause();
    const probe = subscribeProbe();
    await pump(SPEECH, 300);
    await pump(SILENCE, 1530); // frames at 0..1500 ms of the pause
    expect(probe.starts).toBe(1);
    expect(probe.ends).toBe(0);

    expect(setConversationPauseMs(1000)).toBe(true);
    await pump(SILENCE, 30); // the frame at 1530 ms, past the new 1000 ms
    expect(probe.ends).toBe(1);
    expect(getConversationState()).toBe('listening');
    expect(_peekPcmSubscriberCount()).toBe(2);
  });

  // K4: the arm's onPause through a pause that speech resumes, a pause that ends the speech, and a loop stop mid-pause.
  it('K4 onPause hears each pause begin and end, the end of speech and a loop stop', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    const heard: boolean[] = [];
    armWithPause((pausing) => { heard.push(pausing); });
    const probe = subscribeProbe();

    await pump(SPEECH, 300);
    expect(heard).toEqual([]);
    await pump(SILENCE, 600);
    expect(heard).toEqual([true]);
    await pump(SPEECH, 300);
    expect(heard).toEqual([true, false]);

    await pump(SILENCE, 1530); // frames at 0..1500 ms: the speech ends at 1500
    expect(probe.ends).toBe(1);
    expect(heard).toEqual([true, false, true, false]);

    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    expect(heard).toEqual([true, false, true, false, true]);
    stopVoiceActivity();
    expect(heard).toEqual([true, false, true, false, true, false]);
    expect(probe.ends).toBe(1);
  });

  // K5: the pause store on its own: the choices, a write of each, refused writes, and storage that throws.
  it('K5 the pause store keeps only the choices and survives storage that throws', () => {
    expect(CONVERSATION_PAUSE_CHOICES_MS).toEqual([1000, 1500, 2000, 2500, 3000]);
    expect(CONVERSATION_PAUSE_DEFAULT_MS).toBe(1500);
    expect(getConversationPauseMs()).toBe(1500);
    for (const ms of CONVERSATION_PAUSE_CHOICES_MS) {
      expect(setConversationPauseMs(ms)).toBe(true);
      expect(localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY)).toBe(String(ms));
      expect(getConversationPauseMs()).toBe(ms);
    }
    for (const refused of [1200, 0, -1000, 700, 5000, Number.NaN]) {
      expect(setConversationPauseMs(refused), String(refused)).toBe(false);
      expect(localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY)).toBe('3000');
    }
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    expect(setConversationPauseMs(2000)).toBe(false);
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied'); });
    expect(getConversationPauseMs()).toBe(1500);
  });

  // K6: 3 s stored and no arm: the one subscriber asks no hangover.
  it('K6 with a 3 s pause stored and no arm, press-to-talk ends at 700 ms', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(setConversationPauseMs(3000)).toBe(true);
    const probe = subscribeProbe();
    expect(_peekPcmSubscriberCount()).toBe(1);
    await pump(SPEECH, 300);
    await pump(SILENCE, 720); // frames at 0..690 ms
    expect(probe.ends).toBe(0);
    await pump(SILENCE, 30); // the frame at 720 ms
    expect(probe.ends).toBe(1);
  });

  // K7: an arm whose pause getter throws, then returns NaN.
  it('K7 a pause getter that throws or returns NaN keeps 1.5 s', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    let read: () => number = () => { throw new Error('the pause store failed'); };
    armConversationMode({
      agentId: 'seam-agent',
      submitTranscript: async () => undefined,
      speechEndHangoverMs: () => read(),
    });
    expect(getConversationState()).toBe('listening');
    const probe = subscribeProbe();
    let ends = 0;
    for (const label of ['throws', 'NaN']) {
      if (label === 'NaN') read = () => Number.NaN;
      await pump(SPEECH, 300);
      await pump(SILENCE, 1500); // frames at 0..1470 ms: one short of 1500
      expect(probe.ends, label).toBe(ends);
      await pump(SILENCE, 30); // the frame at 1500 ms
      ends += 1;
      expect(probe.ends, label).toBe(ends);
    }
  });
});
>>>>>>> REPLACE
```

**File T3 (amended):** `ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts`, T7 updated.

```
<<<<<<< SEARCH
import {
  armConversationMode,
  CONVERSATION_SPEECH_END_HANGOVER_MS,
  disarmConversationMode,
=======
import {
  armConversationMode,
  disarmConversationMode,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';
=======
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';
import { CONVERSATION_PAUSE_DEFAULT_MS } from '../conversationTuning';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  // T7 (section 4).
  it('the_controller_asks_the_tap_for_the_conversation_hangover', () => {
    expect(CONVERSATION_SPEECH_END_HANGOVER_MS).toBe(1500);

    armCall(); // the call path
    expect(_vadState.handler).not.toBeNull();
    expect(_vadState.handler?.speechEndHangoverMs).toBe(CONVERSATION_SPEECH_END_HANGOVER_MS);

    disarmConversationMode();
    expect(_vadState.handler).toBeNull();

    armConversationMode({ agentId: 'thread-host' }); // the 1:1 path
    expect(_vadState.handler).not.toBeNull();
    expect(_vadState.handler?.speechEndHangoverMs).toBe(CONVERSATION_SPEECH_END_HANGOVER_MS);
  });
=======
  // T7 (section 4), updated by BF-1025 S2b-1 (#1959): the default pause moved to conversationTuning.ts; an arm that passes no pause asks the tap for it.
  it('the_controller_asks_the_tap_for_the_conversation_hangover', () => {
    expect(CONVERSATION_PAUSE_DEFAULT_MS).toBe(1500);

    armCall(); // the call path
    expect(_vadState.handler).not.toBeNull();
    expect(_vadState.handler?.speechEndHangoverMs).toBe(CONVERSATION_PAUSE_DEFAULT_MS);

    disarmConversationMode();
    expect(_vadState.handler).toBeNull();

    armConversationMode({ agentId: 'thread-host' }); // the 1:1 path
    expect(_vadState.handler).not.toBeNull();
    expect(_vadState.handler?.speechEndHangoverMs).toBe(CONVERSATION_PAUSE_DEFAULT_MS);
  });
>>>>>>> REPLACE
```

**File T4 (amended):** `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`, 9 new cases, 13 runs (W2, W3, W6 and W7 run for ordinary chat and for a 1:1 call; W8, W9 and W5's narrowing: §3a). The voice-activity mock now keeps its subscribers; no existing case calls them. The meeting-voice mock reports a speaker in an active meeting and none outside one, as the real hook does (`useMeetingVoice.ts:121-124`); the P case that sets a speaker, P9, runs in a live group call (Absence Verified, row 11). So P1 to P16 are unchanged.

```
<<<<<<< SEARCH
 *  dispatches them), speech output (a bus on which `stopSpeaking` ends what plays) and the meeting voice.
 */
=======
 *  dispatches them), speech output (a bus on which `stopSpeaking` ends what plays) and the meeting voice.
 *
 *  BF-1025 slice 2b-1: the W cases (the pause setting and the "Still listening..." cue) use the same harness; the
 *  voice-activity mock keeps its subscribers, so a case can tell the open mic's tap handler a pause began or ended.
 */
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  render,
  screen,
  type RenderResult,
} from '@testing-library/react';
=======
  render,
  screen,
  within,
  type RenderResult,
} from '@testing-library/react';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
type MeetingHooks = {
  shouldContinue: () => boolean;
  onUtteranceStart: (reply: GroupReply) => void;
};
=======
type MeetingHooks = {
  shouldContinue: () => boolean;
  onUtteranceStart: (reply: GroupReply) => void;
};
type PcmHandler = {
  onFrame?: (...args: unknown[]) => void;
  onSpeechStart?: (now: number) => void;
  onSpeechEnd?: (now: number) => void;
  onPauseChange?: (pausing: boolean, now: number) => void;
  onLoopStopped?: () => void;
  speechEndHangoverMs?: number;
};
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
const meeting = vi.hoisted(() => ({ speaking: null as string | null }));
=======
const meeting = vi.hoisted(() => ({ speaking: null as string | null }));

/** The voice-activity tap: it keeps its subscribers, so a case can reach the open mic's handler. */
const pcm = vi.hoisted(() => {
  const handlers = new Set<PcmHandler>();
  return {
    handlers,
    subscribe(handler: PcmHandler): () => void {
      handlers.add(handler);
      return () => { handlers.delete(handler); };
    },
  };
});
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: () => () => {},
}));
=======
vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: PcmHandler) => pcm.subscribe(handler),
}));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
const cue = (): HTMLElement | null => screen.queryByTestId('bf1025-open-mic-released');
=======
const cue = (): HTMLElement | null => screen.queryByTestId('bf1025-open-mic-released');
const STILL_TEXT = 'Still listening...';
const PAUSE_KEY = 'hxi_conversation_pause_ms';
const stillCue = (): HTMLElement | null => screen.queryByTestId('bf1025-still-listening');

/** The open mic's tap handler: the subscriber that hears speech start (the view's level meter hears frames only). */
function openMicTap(): PcmHandler {
  const taps = [...pcm.handlers].filter((handler) => handler.onSpeechStart !== undefined);
  expect(taps).toHaveLength(1);
  return taps[0];
}

/** The open mic's tap tells the arm a pause began (true) or ended (false). */
function pauseChanges(pausing: boolean): void {
  act(() => { openMicTap().onPauseChange?.(pausing, Date.now()); });
}

function toggleMicMenu(): void {
  fireEvent.contextMenu(micButton());
}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  meeting.speaking = null;
  groupReplies = [];
=======
  meeting.speaking = null;
  pcm.handlers.clear();
  groupReplies = [];
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      expect({ scopedArms: scopedArms(), arms: legacyArms(), state: getConversationState(), cue: cue()?.textContent ?? null })
        .toEqual({ scopedArms: 1, arms: 1, state: 'inactive', cue: null });
    } finally {
      info.mockRestore();
    }
  });
});
=======
      expect({ scopedArms: scopedArms(), arms: legacyArms(), state: getConversationState(), cue: cue()?.textContent ?? null })
        .toEqual({ scopedArms: 1, arms: 1, state: 'inactive', cue: null });
    } finally {
      info.mockRestore();
    }
  });
});

describe('BF-1025 S2b-1 the pause setting and the still-listening cue', () => {
  // W1: conversation mode in ordinary chat; the menu opened with nothing stored, then with stored values.
  it('W1 the menu offers the pause choices in conversation mode and checks the stored one', async () => {
    await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    toggleMicMenu();
    const group = screen.getByRole('group', { name: 'Pause before sending' });
    const items = within(group).getAllByRole('menuitemradio');
    expect(items.map((item) => item.textContent)).toEqual(['1 s', '1.5 s', '2 s', '2.5 s', '3 s']);
    expect(items.map((item) => item.getAttribute('aria-checked'))).toEqual(['false', 'true', 'false', 'false', 'false']);
    toggleMicMenu();
    for (const [stored, checked] of [['abc', '1500'], ['2500', '2500'], [' 2000', '1500']] as const) {
      localStorage.setItem(PAUSE_KEY, stored);
      toggleMicMenu();
      expect(screen.getByTestId(`profile-chat-pause-${checked}`).getAttribute('aria-checked'), stored).toBe('true');
      toggleMicMenu();
    }
  });

  // W2: an armed open mic; 3 s picked in the menu.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W2 picking 3 s stores it and the armed open mic asks the tap for 3000 without re-arming [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      expect(legacyArms()).toBe(1);
      expect(openMicTap().speechEndHangoverMs).toBe(1500);

      toggleMicMenu();
      fireEvent.click(screen.getByTestId('profile-chat-pause-3000'));
      expect(localStorage.getItem(PAUSE_KEY)).toBe('3000');
      expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
      expect(openMicTap().speechEndHangoverMs).toBe(3000);
      expect(legacyArms()).toBe(1);
      expect(getConversationState()).toBe('listening');
    },
  );

  // W3: a 300 ms pause between words, then a pause that runs past 700 ms; speech resumes after each.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W3 a pause shows Still listening... once it has run 700 ms, and resumed speech clears it [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      pauseChanges(true);
      await advance(300);
      pauseChanges(false);
      await advance(1000);
      expect(stillCue()).toBeNull();

      pauseChanges(true);
      await advance(699);
      expect(stillCue()).toBeNull();
      await advance(1);
      expect(stillCue()?.textContent).toBe(STILL_TEXT);
      pauseChanges(false);
      expect(stillCue()).toBeNull();
    },
  );

  // W4: a shown cue, then the tap's end of speech; a shown cue, then a stop of the voice-activity loop.
  it('W4 the end of speech and a loop stop clear the cue', async () => {
    await mountDm(true, false);
    for (const end of ['speech end', 'loop stop'] as const) {
      pauseChanges(true);
      await advance(700);
      expect(stillCue(), end).not.toBeNull();
      act(() => {
        if (end === 'speech end') openMicTap().onSpeechEnd?.(Date.now());
        else openMicTap().onLoopStopped?.();
      });
      expect(stillCue(), end).toBeNull();
    }
  });

  // W5: a shown cue while the agent's speech plays, then a pause while a call's crew member speaks.
  it('W5 the cue is not shown while the agent or a crew member speaks', async () => {
    await mountDm(true, false);
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).not.toBeNull();
    agentSpeaks(AGENT_ID);
    expect(stillCue()).toBeNull();
    act(() => { speech.stop(); });
    expect(stillCue()).not.toBeNull();

    meeting.speaking = PEER_ID;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).toBeNull();
    meeting.speaking = null;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).not.toBeNull();
  });

  // W6: a shown cue when press-to-talk is picked in the mic-mode menu.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W6 picking press-to-talk clears the cue, and the menu then offers no pauses [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      pauseChanges(true);
      await advance(700);
      expect(stillCue()).not.toBeNull();

      toggleMicMenu();
      fireEvent.click(screen.getByTestId('profile-chat-mic-mode-ptt'));
      await act(async () => { await flush(); });
      expect(getConversationState()).toBe('inactive');
      expect(stillCue()).toBeNull();

      toggleMicMenu();
      expect(screen.getByTestId('profile-chat-mic-mode-menu')).not.toBeNull();
      expect(screen.queryByRole('group', { name: 'Pause before sending' })).toBeNull();
    },
  );

  // W7: release time 1000 ms; one turn, then a shown cue when the controller releases the open mic.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W7 the controller releasing the open mic clears the cue [%s]',
    async (_kind, call) => {
      useSettingsStore.setState({
        snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
      });
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      await captainSays('One turn.');
      expect(getConversationState()).not.toBe('inactive');
      pauseChanges(true);
      await advance(700);
      expect(stillCue()).not.toBeNull();

      await advanceUntilInactive();
      expect(getConversationState()).toBe('inactive');
      expect(cue()?.textContent).toBe(CUE_TEXT);
      expect(stillCue()).toBeNull();
    },
  );
});
>>>>>>> REPLACE
```

**Red or green on the base (`cf1ffd30b` + File P1):**

| Case | Base | Why |
|---|---|---|
| V1, V2 | red | the tap tells no pause |
| V3 | green (guard) | the tap already reads the hangover on each frame |
| K1 | red | the controller asks a fixed 1500, so the probe's end comes inside the 2.5 s pause |
| K2 | green (guard) | 1500 either way |
| K3 | red | the end comes at the 1500 ms frame |
| K4 | red | `onPause` is never called |
| K5 | green after P1 (red before P1: the module does not exist) | |
| K6, K7 | green (guard) | |
| T7 (amended) | green after P1 (does not load before P1) | |
| W1 | red | no `Pause before sending` group |
| W2 (x2) | red | no `profile-chat-pause-3000` item; its first check of 1500 holds |
| W3 (x2), W4, W5, W6 (x2), W7 (x2) | red | no cue is ever shown, so each case fails at its first "shown" check |

**Red or green on the candidate (`c88657eaa`, §3a's test blocks applied, its production blocks not):**

| Case | Candidate | Why |
|---|---|---|
| V4 | red | the tap's catch reports nothing |
| K8 | red | the removed handler, still in the stop's copy of the subscribers, forwards `false`, so `heard` ends `[true, false]` |
| K9 | red | the store's catches report nothing |
| K10 | red | the controller's catch reports nothing |
| W8 | red | the menu closes on a refused pick, so the case fails at its first look-up of the open menu |
| W9 | green (guard) | the candidate already hides the cue while `speakingAgentId` is set |

**Totals:** 23 new cases (27 runs) and 1 amended case (T7): the 17 cases (21 runs) of the base table and the 6 cases (6 runs) of the candidate table. On the base, 12 of the 17 (16 runs) are red: V1, V2, K1, K3, K4, W1 to W7; the other 5 and T7 are green: V3, K2, K5, K6, K7, T7. On the candidate, 5 of the 6 are red: V4, K8, K9, K10, W8; W9 is green. W5 (narrowed) and V3 (retitled) are green on the candidate.

## 5. Enumeration (for the reviewer)

- **Tap subscribers that ignore the new optional `onPauseChange`:** `transformersStt.ts:862`, `whisperStt.ts:164`, `bargeInDetector.ts:134` (frames only), `ProfileChatTab.tsx:486` (frames only).
- **Tests that call `onSpeechEnd` on every tap subscriber:** `conversationController.test.ts:168` does it over the subscribers its tap double keeps (`:56-61`), the controller's handler among them when its case has armed the controller; those arms set no `onPause`. `IntentSurface.audioRender.test.tsx:81` and `useMeetingMic.test.tsx:91` call it on their own tap doubles and do not arm this controller (Absence Verified, row 10).
- **The only other `onLoopStopped` implementer:** `transformersStt.ts:675`.
- **The test files that mock the controller with a factory** (`rg -l "vi\.mock\([^)]*conversationController" ui/src`): they ignore the new options and get the real `conversationTuning.ts`, which has no imports.
- **`?raw` scanners of `ProfileChatTab.tsx`:**
  - `voicewave:21,22,49,53,57,61,73` still match: `if (mode !== 'conversation')`, `const armOpts: ArmOptions = {`, the `canListen` line, and the dependency regex, which allows `notePause` to be appended.
  - The scanners in `a2ui`, `ad1062`, `ad1075`, `audioControl:1067-1068`, `threadTranscript` and `voice.balancedEnd:393-401` pin none of the changed lines.
  - The no-emoji scan: the cue text is ASCII.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A scratch edit must still compile: a run that ends in a transform error (no case ran) is not a kill. Rows C15, C17 and C18 keep the `else` of the click handler attached for that reason (their first `new` texts left it dangling: esbuild reported `Unexpected "else"`).
- Each row runs the file of its named case only; a kill counts only when it comes from that case.
- Record the base tree and the sha256 of each file; this is the campaign of record.

**Files:** `va` = `ui/src/audio/voiceActivity.ts`; `ctl` = `ui/src/audio/conversationController.ts`; `tun` = `ui/src/audio/conversationTuning.ts`; `chat` = `ui/src/components/profile/ProfileChatTab.tsx`. V cases are in T1, K cases in T2, W cases in T4.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| A1 | va | `      if (resumed) _tellPause(loop, false, now); // BF-1025 S2b-1 (#1959): speech resumed inside the hangover, so the pause is over` | (empty) | V1 |
| A2 | va | `        _tellPause(loop, true, now); // BF-1025 S2b-1 (#1959): a pause in speech began at this frame` | (empty) | V1 |
| A3 | va | `      handler.onPauseChange?.(pausing, now);` | `      handler.onPauseChange?.(true, now);` | V1 |
| A4 | va | `      const resumed = loop.tapSilenceStartAt !== null;` | `      const resumed = true;` | V1 |
| R1 | ctl | `    onPauseChange: (pausing: boolean) => _forwardPause(owner, pausing),` | (empty) | K4 |
| R2 | ctl | `    onSpeechEnd: () => _forwardPause(owner, false),` | (empty) | K4 |
| R3 | ctl | `    onLoopStopped: () => _forwardPause(owner, false),` | (empty) | K4 |
| R4 | ctl | `      return _askedPauseMs(owner);` | `      return CONVERSATION_PAUSE_DEFAULT_MS;` | K1 |
| R5 | ctl | `    if (typeof value === 'number' && Number.isFinite(value)) return value;` | `    if (typeof value === 'number') return value;` | K7 |
| U1 | tun | `  const picked = CONVERSATION_PAUSE_CHOICES_MS.find((ms) => String(ms) === stored);` | `  const picked = CONVERSATION_PAUSE_CHOICES_MS.find((ms) => ms === Number(stored));` | K2 |
| U2 | tun | `  if (!CONVERSATION_PAUSE_CHOICES_MS.includes(ms)) return false;` | (empty) | K5 |
| U3 | tun | `export const CONVERSATION_PAUSE_DEFAULT_MS = 1500;` | `export const CONVERSATION_PAUSE_DEFAULT_MS = 2000;` | K5 |
| U4 | tun | `    return CONVERSATION_PAUSE_DEFAULT_MS;` | `    throw new Error('mutant');` | K5 |
| C1 | chat | `      {stillListening && !ttsActive && speakingAgentId == null && (` | `      {stillListening && speakingAgentId == null && (` | W5 |
| C2 | chat | C1's `old` | `      {stillListening && !ttsActive && (` | W9 |
| C3 | chat | `    }, STILL_LISTENING_AFTER_MS);` | `    }, 0);` | W3[ordinary chat] |
| C4 | chat | `      clearTimeout(stillListeningTimerRef.current);` | (empty) | W3[ordinary chat] |
| C5 | chat | `    if (!pausing) return;` | (empty) | W3[ordinary chat] |
| C6 | chat | `    setStillListening(false);` | (empty) | W3[ordinary chat] |
| C7 | chat | `        speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (call)` | (empty) | W2[call] |
| C8 | chat | `      speechEndHangoverMs: getConversationPauseMs, // BF-1025 S2b-1: the pause picked in the mic-mode menu (chat)` | (empty) | W2[ordinary chat] |
| C9 | chat | `        onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (call)` | (empty) | W3[call] |
| C10 | chat | `      onPause: notePause, // BF-1025 S2b-1: the "Still listening..." cue (chat)` | (empty) | W3[ordinary chat] |
| C11 | chat | `          if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (call)` | (empty) | W7[call] |
| C12 | chat | `        if (state === 'inactive') notePause(false); // BF-1025 S2b-1: no pause outlives the arm (chat)` | (empty) | W7[ordinary chat] |
| C13 | chat | `                {micMode === 'conversation' && (` | `                {(` | W6[ordinary chat] |
| C14 | chat | `    if (micMenuOpen) setPausePickMs(getConversationPauseMs());` | (empty) | W1 |
| C15 | chat | `                          if (setConversationPauseMs(ms)) setMicMenuOpen(false);` | `                          if (ms > 0) setMicMenuOpen(false);` | W2[ordinary chat] |
| C16 | chat | `                        aria-checked={pausePickMs === ms}` | `                        aria-checked={ms === 1500}` | W1 |
| C17 | chat | C15's `old` | `                          if (setConversationPauseMs(ms)) void 0;` | W2[ordinary chat] |
| A5 | va | `        console.warn('[voice] BF-1025: a pause observer of the voice-activity tap failed; the speech boundaries go on.', err);` | (empty) | V4 |
| A6 | va | `        _pauseObserverFailureReported = true;` | (empty) | V4 |
| R6 | ctl | `  if (_owns(owner)) owner.opts.onPause?.(pausing);` | `  owner.opts.onPause?.(pausing);` | K8 |
| R7 | ctl | `      console.warn('[voice] BF-1025: the pause getter of a conversation arm failed; the arm keeps the default pause.', err);` | (empty) | K10 |
| R8 | ctl | `      _pauseGetterFailureReported = true;` | (empty) | K10 |
| U5 | tun | `    console.warn('[voice] BF-1025: this browser refused to store the pause before sending; the stored pause stays in force.', err);` | (empty) | K9 |
| U6 | tun | `      console.warn('[voice] BF-1025: the stored pause before sending could not be read; conversation mode uses the default pause.', err);` | (empty) | K9 |
| U7 | tun | `      _readFailureReported = true;` | (empty) | K9 |
| C18 | chat | C15's `old` | `                          if (setConversationPauseMs(ms), true) setMicMenuOpen(false);` | W8 |
| C19 | chat | `                          else setPauseSaveFailed(true);` | (empty) | W8 |
| C20 | chat | `    setPauseSaveFailed(false); // a refused pick is reported until the menu next closes or opens` | (empty) | W8 |

- Totals: 41 rows (6 va, 8 ctl, 7 tun, 20 chat).
- **Lines with no row:**
  - The two cleanup `notePause(false)` lines (E6, E9): removing either in turn fails no case of File T4 (the supplementary probes X1 and X2, re-run on the repaired files: §7). They are kept for BF-918's R21, a merged `'inactive'` notice that never reaches the arm.
  - The catches in `_tellPause` and `_askedPauseMs`: removing the first try/catch fails V2 and removing the second fails K7 (the supplementary probes X3 and X4, re-run on the repaired files: §7).
  - The three test-reset lines (`_readFailureReported = false`, `_pauseGetterFailureReported = false`, `_pauseObserverFailureReported = false`) sit in test hooks that no production file calls (Absence Verified, row 12).

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only)

**Run A (audio):**
- `src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts`
- `src/audio/__tests__/conversationController.hangover.bf1025.test.ts`
- `src/audio/__tests__/conversationController.replyHold.bf1025.test.ts`
- `src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx`
- `src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts`
- `src/audio/__tests__/conversationController.test.ts`
- `src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts`
- `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`
- `src/__tests__/conversationSttRecovery.bf1029s3.test.ts`

**Run B (view):**
- `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`
- `src/__tests__/ProfileChatTab.conversationWiring.test.tsx`

Neither run includes a file on the lane's cap-culprit list. `npx tsc -b` runs through the guarded wrapper (`tsc_guarded.ps1`) on the repaired candidate before its review, and again in M3; the Build notes say whether a gate was running at each run.

| M | Who | Files | Commands | Records |
|---|---|---|---|---|
| M1 | Builder | T1 to T4, then P1 | Apply T1 to T4. Run the four §4 files: T2 and T3 do not load; V1, V2 and W1 to W7 are red; V3 is green. Write P1 and run them again; §4's table must hold. A red-listed case that is green, or a green-listed case that is red, is a hard stop. | each case's result in both runs |
| M2 | Builder | `voiceActivity.ts` (VA-E1 to E3), `conversationController.ts` (CC-E1 to E5), `ProfileChatTab.tsx` (E1 to E11) | Run A, then Run B: all green | each run's counts; sha256 of the 4 production files |
| Campaign | orchestrator | none | §6, guarded, one worker | the campaign of record |
| R1 | Builder | §3a: the test blocks (T1-R1 to T4-R4), then the production blocks (TUN-R1 to CH-R4) | Apply the test blocks; run T1, T2 and T4: §4's candidate table must hold, and every other case is green. Apply the production blocks; Run A, then Run B: all green. A case off its listed result, or a SEARCH that does not occur exactly once, is a hard stop. | each case's result in both runs; each run's counts; sha256 of the 4 production files |
| Campaign (round 1) | orchestrator | none | all §6 rows (every production file changed), then the probes X1 to X4; `npx tsc -b`; guarded, one worker | the campaign of record, replacing M2's |
| R2 | Builder | §3b: TUN-S1 and VA-S1 (comments only) | Apply the two blocks. No test and no build runs in this milestone. The sha256 of the two files must equal the oracle's, and each line that `git diff` shows added or removed starts, after its white space, with `*` or `//`. | sha256 of the 2 files; the changed lines |
| Campaign (round 2) | orchestrator | none | the rows of the two changed files (A1 to A6 and U1 to U7) and the probe X3, then Run A, Run B and `npx tsc -b`; guarded, one worker | the rows' results, which replace round 1's for those rows |
| M3 | orchestrator, after merging `origin/main` (tracker conflicts at the top of `PROGRESS.md`, `DECISIONS.md` and the ledger pair) | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:** apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it; do not adapt it. List any judgement made where this prompt is silent. No `git stash`; stage by path; never `git add -A`.
- **What the orchestrator re-runs:** if the campaign ran on M2's tree and a production file's sha256 changes later, rerun only that file's rows.

## 8. What does not change

- BF-316's 700 ms (H3 and K6), the 5 s cap (H4), and how the tap merges asked pauses (H2).
- `transformersStt.ts`, `IntentSurface.tsx`, `bargeInDetector.ts`, `useMeetingVoice.ts`, `voice.ts`.
- BF-1088's hold and timing, the release time, `canListen`, `replyActive`, and 2a's press lifecycle and its cue.
- The reopen flush and `stopVoiceActivity` (`voiceActivity.ts:543-556`, `:775-795`).
- The existing silent catches of `voiceActivity.ts`, and `_speechEndHangoverMs`'s unguarded read of each subscriber's value (round 1's F8, a follow-up on #2034).

## 9. Follow-ups

**Considered, deferred:**
- An open menu does not refresh when another tab picks a pause. The menu re-reads on open, and the controller reads storage on each frame.
- `role="status"` on a cue that appears at each long pause may be chatty for a screen reader. It matches 2a's cue; revisit if reported.
- A semantic end-of-turn model: AD-1389 (#1965).
- The refused-save notice is a `role="alert"` inside the menu's `role="group"`, which ARIA's menu model does not list as an owned element. It is announced at once, which a refused save warrants; revisit if a screen reader misreads it.
- A subscriber whose `speechEndHangoverMs` getter throws rejects the frame before the speech-end fan-out (round 1's F8, #2034).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1025 slice 2b-1 (#1959), UI only. Conversation mode's pause before sending becomes a per-browser setting picked in the mic-mode menu, and a pause that runs 700 ms shows "Still listening...". Contract: `prompts/bf-1025-s2b1-conversation-pause.md`, section 2.
>
> **Verify these properties:**
> 1. The tap tells `onPauseChange(true, now)` at the frame that starts the silence clock, and `(false, now)` at the frame of resumed speech inside the hangover. It tells nothing at the end of speech, and a throwing observer stops neither the other subscribers nor the speech boundaries (V1, V2).
> 2. The hangover an arm asks for is read as §2.3 states. It comes from the arm's getter, or is `CONVERSATION_PAUSE_DEFAULT_MS` when the getter is absent, throws or returns a non-finite value (K1, K3, K7, T7). When no tap subscriber asks for a longer hangover, as with press-to-talk and no conversation arm, the tap ends speech at 700 ms (K6; X1 after its disarm). The tap uses the longest hangover any subscriber asks for, up to 5 s (`voiceActivity.ts:121-128`), so while an arm asks for more, a subscriber that asks for none waits as long (X1 before its disarm). The browser recognition fallback has its own gap (`endOfSpeechGapMs`), which these cases do not test.
> 3. The store accepts a value only when it is exactly `String(ms)` of a choice, and falls back to the default on unreadable storage (K2, K5).
> 4. A pick never re-arms the controller, and the menu shows the stored pick each time it opens (W1, W2). A pick the browser refuses to store keeps the menu open, with the stored pick checked, and shows §2.7's notice until the menu next closes or opens (W8).
> 5. The cue appears after 700 ms of a pause. It is hidden while the agent's speech plays (W5) and while a crew member speaks in a group call (W9; the meeting-voice double reports a speaker in an active meeting and none outside one). It clears on resumed speech, end of speech, loop stop, a mode change and the controller's release (W3, W4, W6, W7, K4).
> 6. `conversationTuning.ts` imports nothing, and nothing else reads the removed `CONVERSATION_SPEECH_END_HANGOVER_MS` (`rg -n CONVERSATION_SPEECH_END_HANGOVER_MS ui/src` prints nothing).
> 7. An arm that no longer owns the controller hears no `onPause`, including from a stop the tap tells from its copy of the subscribers (K8).
> 8. The new catches report as §2.7 states; a once-per-page report appears once across repeated failures (K9, K10, V4).
>
> **Round 1.** Review the delta from `c88657eaa` to the repaired candidate against §3a and properties 2, 4, 5, 7 and 8; the findings it answers are round 1's F1 to F7.
>
> **Round 2.** Review the delta from `088c9a4f7` to the next candidate against §3b and the contract's text edits (§2.3, §7, §11, §12 and §15); the findings it answers are round 2's R2-F1 to R2-F4. The code delta is two comments: each line `git diff` shows added or removed in the two production files starts, after its white space, with `*` or `//`.
>
> **Consumers:**
> - the tap's other subscribers (`transformersStt.ts:862`, `whisperStt.ts:164`, `bargeInDetector.ts:134`, `ProfileChatTab.tsx:486`);
> - both arms of `ProfileChatTab`;
> - the test files that factory-mock the controller (`rg -l "vi\.mock\([^)]*conversationController" ui/src`);
> - `conversationController.test.ts:168`, which calls `onSpeechEnd` on every subscriber of its tap double (§5);
> - the `?raw` scanners of `ProfileChatTab.tsx` (`voicewave`).
>
> **Live probes.** None.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:**
- Note the entry at the top of `PROGRESS.md` and the first `### ` heading under `## Era V` in `DECISIONS.md` on that day.
- `grep -c -F "### BF-1025 slice 2b-1 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's red-first, M2's counts, R1's red-first and counts, the round-1 campaign of record (it replaces M2's) with the rows of the two files that §3b changed re-run, each review round, and the departures: `tsc -b` ran on `c88657eaa` before review under the old §7 rule (exit 0, 18.5 s, guarded wrapper); M1's commit message `2f7187206` cites Build notes that did not exist yet; X5 is superseded by rows C17 and C18; the first run of rows C15, C17 and C18 did not compile, and the rows were re-run after `088c9a4f7` amended their `new` texts; R1's red-first ran in two parts, because block T2-R2's call of the new test hook fails every case of file T2 until block TUN-R3 exists; `tsc -b` on the repaired candidate ran while a gate was running (the guarded wrapper's record says so); and the message of commit `61e536137` says that press-to-talk "arms nothing" (round 2's R2-F2: §3b repairs the comment, and the message is not rewritten).
2. **`PROGRESS.md`:** a new top entry, dated with the host's local date: `**BF-1025 slice 2b-1 (<date>), #1959 -- conversation mode's pause before sending is a per-browser setting (1 to 3 s), and a long pause says "Still listening...".**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12, steps 2 to 5);
   - **Remaining on #1959:** 2b-2, 2b-3 (or the Architect's ruling), 2b-4, 2c, 2b-5;
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1025 slice 2b-1 -- conversation mode's pause before sending is a per-browser setting, and a long pause says "Still listening..." (<date>, #1959)
   - **The rule.** In conversation mode the Captain's turn ends after the pause he picks in the mic-mode menu ("Pause before sending": 1, 1.5, 2, 2.5 or 3 s; 1.5 s when nothing valid is stored), kept in this browser's localStorage (`hxi_conversation_pause_ms`). The open mic reads it at each silent frame of a pause after the first, so a pick applies without a re-arm; a pick the browser refuses to store keeps the menu open and says so; press-to-talk, which does not arm the controller, keeps its local capture's 700 ms. Once a pause has run 700 ms the view says "Still listening..." until speech resumes, the speech ends, the voice-activity loop stops or the open mic ends; it is not shown while the agent or a crew member speaks.
   - **Why.** #1959: thinking pauses in lessons run past 1.5 s, and the right pause depends on the speaker, the microphone and the room.
   - **Not covered.** Automatic barge-in in calls (2b-2), calibration (2b-3), group-call barge-in (2b-4), server logging (2c, 2b-5), a semantic end-of-turn model (AD-1389, #1965).
   - **Rejected.** A config field (the value belongs to one speaker and room); a grace window after the pause (same end time, plus a held-but-not-pending state for BF-1088); re-arming on a pick (drops held speech); a `<select>` in the role="menu" popover; keeping the default in the controller (factory mocks of the controller would throw when the view reads it).
4. **`docs/development/roadmap.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. PR text rules and the live check

**Title:** no `AD-` or `BF-`, and none of close, fix or resolve: `HXI voice: pick the pause before sending in conversation mode, and see "Still listening..."`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect: the choices and the kept 1.5 s default; a getter the tap reads during a pause (§2.3; no re-arm); a refused save reported in the menu (§2.7); the cue's 700 ms rule and when it hides; the default moved to `conversationTuning.ts`.
- Review rounds and `Size findings: <n>`.
- The gate label (alone `bf-1025-s2b1`; batched with BF-1090, the batch's label), its kind and its worker count.
- The live check below.
- `Refs #1959`, with no closing word. **It closes no issue:** #1959 still has 2b-2, 2b-3, 2b-4, 2c and 2b-5.

**Commit messages** end their prose with `Refs #1959`, before the standard trailers, which stay last.

**Pre-push scan:** the scan of `prompts/bf-1025-s2a-press-stops-speech.md` §12, over the commits, the title and the body, prints nothing.

**The live check (the Captain's actions).** Prerequisites, all of them:
- The local speech model is loaded: the mic's tooltip shows it ready. The browser's own recognition, the fallback, ends speech after a fixed 1.5 s gap (`endOfSpeechGapMs: 1500` in `ProfileChatTab.tsx`), so this check needs the local model.
- Ezri's 1:1 chat is open, not a call, and TTS for Ezri is off, so no reply audio hides the cue or holds the open mic.
- The browser's audio loop is running: `perception.vad_engagement_enabled` is true in the ship's configuration (the checked-in `config/system.yaml` sets it under `perception:`, and `ui/src/App.tsx:114-124` starts the loop only then). The pause events and the pause he picks both live in that loop.
- Each of steps 3 and 4 starts with the open mic armed afresh. The release time (`cognitive.conversation_silence_timeout_ms`, 30000 in the checked-in `config/system.yaml`) starts when the agent's reply ends, keeps running while he speaks and is cancelled when his next utterance has been transcribed, so an open mic that has already answered once can release in the middle of a long pause, and "Open mic off. Press the mic to turn it back on." then shows. An open mic armed afresh has no release time running until its first reply: in a 1:1 chat the timer starts only in `_enterSilencePending`, which `markAgentReplyComplete` calls when a reply ends (Verified for the round-2 repair, rows 1 and 2). Step 2 and the start of step 4 arm it afresh by picking Press to talk and then Conversation mode (the arm effect of `ProfileChatTab.tsx` arms the controller only in Conversation mode: row 3). If "Open mic off" shows during step 3 or 4, or either step has to be repeated, arm the open mic afresh as step 2 does (pick Press to talk, then Conversation mode; the stored pause stays), then repeat that step. Step 5 needs no arm. Before going on from step 3 or 4, wait until Ezri's reply shows: the next step's pick of Press to talk ends the arm, and a reply still on its way is then dropped (`conversationController.ts:594`).
1. In `D:\ProbOS`, run `cd ui; npm run build`, then hard-refresh the HXI.
2. Right-click the mic (or press Shift+F10 on it), pick **Press to talk**, then right-click it again and pick **Conversation mode**: this arms the open mic afresh. Open the menu again and pick **1.5 s** under **Pause before sending** (the menu closes). Open it again: **1.5 s** is checked. Close it.
3. Say a sentence, stop for about 1.2 s, finish it, then stay silent. During the stop, "Still listening..." appears 0.7 s into it and goes when he speaks again. After he finishes, it appears 0.7 s into the silence and goes 1.5 s after he stopped: the utterance closes then. Once the speech model has transcribed it, one message holding the whole sentence is sent.
4. Pick **Press to talk**, then right-click the mic again and pick **Conversation mode**: this arms the open mic afresh. Open the menu again and pick **3 s** (the menu closes; open it again: **3 s** is checked). Say a sentence with a 2-second pause in the middle, then stay silent. "Still listening..." shows from 0.7 s into the pause until he speaks again; the utterance does not close at the pause. After he finishes, it shows from 0.7 s into the silence until 3 s, when the utterance closes, and one message holding both halves is sent after transcription. "Open mic off" does not appear during this step.
5. Pick **Press to talk**, press the mic, say a few words, pause for about 1.5 s, then say a few more. The press capture's utterance closes 0.7 s into the pause, as before this change (BF-316), so the message he sends holds the words before the pause and not the words after it. "Still listening..." does not show.

Not in the live check: the cue's hiding while speech plays. In a 1:1 chat his speech over Ezri's stops her (barge-in, `conversationController.ts:497-510`), so it has no reliable stimulus here; W5 and W9 pin it.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists: `ui/src/audio/conversationTuning.ts`, `voiceActivity.ts`, `conversationController.ts`, `ProfileChatTab.tsx`, the four §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. In a batch, BF-1090's files are added.
3. M1, M2, R1 and R2 match §4 and §7; `npx tsc -b` passes on the repaired candidate and again after the merge, and the whole UI suite passes after the merge. Report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1025 slice 2b-1 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label <label> --receipt logs/gates/<label>.receipt.json`.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**External** (the sources below come from the 2b plan):
- [LiveKit turn handling](https://docs.livekit.io/reference/agents/turn-handling-options/) and [Pipecat's Silero VAD analyzer](https://docs.pipecat.ai/api-reference/server/utilities/audio/silero-vad-analyzer.md) both expose the end-of-speech silence as a tunable parameter. **Absorbed:** the pause is a setting, per browser.
- Semantic end-of-turn detection (LiveKit's turn detector, Pipecat's smart-turn): considered, deferred to AD-1389 (#1965).
- `docs/research/reference-projects.md`: the Speech and voice rows were last reviewed 2026-11-29 and 2026-12-04 at a 180-day interval, so none is overdue on 2026-12-19. 2a's suggestion of a LiveKit Agents row stands.

**Internal:** BF-316 (the 700 ms floor), BF-1025 S1 (the 1.5 s default and the 5 s cap), BF-918's R21 (a merged `'inactive'` notice), BF-1032 (`onLoopStopped`), BF-1022 (the reopen flush tells `onSpeechEnd`).

**Blind spots settled:**
1. A cue that lies while the agent speaks (W5) or a crew member speaks in a group call (W9).
2. A cue stuck after the controller's release (W7), a loop stop or the end of speech (K4, W4).
3. A pick that re-arms and drops held speech (W2).
4. A stale tick after another tab's pick (re-read on open, W1).
5. A failing pause getter (K7).
6. Press-to-talk inheriting the stored pause (K6).
7. Unreadable storage (K5).
8. A default the view reads from a module that tests factory-mock (§2.1).
9. A save the browser refuses (W8).
10. A finished arm hearing a stop told from a copy of the subscribers (K8).
11. Silent failures in the new catches, without per-frame spam (K9, K10, V4).

## 15. Verified Against Codebase (2026-12-19, base `origin/main` `cf1ffd30b`, clean)

```
ui/src/audio/voiceActivity.ts
  :77-95   PcmTapHandler; :88 speechEndHangoverMs?: number; :94 onLoopStopped?(): void
  :112     const SILENCE_HANGOVER_MS = 700;   :114 SPEECH_END_HANGOVER_MAX_MS = 5000
  :115-122 _speechEndHangoverMs reads handler.speechEndHangoverMs per call
  :158     function _loopStale(loop)
  :216-220 resumed speech resets tapSilenceStartAt; :225-227 clock start and per-frame hangover read
  :241     if (_loopStale(loop)) return;
  :543-556 _flushSpeechForReopen tells onSpeechEnd; :775-795 stopVoiceActivity tells onLoopStopped
  :866-874 subscribePcm
ui/src/audio/conversationController.ts
  :60-65   imports (voiceActivity, voice, bargeInDetector)
  :88-150  ArmOptions; :137 onCapture
  :199-201 CONVERSATION_SPEECH_END_HANGOVER_MS = 1500;  :202 REPLY_POLL_MS doc
  :392     function _wireSubscriptionsAndListen
  :406-416 vadHandler (onFrame, onSpeechStart, speechEndHangoverMs; no onSpeechEnd, no onLoopStopped); _subscribePcm(vadHandler)
ui/src/components/profile/ProfileChatTab.tsx
  :31-37   controller import; :148-151 conversationSilenceTimeoutMs
  :453     const [ttsActive, setTtsActive]; :523 micMenuOpen; :540-541 openMicReleased, openMicEpoch
  :695-700 mic-mode hydrate effect; :718-763 speech events set ttsActive ('end' clears it)
  :1325    speakingAgentId from useMeetingVoice
  :2395-2437 call arm and cleanup; :2468-2471 armOpts head; :2619-2641 1:1 onStateChange, cleanup, deps
  :2916-2927 BF-1088 and 2a cues; :3567-3648 mic-mode menu (role="menu", menuitemradio)
ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts   :63-77 subscribeRecorder; :178-202 H5 (file end)
ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts  :36-40 imports; :94-118 hooks; :122 X1; :145-149 file end
ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts :61-73 imports; :274-288 T7
ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
  :1-7 header; :8-15 RTL import; :22-25 MeetingHooks; :132 meeting; :171-173 voiceActivity mock
  :371-377 mountDm; :423-431 advance, advanceUntilInactive; :451 cue; :453-479 beforeEach (meeting.speaking reset)
  :602-626 P6 pattern (release time 1000, it.each); :922-928 file end
ui/vitest.config.ts:7 environment: 'jsdom'
```

### Absence Verified (2026-12-19)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No pause API or cue exists yet | `rg -n "onPauseChange\|onPause\b\|conversationTuning\|hxi_conversation_pause\|Still listening\|stillListening\|getConversationPauseMs" ui/src` | nothing | yes |
| 2 | The constant has no reader outside the controller and T7; the controller is the only subscriber asking for a pause | `rg -n "CONVERSATION_SPEECH_END_HANGOVER_MS\|speechEndHangoverMs\|SILENCE_HANGOVER_MS" ui/src` | `conversationController.ts:201,412`; `replyHold:37,63,276,280,287`; type lines `heldTurn.bf1088:39`, `capture.bf1025s2a:75`; `voiceActivity.ts:87,88,112,115,116,118,223,227`; `voiceActivity.hangover:63,74` | yes |
| 3 | Tap subscribers | `rg -n "subscribePcm\(" ui/src -g '!**/__tests__/**'` | `conversationController.ts:416`, `transformersStt.ts:862`, `whisperStt.ts:164`, `bargeInDetector.ts:134`, `ProfileChatTab.tsx:486`, `voiceActivity.ts:866` (definition) | yes |
| 4 | `tapSilenceStartAt` is written only in `voiceActivity.ts` | `rg -n "tapSilenceStartAt" ui/src` | `voiceActivity.ts:152,207,220,225,226,227,229,547,760` | yes |
| 5 | No test counts menu items or roles | `rg -n "menuitemradio\|getAllByRole\('menuitem\|role=\"menu\"\|getByRole\('menu'" ui/src -g '**/__tests__/**'` | nothing | yes |
| 6 | Tests factory-mock the controller, so a value the view reads cannot live there | `rg -l "vi\.mock\([^)]*conversationController" ui/src` | 22 files (`bf300`, `bf294`, `voiceE2E.smoke`, `bf293`, `voiceE2E.preload.bf1029s2`, `bf292`, `bf290`, `bf1029`, `bf1022`, `ad826`, `conversationWiring`, `bf301`, `bf764`, `bf718`, `bf1027`, `groupsend`, `preload.bf1029s2`, `ad1291.e2e`, `audioControl`, `bf767`, `groupReplyIdentity`, `issue1340.groupUnmount`) | yes: §2.1 |
| 7 | `onLoopStopped` implementers | `rg -n "onLoopStopped" ui/src -g '!**/__tests__/**'` | `transformersStt.ts:675`, `voiceActivity.ts:94,790` | yes |
| 8 | The new single-line `old`s of §6 do not exist yet | `rg -n "^\s*\{micMode === 'conversation' && \(\|^    \}, [A-Z_]+\);$\|^\s*if \(micMenuOpen\)" ui/src/components/profile/ProfileChatTab.tsx` | nothing | yes |
| 9 | `?raw` importers of the changed files | `rg -n "(ProfileChatTab\|voiceActivity\|conversationController)(\.tsx?)?\?raw" ui/src` | 7 files, all `ProfileChatTab.tsx?raw`; their pinned strings are listed in §5 | yes |
| 10 | The two harnesses of §5 do not arm this controller | `rg -n "armConversationMode\|conversationController" ui/src/__tests__/IntentSurface.audioRender.test.tsx ui/src/audio/__tests__/useMeetingMic.test.tsx` | nothing | yes |
| 11 | Writers of `meeting.speaking` in T4 (at `c88657eaa`) | `rg -n "meeting\.speaking" ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` | `:202` (mock), `:506` (reset), `:715` (P9, group call), `:1060`, `:1064` (W5, removed by T4-R3) | yes |
| 12 | The reset hooks have no production caller | `rg -n "_resetPcmSubscribers\(\|_resetConversationControllerForTests\(" ui/src -g '!**/__tests__/**'` | the two definitions only: `voiceActivity.ts:902`, `conversationController.ts:852` | yes |
| 13 | No T4 case turns call audio off | `rg -n "callAudio: false\|callAudioEnabled: false" ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` | nothing | yes |
| 14 | The round-1 names are new, and no once-per-page warning helper exists | `rg -n "_forwardPause\|_pauseGetterFailureReported\|_readFailureReported\|_pauseObserverFailureReported\|_resetConversationTuningForTests\|pauseSaveFailed\|profile-chat-pause-save-failed\|\[voice\] BF-1025" ui/src`; `rg -n "[wW]arned\b\|warnedOnce\|_warned" ui/src -g '!**/__tests__/**'` | nothing; nothing | yes |
| 15 | `onPause` setters | `rg -n "onPause[:?(]" ui/src` | `conversationController.ts:147,437-439`; `ProfileChatTab.tsx:2456,2507`; T2 `:164` | yes |

### Verified for the round-1 repair (2026-12-19, candidate `c88657eaa`)

ui/src/audio/voiceActivity.ts      :87-88 hangover doc; :120-127 _speechEndHangoverMs (F8); :129-139 _tellPause; :244-247 first silent frame starts the clock; :563-576 and :807-815 snapshot loops; :886-893 subscribePcm; :902-905 _resetPcmSubscribers
ui/src/audio/conversationController.ts  :139-147 ArmOptions docs; :223-229 _owns; :399-409 _askedPauseMs; :425-441 vadHandler; :497-510 barge-in; :725-750 disarm bumps the generation; :852-864 reset
ui/src/audio/conversationTuning.ts  :6-7, :22-33, :37-45
ui/src/audio/useMeetingVoice.ts     :121-131 the batch gates
ui/src/components/profile/ProfileChatTab.tsx  :554; :727-730; :812-834 the outside-click close; :2399-2402 press-to-talk disarms; :2409-2471 the call arm (any participant count); :3322; :3352-3367; :3611-3615; :3700-3734
ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx  :25-29 types; :199-204 mock; :244-246 GROUP, MIC_KEY; :395-408 mountDm, mountGroupCall; :496-535 hooks (no restoreAllMocks); :711-744 P9; :1049-1068 W5; :1106-1112 W7 end
docs/development/engineering-principles.md :16-22

### Verified for the round-2 repair (2026-12-19, candidate `088c9a4f7`; the code lines are those of `ui/src` at R2, `598bfb5de`)

| # | Claim | Command | Result | Holds? |
|---|---|---|---|---|
| 1 | In a 1:1 chat the release timer starts only in `_enterSilencePending`, which the 1:1 arm reaches from `markAgentReplyComplete` | `rg -n "_enterSilencePending\(" ui/src/audio/conversationController.ts`; `rg -n "markAgentReplyComplete\(\)" ui/src/components/profile/ProfileChatTab.tsx` | the definition `:679`; calls at `:585` (after `submitTranscript`, an option only the call arm passes), `:643` (`_holdTranscript`, reached only when `submitTranscript` is set), `:672` (`markAgentReplyComplete`) and `:730` (`_refreshSilenceTimer`, which acts only while a timer is pending); the view calls `markAgentReplyComplete()` at `:2561`, `:2571` and `:2600` | yes |
| 2 | A speech start leaves the release timer running, and an accepted transcript cancels it | `rg -n "_cancelSilenceTimer\(" ui/src/audio/conversationController.ts` | the definition `:733`; calls at `:524` (a barge-in, in `agent_speaking`), `:560` (an accepted transcript), `:683` (a re-entry of `_enterSilencePending`) and `:831` (a disarm); `_onVadSpeechStart` calls it only in `agent_speaking` | yes |
| 3 | Press-to-talk does not arm the conversation controller: the arm effect arms it only in Conversation mode, and its press capture arms the speech module | `rg -n "armConversationMode\(\|disarmConversationMode\(\|armWhisperStt\(" ui/src/components/profile/ProfileChatTab.tsx` | the effect returns after `disarmConversationMode()` (`:2403`) when the mode is not Conversation; the arms are `:2427` (a call) and `:2669` (a 1:1 chat); `disarmConversationMode()` also at `:2414` and `:2421`; the press capture's `armWhisperStt(scope)` at `:3369` | yes |
| 4 | The browser recognition fallback has a gap of its own | `rg -n "endOfSpeechGapMs" ui/src/components/profile/ProfileChatTab.tsx` | `:3324`, `endOfSpeechGapMs: 1500` | yes |
| 5 | §3b's blocks apply once to R1's files, and the files equal the committed R2 | the orchestrator's oracle script (sections 3, 3a and 3b), then `Get-FileHash` of the two files | `TUN-S1` and `VA-S1` each occur once; sha256 `E7B6FD44DCBF49AB8EDB1490BBC17CA1BDEABF075C6DDE9B202CCE0EFFD8BDB9` (`conversationTuning.ts`) and `76BCAC6C57778E443B64ADE6059AAF8A56BF6CF27CB99CFBE1C558D982893AB8` (`voiceActivity.ts`), equal to the work tree's; each §6 `old` still occurs once | yes |
| 6 | R2's code delta is comments only | `git diff -U0 088c9a4f7 598bfb5de -- ui \| Select-String '^[+-]' \| Where-Object { $_.Line -notmatch '^(\+\+\+\|---)' -and $_.Line -notmatch '^[+-]\s*(\*\|//)' }` | nothing (the numstat of the two files is `3 2` and `1 1`) | yes |

## Build notes

Written at M3 on 2026-12-19 from the tree at `4c2ec981d` (branch `fix/bf-1025-s2b1-conversation-pause-20261219`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree.

### What was built

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `32977c6b7cd52d12f15995bac6892abda53e8f61` | The build prompt (the contract): conversation mode's pause before sending becomes a per-browser setting, and a long pause says "Still listening..." | `4c79d5dd0cc311bab9b3c10a854e84871b417aa2` | `19ca3b47e1ce7a9a818d4d4bd68df0eb4e0a1d81` |
| `ba1ea7504cd64fe98b466a8ca4e913495249e27c` | The contract's red-first totals follow the table above them (one case was undercounted) | `2e1bcb15721f3527c0bdfa3d1733c8bd878b07d0` | `19ca3b47e1ce7a9a818d4d4bd68df0eb4e0a1d81` |
| `2f718720600b48157065eda05298c4cf5c164dcb` | M1: the four test files and the settings module (the pause setting) | `c3588b21ace2f2b2b158ed33ad9304b7631f7912` | `dd468ae5b3910b3984bec840ee2e0ca27f4b3449` |
| `94756f53e587e737c4426a0f8920524db39009c9` | M2: the production blocks (the tap's pause events, the controller's getter and forwarding, the view's cue and menu control) | `54b0d77fe0b6faf8c1e2e35f69e3ff316a336cec` | `fdb5515f3c93fefeeb51b5e6fdc6433c7225d615` |
| `c88657eaa66900542fa8f72ce2008ea7e0088794` | The contract's live check names the audio-loop prerequisite, and the menu close on a pick gets a mutation row (C17); the first candidate | `4edc795b7f506bb51f555e25251c9048539cd7e9` | `fdb5515f3c93fefeeb51b5e6fdc6433c7225d615` |
| `8b71c7a801d6d3cce58dff744243508b34be792a` | The contract takes the Architect's ruling on review round 1 (section 3a's repair blocks, a live check that can be repeated, the added mutation rows) | `3bb106e33a9d2d1ca5a6752fc4a1f33788145c23` | `fdb5515f3c93fefeeb51b5e6fdc6433c7225d615` |
| `61e5361376a800b829fcb6d29d687583fdcc0238` | R1: the round-1 repair (a refused pick keeps the menu open and says so; the controller forwards a pause only for the arm that owns it; each new catch reports) | `41bff30bdce5fe4374513b2e061d36b85dcc02be` | `bda9295d3ab0cafda615dbf2243df7480dfd8e20` |
| `088c9a4f724557611f7ae184e98ddc41431cd8b3` | Three mutation rows keep the pick handler's else attached (their first scratch edits did not compile) | `4cf502f7f900629027a20ba6eceec83de40c6cc0` | `bda9295d3ab0cafda615dbf2243df7480dfd8e20` |
| `aef77a22b76a73063233000b1fe25f77de36b53f` | The contract's section 3b and section 2.3: the two comment repairs of review round 2 | `78c90fa3ef6c31b5eb1df7ae8353874a166fb101` | `bda9295d3ab0cafda615dbf2243df7480dfd8e20` |
| `598bfb5de41b8a5e4b201536f66b14039616ba6b` | R2: the two comment repairs of review round 2 (press-to-talk does not arm the conversation controller; an observer that throws may throw again) | `a22cf0a8a5bc637b9efef285c4cdd042418092f2` | `30a927a492c889cb88e0f426464c1a47a9d02cb1` |
| `62cafc7f3d11c92db37fba590a002347e334a084` | The contract answers review round 2: the live check re-arms the open mic before the long steps, section 7's type-check sentence, the press-to-talk wording, the record of what ran, section 15's commands | `8776df51e7f7a482e08c5bf2181303bc57113bf7` | `30a927a492c889cb88e0f426464c1a47a9d02cb1` |
| `48b35d723dea4ab153dfc8deaa3d32c555202463` | Section 3b names the two lines block TUN-S1 replaces, and the tracking item says each review round | `ab75607ef41be6329d6f76e0a454ae7771139017` | `30a927a492c889cb88e0f426464c1a47a9d02cb1` |
| `45fd53bf0371d04bce4d637cbaa373cced2c1d7f` | The live check's recovery sentence and review property 2, in the wording of the Architect's round-three ruling (no fourth round) | `1658f4d586889877e3bc51a51c77a4af1f298ab3` | `30a927a492c889cb88e0f426464c1a47a9d02cb1` |
| `4c2ec981d2725665334d4ee71d551c3fceeeb1d2` | The batch merge: the branch of BF-1090 (f5fb43c23) merged into this branch | `f2f950f0fe08ec6249013856042ce92796610dd6` | `c5c724c14d5b7772c8ce4317e06a5fc879c1c0d6` |

This change's lists below are taken from `f5fb43c23c2cc34d4fee4a4770ec71068fa1a565`, the tip of BF-1090's branch: the batch merge brought it into this branch (together with `origin/main` `f83a0eaf1`, which that branch holds), so the lists show this change's own commits and files. `git diff --name-status f5fb43c23 4c2ec981d -- ui`, at `4c2ec981d`:

```
M	ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts
M	ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts
M	ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts
M	ui/src/audio/conversationController.ts
A	ui/src/audio/conversationTuning.ts
M	ui/src/audio/voiceActivity.ts
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

`git diff --numstat f5fb43c23 4c2ec981d -- ui`, at `4c2ec981d`:

```
229	0	ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts
5	5	ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts
74	0	ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts
49	7	ui/src/audio/conversationController.ts
64	0	ui/src/audio/conversationTuning.ts
31	1	ui/src/audio/voiceActivity.ts
101	1	ui/src/components/profile/ProfileChatTab.tsx
238	3	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

The eight files are the contract's blocks, in two stages. The orchestrator's scripts `check_blocks_bf1025s2b1.py` and `check_blocks_bf1025s2b1_r1.py` (not in the repository) applied the module and the blocks of sections 3 and 4 to the base's files, and then section 3a's repair blocks to the result, asserting that each SEARCH occurs once at its step and that each `old` line of section 6 occurs once in the final text. The files of the tree of `94756f53e` (the first candidate, `c88657eaa`) have the sha256 of the first stage (working-tree line endings): `conversationTuning.ts` `E9083FAD800B5A325D2FF4C883C149F0E24028D2F000239E7C0A78A7D2B621E4`, `voiceActivity.ts` `C32CB313123D990E6EA2EAE15140DE2F8982BBFED5F8A4624C35AB579ABAA55E`, `conversationController.ts` `0E43D83DDFFCD6742E08C3A38A764C533094E834776AF9DE6A3EE594AFF07C1F`, `ProfileChatTab.tsx` `459774B7E3966EAF2B94ECB90074C98B9F56C765EA46BA318499195A101D9199`, `voiceActivity.hangover.bf1025.test.ts` `969F0E440F6B64E850832B70E70B327378EE0401374FECFEF9DEAB9048285FCE`, `conversationController.hangover.bf1025.test.ts` `92C53A1CC58D006467C25FD39A0A0AB381C0A23EB9DD1C30D6CD7A984F9E4112`, `conversationController.replyHold.bf1025.test.ts` `ACF185E584BF8A2DD52EA06B6E3710FD3657816B6599A1B18ADE7158977595E6` and `ProfileChatTab.pressStop.bf1025s2a.test.tsx` `DA57DDDD70F927E4278F764B2045117F2A5DA9F5695B628990FB3D29BC9EA881`. The files of the tree of `61e536137` (the repair, R1) have the sha256 of the second stage: `conversationTuning.ts` `38279054C9D7EDB25D981282704ED49F3E8F75729E6661D7497F21FF3DBDF7FA`, `voiceActivity.ts` `A7D8B0E09F48FA1D5A7563A2FDFE69DFE0D34033C46D7B7E2005E33328B660D6`, `conversationController.ts` `CAED9453AF1B2E85D863AD8FB8985499DADBCE4D1F3CFEAFAE970FA575C64238`, `ProfileChatTab.tsx` `BC386C04220DF46955D265E27A84C9070AA5FAB227C135D5273D6DC9E33F6270`, `voiceActivity.hangover.bf1025.test.ts` `B3E58864C6C41F8053AED2726F142504C78E83C4D22052F1D679BDB141C92CEB`, `conversationController.hangover.bf1025.test.ts` `243CE37766E3D307262B2B0463C639704AC68F33C4D9704BB31DAD3DEBB2F8EB` and `ProfileChatTab.pressStop.bf1025s2a.test.tsx` `19E55400437305A0689ECE67A147BD0D41358AD5150FE4359931F88B27150AB7`; `conversationController.replyHold.bf1025.test.ts` did not change in R1. The files of the tree of `598bfb5de` (the round-2 repair, R2: two comments) have the sha256 of the third stage, and the same two files are in the final tree: `conversationTuning.ts` `E7B6FD44DCBF49AB8EDB1490BBC17CA1BDEABF075C6DDE9B202CCE0EFFD8BDB9` and `voiceActivity.ts` `76BCAC6C57778E443B64ADE6059AAF8A56BF6CF27CB99CFBE1C558D982893AB8`; the other six equal the second stage in the tree of R2. R2's diff shows only lines that start, after their white space, with `*` or `//`. The batch merge then changed one of the six, `ProfileChatTab.tsx` (BF-1090's branch holds main's call-greeting work): its sha256 in the final tree, at `4c2ec981d`, is `F998313D8361A9B1F891EC3658BA9A27EC0C48A9AC637B46CE455AE5F8AFBE02`; the other five are the second stage's.

### Red first (M1), the focused sets (M2) and the repair (R1)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker; each line is the run's `Test Files` and `Tests` lines from its log, and the red cases are the failing case ids with the number of runs of each):

| Run (label) | What was run | `Test Files` | `Tests` | Red cases (runs) |
|---|---|---|---|---|
| `m1-2b1-baseA` | Run A (the nine audio and recovery files of the contract's section 7) on the unedited tree | 9 passed (9) | 154 passed (154) | none |
| `m1-2b1-baseB` | Run B (the six view files of section 7) on the unedited tree | 6 passed (6) | 113 passed (113) | none |
| `m1-2b1-red` | the four test files with the tests applied and neither the module nor a production block (the two controller files do not load) | 4 failed (4) | 13 failed, 27 passed (40) | V1, V2, W1, W2 x2, W3 x2, W4, W5, W6 x2, W7 x2 |
| `m1-2b1-p1` | the same four files with the module added and no production block | 3 failed, 1 passed (4) | 16 failed, 42 passed (58) | K1, K3, K4, V1, V2, W1, W2 x2, W3 x2, W4, W5, W6 x2, W7 x2 |
| `m2-2b1-runA` | Run A with the production blocks (the candidate `c88657eaa`) | 9 passed (9) | 164 passed (164) | none |
| `m2-2b1-runB` | Run B with the production blocks (the candidate `c88657eaa`) | 6 passed (6) | 124 passed (124) | none |
| `r1-2b1-red` | R1 part 1a: the repair's test blocks except T2-R1 and T2-R2 on the candidate, no production block (the three files T1, T2 and T4) | 3 failed (3) | 5 failed, 49 passed (54) | K8, K9, K10, V4, W8 |
| `r1-2b1-t2hook` | R1 part 1b: the file T2 with T2-R1 and T2-R2 added, before the hook exists (TUN-R3 not applied) | 1 failed (1) | 11 failed (11) | K1, K2, K3, K4, K5, K6, K7, K8, K9, K10 |
| `r1-2b1-runA` | Run A with the repair's production blocks | 9 passed (9) | 168 passed (168) | none |
| `r1-2b1-runB` | Run B with the repair's production blocks | 6 passed (6) | 126 passed (126) | none |

The first failing assertion of each red case in the run `m1-2b1-p1` (the tests and the module, no production block): V1 and V2 fail where they compare the pauses the tap told with the expected events (the tap told none); K1 fails at its first assertion on the utterance count (the controller ended the utterance inside the 2.5 s pause: two starts instead of one); K3 at the count of ends (an end where none should be yet); K4 at the pauses heard (none); W1 at the missing `Pause before sending` group; W2 at the missing `profile-chat-pause-3000` item; W3 at the missing cue text; W4 to W7 at the cue they expect to see first (not there). In the run `m1-2b1-red` (no module) the two controller test files do not load: `Failed to resolve import "../conversationTuning"`.

The first failing assertion of each red case in the run `r1-2b1-red` (the repair's tests on the candidate, no production block; Part 1a of R1): V4 at the once-per-page filter of the `[voice] BF-1025: a pause observer ...` warnings (none were written; expected a length of 1); K8 at `expect(heard).toEqual([true])` (it was `[true, false]`: the removed arm's handler, still in the stop's copy of the subscribers, forwarded the loop stop's `false`); K9 at the count of refused-write warnings (0 of 3); K10 at the once-per-page filter of the getter's warnings (none were written); W8 at its first look-up of the open menu (`getByTestId('profile-chat-mic-mode-menu')` found nothing: the menu closed on the refused pick). W9, the retitled V3 and the narrowed W5 were green on the candidate, as the contract's table says. In the run `r1-2b1-t2hook` (Part 1b: the two blocks T2-R1 and T2-R2 added, which call the new test hook `_resetConversationTuningForTests` in the file's `beforeEach`, and no production block) every case of the file fails with `TypeError: _resetConversationTuningForTests is not a function`: the hook exists only after block TUN-R3. That is why the Builder applied T2-R1 and T2-R2 after the first run (departure 4 below).

### Campaign of record (round 1)

Each run is `tools/run_bf1025s2b1_rows.py` (the orchestrator's script, not in the repository) calling the guarded wrapper once on the test file of the row's named case, with the row's scratch edit (section 6) applied to its production file; the script asserts the sha256 of the four production files before it starts, and each scratch edit was reverted by restoring the file's bytes and comparing the sha256. Rows R1 to R8 (on `conversationController.ts`) ran on the tree of `61e536137`, where the four production files have the second-stage sha256 above; `conversationController.ts` has the same sha256 in the final tree. The baseline and the rows of the three files that R2 or the batch merge changed (A1 to A6 on `voiceActivity.ts`, U1 to U7 on `conversationTuning.ts`, C1 to C20 on `ProfileChatTab.tsx`) were re-run on the batch tree at `4c2ec981d` (final-tree sha256 above), and those results replace the round-1 runs of the same rows. A kill counts only when it comes from the case the row names. The baseline runs the four test files of section 4. This campaign replaces the first one, which ran on the first candidate (`c88657eaa`): that one had the baseline and 30 rows, each killed by the case it names, and its records are in the orchestrator's session files, not in the repository. Rows C15, C17 and C18 were run more than once: their first `new` texts (section 6 as written for R1) left the pick handler's `else` dangling, so esbuild reported `Unexpected "else"` and no case ran; the contract's commit `088c9a4f7` amended the three `new` texts and the rows were re-run on the tree of `61e536137` and then on the batch tree; the table holds the batch tree's runs.

| Run | File | Named case | `Tests` line | Cases that failed (named case in bold) |
|---|---|---|---|---|
| BASE | none | - | 64 passed (64) | none |
| A1 | voiceActivity.ts | V1 | 3 failed, 6 passed (9) | **V1**, V2, V4 |
| A2 | voiceActivity.ts | V1 | 3 failed, 6 passed (9) | **V1**, V2, V4 |
| A3 | voiceActivity.ts | V1 | 2 failed, 7 passed (9) | **V1**, V2 |
| A4 | voiceActivity.ts | V1 | 3 failed, 6 passed (9) | **V1**, V2, V4 |
| A5 | voiceActivity.ts | V4 | 1 failed, 8 passed (9) | **V4** |
| A6 | voiceActivity.ts | V4 | 1 failed, 8 passed (9) | **V4** |
| R1 | conversationController.ts | K4 | 2 failed, 9 passed (11) | **K4**, K8 |
| R2 | conversationController.ts | K4 | 1 failed, 10 passed (11) | **K4** |
| R3 | conversationController.ts | K4 | 1 failed, 10 passed (11) | **K4** |
| R4 | conversationController.ts | K1 | 3 failed, 8 passed (11) | **K1**, K10, K3 |
| R5 | conversationController.ts | K7 | 1 failed, 10 passed (11) | **K7** |
| R6 | conversationController.ts | K8 | 1 failed, 10 passed (11) | **K8** |
| R7 | conversationController.ts | K10 | 1 failed, 10 passed (11) | **K10** |
| R8 | conversationController.ts | K10 | 1 failed, 10 passed (11) | **K10** |
| U1 | conversationTuning.ts | K2 | 1 failed, 10 passed (11) | **K2** |
| U2 | conversationTuning.ts | K5 | 1 failed, 10 passed (11) | **K5** |
| U3 | conversationTuning.ts | K5 | 7 failed, 4 passed (11) | K10, K2, K4, **K5**, K7, K9 |
| U4 | conversationTuning.ts | K5 | 2 failed, 9 passed (11) | **K5**, K9 |
| U5 | conversationTuning.ts | K9 | 1 failed, 10 passed (11) | **K9** |
| U6 | conversationTuning.ts | K9 | 1 failed, 10 passed (11) | **K9** |
| U7 | conversationTuning.ts | K9 | 1 failed, 10 passed (11) | **K9** |
| C1 | ProfileChatTab.tsx | W5 | 1 failed, 33 passed (34) | **W5** |
| C2 | ProfileChatTab.tsx | W9 | 1 failed, 33 passed (34) | **W9** |
| C3 | ProfileChatTab.tsx | W3[ordinary chat] | 2 failed, 32 passed (34) | **W3** |
| C4 | ProfileChatTab.tsx | W3[ordinary chat] | 2 failed, 32 passed (34) | **W3** |
| C5 | ProfileChatTab.tsx | W3[ordinary chat] | 4 failed, 30 passed (34) | **W3**, W7 |
| C6 | ProfileChatTab.tsx | W3[ordinary chat] | 8 failed, 26 passed (34) | **W3**, W4, W6, W7, W9 |
| C7 | ProfileChatTab.tsx | W2[call] | 1 failed, 33 passed (34) | **W2** |
| C8 | ProfileChatTab.tsx | W2[ordinary chat] | 1 failed, 33 passed (34) | **W2** |
| C9 | ProfileChatTab.tsx | W3[call] | 4 failed, 30 passed (34) | **W3**, W6, W7, W9 |
| C10 | ProfileChatTab.tsx | W3[ordinary chat] | 5 failed, 29 passed (34) | **W3**, W4, W5, W6, W7 |
| C11 | ProfileChatTab.tsx | W7[call] | 1 failed, 33 passed (34) | **W7** |
| C12 | ProfileChatTab.tsx | W7[ordinary chat] | 1 failed, 33 passed (34) | **W7** |
| C13 | ProfileChatTab.tsx | W6[ordinary chat] | 2 failed, 32 passed (34) | **W6** |
| C14 | ProfileChatTab.tsx | W1 | 1 failed, 33 passed (34) | **W1** |
| C15 | ProfileChatTab.tsx | W2[ordinary chat] | 3 failed, 31 passed (34) | **W2**, W8 |
| C16 | ProfileChatTab.tsx | W1 | 1 failed, 33 passed (34) | **W1** |
| C17 | ProfileChatTab.tsx | W2[ordinary chat] | 2 failed, 32 passed (34) | **W2** |
| C18 | ProfileChatTab.tsx | W8 | 1 failed, 33 passed (34) | **W8** |
| C19 | ProfileChatTab.tsx | W8 | 1 failed, 33 passed (34) | **W8** |
| C20 | ProfileChatTab.tsx | W8 | 1 failed, 33 passed (34) | **W8** |

### Supplementary probes

Section 6's statements about lines with no row rest on these probes (`tools/run_probes_s2b1.py`, the orchestrator's script, not in the repository: the same guarded wrapper, the scratch edit removing the line or its try/catch, the test file of section 4 that exercises it; restored by bytes and checked by sha256), run on the batch tree at `4c2ec981d`. The probes are not rows of the campaign of record. The first campaign's probe X5 (the menu close on a pick) is superseded by rows C17 and C18.

| Probe | Scratch edit | `Tests` line | Cases that failed |
|---|---|---|---|
| X1 | the call arm cleanup line (E6) removed | 34 passed (34) | none |
| X2 | the 1:1 arm cleanup line (E9) removed | 34 passed (34) | none |
| X3 | _tellPause's try/catch removed | 2 failed, 7 passed (9) | V2, V4 |
| X4 | _askedPauseMs's try/catch removed | 2 failed, 9 passed (11) | K10, K7 |

### Type check

`npx tsc -b`, through the guarded wrapper: on the first candidate `c88657eaa` before its review: exit 0 in 18.5 s (departure 1 below); on R1's tree `61e536137` (`ui` tree `bda9295d3ab0cafda615dbf2243df7480dfd8e20`): exit 0 in 21.2 s, with a gate running (the wrapper's own output says `gate running True`; departure 7 below); on the final tree `4c2ec981d` (`ui` tree `c5c724c14d5b7772c8ce4317e06a5fc879c1c0d6`): exit 0 in 20.5 s, with no gate running (the wrapper's own output says `gate running False`; peak tree memory 1,418 MB under its 2,048 MB cap).

### Review

Round 1 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the whole candidate `c88657eaa`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and nine findings; the orchestrator confirmed F1 to F7 by reading, and the Architect ruled on every finding in a read-only consult (`Design: holds`; no decision for the Captain; no shared contract changes, so the next review read the delta). The repair is the contract's commit `8b71c7a80` (sections 2.7, 3a, 4, 6, 7, 10, 11, 12) and R1 `61e536137` (the seven files).

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| F1 | P2 | The menu ignored the boolean `setConversationPauseMs` returns and closed on a pick the browser refused to store | The menu stays open, the stored pick stays checked and a `role="alert"` notice says "Could not save the pause: this browser refused to store it." until the menu next closes or opens (blocks CH-R1 to CH-R4; case W8) |
| F2 | P2 | W5's crew half ran a state the real meeting-voice hook cannot produce in a 1:1 chat | The double reports a speaker only when `opts.meetingActive`; W5 keeps its agent half; W9 covers a live group call (blocks T4-R1, T4-R3, T4-R4) |
| F3 | P2, injected-only, introduced | The controller's three tap-handler forwarders had no `_owns(owner)` check, and the tap's stop and reopen flush iterate copies of the subscriber set | `_forwardPause` checks `_owns` and the three forwarders use it (blocks CC-R2, CC-R3; case K8, row R6) |
| F4 | P3 | The live check was not repeatable (an assumed first state, message timings that include transcription, an unnamed release time, the browser fallback's fixed gap) | Section 12's prerequisites and step list were rewritten |
| F5 | P3 | Three literal claims ("press-to-talk never reads it"; "each frame of a pause"; three harnesses reaching the handler) | Wording of the module, tap and controller docs, V3's title and the contract's section 5 (blocks TUN-R1, TUN-R2, VA-R1, CC-R1, CC-R3, T1-R1) |
| F6 | P3 | The new Tier-2 catches logged nothing | `console.warn` lines tagged `[voice] BF-1025:`: each refused write, and once per page for unreadable storage, a throwing pause getter and a throwing pause observer, with test resets (blocks TUN-R2, TUN-R3, VA-R2, VA-R3, CC-R2, CC-R4; cases K9, K10, V4) |
| F7 | P3 | "No new searches" had no enumeration behind it | The claim was removed from the contract |
| F8 | P3, injected-only, not introduced | A throwing direct accessor in `_speechEndHangoverMs` | Not repaired: recorded in contract sections 8 and 9 and filed as F250 on #2034 (comment 7873366431) |
| F9 | P3 | `tsc -b` ran before the review although section 7 said none, and M1's commit message cites Build notes that did not exist | Recorded in departures 1 and 2 below |

Round 2 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta from `c88657eaa` to `088c9a4f7`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and four P3 findings, none about what the code does; the orchestrator confirmed each by reading the code. The repair is the contract's commits `aef77a22b` (section 3b and section 2.3), `62cafc7f3` and `48b35d723` (sections 7, 10, 11, 12, 13 and 15) and R2 `598bfb5de` (two comments).

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| R2-F1 | P3, ordinary, not introduced | The live check's rule "start each step within 30 s of the previous reply" did not cover a step longer than the time left: in a 1:1 chat the release timer starts when the reply ends and speech does not refresh it | Section 12: steps 3 and 4 each start with the open mic armed afresh (steps 2 and 4 pick Press to talk and then Conversation mode); section 15's rows 1 to 3 hold the commands that show why |
| R2-F2 | P3, ordinary, introduced | "Press-to-talk arms nothing" and an unqualified 700 ms (the module's header, the contract and the message of commit `61e536137`): a press capture arms the speech module, and the browser fallback has a gap of its own | Block TUN-S1, section 2.3 and the DECISIONS text: press-to-talk does not arm the conversation controller, its local capture keeps the tap's 700 ms; the commit message is not rewritten (departure 8) |
| R2-F3 | P3, ordinary, introduced | Section 7 required the type check to run when no gate is running, and the saved record says a gate was running | Section 7's sentence states no gate condition, and departure 7 records the gate |
| R2-F4 | P3, injected-only, introduced | A comment said that an observer that throws "would throw at every pause" | Block VA-S1: "may throw again at later pauses" |

Round 3 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta from `088c9a4f7` to `48b35d723`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and two P3 findings, both in the contract's text and none in code; the orchestrator confirmed both by reading. R3-F1: the recovery sentence "begin that step again from its first action" left step 3's open mic released, because step 3's first action is speaking, and a mic press or a mode change is what re-arms a released open mic (`ProfileChatTab.tsx`, the arm effect and the press handler; `conversationController.ts` drops a transcript when the controller is inactive). R3-F2: section 10's property 2 said "Press-to-talk without an arm keeps 700 ms (K6, X1)", which is unqualified, because the browser recognition fallback has its own gap (`endOfSpeechGapMs: 1500`).

**The round-three brake.** A read-only Architect consult (2026-12-19, 19:46Z to 19:49Z; `Design: holds`; no decision for the Captain) ruled that the repair lands as one documents commit with no fourth round, as for BF-1023, BF-1029 slice 3 and BF-1090, and corrected both sentences I had proposed: property 2 must say that the tap ends speech at the longest hangover any subscriber asks for (up to 5 s), so a subscriber that asks for none ends at 700 ms only when no arm asks for more (K6, and X1 after its disarm); and the live check must also say to wait until the agent's reply shows before going on from step 3 or 4, because the next step's pick of Press to talk ends the arm and a reply still on its way is then dropped (`conversationController.ts:594`). The repair is the contract's commit `45fd53bf0`. The conditions the Architect set were shown when it was committed: `git diff --numstat 48b35d723 45fd53bf0` printed one line (the contract, 2 insertions and 2 deletions); `git diff --stat 48b35d723 45fd53bf0 -- ui src tests` printed nothing; `grep -c -F` printed 0 for each of the two old sentences and 1 for each of two fragments of the new ones; the orchestrator's script printed ALL OK; the commit message ends its prose with `Refs #1959`; and the last condition, that the broad gate's receipt covers a tree that includes that commit, is shown with the gate's result in the pull request.

### Departures

1. Section 7 (first version) said "no `tsc` until after the merge"; `npx tsc -b` ran on the first candidate `c88657eaa` before its review (exit 0, 18.5 s, the guarded wrapper). The amended section 7 allows it before review, and it ran again on the repaired candidate.
2. The commit message of M1 (`2f7187206`) says the sha256 of the files are in Build notes; the notes did not exist until M3. It is not rewritten; these notes hold the hashes.
3. Probe X5 (the menu close on a pick, first campaign) is superseded by rows C17 and C18 (section 6).
4. Section 7's R1 row expected "every other case green" after the repair's test blocks and before its production blocks. Block T2-R2 calls the new test hook in the file's `beforeEach`, so with it applied and the hook not yet present every case of file T2 fails (`r1-2b1-t2hook`). The Builder applied T2-R1 and T2-R2 after the red-first run and checked the five red cases (V4, K8, K9, K10, W8) without them; the contract's table "Red or green on the candidate" holds for that order.
5. The campaign of record is the round-1 one (rows R1 to R8 on the tree of `61e536137`; the baseline and rows A1 to A6, U1 to U7 and C1 to C20 re-run on the batch tree at `4c2ec981d`); the first campaign's records, which are not in the repository, are not the record of this change.
6. The first run of rows C15, C17 and C18 did not compile (esbuild: `Unexpected "else"`, no case ran); the contract's commit `088c9a4f7` amended the three `new` texts, and the rows were re-run on the same tree.
7. `npx tsc -b` on R1's tree ran while the main lane's broad gate was running (the wrapper's own output says `gate running True`); the first version of section 7 said it would run when no gate is running, and the amended sentence states no gate condition.
8. The message of commit `61e536137` says that press-to-talk "arms nothing" (round 2, R2-F2): R2 repairs the comment, and the message is not rewritten.

### Findings recorded

1. Run A and Run B of the contract's section 7 pass on the repaired candidate (the Builder's runs `r1-2b1-runA` and `r1-2b1-runB` above) and on the batch tree at `4c2ec981d` (the window's guarded runs `r2-2b1-runA` (`Test Files` 9 passed (9); `Tests` 168 passed (168)) and `r2-2b1-runB` (`Test Files` 6 passed (6); `Tests` 126 passed (126))); the whole UI suite and the broad gate are reported in the pull request.
2. F8 of round 1 (a throwing direct accessor in `_speechEndHangoverMs`) is a follow-up, filed as F250 on #2034 (comment 7873366431).
