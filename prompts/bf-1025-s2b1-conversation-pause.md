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
   - The controller's tap handler exposes `speechEndHangoverMs` as a getter that calls it. The tap reads it on each frame of a pause (`voiceActivity.ts:227`), so a pick applies at the next frame without a re-arm.
   - If the getter is absent, throws or returns a non-finite value, the controller asks for `CONVERSATION_PAUSE_DEFAULT_MS`.
   - **A change mid-pause** is measured against the running pause at the next frame: if the pause has already run longer than the new value, the turn ends at that frame.
   - Press-to-talk has no arm, so it keeps 700 ms.
4. **The pause events.** `PcmTapHandler.onPauseChange?(pausing, now)`:
   - `true` at the frame that starts the silence clock;
   - `false` at the frame of speech that resumes before the hangover runs out;
   - nothing at the end of speech (`onSpeechEnd` says that) or at a loop stop (`onLoopStopped` says that).
   - The tap's Tier-2 catch keeps a throwing observer from stopping the other subscribers or the speech boundaries.
   - The controller forwards these as `ArmOptions.onPause?(pausing)`, and also sends `false` from its `onSpeechEnd` and `onLoopStopped`. So `false` can arrive when no pause is running.
5. **The cue.**
   - The view shows `Still listening...` (`data-testid="bf1025-still-listening"`, `role="status"`, styled like the existing cues) once `onPause(true)` has stood for `STILL_LISTENING_AFTER_MS` (700) with no `false` since.
   - It is not shown while `ttsActive` is true or `speakingAgentId` is set.
   - It clears on `onPause(false)`, when the controller tells the arm `'inactive'`, and in both arms' cleanup.
   - The cleanup line covers BF-918's R21, where the `'inactive'` notice is merged into a later one and never reaches the arm.
6. **The control.**
   - In Conversation mode, the mic-mode menu shows a `role="group"` named `Pause before sending`. It holds one `menuitemradio` button per choice, labelled `1 s`, `1.5 s`, `2 s`, `2.5 s` and `3 s`, with `data-testid="profile-chat-pause-<ms>"`.
   - The checked value is re-read from storage each time the menu opens.
   - A pick stores the choice and closes the menu. It is not in the arm effect's dependencies, so it never re-arms.

**Rejected:**
- A config field: the value belongs to one speaker and room.
- A grace window after the pause: the turn ends at the same moment, and it would add a "held but not pending" state to BF-1088.
- Re-arming on a pick: a re-arm drops held speech.
- A `<select>` inside the `role="menu"` popover: a menu holds menu items.
- Keeping the default in the controller: §2.1.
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

## 4. Tests (counts stated here and in §6 only)

On "the base": every case runs on `cf1ffd30b` plus File P1 (`conversationTuning.ts`) only, which is M1's second run. Before P1 exists, File T2 and File T3 do not load.

**File T1 (amended):** `ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts`, 3 new cases.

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

**File T2 (amended):** `ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts`, 7 new cases (real controller, real tap, real `conversationTuning`).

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

**File T4 (amended):** `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`, 7 new cases, 11 runs (W2, W3, W6 and W7 run for ordinary chat and for a 1:1 call). The voice-activity mock now keeps its subscribers. No existing case calls them, so P1 to P16 are unchanged.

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

**Totals:** 17 new cases (21 runs) and 1 amended case (T7). On the base, 12 new cases (16 runs) are red: V1, V2, K1, K3, K4, W1 to W7. The other 5 new cases and the amended T7 are green: V3, K2, K5, K6, K7, and T7.

## 5. Enumeration (for the reviewer)

- **Tap subscribers that ignore the new optional `onPauseChange`:** `transformersStt.ts:862`, `whisperStt.ts:164`, `bargeInDetector.ts:134` (frames only), `ProfileChatTab.tsx:486` (frames only).
- **Tests that call `onSpeechEnd` on every tap**, where the controller's new `onSpeechEnd` reaches an `onPause` that was never set: `conversationController.test.ts:168`, `IntentSurface.audioRender.test.tsx:81`, `useMeetingMic.test.tsx:91`.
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
- Each row runs the file of its named case only; a kill counts only when it comes from that case.
- Record the base tree and the sha256 of each file; this is the campaign of record.

