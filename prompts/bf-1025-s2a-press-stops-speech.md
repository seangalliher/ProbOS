# BF-1025 slice 2a -- a mic press while speech plays stops it and listens once it has ended; in conversation mode the open mic is the only capture (#1959)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Status:** ready to build after #1964 S3 and BF-1029 slice 2 merge. Re-verify §15 against that day's `origin/main` before building.
**Dependencies:** #1964 S3 (it touches `conversationController.ts` and `ProfileChatTab.tsx`: §15, Re-verify).
**Estimated tests:** §4.
**Save as:** `prompts/bf-1025-s2a-press-stops-speech.md`

## 0. Scope

**In scope (UI only):**
- A press while speech plays stops it and listens once it has ended.
- In conversation mode a press never opens a second capture.
- The open-mic "released" cue, and re-arming the open mic with a press.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist` in `D:\ProbOS`.
- `sendText` and its busy guard.
- The values of `replyActive` and `canListen`.
- BF-1088's hold and timing.
- `voice.ts`, `transformersStt.ts`, `voiceActivity.ts`, `useMeetingVoice.ts`, `meetingVoice.ts`, `bargeInDetector.ts`, `MicIndicator.tsx`.
- S2b (automatic barge-in in calls, calibration) and S2c (configuration, server logging).

## 1. Problem (anchors in tree `e0e7ddf81`)

1. **He cannot interrupt.** `ProfileChatTab.tsx:3125-3138` ignores a press while the agent's TTS plays (BF-300). In a call, barge-in never attaches: the AD-985 path never enters `agent_speaking` (`conversationController.ts:449-463`).
2. **Double send in conversation mode.**
   - A press opens a scoped capture (`ProfileChatTab.tsx:3183-3232`) while the controller's legacy capture is still tapped (`conversationController.ts:365`).
   - Both taps get the same `onSpeechEnd` (`voiceActivity.ts:230-237`), and each dispatches its own job (`transformersStt.ts:593-598`).
   - So one utterance is sent by `sendText` (`ProfileChatTab.tsx:3220`) and again by the controller's POST (`conversationController.ts:465-470`) or its `submitTranscript` (`ProfileChatTab.tsx:2340-2343`).
   - The comment at `:3111-3118` claims the press pre-empts the controller. The press takes no lease (§15).
3. **A group call keeps talking.** `stopSpeaking` stops the reply that is playing, then the sequencer speaks the next one (`meetingVoice.ts:171-200`).
4. **A released open mic is silent and stuck.** The controller's `'inactive'` reaches the arm's `onStateChange` (`conversationController.ts:633-654`) and nothing is shown. Choosing Conversation mode again sets the same value (`ProfileChatTab.tsx:3521-3524`), so the arm effect (`:2551`) does not run again.

## 2. Solution: the press lifecycle (stated here only; every other mention refers to this section)

**A press, when not already listening:**

1. **A press while an earlier press waits for its stopped speech** cancels that wait. Nothing starts. `cancelCapture` owns the cancel, so an agent or thread switch and an unmount cancel it too.
2. **Speech plays** (`ttsActiveRef`: this agent's speech; or `speakingAgentIdRef`: a call's crew reply). The press:
   - ends a group call's speech batch (`endGroupSpeech`: the epoch that `ownsSpeech` reads, and the thread's beat);
   - calls `stopSpeaking()`. The device is silent when it returns (`voice.ts:1259-1285`), and the queue is flushed (`:1241-1244`);
   - then waits. The press continues in a new task after the first `'end'` event from any speaker after the press, or `PRESS_STOP_SETTLE_MS` (500 ms) after the press if no `'end'` comes. A stop between two sentences fires none (BF-918's R25).
   - When it continues, it clears BF-300's gate and presses the mic button again, marked as the press after a stop. Going through the button gives the next press the current render's state.
3. **The controller released this view's open mic:** the press arms it again (`openMicEpoch` re-runs the arm effect), and the cue goes.
4. **The open mic is live:**
   - after a stop, the press restarts its capture (`OpenMicCapture.restart`: cancelling the legacy capture settles its jobs, `transformersStt.ts:326-329`, so nothing heard before the restart reaches a transcript);
   - with nothing stopped, the press does nothing. The open mic already listens.
5. **Otherwise** (press-to-talk, or conversation mode with no open mic), the press capture runs as today.

**Where the utterance goes:**
- Through the open mic (items 3 and 4): the controller handles it. In a call it follows BF-1088's rule: after a stop the turn is over, so it goes at once.
- From the press capture (item 5): `sendText`, unchanged.

**The cue:** `Open mic off. Press the mic to turn it back on.` It shows when the controller ended an arm that this view did not end. Each run of the arm effect clears it.

**Rejected:**
- A press that takes a mic lease to pre-empt the open mic: the open mic would stay off after one press.
- Re-arming the controller on every interrupt: it drops held speech (`conversationController.ts:729`).
- Wrapping the capture start in a function: it re-indents about 150 lines, and the continuation would run with the press render's state.
- Headset detection: stopping before listening makes it unneeded.

## 3. The change

### 3.1 `ui/src/audio/conversationController.ts`

**CC-E0.** SEARCH
```ts
 * Press-to-talk preempts the conversation through the standard
 * BF-318 priority order. ``onPreempted`` triggers a clean disarm; the
 * caller may re-arm on the next active-agent signal.
```
REPLACE
```ts
 * A higher-priority mic holder preempts the conversation through the
 * BF-318 priority order. ``onPreempted`` triggers a clean disarm; the
 * caller may re-arm on the next active-agent signal. ProfileChatTab's mic
 * press takes no lease: while an arm listens it opens no capture of its
 * own, and restarts the arm's through ``OpenMicCapture`` (BF-1025 S2a).
```

**CC-E1.** SEARCH
```ts
  | 'agent_speaking'
  | 'silence_pending';