**Files:** `va` = `ui/src/audio/voiceActivity.ts`; `ctl` = `ui/src/audio/conversationController.ts`; `tun` = `ui/src/audio/conversationTuning.ts`; `chat` = `ui/src/components/profile/ProfileChatTab.tsx`. V cases are in T1, K cases in T2, W cases in T4.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| A1 | va | `      if (resumed) _tellPause(loop, false, now); // BF-1025 S2b-1 (#1959): speech resumed inside the hangover, so the pause is over` | (empty) | V1 |
| A2 | va | `        _tellPause(loop, true, now); // BF-1025 S2b-1 (#1959): a pause in speech began at this frame` | (empty) | V1 |
| A3 | va | `      handler.onPauseChange?.(pausing, now);` | `      handler.onPauseChange?.(true, now);` | V1 |
| A4 | va | `      const resumed = loop.tapSilenceStartAt !== null;` | `      const resumed = true;` | V1 |
| R1 | ctl | `    onPauseChange: (pausing: boolean) => owner.opts.onPause?.(pausing),` | (empty) | K4 |
| R2 | ctl | `    onSpeechEnd: () => owner.opts.onPause?.(false),` | (empty) | K4 |
| R3 | ctl | `    onLoopStopped: () => owner.opts.onPause?.(false),` | (empty) | K4 |
| R4 | ctl | `      return _askedPauseMs(owner);` | `      return CONVERSATION_PAUSE_DEFAULT_MS;` | K1 |
| R5 | ctl | `    if (typeof value === 'number' && Number.isFinite(value)) return value;` | `    if (typeof value === 'number') return value;` | K7 |
| U1 | tun | `  const picked = CONVERSATION_PAUSE_CHOICES_MS.find((ms) => String(ms) === stored);` | `  const picked = CONVERSATION_PAUSE_CHOICES_MS.find((ms) => ms === Number(stored));` | K2 |
| U2 | tun | `  if (!CONVERSATION_PAUSE_CHOICES_MS.includes(ms)) return false;` | (empty) | K5 |
| U3 | tun | `export const CONVERSATION_PAUSE_DEFAULT_MS = 1500;` | `export const CONVERSATION_PAUSE_DEFAULT_MS = 2000;` | K5 |
| U4 | tun | `    return CONVERSATION_PAUSE_DEFAULT_MS; // Tier-2: storage that cannot be read, or none, keeps the default pause` | `    throw new Error('mutant');` | K5 |
| C1 | chat | `      {stillListening && !ttsActive && speakingAgentId == null && (` | `      {stillListening && speakingAgentId == null && (` | W5 |
| C2 | chat | C1's `old` | `      {stillListening && !ttsActive && (` | W5 |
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
| C15 | chat | `                          setConversationPauseMs(ms);` | (empty) | W2[ordinary chat] |
| C16 | chat | `                        aria-checked={pausePickMs === ms}` | `                        aria-checked={ms === 1500}` | W1 |
| C17 | chat | `                          setMicMenuOpen(false);` | (empty) | W2[ordinary chat] |

- Totals: 30 rows (4 va, 5 ctl, 4 tun, 17 chat).
- **Lines with no row:**
  - The two cleanup `notePause(false)` lines (E6, E9): removing either in turn fails no case of File T4 (the supplementary probes X1 and X2 of the Build notes). They are kept for BF-918's R21, a merged `'inactive'` notice that never reaches the arm.
  - The Tier-2 catches in `_tellPause` and `_askedPauseMs`: removing the first fails V2 and removing the second fails K7 (the supplementary probes X3 and X4 of the Build notes).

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

Neither run includes a file on the lane's cap-culprit list. No `tsc` until after the merge.

| M | Who | Files | Commands | Records |
|---|---|---|---|---|
| M1 | Builder | T1 to T4, then P1 | Apply T1 to T4. Run the four §4 files: T2 and T3 do not load; V1, V2 and W1 to W7 are red; V3 is green. Write P1 and run them again; §4's table must hold. A red-listed case that is green, or a green-listed case that is red, is a hard stop. | each case's result in both runs |
| M2 | Builder | `voiceActivity.ts` (VA-E1 to E3), `conversationController.ts` (CC-E1 to E5), `ProfileChatTab.tsx` (E1 to E11) | Run A, then Run B: all green | each run's counts; sha256 of the 4 production files |
| Campaign | orchestrator | none | §6, guarded, one worker | the campaign of record |
| M3 | orchestrator, after merging `origin/main` (tracker conflicts at the top of `PROGRESS.md`, `DECISIONS.md` and the ledger pair) | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:** apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it; do not adapt it. List any judgement made where this prompt is silent. No `git stash`; stage by path; never `git add -A`.
- **What the orchestrator re-runs:** if the campaign ran on M2's tree and a production file's sha256 changes later, rerun only that file's rows.

## 8. What does not change

- BF-316's 700 ms (H3 and K6), the 5 s cap (H4), and how the tap merges asked pauses (H2).
- `transformersStt.ts`, `IntentSurface.tsx`, `bargeInDetector.ts`, `useMeetingVoice.ts`, `voice.ts`.
- BF-1088's hold and timing, the release time, `canListen`, `replyActive`, and 2a's press lifecycle and its cue.
- The reopen flush and `stopVoiceActivity` (`voiceActivity.ts:543-556`, `:775-795`).

## 9. Follow-ups

**Considered, deferred:**
- An open menu does not refresh when another tab picks a pause. The menu re-reads on open, and the controller reads storage on each frame.
- `role="status"` on a cue that appears at each long pause may be chatty for a screen reader. It matches 2a's cue; revisit if reported.
- A semantic end-of-turn model: AD-1389 (#1965).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1025 slice 2b-1 (#1959), UI only. Conversation mode's pause before sending becomes a per-browser setting picked in the mic-mode menu, and a pause that runs 700 ms shows "Still listening...". Contract: `prompts/bf-1025-s2b1-conversation-pause.md`, section 2.
>
> **Verify these properties:**
> 1. The tap tells `onPauseChange(true, now)` at the frame that starts the silence clock, and `(false, now)` at the frame of resumed speech inside the hangover. It tells nothing at the end of speech, and a throwing observer stops neither the other subscribers nor the speech boundaries (V1, V2).
> 2. The hangover an arm asks for is read on each frame of a pause. It comes from the arm's getter, or is `CONVERSATION_PAUSE_DEFAULT_MS` when the getter is absent, throws or returns a non-finite value (K1, K3, K7, T7). Press-to-talk without an arm keeps 700 ms (K6, X1).
> 3. The store accepts a value only when it is exactly `String(ms)` of a choice, and falls back to the default on unreadable storage (K2, K5).
> 4. A pick never re-arms the controller, and the menu shows the stored pick each time it opens (W1, W2).
> 5. The cue appears only after 700 ms of a pause and is hidden while speech plays. It clears on resumed speech, end of speech, loop stop, a mode change and the controller's release (W3 to W7, K4).
> 6. `conversationTuning.ts` imports nothing, and nothing else reads the removed `CONVERSATION_SPEECH_END_HANGOVER_MS` (`rg -n CONVERSATION_SPEECH_END_HANGOVER_MS ui/src` prints nothing).
>
> **Consumers:**
> - the tap's other subscribers (`transformersStt.ts:862`, `whisperStt.ts:164`, `bargeInDetector.ts:134`, `ProfileChatTab.tsx:486`);
> - both arms of `ProfileChatTab`;
> - the test files that factory-mock the controller (`rg -l "vi\.mock\([^)]*conversationController" ui/src`);
> - tests that call `onSpeechEnd` on every tap (`conversationController.test.ts:168`, `IntentSurface.audioRender.test.tsx:81`, `useMeetingMic.test.tsx:91`);
> - the `?raw` scanners of `ProfileChatTab.tsx` (`voicewave`).
>
> **Live probes.** None.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:**
- Note the entry at the top of `PROGRESS.md` and the first `### ` heading under `## Era V` in `DECISIONS.md` on that day.
- `grep -c -F "### BF-1025 slice 2b-1 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's red-first, M2's counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry, dated with the host's local date: `**BF-1025 slice 2b-1 (<date>), #1959 -- conversation mode's pause before sending is a per-browser setting (1 to 3 s), and a long pause says "Still listening...".**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12, steps 2 to 5);
   - **Remaining on #1959:** 2b-2, 2b-3 (or the Architect's ruling), 2b-4, 2c, 2b-5;
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1025 slice 2b-1 -- conversation mode's pause before sending is a per-browser setting, and a long pause says "Still listening..." (<date>, #1959)
   - **The rule.** In conversation mode the Captain's turn ends after the pause he picks in the mic-mode menu ("Pause before sending": 1, 1.5, 2, 2.5 or 3 s; 1.5 s when nothing valid is stored), kept in this browser's localStorage (`hxi_conversation_pause_ms`). The open mic reads it on each frame of a pause, so a pick applies at once without a re-arm; press-to-talk keeps 700 ms. Once a pause has run 700 ms the view says "Still listening..." until speech resumes, the speech ends, the voice-activity loop stops or the open mic ends; it is not shown while the agent or a crew member speaks.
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
- Decided by the Architect: the choices and the kept 1.5 s default; a getter read on each frame of a pause (no re-arm); the cue's 700 ms rule and when it hides; the default moved to `conversationTuning.ts`.
- Review rounds and `Size findings: <n>`.
- The gate label (alone `bf-1025-s2b1`; batched with BF-1090, the batch's label), its kind and its worker count.
- The live check below.
- `Refs #1959`, with no closing word. **It closes no issue:** #1959 still has 2b-2, 2b-3, 2b-4, 2c and 2b-5.

**Commit messages** end their prose with `Refs #1959`, before the standard trailers, which stay last.

**Pre-push scan:** the scan of `prompts/bf-1025-s2a-press-stops-speech.md` §12, over the commits, the title and the body, prints nothing.

**The live check (the Captain's actions).** Prerequisites: the speech model is loaded (the mic's tooltip shows it ready); Ezri's 1:1 chat is open, not a call; the browser's audio loop is running, which needs `perception.vad_engagement_enabled` to be true in the ship's configuration (the checked-in `config/system.yaml` sets it true under `perception:`, and `ui/src/App.tsx:114-124` starts the loop only then), because the tap's pause events and the pause he picks both live in that loop.
1. In `D:\ProbOS`, run `cd ui; npm run build`, then hard-refresh the HXI.
2. Right-click the mic (or press Shift+F10 on it) and pick **Conversation mode**. Open the menu again: under **Pause before sending**, **1.5 s** is checked.
3. Say a sentence, stop for about 1.2 seconds, then finish it. "Still listening..." appears during the stop (it shows once the stop has run 0.7 s), goes when he speaks again, and one message is sent about 1.5 s after he finishes.
4. Pick **3 s**. Say a sentence with a 2-second thinking pause in the middle: one message is sent, about 3 s after he finishes, and "Open mic off" does not appear.
5. With TTS on for Ezri, pause while she is replying aloud: "Still listening..." does not show while she speaks.
6. Pick **Press to talk**, press the mic and speak with a 1-second pause: the capture ends at the pause, as before, and "Still listening..." does not show. His pause choice stays in this browser only.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists: `ui/src/audio/conversationTuning.ts`, `voiceActivity.ts`, `conversationController.ts`, `ProfileChatTab.tsx`, the four §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. In a batch, BF-1090's files are added.
3. M1 and M2 match §4 and §7; `npx tsc -b` and the whole UI suite pass after the merge. Report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1025 slice 2b-1 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label <label> --receipt logs/gates/<label>.receipt.json`.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**External** (from the 2b plan; no new searches, because this is a UI setting):
- [LiveKit turn handling](https://docs.livekit.io/reference/agents/turn-handling-options/) and [Pipecat's Silero VAD analyzer](https://docs.pipecat.ai/api-reference/server/utilities/audio/silero-vad-analyzer.md) both expose the end-of-speech silence as a tunable parameter. **Absorbed:** the pause is a setting, per browser.
- Semantic end-of-turn detection (LiveKit's turn detector, Pipecat's smart-turn): considered, deferred to AD-1389 (#1965).
- `docs/research/reference-projects.md`: the Speech and voice rows were last reviewed 2026-11-29 and 2026-12-04 at a 180-day interval, so none is overdue on 2026-12-19. 2a's suggestion of a LiveKit Agents row stands.

**Internal:** BF-316 (the 700 ms floor), BF-1025 S1 (the 1.5 s default and the 5 s cap), BF-918's R21 (a merged `'inactive'` notice), BF-1032 (`onLoopStopped`), BF-1022 (the reopen flush tells `onSpeechEnd`).

**Blind spots settled:**
1. A cue that lies while the agent or crew speaks (W5).
2. A cue stuck after the controller's release (W7), a loop stop or the end of speech (K4, W4).
3. A pick that re-arms and drops held speech (W2).
4. A stale tick after another tab's pick (re-read on open, W1).
5. A failing pause getter (K7).
6. Press-to-talk inheriting the stored pause (K6).
7. Unreadable storage (K5).
8. A default the view reads from a module that tests factory-mock (§2.1).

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