export interface ArmOptions {
```
REPLACE
```ts
  | 'agent_speaking'
  | 'silence_pending';

/** BF-1025 S2a (#1959): an arm's handle to the open mic's capture (``ArmOptions.onCapture``). */
export interface OpenMicCapture {
  /** True while this arm owns the controller and its capture is listening (the mic lease was granted). */
  live(): boolean;
  /** Drops what the capture has heard (an utterance in progress and every utterance not yet transcribed) and
   *  listens afresh; the arm's transcript and voice-activity subscriptions stay. False when ``live()`` is false
   *  or the capture could not start again. */
  restart(): boolean;
}

export interface ArmOptions {
```

**CC-E2.** SEARCH
```ts
  onHeldTranscript?: (text: string | null) => void;
  /** Defaults; tests override. */
```
REPLACE
```ts
  onHeldTranscript?: (text: string | null) => void;
  /** BF-1025 S2a (#1959): called once per arm with this arm's ``OpenMicCapture``. An observer that throws does
   *  not stop the arm. */
  onCapture?: (capture: OpenMicCapture) => void;
  /** Defaults; tests override. */
```

**CC-E3.** SEARCH
```ts
  const owner: ControllerOwner = {
    generation,
    opts,
    agentId: opts.agentId,
  };
  const lease = _arbiterAcquire({
```
REPLACE
```ts
  const owner: ControllerOwner = {
    generation,
    opts,
    agentId: opts.agentId,
  };
  try {
    opts.onCapture?.({
      live: () => _owns(owner) && _whisperUnsubArmed !== null,
      restart: () => _restartCapture(owner),
    });
  } catch {
    // Tier-2: an observer that throws must not stop the arm (BF-1025 S2a).
  }
  const lease = _arbiterAcquire({
```

**CC-E4.** SEARCH
```ts
function _onVadSpeechStart(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (_state === 'agent_speaking') {
```
REPLACE
```ts
/** BF-1025 S2a (#1959): ``OpenMicCapture.restart``. Cancelling the speech-to-text module's legacy capture settles
 *  its jobs (``transformersStt.ts`` ``_cancelCapture``), so no transcript of audio heard before the restart arrives. */
function _restartCapture(owner: ControllerOwner): boolean {
  if (!_owns(owner) || _whisperUnsubArmed === null) return false;
  disarmWhisperStt();
  _whisperUnsubArmed = null;
  try {
    _whisperUnsubArmed = armWhisperStt();
  } catch {
    // Tier-2: ``live()`` now reads false, so mic presses open a capture of their own until the arm ends.
    console.warn('Open mic capture could not restart; mic presses open a capture of their own until the arm ends.');
    return false;
  }
  return true;
}

function _onVadSpeechStart(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (_state === 'agent_speaking') {
```

### 3.2 `ui/src/components/profile/ProfileChatTab.tsx`

**E1.** SEARCH
```tsx
import {
  speakResponse, stripMarkdownForSpeech, flushSpeechQueue, stopSpeakingFor, type VoiceProfile,
} from '../../audio/voice';
```
REPLACE
```tsx
import {
  speakResponse, stripMarkdownForSpeech, flushSpeechQueue, stopSpeaking, stopSpeakingFor, type VoiceProfile,
} from '../../audio/voice';
```

**E2.** SEARCH
```tsx
import {
  armConversationMode,
  disarmConversationMode,
  markAgentReplyComplete,
  type ArmOptions,
} from '../../audio/conversationController';
```
REPLACE
```tsx
import {
  armConversationMode,
  disarmConversationMode,
  markAgentReplyComplete,
  type ArmOptions,
  type OpenMicCapture,
} from '../../audio/conversationController';
```

**E3.** SEARCH
```tsx
const PTT_SENTENCE_GAP_MS = 5000;

// #1340: identity for ONE mounted chat surface, used to scope the arbiter's
```
REPLACE
```tsx
const PTT_SENTENCE_GAP_MS = 5000;

// BF-1025 S2a (#1959): a press that stopped speech presses again at the first 'end' after the stop, or this long
// after the press when none comes (a stop between two sentences fires none).
const PRESS_STOP_SETTLE_MS = 500;

// #1340: identity for ONE mounted chat surface, used to scope the arbiter's
```

**E4.** SEARCH
```tsx
  const localCaptureReleaseRef = useRef<(() => void) | null>(null);
  const browserListeningRef = useRef<ListeningHandle | null>(null);
  const captureGeneration = useRef(0);
  const captureTimers = useRef(new Set<ReturnType<typeof setTimeout>>());
  const cancelBrowserListening = useCallback((): void => {
    const handle = browserListeningRef.current;
    browserListeningRef.current = null;
    handle?.cancel();
  }, []);
  const cancelCapture = useCallback((): void => {
    captureGeneration.current += 1;
    for (const timer of captureTimers.current) clearTimeout(timer);
    captureTimers.current.clear();
    cancelBrowserListening();
    const release = localCaptureReleaseRef.current;
    localCaptureReleaseRef.current = null;
    release?.();
  }, [cancelBrowserListening]);
```
REPLACE
```tsx
  const localCaptureReleaseRef = useRef<(() => void) | null>(null);
  const browserListeningRef = useRef<ListeningHandle | null>(null);
  const captureGeneration = useRef(0);
  const captureTimers = useRef(new Set<ReturnType<typeof setTimeout>>());
  // BF-1025 S2a (#1959): the press lifecycle's state (prompts/bf-1025-s2a-press-stops-speech.md, section 2).
  const pressWaitRef = useRef<(() => void) | null>(null); // cancels a press waiting for the speech it stopped to end
  const pressAfterStopRef = useRef(false); // marks the press made once that speech has ended
  const openMicRef = useRef<OpenMicCapture | null>(null); // the current arm's handle to the open mic's capture
  const [openMicReleased, setOpenMicReleased] = useState(false); // the controller ended the arm, not this view
  const [openMicEpoch, setOpenMicEpoch] = useState(0); // a press after a release arms the open mic again
  const cancelBrowserListening = useCallback((): void => {
    const handle = browserListeningRef.current;
    browserListeningRef.current = null;
    handle?.cancel();
  }, []);
  const cancelCapture = useCallback((): void => {
    captureGeneration.current += 1;
    for (const timer of captureTimers.current) clearTimeout(timer);
    captureTimers.current.clear();
    pressWaitRef.current?.(); // BF-1025 S2a: a press waiting for speech to end starts nothing
    cancelBrowserListening();
    const release = localCaptureReleaseRef.current;
    localCaptureReleaseRef.current = null;
    release?.();
  }, [cancelBrowserListening]);
```

**E5.** SEARCH
```tsx
  const groupSpeechEpochRef = useRef(0);
  useEffect(() => () => {
    groupSpeechEpochRef.current += 1;
    const state = useStore.getState();
    if (state.typingAgent?.threadId === activeThreadId) {
      state.setTypingAgent(null);
    }
  }, [activeThreadId, meetingActive, callAudioEnabled]);
```
REPLACE
```tsx
  const groupSpeechEpochRef = useRef(0);
  // BF-1025 S2a (#1959): shared with a press that stops speech. A group call's speech batch stops at its next
  // reply (its `ownsSpeech` reads this epoch), and the thread's typing or speaking beat clears.
  const endGroupSpeech = useCallback((threadKey: typeof activeThreadId): void => {
    groupSpeechEpochRef.current += 1;
    const state = useStore.getState();
    if (state.typingAgent?.threadId === threadKey) {
      state.setTypingAgent(null);
    }
  }, []);
  useEffect(() => () => endGroupSpeech(activeThreadId), [activeThreadId, meetingActive, callAudioEnabled, endGroupSpeech]);
  // BF-1025 S2a: a press while speech plays stops it, then presses again once it has ended.
  const stopSpeechThenPress = useCallback((): void => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let unsubscribe = (): void => undefined;
    const cancel = (): void => {
      clearTimeout(timer);
      unsubscribe();
      if (pressWaitRef.current === cancel) pressWaitRef.current = null;
    };
    const press = (): void => {
      cancel();
      if (ttsWatchdogRef.current !== null) {
        clearTimeout(ttsWatchdogRef.current);
        ttsWatchdogRef.current = null;
      }
      ttsActiveRef.current = false; // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came
      setTtsActive(false);
      pressAfterStopRef.current = true;
      try {
        micButtonRef.current?.click();
      } finally {
        pressAfterStopRef.current = false;
      }
    };
    pressWaitRef.current = cancel;
    timer = setTimeout(press, PRESS_STOP_SETTLE_MS);
    unsubscribe = onSpeechEvent((event) => {
      if (event.type !== 'end') return;
      clearTimeout(timer);
      timer = setTimeout(press, 0); // in its own task, after the event that ended the speech
    });
    endGroupSpeech(activeThreadId);
    stopSpeaking();
  }, [activeThreadId, endGroupSpeech]);
```

**E6.** SEARCH
```tsx
  useEffect(() => {
    const mode = loadMicMode(agentId);
    const armAgentId = agentId;
    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time
    if (mode !== 'conversation') {
```
REPLACE
```tsx
  useEffect(() => {
    const mode = loadMicMode(agentId);
    const armAgentId = agentId;
    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time
    setOpenMicReleased(false); // BF-1025 S2a: each run of this effect starts with no release to tell
    if (mode !== 'conversation') {
```

**E7a.** SEARCH
```tsx
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
      const disposeConversation = armConversationMode({
        agentId: armAgentId,
```
REPLACE
```tsx
      console.info(`AD-985: meeting open-mic armed for thread of agent ${agentId}`);
      let ending = false; // BF-1025 S2a: set when this view ends the arm
      const disposeConversation = armConversationMode({
        agentId: armAgentId,
        onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
```

**E7b.** SEARCH
```tsx
        // BF-1088 (#2183): speech while the reply is pending is held by the controller and sent when the turn ends.
        onHeldTranscript: (text) => setHeldUtterance(text),
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
        },
      });
      return () => {
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        disposeConversation();
      };
    }
```
REPLACE
```tsx
        // BF-1088 (#2183): speech while the reply is pending is held by the controller and sent when the turn ends.
        onHeldTranscript: (text) => setHeldUtterance(text),
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
          if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the call's open mic was released
        },
      });
      return () => {
        ending = true;
        openMicRef.current = null;
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        disposeConversation();
      };
    }
```

**E8a.** SEARCH
```tsx
    let replyTurn = 0;
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
```
REPLACE
```tsx
    let replyTurn = 0;
    let ending = false; // BF-1025 S2a: set when this view ends the arm
    const armOpts: ArmOptions = {
      agentId: armAgentId,
      silenceTimeoutMs,
      onCapture: (capture) => { openMicRef.current = capture; }, // BF-1025 S2a
```

**E8b.** SEARCH
```tsx
      onStateChange: (state) => {
        console.info(`AD-747/BF-290: conversation state for ${armAgentId}: ${state}`);
        // BF-918 (review round 3): the controller has ended this arm (a newer arm
        // took it, a pre-emption, the silence timer, or this arm's own dispose).
        // Nothing re-arms these options, so retiring is enough.
        if (state === 'inactive') retirePendingReplies();
      },
    };
    console.info(`AD-760: mic mode ${mode} armed for agent ${armAgentId}`);
    const disposeConversation = armConversationMode(armOpts);
    // BF-918 (review round 3): React ends the arm here (an unmount, or a change
    // of any dependency below). Retire first, whether or not the controller
    // still tells this arm it is inactive; disposing may then notify again,
    // which finds nothing left.
    return () => {
      retirePendingReplies();
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner]);
```
REPLACE
```tsx
      onStateChange: (state) => {
        console.info(`AD-747/BF-290: conversation state for ${armAgentId}: ${state}`);
        // BF-918 (review round 3): the controller has ended this arm (a newer arm
        // took it, a pre-emption, the silence timer, or this arm's own dispose).
        // Nothing re-arms these options, so retiring is enough.
        if (state === 'inactive') retirePendingReplies();
        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released
      },
    };
    console.info(`AD-760: mic mode ${mode} armed for agent ${armAgentId}`);
    const disposeConversation = armConversationMode(armOpts);
    // BF-918 (review round 3): React ends the arm here (an unmount, or a change
    // of any dependency below). Retire first, whether or not the controller
    // still tells this arm it is inactive; disposing may then notify again,
    // which finds nothing left.
    return () => {
      ending = true;
      openMicRef.current = null;
      retirePendingReplies();
      disposeConversation();
    };
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch]);
```

**E9.** SEARCH
```tsx
      {heldUtterance !== null && (
        <div data-testid="bf1088-held-utterance" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          {`Held until the reply ends, then sent: "${heldUtterance}"`}
        </div>
      )}
```
REPLACE
```tsx
      {heldUtterance !== null && (
        <div data-testid="bf1088-held-utterance" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          {`Held until the reply ends, then sent: "${heldUtterance}"`}
        </div>
      )}
      {/* BF-1025 S2a (#1959): the controller ended the open mic; this view did not. A mic press arms it again. */}
      {openMicReleased && (
        <div data-testid="bf1025-open-mic-released" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Open mic off. Press the mic to turn it back on.
        </div>
      )}
```

**E10.** SEARCH. It holds an em dash at `:3135`; copy it from the file, not from this text.
```tsx
              onClick={() => {
                if (micMode === 'conversation') {
                  // In conversation mode, left-click is press-to-talk
                  // preemption (PRIORITY_PRESS_TO_TALK wins per BF-318);
                  // we still drive it through the standard PTT path
                  // below — the ConversationController will see the
                  // preempt and re-arm on release. The mode-switching
                  // logic stays in the popover.
                }
                if (listening) {
                  cancelCapture();
                  setListening(false);
                  setProcessing(false); // BF-294: cancel any pending processing visual
                  return;
                }
                // BF-300 — TTS-active gate. Refuse to start a new SR
                // session while the agent's own TTS is playing through
                // the speakers; otherwise the mic captures it and
                // auto-sends it back as a new user message (echo loop,
                // #774). The 'muted' MicIndicator state communicates
                // this state to the operator (HXI #4 motion conveys
                // state). Stop-path above is intentionally NOT gated:
                // the operator must always be able to abort.
                if (ttsActiveRef.current) {
                  console.info(
                    `BF-300: mic press ignored for agent ${agentId} — TTS playback in progress`,
                  );
                  return;
                }
                cancelCapture();
                const generation = captureGeneration.current;
```
REPLACE
```tsx
              onClick={() => {
                // BF-1025 S2a (#1959): the press lifecycle (prompts/bf-1025-s2a-press-stops-speech.md, section 2).
                // The press that stopSpeechThenPress makes, once the speech it stopped has ended, carries this mark.
                const afterStop = pressAfterStopRef.current;
                pressAfterStopRef.current = false;
                if (listening) {
                  cancelCapture();
                  setListening(false);
                  setProcessing(false); // BF-294: cancel any pending processing visual
                  return;
                }
                // A second press while the first waits for the speech it stopped cancels that wait.
                if (pressWaitRef.current !== null) {
                  cancelCapture();
                  return;
                }
                // BF-300's echo rule (#774) is kept: no capture starts while speech plays. A press now stops the
                // speech and listens once it has ended, instead of being ignored. The stop path above stays ungated.
                if (!afterStop && (ttsActiveRef.current || speakingAgentIdRef.current != null)) {
                  console.info(`BF-1025 S2a: mic press for agent ${agentId} stops speech first`);
                  stopSpeechThenPress();
                  return;
                }
                // Conversation mode: the open mic is the only capture. A press never opens a second one, which
                // sent each utterance twice; after a release it arms the open mic again.
                if (openMicReleased) {
                  setOpenMicEpoch((epoch) => epoch + 1);
                  return;
                }
                const openMic = openMicRef.current;
                if (openMic !== null && openMic.live() && (!afterStop || openMic.restart())) return;
                cancelCapture();
                const generation = captureGeneration.current;
```

**Anchors chosen with S3 in mind:**
- S3 changes `sttFailureText`, one import and a text table in `ProfileChatTab.tsx`. E1 to E10 sit on the voice and controller imports, the constants, the capture refs, the group epoch effect, the arm effect, the held line and the press handler. None of them is the speech-status import at `:44-47` or the helper region at `:150-330`.
- In the controller, S3 adds a status watch (state, `_onSttStatus`, `_retapAfterFailure`, teardown lines). CC-E0 to CC-E4 use the header, the type block, `ArmOptions`, the owner literal in `armConversationMode` and the head of `_onVadSpeechStart`. None of them is `_wireSubscriptionsAndListen` or `_teardownInvalidatedOwner`.

## 4. Tests (counts stated here and in §6 only)

**File 1 (new):** `ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`, 5 cases.
- Harness: copy the module-boundary mocks of `conversationController.heldTurn.bf1088.test.ts:16-60`. The `transformersStt` mock also counts arms and disarms, can be made to throw on arm, and keeps its transcript listener across a disarm.

| Case | Steps and assertions | Base |
|---|---|---|
| C1 | Arm with an `onCapture` spy. The spy is called once; `live()` is true while the state is `listening`, and false after `disarmConversationMode()`. | red: `onCapture` is never called |
| C2 | A call arm whose turn is pending (as in heldTurn's `pending45`). The first turn is submitted; an utterance at +10 s is held. `restart()` returns true; arms go 1 to 2 and disarms 0 to 1; the same transcript listener and one VAD handler remain; the state stays `silence_pending`. Once the turn is over plus the quiet window, `submitTranscript` gets the held text. | red: no handle |
| C3 | Arm A, then arm B. A's `live()` is false; A's `restart()` returns false and leaves the arm and disarm counts unchanged. | red |
| C4 | Arming throws on the next call. `restart()` returns false, `live()` is then false, and `console.warn` is called once with `Open mic capture could not restart`. | red |
| C5 | An `onCapture` that throws leaves the arm in `listening`. | green (guard) |

**File 2 (new):** `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`, 9 cases, 11 test runs (P6 and P7 run once for ordinary chat and once for a 1:1 call).
- Harness: copy `ProfileChatTab.bf1088.test.tsx:9-285` (real ProfileChatTab, controller and arbiter), with these changes:
  - `/api/voice/health` answers `{primary_stt:'transformers', engine:'transformers', backend_available:true, healthy:true}`.
  - **Speech-output double:** the voice mock keeps a speech bus. `agentSpeaks(id)` emits `'start'` and marks that speaker as playing. `stopSpeaking: vi.fn()` emits `'end'` with `final: true` for whatever is playing; with nothing playing it emits nothing. `stopSpeakingFor: vi.fn()` is added.
  - **Speech-to-text hub** (the `transformersStt` mock), one job per armed capture, as at `transformersStt.ts:593-598`:
    - it records each arm with its scope, and legacy disarms;
    - `heard(text)` queues one job for each armed capture;
    - `transcribe()` delivers each job to the listeners of its own scope;
    - a legacy disarm drops the legacy jobs, and a scoped cancel drops that scope's jobs;
    - `captainSays(text)` is `heard` followed by `transcribe`.
  - **Meeting-voice mock:** `useMeetingVoice` returns a hoisted `meeting.speaking`.
  - **Clock:** fake timers, as `bf1088` uses them.
  - Count chat POSTs as `bf1088`'s `postsTo` does: non-system `/api/agent/<id>/chat` POSTs.

| Case | Steps and assertions | Base |
|---|---|---|
| P1 | The lead, ordinary chat in conversation mode. Premise: state `listening`, one legacy capture, no scoped capture. Press, then `captainSays` once: exactly one chat POST, no scoped arm, `stopSpeaking` not called. | red: a scoped arm and 2 POSTs |
| P2 | The lead, 1:1 call in conversation mode (meeting active; the arm passes `submitTranscript`). Press, then one utterance: exactly one chat POST. | red: 2 POSTs. If green, see §1 of the answer: P2 stays as a guard. |
| P3 | Press-to-talk, ordinary chat. `agentSpeaks(AGENT)`, then press: `stopSpeaking` once, no capture yet. 1 ms later (the stop's `'end'` came inside `stopSpeaking`) there is one scoped arm. One utterance gives one POST. | red: the press is ignored |
| P4 | 1:1 call in conversation mode, between two sentences: `'start'`, then `'end'` with `final: false`. Press: `stopSpeaking` once. At 499 ms legacy arms are 1; at 500 ms they are 2 and the muted ring is gone. One utterance gives one POST. | red |
| P5 | 1:1 call in conversation mode. `agentSpeaks(AGENT)`, `heard('echo')`, then press. After 1 ms: legacy arms 2, legacy disarms 1, no scoped arm. `transcribe()` posts nothing. Then `captainSays('After the stop.')` gives exactly one POST carrying that text, with no clock advance. | red: `stopSpeaking` not called |
| P6 (x2) | Release time 1000 ms (settings snapshot). One turn; advance until the controller is `inactive`: `bf1025-open-mic-released` is shown. Press: state is `listening` again, arms go up by 1, the cue is gone, no scoped arm. | red: no cue |
| P7 (x2) | An armed open mic; open the mic popover; pre-empt the open mic with `acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK })` and, with no `await` between, switch to press-to-talk in the popover; then flush. The controller is `inactive` and no cue is shown: the pre-emption's `'inactive'` reaches the old arm a microtask late, after the view ended it. | green (guard) |
| P8 | Press-to-talk, ordinary chat, between two sentences. Press, press again, advance 500 ms: no capture (no scoped arm, no `startListening`), `stopSpeaking` called once. | red: `stopSpeaking` 0 |
| P9 | Group call (three participants), press-to-talk. A typed send (as `audioControl`'s `sendTyped`); the group reply has one `per_agent_replies` entry. The `speakMeetingReplies` mock captures its hooks, sets `meeting.speaking = PEER` and calls `onUtteranceStart`; `agentSpeaks(PEER)`. Press: `stopSpeaking` once, the hooks' `shouldContinue()` reads false, `typingAgent` is null. 1 ms later there is one capture. | red: `stopSpeaking` 0, `shouldContinue` true |

**File 3 (amended):** `ui/src/__tests__/ProfileChatTab.bf300.test.tsx`.
- Add `stopSpeakingMock: vi.fn(),` to `mocks` and `stopSpeaking: mocks.stopSpeakingMock,` to the voice mock.
- In the header, replace Layer 2 with `Layer 2: no SR session starts during TTS playback; since BF-1025 S2a a press stops the playback and starts the session after its end.`
- Replace case 3 (`:181-192`) with B3 below. Base: red.

```tsx
  it('clicking the mic while TTS is playing stops it, and the capture starts after its end', async () => {
    // BF-1025 S2a (#1959): the press used to be ignored here (BF-300); it now stops the speech and listens after its end.
    render(<ProfileChatTab agentId="a1" />);
    const mic = await screen.findByLabelText('Voice input');
    expect(speechListeners.length).toBeGreaterThan(0);

    dispatchSpeechEvent('start', 'a1');
    fireEvent.click(mic);
    expect(mocks.stopSpeakingMock).toHaveBeenCalledTimes(1);
    expect(mocks.startListeningMock).not.toHaveBeenCalled();
    expect(mocks.armWhisperSttMock).not.toHaveBeenCalled();

    dispatchSpeechEvent('end', 'a1');
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    expect(mocks.startListeningMock).toHaveBeenCalledTimes(1);
  });
```

**File 4 (amended):** `ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`. C22's last check (`:779`) becomes the two lines below. Green on the base and after.
```tsx
        // BF-1025 S2a (#1959): a press during speech now stops it; a2's view must not take a1's speech for a2's.
        expect(info.mock.calls.some((args) => String(args[0]).includes('mic press for agent a2 stops speech first'))).toBe(false);
```

**Totals:** 14 new cases (16 runs), 12 red on the base. Two cases amended: B3 red, C22 green.

## 5. Enumeration (for the reviewer)

- **Tests that reach the stop path:** `rg -c "'start'"` over the ProfileChatTab, AgentProfilePanel and voiceE2E test files gives `bf300:4, audioControl:3, bf764:1, bf767:1, bf918:7`.
  - `bf764` and `bf767` have no mic click (rg `Voice input|mic-indicator|fireEvent\.click`: 0).
  - `audioControl` clicks once (`:725`), in press-to-talk with no speech playing.
  - So only B3 and the new File 2 read `stopSpeaking` from a voice mock, and both list it.
- **Real-controller tests that click the mic:** 17 files click it. 12 of those mock the controller. Of the rest, `ProfileChatTabVoice` has no conversation mode, and `bf918` C22 clicks after the agent switch, where the open mic is live and nothing is playing (item 4: nothing happens).
- **Mocked controllers:** they ignore `onCapture`, and no test drives `'inactive'` on a mocked arm (rg `onStateChange` in `*.test.tsx`: only `bf290:6,163,173`, all asserting that it is present).
- **`?raw` scanners:**
  - `voicewave:21,22,49,53,57,61,73` still match; the dependency regex allows appended entries.
  - `audioControl:1067-1068`: the new `stopSpeaking` call (E5) is more than 500 characters after `toggleOutputAudio` (`:1127`, `:3041`).
  - `voice.balancedEnd:393-401` still match.
  - The `threadTranscript`, `a2ui`, `ad1062` and `ad1075` scanners pin none of the changed lines (rg for the touched identifiers: 0).
- **Status-region counts:** the `bf1022` and `bf1029` counts are scoped to the mic corner or to a name. The cue is unnamed and sits above the attachment chips.

## 6. Mutation table (M3)

**Rules:** as BF-1088 §6.
- Each `old` is one line; `grep -c -F` must print 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when it comes from the named case.
- Record the base tree and each file's sha256; this is the campaign of record.

**Run:** `npx vitest run src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| S1 | chat | `                if (!afterStop && (ttsActiveRef.current \|\| speakingAgentIdRef.current != null)) {` | `                if (!afterStop && ttsActiveRef.current) {` | P9 |
| S2 | chat | S1's `old` | `                if (false) {` | P3 |
| S3 | chat | `                if (openMic !== null && openMic.live() && (!afterStop \|\| openMic.restart())) return;` | (empty) | P1 |
| S4 | chat | S3's `old` | `                if (openMic !== null && openMic.live()) return;` | P5 |
| S5 | chat | `    pressWaitRef.current?.(); // BF-1025 S2a: a press waiting for speech to end starts nothing` | (empty) | P8 |
| S6 | chat | `      timer = setTimeout(press, 0); // in its own task, after the event that ended the speech` | (empty) | P3 |
| S7 | chat | `      ttsActiveRef.current = false; // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came` | (empty) | P4 |
| S8 | chat | `    endGroupSpeech(activeThreadId);` | (empty) | P9 |
| S9 | chat | `          if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the call's open mic was released` | `          if (state === 'inactive') setOpenMicReleased(true);` | P7[call] |
| S10 | chat | `        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released` | `        if (state === 'inactive') setOpenMicReleased(true);` | P7[ordinary chat] |
| S11 | chat | `                if (openMicReleased) {` | `                if (false) {` | P6[call] |
| S12 | chat | `ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch]);` | `ttsKey, callPlaysElsewhere, threadId, speechOwner]);` | P6[call] |
| S13 | chat | `      {openMicReleased && (` | `      {false && (` | P6[call] |
| S14 | chat | `    setOpenMicReleased(false); // BF-1025 S2a: each run of this effect starts with no release to tell` | (empty) | P6[call] |
| K1 | ctl | `      live: () => _owns(owner) && _whisperUnsubArmed !== null,` | `      live: () => _whisperUnsubArmed !== null,` | C3 |
| K2 | ctl | K1's `old` | `      live: () => _owns(owner),` | C4 |
| K3 | ctl | `  disarmWhisperStt();` | (empty) | C2 |
| K4 | ctl | `  if (!_owns(owner) \|\| _whisperUnsubArmed === null) return false;` | (empty) | C3 |
| K5 | ctl | `    opts.onCapture?.({` | `    void ({` | C1 |

- `ctl` = `ui/src/audio/conversationController.ts`; `chat` = `ui/src/components/profile/ProfileChatTab.tsx`.
- The `\|` in S1, S3 and K4 is a table escape: the file holds a plain `||`.
- Totals: 19 rows (14 chat, 5 ctl).

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`)

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `conversationController.ts`, File 1 | First File 1 on the base controller: C1 to C4 red (no handle), C5 green. Then CC-E0 to CC-E4; `npx tsc -b`; `npx vitest run src/audio/__tests__` | each case's red or green; the sha256 of the base and tree controller |
| M2 | `ProfileChatTab.tsx`, Files 2 to 4 | First, on M1's tree: P1 to P6, P8 and P9 red for their §4 reasons, P7 green, B3 red, C22 green. A P2 green on the base is reported, not a stop; P1 green is a hard stop. Then E1 to E10; `npx tsc -b`; `npx vitest run src/components/profile/__tests__ src/audio/__tests__ src/__tests__/ProfileChatTab`; then the whole UI suite `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M3 | none | §6 | the campaign of record |
| M4 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | §11; `gen_ad_ledger.py --check` | the tracking |

- **Fake timers:** if `shouldAdvanceTime` fake timers do not work with RTL's `waitFor` in File 2, use real timers with the same waits and record it as a departure.
- **Readings for the Builder:**
  - P9's group send uses `audioControl`'s typed-send helper; copy it rather than writing a new one.
  - List every judgement made where this prompt is silent.
  - No `git stash`; stage by path; never `git add -A`.

## 8. What does not change

- `sendText`, its busy guard, and where a press-capture transcript goes.
  - A press-to-talk press while a reply is pending still leaves the text in the composer, unsent.
- `replyActive`, `canListen`, BF-1088's hold and timing, and the release time.
- BF-300's 'muted' ring and BF-918's sentence-gap gate (C19 to C24 unchanged).
- `voice.ts`, `transformersStt.ts`, `voiceActivity.ts`, `useMeetingVoice.ts`, `meetingVoice.ts`, `bargeInDetector.ts`, `MicIndicator.tsx`.
- The controller's 1:1 POST path and its barge-in detector.
- S2b: automatic barge-in in calls and its calibration. S2c: config fields and server logging (main lane).

## 9. Follow-ups and inheritance

- **S2b** inherits §2: an automatic barge-in in a call can call the same `stopSpeechThenPress` path, or the controller can use `OpenMicCapture.restart` itself.
- **Considered, deferred:**
  - A stop between two sentences of a group call's crew reply leaves `speakingAgentId`, and so the call's echo gate, set until the batch's own timeout (BF-918's R32). Sentence pipelining is off by default (`experience.py:1134`).
  - On loudspeakers, a Captain utterance that starts within the hangover of an echo the mic picked up is dropped rather than sent. The tap is still mid-utterance, so the new capture never opens it.
  - Naming dropped held speech in the cue (BF-1088 §10 item 5).
  - Showing the live open mic on the mic button.
  - `IntentSurface.tsx:305` shares the legacy capture: a restart cancels its pending job, as the controller's teardown already does today.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1025 slice 2a (#1959), UI only. A mic press while speech plays stops it (and a group call's reply batch) and listens once it has ended: at the first `'end'` after the press, in a new task, or 500 ms after the press. In conversation mode a press never opens a second capture: after a stop it restarts the open mic's capture (`OpenMicCapture.restart`); after the controller released the open mic it re-arms it, and the cue `Open mic off. Press the mic to turn it back on.` shows the release. Contract: `prompts/bf-1025-s2a-press-stops-speech.md`, section 2.
>
> **Verify these properties:**
> 1. No utterance reaches two captures in conversation mode (P1, P2).
> 2. No capture starts while speech plays; the continuation's timing statement matches E5.
> 3. A second press, an agent or thread switch, and an unmount cancel a waiting press (`cancelCapture`).
> 4. The restart drops pending jobs and keeps the arm's subscriptions and held text (C2; `transformersStt.ts:326-329`).
> 5. The cue shows only when the controller ended an arm this view did not end (P6, P7).
> 6. The `endGroupSpeech` refactor leaves the epoch effect's behaviour unchanged.
> 7. The press made through `micButtonRef.current.click()` always runs from a timer task, never inside a click, and does nothing when the button is gone.
>
> **Consumers.** Both arms of `ProfileChatTab`; the 1:1 and group send paths; the controller test files; the 12 mocked-controller ProfileChatTab files (the option is ignored); `bf918` (real controller and voice); `IntentSurface`'s shared legacy capture.
>
> **Live probes.** None.

## 11. Tracking (M4, in this order)

**Verify-first:**
- Note the entry at the top of `PROGRESS.md` and the first `### ` heading under `## Era V` in `DECISIONS.md` on the build day (S3's, if merged).
- `grep -c -F "### BF-1025 slice 2a -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry, dated with the host's local date: `**BF-1025 slice 2a (<date>), #1959 -- a mic press while the agent speaks stops her and listens; in conversation mode one capture, and a released open mic says so.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests: "§4's counts; the mutation campaign of record";
   - What the Captain sees (§12, steps 2 to 6);
   - Slices 2b and 2c remain;
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1025 slice 2a -- a mic press while speech plays stops it and listens once it has ended; in conversation mode the open mic is the only capture (<date>, #1959)
   - **The rule.** A press while this view's agent or a call's crew member is speaking stops all speech, and a group call's reply batch, and starts listening at the first speech end after the press, or 500 ms after it when none comes; no capture starts while speech plays (BF-300's echo rule, kept). In conversation mode the open mic is the only capture: a press never opens a second one; after a stop it drops what the open mic heard and listens afresh, and after the controller released the open mic it arms it again. "Open mic off. Press the mic to turn it back on." shows the release. An utterance after an interrupt goes at once.
   - **Why.** The Captain could not interrupt (BF-300 ignored the press), barge-in never attaches in a call, and a press in conversation mode opened a second capture, so one utterance was sent twice.
   - **Not covered.** Automatic barge-in in calls and its calibration (slice 2b); configuration and server logging (slice 2c); a press-to-talk press while a reply is pending still leaves its text unsent in the composer; a stop between two sentences of a group call's crew reply keeps the call's echo gate closed until that reply's timeout.
   - **Rejected.** A press that pre-empts the open mic through the mic arbiter (the open mic would stay off after one press); re-arming the controller at every interrupt (drops held speech); headset detection (stopping before listening needs none).
4. **`docs/development/roadmap.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. PR text rules and the live check

**Subject:** no `AD-` or `BF-`, and none of close, fix or resolve. Example: `HXI voice: a mic press stops the agent and listens; one capture in conversation mode`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect: stop then listen (with the 500 ms bound); one capture in conversation mode; restart after a stop; re-arm and cue after a release; the group batch ends with the stop.
- Review rounds and `Size findings: <n>`.
- The gate label `bf-1025-s2a`, its kind and its worker count.
- The live check below.
- `Refs #1959`, with no closing word. **It closes no issue:** #1959 still has S2b and S2c.

**Commit messages** end with `Refs #1959`.

**Pre-push scan:** BF-1088 §13's `grep` over the commits, the title and the body prints nothing.

**The live check (the Captain's actions):**
1. Rebuild `ui/dist`.
2. In a 1:1 call with Ezri, in conversation mode, on headphones: while she speaks, press the mic. Her speech stops at once. Say something: it appears once in the thread, and she answers it.
3. The same on loudspeakers: the message holds none of her words.
4. In press-to-talk mode, press while she speaks: she stops, the mic shows listening, and one message is sent.
5. In conversation mode, press while she is silent: nothing visible happens, and the next thing he says is sent once.
6. Stay silent past the release time (default 30 s after her reply): `Open mic off. Press the mic to turn it back on.` appears. Press: the line goes, and the next utterance is sent.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists exactly: the 2 production files, the 4 test files of §4, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. All M1 and M2 commands exit 0 and the §4 cases pass. Report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1025 slice 2a -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1025-s2a --receipt logs/gates/bf-1025-s2a.receipt.json`.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**External:**
- LiveKit Agents' push-to-talk calls `interrupt()` (stop the agent's speech) and `clear_user_turn()` (discard input heard so far) before enabling audio ([turn detection](https://docs.livekit.io/agents/build/turn-detection), [`push_to_talk.py`](https://cdn.jsdelivr.net/gh/livekit/agents@main/examples/voice_agents/push_to_talk.py)). **Absorbed:** stop, then `restart` drops what was heard, then listen.
- One search, because this is a UI fix. `reference-projects.md` has no overdue Speech and voice row as of 2026-12-18. LiveKit Agents is suggested as a new row.

**Internal:**
- BF-300 (#774): the echo rule, kept.
- BF-918's R25 and R32: no `'end'` after a stop between sentences.
- AD-1291: `stopSpeaking` flushes the queue.
- BF-1088 §10: items 3 and 5 are settled here.
- The AD-760 comment's pre-emption claim is false (deleted).

**Blind spots settled:**
1. Two captures per utterance (the lead).
2. A group call's next reply plays after a stop (`endGroupSpeech`).
3. No `'end'` comes for a stop between two sentences (the bound, and the gate is cleared).
4. Pending echo jobs pass the open mic's gate after a stop (`restart`).
5. Stale press-time state in the continuation (it presses again through the button).
6. A released open mic had no re-arm (press plus cue).
7. The released cue firing for an arm the view has ended (`ending`): a pre-emption's `'inactive'` comes a microtask late, after the view's dispose and E6's reset (P7). A synchronous dispose cannot show it, because E6's reset in the next run hides it.

## 15. Verified Against Codebase (2026-12-18, base `e0e7ddf81`, tree `0c16c0ca`; `origin/main` `59093b6a7` differs in these files only by BF-1029 slice 2)

**`ui/src/components/profile/ProfileChatTab.tsx`**
- `:8-10` voice import (`stopSpeakingFor`); `:31-36` controller import (`type ArmOptions`); `:37` `onSpeechEvent`; `:39` `armTransformersStt as armWhisperStt`.
- `:219-223` `localSttHealthy`; `:337` `PTT_TTS_WATCHDOG_MS`; `:345` `PTT_SENTENCE_GAP_MS`; `:394-396` `activeThreadId`.
- `:435-442` `ttsActiveRef`, `ttsActive`, `ttsWatchdogRef`; `:507` `micButtonRef`; `:515-532` capture refs and `cancelCapture`; `:533-537` the switch effect calls `cancelCapture`; `:544-546` `speakingAgentIdRef`, `sendTextRef`, `sendingRef`.
- `:687-749` BF-300 subscription; `:1294-1308` `useMeetingVoice` and the refs.
- `:1649-1656` group epoch effect.
- `:1798-1801` `sendText` guard; `:1815-1816` `setInput('')`, `setSending(true)`; `:2002` group `setSending(false)`; `:2047-2060` `ownsSpeech`, `shouldContinue`; `:2264-2276` 1:1 `speakResponse`, then `finally`.
- `:2292-2299` effect top; `:2316-2355` call arm; `:2382-2385` `armOpts`; `:2533-2551` `onStateChange`, cleanup and dependencies.
- `:2826-2831` held line; `:3110-3139` press head; `:3183-3232` local capture; `:3220` `sendText`; `:3223` scoped arm; `:3349-3361` MicIndicator state; `:3521-3524` conversation menu item.

**`ui/src/audio/conversationController.ts`**
- `:36-38` header claim; `:63-71` types; `:117-118` `onHeldTranscript`; `:136` `_whisperUnsubArmed`.
- `:303-308` owner; `:365` `armWhisperStt()`; `:367-370` transcript listener; `:379` hangover.
- `:388-390` `_onVadSpeechStart`; `:420-435` `canListen`, hold; `:449-470` submit, 1:1 POST.
- `:633-654` disarm, notify; `:656-688` pre-emption microtask; `:710-717`, `:729` teardown.

**Other files**
- `transformersStt.ts`: `:301-332` (`:326-329` settle jobs), `:581-627` (`:593-598`), `:662-672`, `:790-796`, `:836-869`, `:877-880`.
- `voiceActivity.ts`: `:115-122`, `:186-196`, `:230-237`, `:639` (AEC on).
- `voice.ts`: `:98-101`, `:625-634`, `:1241-1244`, `:1259-1285`.
- `useMeetingVoice.ts`: `:110-179`. `meetingVoice.ts`: `:105-163`, `:167-201`.
- `src/probos/config_models/experience.py:1134` `sentence_pipelining_enabled: bool = False`.
- `IntentSurface.tsx:305` legacy arm.

**Tests**
- `ProfileChatTab.bf300.test.tsx:12-52`, `:181-192`.
- `ProfileChatTab.bf918.test.tsx:33-49`, `:745-784` (`:779`).
- `ProfileChatTab.bf1088.test.tsx:9-285`.
- `conversationController.heldTurn.bf1088.test.ts:16-110`.
- `voicewave:21-73`; `audioControl:32-66`, `:1066-1069`; `voice.balancedEnd:391-403`.

### Absence Verified (2026-12-18)

| Claim | Run | Found | Holds |
|---|---|---|---|
| ProfileChatTab takes no mic lease | Grep `speechRecognitionArbiter\|acquire\(\|PRIORITY_` in `ProfileChatTab.tsx` | `:3113`, a comment | yes |
| ProfileChatTab reads no controller state | Grep `getConversationState\|onConversationState` in `ProfileChatTab.tsx` | 0 | yes |
| No test drives `'inactive'` on a mocked arm | Grep `onStateChange` in `*.test.tsx` | `bf290:6,163,173` | yes |

### Re-verify after S3 and A merge (the orchestrator, on that day's `origin/main`)

1. Every SEARCH block of §3 prints 1 with `grep -c -F` (per line block) in its file.
2. **S3's `_retapAfterFailure` and `_sttCaptureLost`:** if S3 keeps a "capture lost" flag that its retap clears when it re-arms, `_restartCapture` clears it the same way after a successful `armWhisperStt()`. Take the same reading the retap does, and record it in Build notes.
3. Re-run §5's two `rg` census commands. A new file that clicks the mic during speech with a voice mock that lacks `stopSpeaking` gets it added.
