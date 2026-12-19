# BF-1025 slice 2a -- a mic press while speech plays stops it and listens once it has ended; in conversation mode the open mic is the only capture (#1959)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 1: A1 a worker failure left the open mic reading live (F1), A2 a press capture survived an arm of the open mic (F2), A3 speech starting during the wait (F3), A4 a queued re-arm cleared the cue (F4), A5 a thread switch ruled no change (F5), A6 the continuation's timing wording (F6), A7 the commit-ending wording (F7), A8 C5's observer premise; §2, §3.1 CC-E1 CC-E3 CC-E4, §3.2 E3 E4 E5 E6 E7a E7b E8a E8b E10, §4, §5, §6, §7, §8, §9, §10, §11, §12, §14, §15. Review round 2: A9 the released cue survived an agent switch (R2-1), A10 the PROGRESS Change bullet named only a listening open mic (R2-2); §2, §3.2 E4a, §4, §6, §7, §8, §10, §11, §14, §15)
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

1. **A press while an earlier press waits for its stopped speech** cancels that wait. Nothing starts. `cancelCapture` owns the cancel, so an agent or thread switch, an arm of the open mic (`endPressCapture`, below) and an unmount cancel it too.
2. **Speech plays** (`ttsActiveRef`: this agent's speech; or `speakingAgentIdRef`: a call's crew reply). The press:
   - ends a group call's speech batch (`endGroupSpeech`: the epoch that `ownsSpeech` reads, and the thread's beat);
   - calls `stopSpeaking()`. The device is silent when it returns (`voice.ts:1259-1285`), and the queue is flushed (`:1241-1244`);
   - then waits. The press continues in a task of its own once an `'end'` event from any speaker comes after the press, or `PRESS_STOP_SETTLE_MS` (500 ms) after the press if none comes. A stop between two sentences fires none (BF-918's R25).
   - Speech that starts while the press waits (a reply that arrived after the stop, from any speaker) is stopped too, in a microtask once its `'start'` has reached every listener, so it ends before the press continues. That reply's text stays in the thread; it is not spoken.
   - When it continues, it clears BF-300's gate and presses the mic button again, marked as the press after a stop. Going through the button gives the next press the current render's state.
3. **The controller released this view's open mic** (the cue shows): the press arms it again (`openMicEpoch` re-runs the arm effect).
4. **An arm of this view handed it an open mic** (`OpenMicCapture`):
   - live, with nothing stopped: the press does nothing. The open mic already listens.
   - live, after a stop: the press restarts its capture (`restart`: cancelling the legacy capture settles its jobs, `transformersStt.ts:326-329`, so nothing heard before the restart reaches a transcript);
   - not live because a speech-worker failure cancelled its capture: the press restarts it, and that restart is the explicit arm that retries the model (the table below);
   - a `restart()` that returns false: item 5.
5. **Otherwise** (press-to-talk; conversation mode with no open mic of this view; a restart that returned false), the press capture runs as today.

**The open mic is the only capture.** A run of the arm effect that arms an open mic first ends this view's press capture (`endPressCapture`: `cancelCapture`, then the listening and processing visuals). A press capture still listening when the Captain picks Conversation ends silently, and so does one listening when a dependency change re-arms the open mic.

**Where the utterance goes:**
- Through the open mic (items 3 and 4): the controller handles it. In a call it follows BF-1088's rule: after a stop the turn is over, so it goes at once.
- From the press capture (item 5): `sendText`, unchanged.

**The cue:** `Open mic off. Press the mic to turn it back on.` It belongs to the agent whose open mic was released.
- It shows when the controller ended an arm that this view did not end (`ending`).
- It goes when an arm of this view reaches any state other than `inactive`, when a run of the arm effect arms nothing (press-to-talk; a call with call audio off; a call played in another tab), and when the view switches to another agent (the agent-switch hydration effect, E4a). That effect runs when `agentId` changes and never on another run for the same agent, and it runs before the arm effect in the same commit. So a first arm for the new agent that is queued shows no cue, and a press opens the press capture (item 5: the queued arm's handle is not live and its `restart()` returns false). The production mounts keep this view's state across an agent change (§15).
- A re-arm for the same agent whose lease is queued (a press-to-talk holder elsewhere, `speechInput.ts:128-145`) leaves the controller `inactive` and tells the view nothing (`conversationController.ts:372-386`), so the cue stays; the queued request's later grant is released (`:342-352`), and the next press re-arms.

**The open mic after a speech-worker failure** (BF-1029 S3; the same for the chat arm and the call arm). `live()` is `_owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost`.

| Step | Status, or the event | Controller | `live()` | A press with nothing playing |
|---|---|---|---|---|
| 0 | `ready`; the capture is tapped | any listening state | true | nothing |
| 1 | `_failWorker` (`transformersStt.ts:702-715`): `_session` cleared, `error` published (`_onSttStatus` sets `_sttCaptureLost`), then every capture cancelled | state unchanged; `_whisperUnsubArmed` still set | false | `restart()`: `disarmWhisperStt()` finds no legacy capture; `armWhisperStt()` registers one and, with no worker resident, starts one (`:860`), which publishes `loading` (`:553`) or `resolving` (`:566`) inside the call; returns true |
| 2 | `loading` or `resolving`, inside step 1's arm | `_onSttStatus` clears the flag and queues `_retapAfterFailure`, whose `armWhisperStt()` returns the existing legacy disarm (`:844`): nothing is tapped twice | true | nothing |
| 3 | `ready` | nothing (the flag is clear) | true | nothing |
| 4 | `error` again (the new worker fails, or the model id is invalid) | the flag is set; the restarted capture is cancelled | false | step 1 again |
| 5 | a press during `loading` or `resolving` | - | true | nothing; after a stop, `restart()` re-taps with the worker resident and publishes nothing |
| 6 | step 1's `armWhisperStt()` throws (the worker factory or wiring in `_createSession`, `:559-565`, before any status write) | `_whisperUnsubArmed` stays null; the arm stops watching the status; one warning | false until the arm ends | `restart()` returns false, so the press opens its own capture (item 5); no later status can make this arm tap beside it |
| 7 | `idle` (`terminateTransformersStt`: `beforeunload` and the test reset, `:245`, `:956`) | page teardown | - | - |

**Rejected:**
- A press that takes a mic lease to pre-empt the open mic: the open mic would stay off after one press.
- Re-arming the controller on every interrupt: it drops held speech (`conversationController.ts:729`).
- Wrapping the capture start in a function: it re-indents about 150 lines, and the continuation would run with the press render's state.
- Headset detection: stopping before listening makes it unneeded.
- Ending a press capture only from the mic-mode menu: a re-arm for any other reason (a call starting, call audio on, the voice profile loading) would open the open mic beside it.
- Every press restarting the open mic: it would recover any lost capture, but it drops what the open mic heard at every press; a press with nothing stopped keeps doing nothing.
- A cue that holds the agent it was shown for: switching back to that agent would show it over a new arm that is queued, and a press would re-arm (queued again) instead of opening the press capture. A reset in the arm effect when the agent differs from the previous run's (a ref): it repeats the agent-change detection the hydration effect already does.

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
  /** True while this arm owns the controller and its capture listens: the mic lease was granted, the capture is
   *  tapped, and no speech-worker failure has cancelled it since (BF-1029 S3's ``_sttCaptureLost``). */
  live(): boolean;
  /** Drops what the capture has heard (an utterance in progress and every utterance not yet transcribed) and
   *  listens afresh; the arm's transcript and voice-activity subscriptions stay. After a speech-worker failure it
   *  is the explicit arm that starts a new worker (BF-1011). False when this arm does not own the controller, when
   *  an earlier restart failed, or when the capture could not start again; after a failed restart the arm captures
   *  nothing until it ends. */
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
      live: () => _owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost,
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

// BF-1025 S2a (#1959): a press that stopped speech presses again once an 'end' comes after the stop, or this long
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
  // BF-1025 S2a: ends this view's press capture, a press waiting for speech to end, and their visuals (section 2).
  const endPressCapture = useCallback((): void => {
    cancelCapture();
    setListening(false);
    setProcessing(false);
  }, [cancelCapture]);
```

**E4a.** SEARCH
```tsx
  // AD-760: hydrate mic mode when the active agent switches.
  useEffect(() => {
    setMicMode(loadMicMode(agentId));
    setMicMenuOpen(false);
    emptyTranscriptCountRef.current = 0;
  }, [agentId]);
```
REPLACE
```tsx
  // AD-760: hydrate mic mode when the active agent switches.
  useEffect(() => {
    setMicMode(loadMicMode(agentId));
    setMicMenuOpen(false);
    emptyTranscriptCountRef.current = 0;
    setOpenMicReleased(false); // BF-1025 S2a: the cue belongs to the agent whose open mic was released (section 2)
  }, [agentId]);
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
      if (event.type === 'start') {
        // Speech that starts while the press waits is stopped too, once this event has reached every listener.
        queueMicrotask(() => { if (pressWaitRef.current === cancel) stopSpeaking(); });
        return;
      }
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
      disarmConversationMode();
      return;
    }

    // AD-985: in a live meeting, open-mic listening routes to the GROUP
    // fan-out, not the 1:1 chat endpoint. Gated on the AD-949 call-scoped
    // ``callAudioEnabled`` (consistent with useMeetingVoice + BF-623's
    // decoupling from the global Ship's-Computer flag).
    if (meetingActive) {
      if (!callAudioEnabled) {
        disarmConversationMode();
        return;
      }
      // BF-1027 (#1961): only the tab that plays the call keeps an open mic, so two tabs never both send the
      // Captain's speech. Taking the call moves the mic with the audio.
      if (callPlaysElsewhere) {
        disarmConversationMode();
        return;
      }
```
REPLACE
```tsx
  useEffect(() => {
    const mode = loadMicMode(agentId);
    const armAgentId = agentId;
    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time
    if (mode !== 'conversation') {
      setOpenMicReleased(false); // BF-1025 S2a: no open mic in press-to-talk, so no cue (section 2)
      disarmConversationMode();
      return;
    }

    // AD-985: in a live meeting, open-mic listening routes to the GROUP
    // fan-out, not the 1:1 chat endpoint. Gated on the AD-949 call-scoped
    // ``callAudioEnabled`` (consistent with useMeetingVoice + BF-623's
    // decoupling from the global Ship's-Computer flag).
    if (meetingActive) {
      if (!callAudioEnabled) {
        setOpenMicReleased(false); // BF-1025 S2a: no open mic with call audio off, so no cue (section 2)
        disarmConversationMode();
        return;
      }
      // BF-1027 (#1961): only the tab that plays the call keeps an open mic, so two tabs never both send the
      // Captain's speech. Taking the call moves the mic with the audio.
      if (callPlaysElsewhere) {
        setOpenMicReleased(false); // BF-1025 S2a: no open mic while the call plays in another tab, so no cue (section 2)
        disarmConversationMode();
        return;
      }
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
      endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (call)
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
          if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the call's open mic listens again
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
    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (chat)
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
        if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the chat's open mic listens again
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
  }, [agentId, micMode, meetingActive, callAudioEnabled, voiceProfile, ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture]);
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
                // A live open mic needs nothing unless the press stopped speech; one whose capture a speech-worker
                // failure cancelled restarts, and that restart is the explicit arm that retries the model.
                const openMic = openMicRef.current;
                if (openMic !== null && ((openMic.live() && !afterStop) || openMic.restart())) return;
                cancelCapture();
                const generation = captureGeneration.current;
```

**Anchors chosen with S3 in mind:**
- S3 changes `sttFailureText`, one import and a text table in `ProfileChatTab.tsx`. E1 to E10 sit on the voice and controller imports, the constants, the capture refs, the group epoch effect, the arm effect, the held line and the press handler. None of them is the speech-status import at `:44-47` or the helper region at `:150-330`.
- In the controller, S3 adds a status watch (state, `_onSttStatus`, `_retapAfterFailure`, teardown lines). CC-E0 to CC-E4 use the header, the type block, `ArmOptions`, the owner literal in `armConversationMode` and the head of `_onVadSpeechStart`. None of them is `_wireSubscriptionsAndListen` or `_teardownInvalidatedOwner`.

## 4. Tests (counts stated here and in §6 only)

**File 1 (new):** `ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`, 7 cases.
- Harness: copy the module-boundary mocks of `conversationController.heldTurn.bf1088.test.ts:16-60`. The `transformersStt` mock counts arms and disarms and can be made to throw on arm. It keeps its transcript listener across a disarm. While the legacy capture is armed, an arm returns the existing disarm and counts nothing (`transformersStt.ts:844`). After `failWorker()` (status `error` through the real status module, then no capture and no resident worker), the next arm that taps publishes `loading` (`:860`), after the throw check.
  - Harness code: add `resident: true` and `publish` to `_stt`. In `armTransformersStt`, first `if (_stt.armed) return disarm;`, then the count and the throw check, then `armed = true`, then `if (!_stt.resident) { _stt.resident = true; _stt.publish({ state: 'loading', model: MODEL, fraction: null }); }`. In `_resetAll`: `_stt.resident = true; _stt.publish = setTransformersSttStatus; _resetTransformersSttStatus();`. Add `const MODEL = 'Xenova/whisper-small.en'`. Add the helper `failWorker()`: `resident = false`, publish `{ state: 'error', model: MODEL, failure: 'inference-failed' }`, then `armed = false`. Import `getTransformersSttStatus`, `setTransformersSttStatus` and `_resetTransformersSttStatus` from `../transformersSttStatus`.

| Case | Steps and assertions | Base |
|---|---|---|
| C1 | Arm with an `onCapture` spy. The spy is called once; `live()` is true while the state is `listening`, and false after `disarmConversationMode()`. | red: `onCapture` is never called |
| C2 | A call arm whose turn is pending (as in heldTurn's `pending45`). The first turn is submitted; an utterance at +10 s is held. `restart()` returns true; arms go 1 to 2 and disarms 0 to 1; the same transcript listener and one VAD handler remain; the state stays `silence_pending`. Once the turn is over plus the quiet window, `submitTranscript` gets the held text. | red: no handle |
| C3 | Arm A, then arm B. A's `live()` is false; A's `restart()` returns false and leaves the arm and disarm counts unchanged. | red |
| C4 | Arming throws on the next call. `restart()` returns false, `live()` is then false, and `console.warn` is called once with `Open mic capture could not restart`. | red |
| C5 (amended) | An `onCapture` that throws is called once, and the arm stays in `listening` (add `expect(onCapture).toHaveBeenCalledTimes(1)` after `not.toThrow()`; its comment becomes `// C5: the observer of the capture handle runs and throws, and the arm is wired and listening all the same.`). | red: `onCapture` is never called |
| C6 | Arm; `live()` true. `failWorker()`. Premise: status `error`, not armed, state `listening`. `live()` is false. `restart()` returns true; status `loading`; armed; arms 2. After `advanceTimersByTimeAsync(0)`, arms are still 2, `live()` is true, the transcript listener is the same and the state is `listening`. | red |
| C7 | Spy on `console.warn`; arm; `failWorker()`; `throwOnNextArm = true`. `restart()` returns false; `live()` false; warn once; arms 2; status still `error`. Publish `loading`, then `advanceTimersByTimeAsync(0)`: arms still 2, not armed, `live()` false. | red |

**File 2 (new):** `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`, 16 cases, 21 test runs (P6, P7, P10, P11 and P13 run once for ordinary chat and once for a 1:1 call).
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
  - **Round-1 repair additions:** the hub holds `worker = { resident: true, publish }`. `arm()`, when it adds a capture with no worker resident, sets `resident` and publishes `{ state: 'loading', model, fraction: null }`. `failWorker()` clears `resident`, publishes `{ state: 'error', model, failure: 'inference-failed' }`, then `captures.clear()` with no disarm counted (as `_failWorker`, `transformersStt.ts:702-715`). `reset()` sets `resident = true`. `beforeEach` points `stt.worker.publish` at `setTransformersSttStatus` and calls `_resetTransformersSttStatus()`; `afterEach` calls it again. The speech bus gets `isPlaying()`. Add the helper `scopedArmed()`, true when any capture scope is a symbol. Import `release` from the arbiter. P7's two comment lines become: `// P7 (section 4): a pre-emption's 'inactive' reaches the old arm a microtask late, after the view ended it and the press-to-talk run cleared the cue. afterEach's resetMicArbiter() releases the test's lease.`
  - **Round-2 repair additions:** `renderProfileChat` and `mountDm` return the `RenderResult` (import `type RenderResult` from `@testing-library/react`; `renderProfileChat` assigns `render(...)` to a `let view!: RenderResult` inside its `act` and returns it; `mountDm` returns that view after its existing checks). Callers that ignore the value are unchanged. Add `const PEER_DM = 'dm-peer';` and ``const PEER_MIC_KEY = `hxi_chat_mic_mode_${PEER_ID}`;`` after `MIC_KEY`.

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
| P10 (x2) | Conversation mode. `failWorker()` inside `act`, then flush. Premise: state `listening`, no legacy capture, status `error`. Press, flush: legacy arms 1 to 2, a legacy capture is armed, no scoped arm, status `loading`. After another flush, legacy arms are still 2. `captainSays('After the failure.')` gives exactly one chat POST with that text. | red: a scoped arm and two POSTs |
| P11 (x2) | Press-to-talk. Press, then +1 ms. Premise: one scoped arm and a scoped capture armed. Open the menu and pick Conversation, then flush: state `listening`, a legacy capture armed, no scoped capture armed. One utterance gives exactly one chat POST. | red: two POSTs |
| P12 | Press-to-talk, ordinary chat, between two sentences. Press: `stopSpeaking` once. At +100 ms `agentSpeaks(AGENT)`; premise: `isPlaying()`. Flush: `stopSpeaking` twice, nothing plays, no scoped arm. At +1 ms one scoped arm; one utterance gives one POST. | red: `stopSpeaking` 0 |
| P13 (x2) | Release time 1000 ms. One turn, until `inactive`; the cue is shown. `acquire` a press-to-talk lease (premise: not null). Press, flush: still `inactive`, cue shown, legacy arms unchanged, no scoped arm. `release(lease)`, flush: still `inactive`, cue shown. Press, flush: `listening`, legacy arms +1, cue gone, no scoped arm. | red: no cue |
| P14 | Ordinary chat, release time 1000 ms; released; cue shown. Pick press-to-talk: cue gone. Press, then +1 ms: one scoped arm. | red: no cue |
| P15 | 1:1 call, release time 1000 ms; released; cue shown. `setCallAudioEnabled(false)` inside `act`, then flush: cue gone. | red: no cue |
| P16 | Ordinary chat, release time 1000 ms; agent A released; cue shown. Store agent B's mic mode (`PEER_MIC_KEY`) as Conversation; `acquire` a press-to-talk lease (premise: not null); spy on `console.info`. In one `act`: add B's 1:1 thread `PEER_DM` to the store (`chatThreads`, `threadIdByAgent`, `threadMessages`, `activeProfileAgent: PEER_ID`), `rerender` with `agentId={PEER_ID} threadId={PEER_DM}`, flush. Premise: an `AD-760: mic mode conversation armed for agent audio-peer` line, state `inactive`, legacy arms 1, no scoped arm. Then: no cue. Press, then +1 ms: one scoped arm, legacy arms 1, state `inactive`, no cue. Restore the spy in a `finally`. | red: no cue |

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

**Totals:** 23 new cases (28 runs), 22 red on the base (all but P7). Two cases amended: B3 red, C22 green. On the candidate `4b80a2043`, C6, C7, P10, P11, P12 and P13 are red (9 runs). On the candidate `98c0a48f9`, P16 is red (1 run).

**Red on the candidate `4b80a2043`, which is M5's red-first:**

| Case | Why |
|---|---|
| C6 | `live()` reads true after the failure |
| C7 | the retap taps: arms reach 3 |
| P10 (both runs) | the press returns on a live handle, so legacy arms stay 1 |
| P11 (both runs) | the scoped capture stays armed |
| P12 | `stopSpeaking` stays at 1 |
| P13 (both runs) | the first press clears the cue |

Every other case is green there: C5 because the candidate calls `onCapture`, and P14, P15 and P16 because every run of the candidate's arm effect clears the cue.

**Red on the candidate `98c0a48f9`, which is M8's red-first:**

| Case | Why |
|---|---|
| P16 | agent B's view shows agent A's cue: B's arm is queued, so no run for B clears it |

Every other case is green there.

## 5. Enumeration (for the reviewer)

- **Tests that reach the stop path:** `rg -c "'start'"` over the ProfileChatTab, AgentProfilePanel and voiceE2E test files gives `bf300:4, audioControl:3, bf764:1, bf767:1, bf918:7`.
  - `bf764` and `bf767` have no mic click (rg `Voice input|mic-indicator|fireEvent\.click`: 0).
  - `audioControl` clicks once (`:725`), in press-to-talk with no speech playing.
  - `git grep -n -E "stopSpeaking\b" <rev> -- 'ui/src/**/ProfileChatTab*.test.tsx' 'ui/src/**/AgentProfilePanel*.test.tsx' 'ui/src/**/voiceE2E*.test.tsx'` prints, at the S3 head, `audioControl:1068` (a `?raw` scanner regex), `bf1088:37` (`stopSpeaking: vi.fn()` in a voice mock that no case reads) and `bf918:270` (it calls the real voice module's `stopSpeaking()`); B3 and File 2 are the cases that read it from a voice mock, and both list it.
- **Real-controller tests that press the mic:** run `git grep -l --all-match -E -e "ProfileChatTab" -e "Voice input|mic-indicator" -e "fireEvent\.click|userEvent\.click|\.click\(\)" <rev> -- 'ui/src/**/*.test.tsx'`; the files of its output that do not `vi.mock` `conversationController` (`git grep -l -E "vi\.mock\([^)]*conversationController" <rev> -- <the files>`) are, at the S3 head, `AgentProfilePanel.avatarPlacement` (it finds the mic and clicks other buttons), `ProfileChatTabVoice` (no conversation mode) and `bf918` (C22 clicks after the agent switch, where the open mic is live and nothing is playing: item 4, nothing happens); File 2 joins them. The Build notes print both lists at the S3 head and at the built tree.
- **Mocked controllers:** they ignore `onCapture`, and no test drives `'inactive'` on a mocked arm (rg `onStateChange` in `*.test.tsx`: only `bf290:6,163,173`, all asserting that it is present).
- **`?raw` scanners:**
  - `voicewave:21,22,49,53,57,61,73` still match; the dependency regex allows appended entries.
  - `audioControl:1067-1068`: the new `stopSpeaking` call (E5) is more than 500 characters after `toggleOutputAudio` (`:1127`, `:3041`).
  - `voice.balancedEnd:393-401` still match.
  - The `threadTranscript`, `a2ui`, `ad1062` and `ad1075` scanners pin none of the changed lines (rg for the touched identifiers: 0).
- **Status-region counts:** the `bf1022` and `bf1029` counts are scoped to the mic corner or to a name. The cue is unnamed and sits above the attachment chips.
- **`endPressCapture` in the arm effect:** see section 15's Absence row: no test that mocks the controller presses the mic in conversation mode.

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
| S3 | chat | `                if (openMic !== null && ((openMic.live() && !afterStop) \|\| openMic.restart())) return;` | (empty) | P1 |
| S4 | chat | S3's `old` | `                if (openMic !== null && openMic.live()) return;` | P5 |
| S5 | chat | `    pressWaitRef.current?.(); // BF-1025 S2a: a press waiting for speech to end starts nothing` | (empty) | P8 |
| S6 | chat | `      timer = setTimeout(press, 0); // in its own task, after the event that ended the speech` | (empty) | P3 |
| S7 | chat | `      ttsActiveRef.current = false; // BF-1025 S2a: nothing plays now, so BF-300's gate opens, also where no 'end' came` | (empty) | P4 |
| S8 | chat | `    endGroupSpeech(activeThreadId);` | (empty) | P9 |
| S9 | chat | `          if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the call's open mic was released` | `          if (state === 'inactive') setOpenMicReleased(true);` | P7[call] |
| S10 | chat | `        if (state === 'inactive' && !ending) setOpenMicReleased(true); // BF-1025 S2a: the chat's open mic was released` | `        if (state === 'inactive') setOpenMicReleased(true);` | P7[ordinary chat] |
| S11 | chat | `                if (openMicReleased) {` | `                if (false) {` | P6[call] |
| S12 | chat | `ttsKey, callPlaysElsewhere, threadId, speechOwner, openMicEpoch, endPressCapture]);` | `ttsKey, callPlaysElsewhere, threadId, speechOwner, endPressCapture]);` | P6[call] |
| S13 | chat | `      {openMicReleased && (` | `      {false && (` | P6[call] |
| S14 | chat | `          if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the call's open mic listens again` | (empty) | P6[call] |
| S15 | chat | `        if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the chat's open mic listens again` | (empty) | P6[ordinary chat] |
| S16 | chat | `        queueMicrotask(() => { if (pressWaitRef.current === cancel) stopSpeaking(); });` | (empty) | P12 |
| S17 | chat | S3's `old` | `                if (openMic !== null && openMic.live() && (!afterStop \|\| openMic.restart())) return;` | P10[ordinary chat] |
| S18 | chat | `      endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (call)` | (empty) | P11[call] |
| S19 | chat | `    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (chat)` | (empty) | P11[ordinary chat] |
| S20 | chat | S18's `old` | `      endPressCapture(); setOpenMicReleased(false);` | P13[call] |
| S21 | chat | S19's `old` | `    endPressCapture(); setOpenMicReleased(false);` | P13[ordinary chat] |
| S22 | chat | `      setOpenMicReleased(false); // BF-1025 S2a: no open mic in press-to-talk, so no cue (section 2)` | (empty) | P14 |
| S23 | chat | `        setOpenMicReleased(false); // BF-1025 S2a: no open mic with call audio off, so no cue (section 2)` | (empty) | P15 |
| S24 | chat | `    setOpenMicReleased(false); // BF-1025 S2a: the cue belongs to the agent whose open mic was released (section 2)` | (empty) | P16 |
| K1 | ctl | `      live: () => _owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost,` | `      live: () => _whisperUnsubArmed !== null && !_sttCaptureLost,` | C3 |
| K2 | ctl | K1's `old` | `      live: () => _owns(owner) && !_sttCaptureLost,` | C4 |
| K3 | ctl | `  disarmWhisperStt();` | (empty) | C2 |
| K4 | ctl | `  if (!_owns(owner) \|\| _whisperUnsubArmed === null) return false;` | (empty) | C3 |
| K5 | ctl | `    opts.onCapture?.({` | `    void ({` | C1 |
| K6 | ctl | K1's `old` | `      live: () => _owns(owner) && _whisperUnsubArmed !== null,` | C6 |
| K7 | ctl | `    _sttStatusUnsub?.(); // BF-1025 S2a: no retap after a failed restart` | (empty) | C7 |

- `ctl` = `ui/src/audio/conversationController.ts`; `chat` = `ui/src/components/profile/ProfileChatTab.tsx`.
- The `\|` in S1, S3 and K4 is a table escape: the file holds a plain `||`.
- Totals: 31 rows (24 chat, 7 ctl). Each new `old` appears once in the amended files, by construction: the `(call)` and `(chat)` suffixes, the different indents and the distinct comments keep them apart.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`)

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `conversationController.ts`, File 1 | First File 1 on the base controller: C1 to C4 red (no handle), C5 green. Then CC-E0 to CC-E4; `npx tsc -b`; `npx vitest run src/audio/__tests__` | each case's red or green; the sha256 of the base and tree controller |
| M2 | `ProfileChatTab.tsx`, Files 2 to 4 | First, on M1's tree: P1 to P6, P8 and P9 red for their §4 reasons, P7 green, B3 red, C22 green. A P2 green on the base is reported, not a stop; P1 green is a hard stop. Then E1 to E10; `npx tsc -b`; `npx vitest run src/components/profile/__tests__ src/audio/__tests__ src/__tests__/ProfileChatTab`; then the whole UI suite `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M3 | none | §6 | the campaign of record |
| M4 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | §11; `gen_ad_ledger.py --check` | the tracking |
| M5 | `conversationController.ts`, `ProfileChatTab.tsx`, Files 1 and 2 | First, on a scratch export of `4b80a2043` with the amended Files 1 and 2 copied in: exactly the cases of section 4's candidate list red, for its reasons. Any other result is a hard stop. Then the amended blocks; `npx tsc -b`; `npx vitest run src/audio/__tests__ src/components/profile/__tests__ src/__tests__/ProfileChatTab` (guarded, one worker, in a window with no gate running) | each case's red or green on the candidate; the sha256 of both production files |
| M6 | none | section 6 in full on M5's tree; both production files change, so every row runs. It replaces the campaign on `4c04e63c5`. | the campaign of record |
| M7 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | section 11 | the tracking |
| M8 | `ProfileChatTab.tsx`, File 2 | First, on a scratch export of `98c0a48f9` with the amended File 2 copied in: P16 red for its section 4 reason and every other case green. Any other result is a hard stop. Then E4a; `npx tsc -b`; `npx vitest run src/audio/__tests__ src/components/profile/__tests__ src/__tests__/ProfileChatTab` (guarded, one worker, in a window with no gate running) | each case's red or green on the candidate; the sha256 of `ProfileChatTab.tsx` |
| M9 | none | section 6 rows S1 to S24 on M8's tree (the view file changed). K1 to K7 carry over from M6 when `conversationController.ts` and File 1 hash as M6 recorded; otherwise every row runs. It replaces M6's campaign for the chat rows. | the campaign of record |
| M10 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | section 11 | the tracking |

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
- A thread switch of one agent: the cue follows §2, as for any other run for the same agent.

## 9. Follow-ups and inheritance

- **S2b** inherits §2: an automatic barge-in in a call can call the same `stopSpeechThenPress` path, or the controller can use `OpenMicCapture.restart` itself.
- **Considered, deferred:**
  - A stop between two sentences of a group call's crew reply leaves `speakingAgentId`, and so the call's echo gate, set until the batch's own timeout (BF-918's R32). Sentence pipelining is off by default (`experience.py:1134`).
  - On loudspeakers, a Captain utterance that starts within the hangover of an echo the mic picked up is dropped rather than sent. The tap is still mid-utterance, so the new capture never opens it.
  - Naming dropped held speech in the cue (BF-1088 §10 item 5).
  - Showing the live open mic on the mic button.
  - `IntentSurface.tsx:305` shares the legacy capture: a restart cancels its pending job, as the controller's teardown already does today.
  - The main chat's wake-word capture (`IntentSurface.tsx:303-319`) shares the legacy capture. Turning it off cancels the open mic's capture with no status change, so `live()` reads true while nothing listens, until a press after a stop, a re-arm or the release. Telling it needs `transformersStt.ts` (out of scope); recorded on #2034.
  - Speech that starts after the continuation has pressed is not stopped; BF-300 gates only a capture's start, as before.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1025 slice 2a (#1959), UI only. A mic press while speech plays stops it (and a group call's reply batch) and listens once it has ended: once an `'end'` comes after the press, in a new task, or 500 ms after the press. Speech that starts during the wait is stopped too. Arming the open mic ends a press capture. After a speech-worker failure the handle reads not live and a press restarts it. The cue stays until an open mic listens, the view arms none or the view switches to another agent. In conversation mode a press never opens a second capture: after a stop it restarts the open mic's capture (`OpenMicCapture.restart`); after the controller released the open mic it re-arms it, and the cue `Open mic off. Press the mic to turn it back on.` shows the release. Contract: `prompts/bf-1025-s2a-press-stops-speech.md`, section 2.
>
> **Verify these properties:**
> 1. No utterance reaches two captures in conversation mode, including a press capture that is listening when the open mic arms (P1, P2, P11).
> 2. No capture starts while speech plays, including speech that starts during the wait; the continuation's timing statement matches E5 (P3, P4, P12).
> 3. A second press, an agent or thread switch, and an unmount cancel a waiting press (`cancelCapture`).
> 4. The restart drops pending jobs and keeps the arm's subscriptions and held text (C2; `transformersStt.ts:326-329`). After a worker failure, `live()` is false and the press's restart is the explicit arm, with no second tap (C6, P10). A failed restart leaves the arm without a capture or a status watch (C4, C7).
> 5. The cue shows only when the controller ended an arm this view did not end (P6, P7). It stays through a re-arm for the same agent that does not reach listening (P13), and goes when an arm listens, a run arms nothing or the view switches to another agent (P6, P14, P15, P16).
> 6. The `endGroupSpeech` refactor leaves the epoch effect's behaviour unchanged.
> 7. The press made through `micButtonRef.current.click()` always runs from a timer task, never inside a click, and does nothing when the button is gone.
>
> **Consumers.** Both arms of `ProfileChatTab`; the 1:1 and group send paths; the controller test files; the `ProfileChatTab` test files that mock the controller (`git grep -l -E "vi\.mock\([^)]*conversationController" <rev> -- 'ui/src/**/ProfileChatTab*.test.tsx'`; the option is ignored); `bf918` (real controller and voice); `IntentSurface`'s shared legacy capture; the controller's status watch (`_wireSubscriptionsAndListen`, `_onSttStatus`, `_retapAfterFailure`, the teardown's `_sttStatusUnsub`); the `ProfileChatTab` test files that mock the controller, as consumers of the arm effect.
>
> **Live probes.** None.

## 11. Tracking (M4, in this order)

**Verify-first:**
- Note the entry at the top of `PROGRESS.md` and the first `### ` heading under `## Era V` in `DECISIONS.md` on the build day (S3's, if merged).
- `grep -c -F "### BF-1025 slice 2a -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with the campaign of record and any departures, plus a `### Round-1 repair` part: M5's red-first and M6's campaign; the earlier campaign is kept, marked superseded. Also a `### Round-2 repair` part: M8's red-first and M9's campaign (the chat rows of M6's campaign are kept, marked superseded).
2. **`PROGRESS.md`:** a new top entry, dated with the host's local date: `**BF-1025 slice 2a (<date>), #1959 -- a mic press while the agent speaks stops her and listens; in conversation mode one capture, and a released open mic says so.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests: "§4's counts; the mutation campaign of record";
   - What the Captain sees (§12, steps 2 to 6);
   - Slices 2b and 2c remain;
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1025 slice 2a -- a mic press while speech plays stops it and listens once it has ended; in conversation mode the open mic is the only capture (<date>, #1959)
   - **The rule.** A press while this view's agent or a call's crew member is speaking stops all speech, and a group call's reply batch, and starts listening once a speech end comes after the press, or 500 ms after it when none comes; speech that starts during that wait is stopped too, so no capture starts while speech plays (BF-300's echo rule, kept). In conversation mode the open mic is the only capture: a press never opens a second one, and arming the open mic ends a press capture that is still listening. After a stop a press drops what the open mic heard and listens afresh; after a speech-model failure cancelled the open mic's capture a press restarts it, which is the explicit retry of the model; after the controller released the open mic a press arms it again. "Open mic off. Press the mic to turn it back on." shows the release and stays until an open mic listens, the view arms none or the view switches to another agent. An utterance after an interrupt goes at once.
   - **Why.** The Captain could not interrupt (BF-300 ignored the press), barge-in never attaches in a call, and a press in conversation mode opened a second capture, so one utterance was sent twice.
   - **Not covered.** Automatic barge-in in calls and its calibration (slice 2b); configuration and server logging (slice 2c); a press-to-talk press while a reply is pending still leaves its text unsent in the composer; a stop between two sentences of a group call's crew reply keeps the call's echo gate closed until that reply's timeout; the main chat's wake-word capture shares the open mic's, and turning wake-word mode off cancels it with no status change, so the open mic reads live while nothing listens until a press after a stop or a re-arm.
   - **Rejected.** A press that pre-empts the open mic through the mic arbiter (the open mic would stay off after one press); re-arming the controller at every interrupt (drops held speech); headset detection (stopping before listening needs none); ending a press capture only from the mic-mode menu (an arm for any other reason would open the open mic beside it).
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

**Commit messages** end their prose with `Refs #1959`, before the standard trailers (`Co-authored-by`), which stay last.

**Pre-push scan:** BF-1088 §13's `grep` over the commits, the title and the body prints nothing.

**The live check (the Captain's actions):**
1. Rebuild `ui/dist`.
2. In a 1:1 call with Ezri, in conversation mode, on headphones: while she speaks, press the mic. Her speech stops at once. Say something: it appears once in the thread, and she answers it.
3. The same on loudspeakers: the message holds none of her words.
4. In press-to-talk mode, press while she speaks: she stops, the mic shows listening, and one message is sent.
5. In conversation mode, press while she is silent: nothing visible happens, and the next thing he says is sent once.
6. Stay silent past the release time (default 30 s after her reply): `Open mic off. Press the mic to turn it back on.` appears. Press: the line goes, and the next utterance is sent.
7. In press-to-talk mode, press the mic (it listens), then pick Conversation before speaking: the mic stops listening; say something: it appears once.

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
7. The released cue firing for an arm the view has ended (`ending`): P7, where a pre-emption's `'inactive'` reaches the old arm a microtask late, after the view ended it and the press-to-talk run cleared the cue.
8. A worker failure left the open mic reading live (C6, P10).
9. A failed restart, then slice 3's retap tapping beside a press capture (C7).
10. A press capture listening when the open mic arms (P11).
11. Speech that starts during the wait (P12).
12. A re-arm queued behind a press-to-talk lease (P13).
13. The cue carried to another agent: the production mounts keep this view's state across an agent change, and a queued first arm tells the view nothing (P16).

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

### Re-verified for the round-1 repair (2026-12-18, candidate `4b80a2043`)
- conversationController.ts: :162-163 `_sttStatusUnsub`, `_sttCaptureLost`; :327-334 onCapture/live; :338-350 stale grant released; :369-383 queued branch, no notify; :392 arm, :395 status watch; :423-434 `_onSttStatus`; :436-444 `_retapAfterFailure`; :448-460 `_restartCapture`; :800-804 teardown.
- transformersStt.ts: :542-555 `_startInit` (:553 loading); :558-568 `_createSession` (:559 factory first, :566 resolving); :702-715 `_failWorker` (:704, :708, :711-712); :841-874 arm (:844 existing, :860 session, :862 subscribePcm, :866-869 catch); :892-897 terminate; :245, :956 its production callers.
- transformersSttStatus.ts:78-87 (no notify on an equal status; listeners caught). voiceActivity.ts:866-874. voice.ts:98-108 (synchronous dispatch), :1012-1019 and :1208 (a 'start' fires from a DOM event).
- ProfileChatTab.tsx: :437, :510; :547-561; :711-756 BF-300; :1685-1717; :2353-2377; :2378-2421; :3200-3219; :3565-3605 menu items. speechRecognitionArbiter.ts:83, :107, :164-185. AgentProfilePanel.tsx:875. IntentSurface.tsx:303-319. voicewave test :21, :45, :72-74 (still match).

| Claim | Run | Found | Holds |
|---|---|---|---|
| No test that mocks the controller presses the mic in conversation mode | Grep `hxi_chat_mic_mode_[^']*', 'conversation'\|mic-mode-conversation\|setItem\([^)]*'conversation'\)` over `ui/src/**/*.test.tsx` (9 files), intersected with D1's list | audioControl (its one press, :725, is press-to-talk), bf918 (real controller), conversationWiring (its presses, :156-188, are in tests that set no mode), bf290 (its presses, :100-157, precede its conversation tests, :164-222), File 2 | yes |
| `terminateTransformersStt` runs only at page unload or test reset | Grep `terminateTransformersStt` in `ui/src` excluding tests | transformersStt.ts:245, :880 (doc), :892 (def), :956 (beforeunload) | yes |
| A throw out of `armTransformersStt` precedes any status write | Read transformersStt.ts:542-568, :841-874; voiceActivity.ts:866-874; transformersSttStatus.ts:78-87 | after a status write only `subscribePcm` (Set.add) and `_buildTapHandler` (object literal) run; `postMessage` is caught | yes |

### Re-verified for the round-2 repair (2026-12-18, candidate `98c0a48f9`)
- ProfileChatTab.tsx: :540 the cue; :563-567 `cancelCapture` on `[agentId, activeThreadId]`; :581-595 voice health on `[agentId]`; :694-699 the hydration effect; :2361-2365 the arm effect reads `loadMicMode(agentId)`; :2369, :2380, :2387 runs that arm nothing; :2427-2428, :2624-2625 the arms' cue lines; :2628 `AD-760: mic mode ${mode} armed for agent`; :2640 dependencies; :3230-3238 the press's branches.
- conversationController.ts: :330-337 `onCapture` before `acquire`; :338 `acquire`; :342-352 stale grant released; :372-386 queued branch, no notify; :454 `_restartCapture` refuses a handle the arm does not own. speechRecognitionArbiter.ts:83-103 (queued returns null), :142-154 `_grantSync`.

| Claim | Run | Found | Holds |
|---|---|---|---|
| No production mount keys ProfileChatTab or its panel by agent | Grep `<ProfileChatTab` and `<AgentProfilePanel` in `ui/src` excluding tests | MobileShell.tsx:261, CompactApp.tsx:253, AgentProfilePanel.tsx:875, App.tsx:135; none has `key` | yes |
| The cue's setters | Grep `setOpenMicReleased` in `ProfileChatTab.tsx` at `98c0a48f9` | :540 (declaration), :2369, :2380, :2387, :2427, :2428, :2624, :2625; after E4a also the hydration effect's line, and the later lines move down by 1 | yes |
| Only File 2 reads the cue | Grep `bf1025-open-mic-released\|Open mic off` in `ui/src` | ProfileChatTab.tsx, File 2 | yes |
| No test pins the hydration effect's body | Grep `setMicMode\|loadMicMode\|emptyTranscriptCount\|setMicMenuOpen\|\[agentId\]` in `ui/src/**/*.test.tsx` | bf290:118 (a comment) and two `[agentId]` array literals that are not the effect (`MobileShell.conversation.ad1308s3b.test.tsx:98`, `ProfileChatTab.personality.test.tsx:36`); none of the seven tests that import `ProfileChatTab.tsx?raw` has a match, and none of them scans the hydration effect or the cue | yes |

## Build notes

Written at M4 on 2026-12-18 from the tree at `4c04e63c5` (M2c's commit, branch `fix/bf-1025-s2a-press-stops-speech-20261218`, stacked on BF-1029 slice 3's head `6b532a643`), the Builders' commit bodies and the orchestrator's own runs. Counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree. Updated at M7 on 2026-12-19 for the round-1 repair: see `### Round-1 repair`. Updated at M10 on 2026-12-19 for the round-2 repair: see the last part, `### Round-2 repair`.

### What was built

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `46c88327b906ae10bd3a0bfc5496e8071ac651c0` | this prompt: the Architect's 2026-12-18 draft (`Drafted by: claude-architect`), written against `e0e7ddf81`; its 17 SEARCH blocks were re-verified on the S3 head | `3aa386377d9b9ebcc52abf0b3456715f484babc9` | `122736a0ac9ee6bebfa3653295cec1c64cb58c0c` (the S3 head's) |
| `cbd5b63178f7a93bd9f7c9a04c09ad9dae5c2a12` | M1 (Builder `bf1025s2a-m1`): `conversationController.ts` (CC-E0 to CC-E4: `OpenMicCapture`, `ArmOptions.onCapture`) and File 1 | `6ed823631610eb7c18fd912bb3a9d3f579a9661c` | `7507bb9a0d4d0f5abece8253b90bf400048ef246` |
| `3a879ea5a1cb016d12e3b9022d27ece1fe778501` | M2 (Builders `bf1025s2a-m2a` for the tests and `-m2b` for the blocks): `ProfileChatTab.tsx` (E1 to E10), File 2, File 3 (`ProfileChatTab.bf300.test.tsx`) and File 4 (`ProfileChatTab.bf918.test.tsx`) | `ead9bcd81c06e558d1c4b8ceae8eed33417a47cb` | `8d5b4a57a2ebe48184bd5cf5e8ee897ed9f97053` |
| `4c04e63c59c92316c1c4bc5f6300dcd2daabc2aa` | M2c (Builder `bf1025s2a-m2c`): case P7 of File 2 amended (the Architect's ruling on the two surviving mutation rows, Campaign of record), and this prompt's section 4 P7 row and section 14 item 7 with it | `bd6a0316a09774b27fe4deda5156b1423572f232` | `73acda0f91e8d5e3faac6bb62222880496257fab` |

This change is stacked on BF-1029 slice 3's head, which has not merged: `6b532a643a0b22f1e78f2a4f35bcb614fb6f286f` ("the S3 head" below). `origin/main` is `1aee7b8ee3046ecb25cf61c5d86b42aa46cca82d`. At `4c04e63c5`, `git log --oneline 6b532a643..HEAD` prints the commits of the table, newest first:

```
4c04e63c5 BF-1025 slice 2a, M2c: P7 reaches the pre-emption's late 'inactive' (the Architect's ruling on the survivors S9 and S10), File 2 only
3a879ea5a BF-1025 slice 2a, M2: a press while speech plays stops it and listens after its end; in conversation mode the open mic is the only capture; a released open mic shows a cue (E1 to E10), with Files 2 to 4
cbd5b6317 BF-1025 slice 2a, M1: the open mic hands each arm an OpenMicCapture (CC-E0 to CC-E4), with File 1
46c88327b BF-1025 slice 2a: the build prompt (drafted 2026-12-18 against e0e7ddf81; its 17 SEARCH blocks re-verified on the slice 3 head 6b532a643)
```

M3 is the orchestrator's mutation campaign and changes no file (section 7); its record is below. M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. `docs/development/roadmap.md` gets no row (section 11 item 4). The red-first replay, the whole-suite run, the campaigns and the apply check are the orchestrator's, run after the code was frozen and before these documents (Readings).

`git diff --name-status 6b532a643 HEAD -- ui`, at `4c04e63c5`, against the S3 head:

```
M	ui/src/__tests__/ProfileChatTab.bf300.test.tsx
A	ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts
M	ui/src/audio/conversationController.ts
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx
A	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

`git diff --numstat 6b532a643 HEAD -- ui`, at `4c04e63c5`, against the S3 head:

```
10	4	ui/src/__tests__/ProfileChatTab.bf300.test.tsx
266	0	ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts
41	2	ui/src/audio/conversationController.ts
93	25	ui/src/components/profile/ProfileChatTab.tsx
2	1	ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx
659	0	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

M2c changed no production file: `git diff --stat 3a879ea5a 4c04e63c5`, at `4c04e63c5`, lists File 2 under `ui/` and this prompt (Departures, item 3):

```
 prompts/bf-1025-s2a-press-stops-speech.md                           | 4 ++--
 .../profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx   | 6 ++++--
 2 files changed, 6 insertions(+), 4 deletions(-)
```

The production code is the blocks of section 3 byte for byte: the orchestrator's script `s2a_apply_check.py` (not in the repository), run on 2026-12-19 against this work tree at `4c04e63c5` with `--no-s3 --compare`, printed `ok ... applies once` for all 17 blocks (CC-E0 to CC-E4 and E1 to E10, E7 and E8 each in two parts) on the blobs of `46c88327b`, `ok compare` for both production files, and `RESULT: ALL BLOCKS APPLY ON BOTH TREES`. The test files are the Builders' work from section 4's tables (File 3's B3 and File 4's C22 lines are section 4's code). Git blobs, first 12 hex digits (`git rev-parse 4c04e63c5:<path>` and `git rev-parse 6b532a643:<path>`):

| Path (under `ui/`) | at `4c04e63c5` | at the S3 head |
|---|---|---|
| `src/audio/conversationController.ts` | `36363c281da1` | `76b6d5a92b79` |
| `src/components/profile/ProfileChatTab.tsx` | `c93f4a7c722c` | `a0502ea52cf9` |
| `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts` (File 1) | `33ab3ff800a8` | (new) |
| `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` (File 2) | `0c2ca697fa46` | (new) |
| `src/__tests__/ProfileChatTab.bf300.test.tsx` (File 3) | `5c1bb96f6c7a` | `b4e93a5102b4` |
| `src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx` (File 4) | `d82fd94adf85` | `581bfb74d14e` |

### Red first

Each file was run before the production change of its milestone, on the tree named: the Builders' runs (their commit bodies: `git show -s cbd5b6317 3a879ea5a 4c04e63c5`) and the orchestrator's replay of File 2 as it is now on M1's tree (2026-12-19 01:57Z; its log is not in the repository).

| File | Tree it ran on | Red, and why | Green there |
|---|---|---|---|
| File 1 (section 4) | the S3 head's controller (M1, before CC-E0 to CC-E4) | C1 to C4, for one reason: `onCapture` is never called (expected 1 call, got 0) after each case's premises held | C5 |
| File 2 as M2a wrote it | M1's tree `cbd5b6317` (M2a, before E1 to E10) | P1 (two chat POSTs and a scoped arm), P2 (two POSTs), P3 (`stopSpeaking` never called, no stop), P4, P5 and P8 (`stopSpeaking` never called), P6 in both runs (no cue), P9 (`stopSpeaking` never called, `shouldContinue` true, the peer's speaking beat stays) | P7 in both runs |
| File 3 | the same | B3 (`stopSpeaking` never called) | its other four cases |
| File 4 | the same | none | C22 in both runs |
| File 2 as it is now (P7 amended in M2c) | M1's tree `cbd5b6317` (the orchestrator's replay, 2026-12-19 01:57Z) | `Tests  9 failed \| 2 passed (11)`: P1 to P6 (P6 twice), P8 and P9 | P7 in both runs |

After the blocks Files 2 to 4 pass whole (44 tests: the M2 commit body) at `3a879ea5a`, and File 2 passes whole (11 runs) at `4c04e63c5` (the M2c run). Section 4's Totals line holds against this table: the new cases are C1 to C5 and P1 to P9 (P6 and P7 twice); the ones red on the base are C1 to C4 and P1 to P6, P8 and P9, section 4's 12; B3 is red and C22 green.

### Counts on the built tree

Each is a Builder's or the orchestrator's guarded run (`--maxWorkers=1`), from the commit bodies and the logs; the start charge is the host's commit charge when the run began, and `peakTreeMB` is the runner's peak reading of the run's process tree.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `cbd5b6317` (M1), at `3a879ea5a` (M2) and at `4c04e63c5` (M2c) | exit 0 each time (M1: start charge 85.2%, peakTreeMB 1,401, 21.8 s, before a last edit of File 1 of two constants and a comment; M2: 86.0%, 1,369, 19.9 s; M2c: 87.8%, 1,371, 22.1 s). M2's and M2c's runs cover File 1 as it is now |
| File 1 | File 1 alone at `cbd5b6317` | 5 passed |
| M1, audio folder | `src/audio/__tests__` at `cbd5b6317`, in 5 chunks | 58 files and 794 tests passed |
| M1, consumers | the two real-controller consumer files at `cbd5b6317` | 2 files and 5 tests passed |
| M2, the three files | Files 2 to 4 at `3a879ea5a` | 44 tests passed |
| M2, profile folder | `src/components/profile/__tests__` at `3a879ea5a`, in chunks | 75 of its 76 files and 944 tests passed; `ConsultedEvidence.test.tsx` (it starts a Python fixture) is the 76th: it was killed by the 1,024 MB cap on its own (1,348 MB) five times between 00:49 and 00:55Z on 2026-12-19, and runs once in the next window with no gate running and in the PR's CI |
| M2, audio folder | `src/audio/__tests__` at `3a879ea5a`, in chunks | 58 files and 794 tests passed |
| M2, `src/__tests__` | the 16 `ProfileChatTab*` test files of `src/__tests__` at `3a879ea5a`; and `voiceE2E.smoke` | 112 tests passed; 14 passed |
| M2c | File 2 alone at `4c04e63c5` | 11 passed (start charge 87.8%, peakTreeMB 385) |
| the `?raw` scanners | `voicewave`, `audioControl`, `ad1062`, `ad1075`, `a2ui`, `threadTranscript` (all `src/components/profile/__tests__/ProfileChatTab.<name>.test.tsx`) and `voice.balancedEnd` (`src/audio/__tests__`) | inside the profile and audio folder runs above, at `3a879ea5a`; `ProfileChatTab.tsx` and those files are unchanged between `3a879ea5a` and `4c04e63c5` (the `git diff --stat 3a879ea5a 4c04e63c5` block under "What was built" lists File 2 alone under `ui/`) |

### The whole UI suite

**Only part of it has run.** The orchestrator's chunked run in this work tree on `4c04e63c5`, 2026-12-19 01:58Z to 02:06Z, through its script (not in the repository): guarded runs of at most 12 files, one worker and a 1,024 MB cap, under the Architect's rulings of 2026-12-18 ~23:35Z and ~23:50Z and 2026-12-19 ~01:10Z on #2173. The command was `pwsh -NoProfile -File files\tools\vitest_chunks.ps1 -Dir D:\ProbOS-worktrees\speech-hxi-s2a\ui -Label s2a-whole -Paths src -VerifyDiscovery`; it printed:

```
DISCOVERY: enumerated 558 file(s), discovered 558, duplicates 0, missing from the enumeration 0, not discovered 0
EXCLUDED (a known cap culprit, not run during a gate): src/components/profile/__tests__/ConsultedEvidence.test.tsx
chunk list 557 + excluded 1 = 558 file(s)
557 test file(s) in 47 chunk(s) of at most 12
chunk 1/47: 12 file(s), exit 0, files passed 12 failed 0, tests passed 111 failed 0, 29.3 s, peakTreeMB 412
chunk 2/47: 12 file(s), exit 0, files passed 12 failed 0, tests passed 179 failed 0, 47.0 s, peakTreeMB 582
chunk 3/47: 12 file(s), exit 0, files passed 12 failed 0, tests passed 64 failed 0, 25.7 s, peakTreeMB 430
chunk 4/47: 12 file(s), exit 1, files passed 0 failed 0, tests passed 0 failed 0, ? s, peakTreeMB ?
chunk 5/47: 12 file(s), exit 0, files passed 12 failed 0, tests passed 73 failed 0, 20.4 s, peakTreeMB 429
chunk 6/47: 12 file(s), exit 0, files passed 12 failed 0, tests passed 122 failed 0, 21.6 s, peakTreeMB 427
chunk 7/47: 12 file(s), exit 124, files passed 0 failed 0, tests passed 0 failed 0, 8.2 s, peakTreeMB 1,335 KILLED (tree private memory 1,335 MB over the 1024 MB limit)
chunk 8 not run: the arrangement has ended (exit 10): REFUSED (10) at 02:06:49Z: the arrangement ended (02:06:48Z s2a-whole-c7: a cap kill of a run that holds no known culprit (a second cap kill caused by a different file)); runs during gates wait for a window with no gate running
CHUNKED: stopped before chunk 8 of 47; files passed 60, tests passed 549, failed tests 0
```

Chunks 1, 2, 3, 5 and 6 passed. Chunk 4 has no result: the wrapper exited 1 and left no result line, no log and no CSV row, and the cause is unknown (its files are `src/__tests__/BrowserStreamPanel.test.tsx` to `src/__tests__/CompactApp.sidebar-integration.test.tsx`). Chunk 7 was killed by the cap at 1,335 MB after 8.2 s (its files are `src/__tests__/IntentSurface.audioRender.test.tsx` to `src/__tests__/KnowledgeBrowserPanel.lifecycle.ad1308s3a.test.tsx`; the runner counted the same 8 processes with the repaired and with the old process walk, so the peak is real, and the file or files that cause it are not yet identified). Chunk 8 was not run: the wrapper refused it because the arrangement had ended (the Architect's 2026-12-19 01:10Z ruling: a second cap kill by a different file), and the chunks after it have not run.

The rest runs once, on the final candidate, in a window with no gate running, before the push (the whole UI suite is run once per frozen candidate); **its result goes in the PR body, not in these notes.** The previous change's whole-suite result is for the `ui` tree of the S3 head (`122736a0ac9ee6bebfa3653295cec1c64cb58c0c`): it is in that change's Build notes ("The whole UI suite") and is not this change's.

### Campaign of record

**Superseded by the campaign of the round-1 repair (`### Round-1 repair`, below).** The repair changed both production files, so section 6's 30 rows were run again on the repaired tree. This part is kept as the record of the candidate `4c04e63c5`.

The orchestrator's campaign of record (section 6's rules), run in full on the built tree: **19 of 19 rows killed by the case each row names; 0 restore failures; baseline: `press` 16 passed.**

- **Candidate.** `4c04e63c59c92316c1c4bc5f6300dcd2daabc2aa` (tree `bd6a0316a09774b27fe4deda5156b1423572f232`; `ui` tree `73acda0f91e8d5e3faac6bb62222880496257fab`), M2c's commit, exported by `git archive` of `ui/` to a scratch directory (`node_modules` a junction into the build work tree's install), and run through the guarded runner one row at a time. The commit that carries these notes changes no `ui` file.
- **Command.** One command for every row, `press` = File 1 and File 2 (section 6's Run line), with `--maxWorkers=1 --cache=false` and a 1,024 MB cap. The baseline passed first: `Tests  16 passed (16)`, 12.8 s.
- **Rows.** The orchestrator's spec generator (`make_mut_spec_bf1025s2a.py`, not in the repository) checked, before it wrote the spec, that each `old` occurs exactly once in its file's blob at the candidate and that each named case's title is in its test file. Each row applied its edit to the export, ran the command and restored the file (0 restore failures). Each row of the table below agrees with section 6 in row id, file and named case (checked at M4).
- **sha256 of the two mutated files in the export** (working-tree line endings; each restored after every row): `ProfileChatTab.tsx` `D3D2670345C39AC71C78A7DA23659ED9D83F9AC4940F70B3BEC70F1E7C4B7449`; `conversationController.ts` `EF3595C773601886FB812BF984BB609ACEF8921B7D43B733DAABA11FCEFB96FF`. M4 re-ran `Get-FileHash -Algorithm SHA256` on those two paths in this work tree at `4c04e63c5` and the values are equal.
- **How a row is read.** A row counts as killed only when its named case is among the failing titles of its own log; a mutant may fail more cases than its named one (the table's last column).
- **A first campaign on `3a879ea5a` (2026-12-19 01:13 to 01:18Z) killed 17 of 19 rows; S9 and S10 survived** (the `&& !ending` guard: a synchronous dispose of the arm cannot show the cue, because the next run of the arm effect starts with E6's `setOpenMicReleased(false)`, so the guard was equivalent in the old P7; section 14 item 7 states it and P7 pins it). The Architect (a read-only consult, 2026-12-19 01:23Z, option D) amended case P7 in place so that it reaches the one delivery that comes after that reset, the arbiter pre-emption's late `'inactive'`; M2c built it (`4c04e63c5`) and showed S9 red under P7[call] and S10 red under P7[ordinary chat] on the real code first (its commit body); the second campaign above, on `4c04e63c5`, is the campaign of record. The first campaign's result file is not kept in the repository.
- **Row S11's first run in the second campaign was inconclusive:** the runner killed it at a reading of 4,755 MB at its first poll, a reading the orchestrator traced (by arithmetic and a probe, not by a log: the runner did not log its root process id then) to the runner counting another lane's gate subtree under a reused process id, a defect of the orchestrator's runner since repaired and ruled on by the Architect; S11 was re-run alone under the repaired runner and was killed by P6[call] (435 MB). The table's S11 row is that re-run.

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| S1 | ProfileChatTab.tsx | P9 | 1 failed, 15 passed | 0 |
| S2 | ProfileChatTab.tsx | P3 | 5 failed, 11 passed | 4 |
| S3 | ProfileChatTab.tsx | P1 | 4 failed, 12 passed | 3 |
| S4 | ProfileChatTab.tsx | P5 | 2 failed, 14 passed | 1 |
| S5 | ProfileChatTab.tsx | P8 | 1 failed, 15 passed | 0 |
| S6 | ProfileChatTab.tsx | P3 | 3 failed, 13 passed | 2 |
| S7 | ProfileChatTab.tsx | P4 | 1 failed, 15 passed | 0 |
| S8 | ProfileChatTab.tsx | P9 | 1 failed, 15 passed | 0 |
| S9 | ProfileChatTab.tsx | P7[call] | 1 failed, 15 passed | 0 |
| S10 | ProfileChatTab.tsx | P7[ordinary chat] | 1 failed, 15 passed | 0 |
| S11 | ProfileChatTab.tsx | P6[call] | 2 failed, 14 passed | 1 |
| S12 | ProfileChatTab.tsx | P6[call] | 2 failed, 14 passed | 1 |
| S13 | ProfileChatTab.tsx | P6[call] | 2 failed, 14 passed | 1 |
| S14 | ProfileChatTab.tsx | P6[call] | 2 failed, 14 passed | 1 |
| K1 | conversationController.ts | C3 | 1 failed, 15 passed | 0 |
| K2 | conversationController.ts | C4 | 1 failed, 15 passed | 0 |
| K3 | conversationController.ts | C2 | 3 failed, 13 passed | 2 |
| K4 | conversationController.ts | C3 | 1 failed, 15 passed | 0 |
| K5 | conversationController.ts | C1 | 8 failed, 8 passed | 7 |

baselines: press: Tests  16 passed (16) (12.8 s); rows: 19; restore failures: 0
rows per mutated file: ProfileChatTab.tsx: 14; conversationController.ts: 5

### Departures

None in the production code, the blocks or the rows (Campaign of record, What was built, and the hunks below): since this prompt's own commit, `git diff -U0 46c88327b 4c04e63c5 -- prompts/bf-1025-s2a-press-stops-speech.md`, at `4c04e63c5`, prints two hunks, section 4's P7 row (line 604 of that tree) and section 14's item 7 (line 827 of that tree):

```
@@ -604 +604 @@ REPLACE
@@ -827 +827 @@ Before the merge: `scripts/nightly_status.py --check-merge`.
```

The departures are of the tests' harness, of process, and of statements of the Architect's text; each is labelled with who made it.

**1. File 2's harness (the Builders', M2a and M2b; from the M2 commit body).** File 2 uses plain `vi.useFakeTimers()` and no `waitFor`: `shouldAdvanceTime` drifts the clock by 20 ms per second, and P4's 499 and 500 ms boundary needs exact time (section 7 allows real timers or a recorded departure; this is the record). Its network has no `/profile` answer: `bf1088`'s re-arms the open mic once at mount and shifts the contract's arm counts by one.

**2. M2's runs (the Builders', M2a and M2b; from the M2 commit body).** Section 7's M2 line ends with the whole UI suite. The Architect's ruling of 2026-12-18 ~23:50Z on #2173 moved it to the frozen candidate, so M2 ran the focused folders (Counts on the built tree). `ConsultedEvidence.test.tsx` was killed by the cap on its own five times between 00:49 and 00:55Z on 2026-12-19, and 16 runs within the cap followed them: the Builder was not told of the ruling's sentence "a chunk or `tsc` peak above its cap ends runs during gates". The Architect ruled on 2026-12-19 ~01:10Z that the runs stand, and that a file killed alone is excluded from gate-time sequences.

**3. Case P7 (the Architect's, applied by the orchestrator in M2c).** The first campaign left S9 and S10 alive (Campaign of record); the Architect's ruling amended case P7 in place, and with it section 4's P7 row and section 14's item 7 (the two hunks above). No count, row, id or production line changed: the ids P7[ordinary chat] and P7[call], the counts of section 4 and every other case are as drafted (M2c's commit body).

**D1. Section 5's real-controller bullet (the orchestrator's, applied by the M4 Builder from the orchestrator's brief).** The orchestrator found the bullet's two numbers irreproducible while preparing the M4 brief; the bullet now names its commands, and the lists are the printed outputs below. Before:

```
- **Real-controller tests that click the mic:** 17 files click it. 12 of those mock the controller. Of the rest, `ProfileChatTabVoice` has no conversation mode, and `bf918` C22 clicks after the agent switch, where the open mic is live and nothing is playing (item 4: nothing happens).
```

After:

```
- **Real-controller tests that press the mic:** run `git grep -l --all-match -E -e "ProfileChatTab" -e "Voice input|mic-indicator" -e "fireEvent\.click|userEvent\.click|\.click\(\)" <rev> -- 'ui/src/**/*.test.tsx'`; the files of its output that do not `vi.mock` `conversationController` (`git grep -l -E "vi\.mock\([^)]*conversationController" <rev> -- <the files>`) are, at the S3 head, `AgentProfilePanel.avatarPlacement` (it finds the mic and clicks other buttons), `ProfileChatTabVoice` (no conversation mode) and `bf918` (C22 clicks after the agent switch, where the open mic is live and nothing is playing: item 4, nothing happens); File 2 joins them. The Build notes print both lists at the S3 head and at the built tree.
```

The first command, `git grep -l --all-match -E -e "ProfileChatTab" -e "Voice input|mic-indicator" -e "fireEvent\.click|userEvent\.click|\.click\(\)" <rev> -- 'ui/src/**/*.test.tsx'`, printed at the S3 head:

```
6b532a643:ui/src/__tests__/AgentProfilePanel.avatarPlacement.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.ad826.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf290.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf292.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf293.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf294.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf300.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf301.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.conversationWiring.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTabVoice.test.tsx
6b532a643:ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx
6b532a643:ui/src/__tests__/voiceE2E.smoke.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx
```

and at `4c04e63c5`:

```
4c04e63c5:ui/src/__tests__/AgentProfilePanel.avatarPlacement.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.ad826.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf290.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf292.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf293.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf294.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf300.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf301.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.conversationWiring.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTabVoice.test.tsx
4c04e63c5:ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx
4c04e63c5:ui/src/__tests__/voiceE2E.smoke.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

The second command, `git grep -l -E "vi\.mock\([^)]*conversationController" <rev> -- <the files>` (`<the files>` is the first command's printed list at that revision, as pathspecs), printed at the S3 head:

```
6b532a643:ui/src/__tests__/ProfileChatTab.ad826.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf290.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf292.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf293.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf294.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf300.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf301.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.conversationWiring.test.tsx
6b532a643:ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx
6b532a643:ui/src/__tests__/voiceE2E.smoke.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
```

and at `4c04e63c5`:

```
4c04e63c5:ui/src/__tests__/ProfileChatTab.ad826.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf290.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf292.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf293.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf294.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf300.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf301.test.tsx
4c04e63c5:ui/src/__tests__/ProfileChatTab.conversationWiring.test.tsx
4c04e63c5:ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx
4c04e63c5:ui/src/__tests__/voiceE2E.smoke.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
```

The files of the first list that the second does not print are, at the S3 head, `AgentProfilePanel.avatarPlacement`, `ProfileChatTabVoice` and `bf918`, and at `4c04e63c5` those and File 2 (`ProfileChatTab.pressStop.bf1025s2a`). The old text said 17 and 12; the lists above are what the commands print.

**D2. Section 5's `stopSpeaking` sub-bullet (the orchestrator's, applied by the M4 Builder from the orchestrator's brief).** The sentence named the cases that read `stopSpeaking` from a voice mock with an "only"; the sub-bullet now names its command. Before:

```
  - So only B3 and the new File 2 read `stopSpeaking` from a voice mock, and both list it.
```

After:

```
  - `git grep -n -E "stopSpeaking\b" <rev> -- 'ui/src/**/ProfileChatTab*.test.tsx' 'ui/src/**/AgentProfilePanel*.test.tsx' 'ui/src/**/voiceE2E*.test.tsx'` prints, at the S3 head, `audioControl:1068` (a `?raw` scanner regex), `bf1088:37` (`stopSpeaking: vi.fn()` in a voice mock that no case reads) and `bf918:270` (it calls the real voice module's `stopSpeaking()`); B3 and File 2 are the cases that read it from a voice mock, and both list it.
```

`git grep -n -E "stopSpeaking\b" <rev> -- 'ui/src/**/ProfileChatTab*.test.tsx' 'ui/src/**/AgentProfilePanel*.test.tsx' 'ui/src/**/voiceE2E*.test.tsx'` printed at the S3 head:

```
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:1068:    expect(profileChatSource).not.toMatch(/toggleOutputAudio[\s\S]{0,500}stopSpeaking/);
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx:37:  stopSpeaking: vi.fn(),
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx:270:    await act(async () => { voice.stopSpeaking(); await flush(); });
```

and at `4c04e63c5`:

```
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf300.test.tsx:31:  stopSpeaking: mocks.stopSpeakingMock,
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:1068:    expect(profileChatSource).not.toMatch(/toggleOutputAudio[\s\S]{0,500}stopSpeaking/);
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx:37:  stopSpeaking: vi.fn(),
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx:270:    await act(async () => { voice.stopSpeaking(); await flush(); });
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:6: *  dispatches them), speech output (a bus on which `stopSpeaking` ends what plays) and the meeting voice.
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:116:  stopSpeaking: vi.fn<() => void>(),
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:129:  stopSpeaking: mocks.stopSpeaking,
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:417:  mocks.stopSpeaking.mockImplementation(() => speech.stop());
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:467:      stops: mocks.stopSpeaking.mock.calls.length,
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:486:  // P3 (section 4): press-to-talk while the agent speaks; the stop's 'end' comes inside stopSpeaking.
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:493:    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:497:      stops: mocks.stopSpeaking.mock.calls.length,
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:520:    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:544:    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:614:    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:619:      stops: mocks.stopSpeaking.mock.calls.length,
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:651:      stops: mocks.stopSpeaking.mock.calls.length,
```

At `4c04e63c5` the command also prints the `bf300` line (File 3's voice mock, from B3's amendment) and File 2's lines.

**D3. Section 10's consumers sentence (the orchestrator's, applied by the orchestrator after the M4 Builder reported it).** The M4 Builder found that section 10's "12 mocked-controller ProfileChatTab files" does not hold; the sentence now names its command and no number. Before:

```
> **Consumers.** Both arms of `ProfileChatTab`; the 1:1 and group send paths; the controller test files; the 12 mocked-controller ProfileChatTab files (the option is ignored); `bf918` (real controller and voice); `IntentSurface`'s shared legacy capture.
```

After:

```
> **Consumers.** Both arms of `ProfileChatTab`; the 1:1 and group send paths; the controller test files; the `ProfileChatTab` test files that mock the controller (`git grep -l -E "vi\.mock\([^)]*conversationController" <rev> -- 'ui/src/**/ProfileChatTab*.test.tsx'`; the option is ignored); `bf918` (real controller and voice); `IntentSurface`'s shared legacy capture.
```

`git grep -l -E "vi\.mock\([^)]*conversationController" <rev> -- 'ui/src/**/ProfileChatTab*.test.tsx'` printed, at the S3 head:

```
6b532a643:ui/src/__tests__/ProfileChatTab.ad826.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf1022.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf1029.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf290.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf292.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf293.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf294.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf300.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.bf301.test.tsx
6b532a643:ui/src/__tests__/ProfileChatTab.conversationWiring.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.ad1291.e2e.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf764.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf767.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.groupReplyIdentity.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.groupsend.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.issue1340.groupUnmount.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx
```

At `4c04e63c5` it prints the same paths: the lines differ only in the revision prefix (compared by script with the prefix removed). The old text said 12.

### Readings where this prompt was silent

M1 (`cbd5b6317`, from its commit body):

- A retap after a restart taps nothing new (`armTransformersStt` returns the existing disarm for the legacy domain), so slice 3's capture-lost flag is left alone: section 15's "Re-verify" item 2, Findings recorded, 3.
- `npx tsc -b` ran before a last edit of File 1 (two constants and a comment); M2's and M2c's runs cover File 1 as it is now (Counts on the built tree).

M2 (`3a879ea5a`, from its commit body):

- M2a wrote Files 2 to 4 and ran them red on M1's tree; M2b applied E1 to E10 and ran them green. The harness choices and the focused-folders choice are Departures, items 1 and 2, not readings.

M2c (`4c04e63c5`, the Builder's report):

- It extended the existing single-line `speechRecognitionArbiter` import in File 2 rather than reformatting it.
- The new body of P7 is the old P7's steps plus one `acquire(...)` line, with no in-body comment.
- The two comment lines above P7 are 140 and 147 characters (the file's previous longest line was 143; `ui` has no line-length rule). "E6" in the comment is this prompt's block id.

The orchestrator:

- The Builders of M1, M2 (M2a and M2b) and M2c were each given the commands of section 7 for their milestone, ran no whole-suite chunk (the chunks under "The whole UI suite" are the orchestrator's) and wrote no document.
- The red-first replay, the whole-suite run, the campaigns and the apply check are the orchestrator's, run after the code was frozen and before these documents (section 7's M table gives the campaign to M3; slice 3 did the same).

### Findings recorded

**1. Line anchors.** Every `file:line` citation of sections 1 and 15 is a line of `e0e7ddf81`, the tree the Architect drafted against (section 1 says so). On the S3 head and on the built tree the lines have moved; the SEARCH blocks are anchored on content. `git diff --name-status e0e7ddf81 6b532a643 -- ui/src/components/profile/ProfileChatTab.tsx ui/src/audio/conversationController.ts` (the base moved by BF-1029 slices 2 and 3) prints:

```
M	ui/src/audio/conversationController.ts
M	ui/src/components/profile/ProfileChatTab.tsx
```

An example: section 15's first "Absence Verified" row cites the comment of the press handler at `:3113` of `e0e7ddf81`; census (c) below prints it at `:3125` of the S3 head.

**2. The census at the S3 head and on the built tree.** Section 5's and section 15's census commands, and (g), the census behind section 5's `?raw` scanner bullet, run as `git grep ... <rev> -- <paths>` at the S3 head (`6b532a643`) and at `4c04e63c5`; each block holds the printed output at the S3 head, then at `4c04e63c5`.

(a) `git grep -c "'start'" <rev> -- 'ui/src/**/*ProfileChatTab*.test.tsx' 'ui/src/**/*AgentProfilePanel*.test.tsx' 'ui/src/**/*voiceE2E*.test.tsx'`:

```
6b532a643:ui/src/__tests__/ProfileChatTab.bf300.test.tsx:4
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:3
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf764.test.tsx:1
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf767.test.tsx:1
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx:7
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf300.test.tsx:4
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:3
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.bf764.test.tsx:1
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.bf767.test.tsx:1
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx:7
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx:2
```

(b) `git grep -c -E "Voice input|mic-indicator|fireEvent\.click" <rev> -- 'ui/src/**/*bf764*' 'ui/src/**/*bf767*'` prints nothing at either tree (exit status 1).

(c) `git grep -n -E "speechRecognitionArbiter|acquire\(|PRIORITY_" <rev> -- ui/src/components/profile/ProfileChatTab.tsx`:

```
6b532a643:ui/src/components/profile/ProfileChatTab.tsx:3125:                  // preemption (PRIORITY_PRESS_TO_TALK wins per BF-318);
```

At `4c04e63c5` it prints nothing (exit status 1): E10's REPLACE no longer holds that comment (section 3's E10 block).

(d) `git grep -n -E "getConversationState|onConversationState" <rev> -- ui/src/components/profile/ProfileChatTab.tsx` prints nothing at either tree (exit status 1).

(e) `git grep -n "onStateChange" <rev> -- 'ui/src/**/*.test.tsx'`:

```
6b532a643:ui/src/__tests__/ProfileChatTab.bf290.test.tsx:6: *  2. Conversation mode missing onAgentReply/onStateChange handlers, so
6b532a643:ui/src/__tests__/ProfileChatTab.bf290.test.tsx:163:  it('armConversationMode receives onAgentReply AND onStateChange handlers', async () => {
6b532a643:ui/src/__tests__/ProfileChatTab.bf290.test.tsx:173:        onStateChange: expect.any(Function),
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf290.test.tsx:6: *  2. Conversation mode missing onAgentReply/onStateChange handlers, so
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf290.test.tsx:163:  it('armConversationMode receives onAgentReply AND onStateChange handlers', async () => {
4c04e63c5:ui/src/__tests__/ProfileChatTab.bf290.test.tsx:173:        onStateChange: expect.any(Function),
```

The clicks of `ProfileChatTab.audioControl.test.tsx`, `git grep -n -E "fireEvent\.click|userEvent\.click" <rev> -- ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx` (the mic click is the one at `:725`, `getByLabelText('Voice input')`, at both trees; the others are `call-start`, `call-audio`, `outputToggle()`, `toggle` and `call-end`):

```
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:370:    fireEvent.click(screen.getByTestId('call-start'));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:374:    fireEvent.click(screen.getByTestId('call-audio'));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:467:    act(() => fireEvent.click(outputToggle()));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:472:    act(() => fireEvent.click(outputToggle()));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:485:    act(() => fireEvent.click(outputToggle()));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:500:    act(() => fireEvent.click(outputToggle()));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:544:    act(() => fireEvent.click(toggle));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:605:      fireEvent.click(screen.getByTestId('call-end'));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:644:      fireEvent.click(screen.getByTestId('call-end'));
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:725:    act(() => fireEvent.click(screen.getByLabelText('Voice input')));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:370:    fireEvent.click(screen.getByTestId('call-start'));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:374:    fireEvent.click(screen.getByTestId('call-audio'));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:467:    act(() => fireEvent.click(outputToggle()));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:472:    act(() => fireEvent.click(outputToggle()));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:485:    act(() => fireEvent.click(outputToggle()));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:500:    act(() => fireEvent.click(outputToggle()));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:544:    act(() => fireEvent.click(toggle));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:605:      fireEvent.click(screen.getByTestId('call-end'));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:644:      fireEvent.click(screen.getByTestId('call-end'));
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx:725:    act(() => fireEvent.click(screen.getByLabelText('Voice input')));
```

(f) The real-controller census and the `stopSpeaking` census are Departures, D1 and D2: the same commands, printed there at both trees.

(g) The `?raw` scanners of the two production files, `git grep -l -E "(ProfileChatTab|conversationController)(\.tsx?)?\?raw" <rev> -- ui/src`:

```
6b532a643:ui/src/audio/__tests__/voice.balancedEnd.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.ad1075.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx
6b532a643:ui/src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx
4c04e63c5:ui/src/audio/__tests__/voice.balancedEnd.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.ad1075.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx
4c04e63c5:ui/src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx
```

Between the two trees the printed outputs differ in these places only: (a) File 2 (`pressStop.bf1025s2a`) is printed at `4c04e63c5`; (c) the comment line is printed at the S3 head only; (f) File 2 in the first list of D1, and `bf300` (File 3) and File 2 in D2's. Everything else, including (b), (d), (e), the clicks and (g), is the same at both trees apart from the revision in each printed line. The scanners of (g) are the files that section 5 and Counts on the built tree name.

**3. S3's capture-lost flag (section 15, "Re-verify" item 2).** `git grep -n -E "_sttCaptureLost|_retapAfterFailure|_restartCapture" 4c04e63c5 -- ui/src/audio/conversationController.ts`:

```
4c04e63c5:ui/src/audio/conversationController.ts:163:let _sttCaptureLost = false; // BF-1029 S3: a speech-worker failure cancelled this arm's capture
4c04e63c5:ui/src/audio/conversationController.ts:330:      restart: () => _restartCapture(owner),
4c04e63c5:ui/src/audio/conversationController.ts:426:    _sttCaptureLost = true;
4c04e63c5:ui/src/audio/conversationController.ts:429:  if (!_sttCaptureLost) return;
4c04e63c5:ui/src/audio/conversationController.ts:430:  _sttCaptureLost = false; // one tap per failure
4c04e63c5:ui/src/audio/conversationController.ts:433:  queueMicrotask(() => _retapAfterFailure(owner));
4c04e63c5:ui/src/audio/conversationController.ts:436:function _retapAfterFailure(owner: ControllerOwner): void {
4c04e63c5:ui/src/audio/conversationController.ts:448:function _restartCapture(owner: ControllerOwner): boolean {
4c04e63c5:ui/src/audio/conversationController.ts:804:  _sttCaptureLost = false; // BF-1029 S3: a failure seen by this arm is not the next arm's
```

The reading (M1's and the orchestrator's): S3's `_sttCaptureLost` is set in `_onSttStatus` when the status is `error` (`:426`) and cleared there when the status next leaves `error` (`:430`, "one tap per failure"); `_retapAfterFailure` (from `:436`) does not clear it, so section 15's condition ("a flag that its retap clears when it re-arms") is not met, and `_restartCapture` (from `:448`) leaves the flag alone. Also: `armTransformersStt` for the legacy domain returns the existing disarm when a capture already exists, so a retap after a restart finds the restarted capture and adds nothing. `git grep -n "if (existing) return scope === undefined" 4c04e63c5 -- ui/src/audio/transformersStt.ts`:

```
4c04e63c5:ui/src/audio/transformersStt.ts:844:  if (existing) return scope === undefined ? disarmTransformersStt : () => _cancelCapture(existing);
```

**4. The unmeasured part.** Until the rest of the whole UI suite has run (the totals line under "The whole UI suite"), the test files that neither the M1 and M2 runs (Counts on the built tree) nor the chunks that passed cover are unmeasured on this change.

**5. Section 13 item 2's command.** `git diff --name-only origin/main...HEAD` lists the paths of section 13 item 2 once BF-1029 slice 3 has merged and this branch is on the new `origin/main`. This branch is stacked on slice 3's head, so today (`origin/main` `1aee7b8ee`) the command also lists slice 3's files. Against the S3 head, `git diff --name-only 6b532a643` (that commit against this work tree, with these documents) prints the paths of section 13 item 2 and no other:

```
DECISIONS.md
PROGRESS.md
docs/development/ad-ledger-snapshot.json
docs/development/open-ads-report.md
prompts/bf-1025-s2a-press-stops-speech.md
ui/src/__tests__/ProfileChatTab.bf300.test.tsx
ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts
ui/src/audio/conversationController.ts
ui/src/components/profile/ProfileChatTab.tsx
ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx
ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

### Round-1 repair

Written at M7 on 2026-12-19. The parts above describe the candidate `4c04e63c5` (and its documents commit `4b80a2043`) and stay as they were written, except where a sentence there is marked superseded. This part records the repair of review round 1.

Review round 1 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, 2026-12-19, about 22 minutes; it ran no test, type check, build or probe, only the two Python document checks its brief allowed, the DECISIONS entry check and the ledger check, and both passed; its report is not in the repository) returned **REQUEST CHANGES** with `Size findings: 0`. The Architect's repair ruling (a read-only consult, 2026-12-19, 03:33Z to 03:55Z) amended this prompt, and M5 built the repair. The Architect ruled that the repair changes no slice 3 line and no shared contract, so round 2 reviews the delta.

**The findings and the rulings.**

| Finding | What round 1 said | The Architect's ruling | Where it lives |
|---|---|---|---|
| F1 (P1, regression) | After a speech-worker failure the worker cancels the open mic's capture, but `live()` stays true, so in conversation mode a press does nothing and slice 3's recovery no longer works | Repaired: `live()` also requires `!_sttCaptureLost`; a press on a handle that is not live gets one `restart()`, the explicit arm that retries the model; a restart that fails also stops the arm's status watch, so slice 3's retap cannot tap a second capture | CC-E3, CC-E4, E10; cases C6, C7, P10 |
| F2 (P2, a defect inside the claimed invariant, not a regression) | Picking Conversation did not end a press capture that was listening, so two captures heard the next utterance | Repaired: `endPressCapture()` runs in both arming branches of the arm effect | E4, E7a, E8a; case P11 |
| F3 (P2, regression) | The continuation cleared BF-300's gate unconditionally, so speech that started after the stop was captured | Repaired: while the press waits, every `'start'` is stopped, in a microtask after the event has reached every listener | E5; case P12 |
| F4 (P2, regression) | E6 cleared the cue before the arm existed, and a queued re-arm left a dead arm without the cue | Repaired: the three branches that arm nothing clear the cue, and both arms clear it when they leave `inactive`; the cue stays through a re-arm that does not reach `listening` | E6, E7b, E8b; cases P13, P14, P15 |
| F5 (P2) | The arm effect is not keyed to the resolved thread | No change: the arm, its handle and the cue belong to the agent; the effect depends on the `threadId` prop, and `AgentProfilePanel.tsx:875` passes none | section 8 |
| F6 (P3) | Every `'end'` reschedules the continuation | Reworded, no code: no case can tell a latched schedule from an unlatched one, and the unpinned word "first" left section 2, E3's comment, section 10 and the two entries | E3 comment, section 2 |
| F7 (P3) | Commits end with the trailer after `Refs #1959` | Wording: section 12 says `Refs #1959` ends the prose, before the standard trailers, which stay last | section 12 |
| Scheduled (P3, injected-only) | C5 did not assert that its observer ran | Repaired now: C5 asserts that `onCapture` was called once | File 1, case C5 |
| Found by the Architect while tracing F1 (P3, rare reach, a regression) | Turning off the main chat's wake-word capture cancels the open mic's shared capture with no status change, so `live()` reads true while nothing listens | Not repaired: it needs `transformersStt.ts`, which this prompt forbids; recorded as F247 on #2034 (`https://github.com/seangalliher/ProbOS/issues/2034#issuecomment-7861367771`) | section 9 |

**What was built.**

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `4b80a2043072a331d2b0073180bf7befd0550a84` | M4: the documents of the first candidate, the commit round 1 reviewed | `6b6ddbee912caa6385f83b3bd6b27ebe60308e28` | `73acda0f91e8d5e3faac6bb62222880496257fab` |
| `1081b261629efee64ef9bd9b1c89f4051776ed36` | this prompt amended by the Architect's repair ruling, applied mechanically by the orchestrator's script (42 steps, each anchor matching once); no `ui` file changes | `616965078cfa1d8acff2c492a57d1370941cce32` | `73acda0f91e8d5e3faac6bb62222880496257fab` |
| `3c7fe69e5ce392404d64608280a5dbb73abb61a2` | M5 (Builders `bf1025s2a-m5a1` for File 1, `bf1025s2a-m5a2` for File 2, `bf1025s2a-m5b` for the production delta): the repair | `abcfe8abc527a2c53f0d25d3e968ea7fd38c7d5c` | `53aca5624cb597c38a3af52001405d5eb6122557` |

`git log --oneline 6b532a643..3c7fe69e5`, at `3c7fe69e5`, prints:

```
3c7fe69e5 BF-1025 slice 2a, M5: the round-1 repair: a failed speech worker no longer leaves the open mic's handle live, a press capture ends when the open mic arms, a stop meets late speech, the cue follows the open mic
1081b2616 BF-1025 slice 2a, round 1: the Architect's repair amendment to the contract
4b80a2043 BF-1025 slice 2a, M4: the documents (Build notes with the campaign of record, PROGRESS.md, DECISIONS.md and the ledger pair)
4c04e63c5 BF-1025 slice 2a, M2c: P7 reaches the pre-emption's late 'inactive' (the Architect's ruling on the survivors S9 and S10), File 2 only
3a879ea5a BF-1025 slice 2a, M2: a press while speech plays stops it and listens after its end; in conversation mode the open mic is the only capture; a released open mic shows a cue (E1 to E10), with Files 2 to 4
cbd5b6317 BF-1025 slice 2a, M1: the open mic hands each arm an OpenMicCapture (CC-E0 to CC-E4), with File 1
46c88327b BF-1025 slice 2a: the build prompt (drafted 2026-12-18 against e0e7ddf81; its 17 SEARCH blocks re-verified on the slice 3 head 6b532a643)
```

`git diff --name-status 4b80a2043 3c7fe69e5 -- ui` prints:

```
M	ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts
M	ui/src/audio/conversationController.ts
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

`git diff --numstat 4b80a2043 3c7fe69e5 -- ui` prints:

```
119	7	ui/src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts
14	6	ui/src/audio/conversationController.ts
23	4	ui/src/components/profile/ProfileChatTab.tsx
223	4	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

The production files are the amended blocks' result byte for byte: the orchestrator's script `s2a_apply_check.py` (not in the repository), run on 2026-12-19 against this work tree at `3c7fe69e5` with `--no-s3 --compare`, printed `ok ... applies once` for all 17 blocks on the blobs of `46c88327b`, `ok compare` for both production files and `RESULT: ALL BLOCKS APPLY ON BOTH TREES`; its sibling `check_rows_oracle.py` (also not in the repository) printed `OK: 30 rows, every ... occurs exactly once ... (23 chat, 7 ctl)` against the same two files. The test files are the Builders' work from section 4's tables. Git blobs, first 12 hex digits (`git rev-parse 3c7fe69e5:<path>`):

| Path (under `ui/`) | at `3c7fe69e5` | at `4c04e63c5` |
|---|---|---|
| `src/audio/conversationController.ts` | `09d94eb9dc3c` | `36363c281da1` |
| `src/components/profile/ProfileChatTab.tsx` | `04e32b74e5a6` | `c93f4a7c722c` |
| `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts` (File 1) | `c438724d12fe` | `33ab3ff800a8` |
| `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` (File 2) | `d9a95456994a` | `0c2ca697fa46` |

**Red first.** Each of the two amended files was run before the production delta, on the unrepaired candidate: the Builders' runs (M5a-1 and M5a-2, their reports) and the orchestrator's replay (2026-12-19 04:33Z; its log is not in the repository).

| File | Tree it ran on | Red, and why | Green there |
|---|---|---|---|
| File 1 (C5 amended; C6 and C7 new) | the candidate's controller | C6 (`live()` read true after the failure) and C7 (the retap tapped: the arm count reached 3 where the case expects 2) | C1 to C5 |
| File 2 (P7's comment; P10 to P15 new) | the candidate's controller and view | P10 in both runs (the press returned on a live handle, so the legacy arm count stayed 1), P11 in both runs (the press capture stayed armed after Conversation was picked), P12 (`stopSpeaking` stayed at 1), P13 in both runs (the first press cleared the cue) | P1 to P9 (11 runs) and P14, P15 |

The orchestrator's replay of both files together on the candidate printed `Tests  9 failed | 18 passed (27)`, and its nine failing titles are the nine runs above. After the production delta both files pass whole (27 runs), and the nine runs that were red are green. Section 4's "Red on the candidate" table states the same.

**Counts on the repaired tree.** Each is a Builder's guarded run (`--maxWorkers=1`) in M5b, on the working tree that became `3c7fe69e5`; the start charge is the host's commit charge when the run began, and `peakTreeMB` is the runner's peak reading of the run's process tree.

| What | Command (from `ui/`) | Result |
|---|---|---|
| types | `npx tsc -b` | exit 0 (start charge 85.6%, peakTreeMB 1,334, 22.8 s) |
| the two amended files | File 1 and File 2 whole (the orchestrator's own run at 04:52Z agrees) | 27 passed (7 and 20) |
| audio folder | `src/audio/__tests__`, in 5 chunks | 58 files and 796 tests passed |
| profile folder | `src/components/profile/__tests__`, in 7 chunks | 75 of its 76 files and 953 tests passed; `ConsultedEvidence.test.tsx` is the 76th, the known cap culprit of the notes above, and runs once in the next window with no gate running |
| `src/__tests__` | the 16 `ProfileChatTab*` test files, in two runs | 112 tests passed |
| the consumers of the real controller | `conversationSttRecovery.bf1029s3`, `voiceE2E.preload.bf1029s2`, `voiceE2E.smoke`, `AgentProfilePanel.ad1074a`, `AgentProfilePanel.avatarPlacement` and `AgentProfilePanel.threadKeyed`, in one run | 53 tests passed |

**Superseded by the campaign of the round-2 repair (`### Round-2 repair`, below).** The repair changed `ProfileChatTab.tsx` and File 2, so section 6's 31 rows were run again on the repaired tree. The campaign below and its table are kept as the record of the candidate `3c7fe69e5`.

**Campaign of record.** The orchestrator's campaign of record (section 6's rules), run in full on the repaired tree: **30 of 30 rows killed by the case each row names; 0 restore failures; baseline: `press` 27 passed.** It replaces the campaign of `4c04e63c5` above, because the repair changed both production files and added eleven rows.

- **Candidate.** `3c7fe69e5ce392404d64608280a5dbb73abb61a2` (tree `abcfe8abc527a2c53f0d25d3e968ea7fd38c7d5c`, `ui` tree `53aca5624cb597c38a3af52001405d5eb6122557`, both as in the table above), M5's commit, exported by `git archive` of `ui/` to a scratch directory (`node_modules` a junction into the build work tree's install) and run through the guarded runner one row at a time, 2026-12-19 04:53Z to 05:01Z. The commit that carries these notes changes no `ui` file.
- **Command.** One command for every row, `press` = File 1 and File 2 (section 6's Run line), with `--maxWorkers=1 --cache=false` and a 1,024 MB cap. The baseline passed first: `Tests  27 passed (27)`, 6.9 s.
- **Rows.** The orchestrator's spec generator (`make_mut_spec_bf1025s2a.py`, not in the repository) checked, before it wrote the spec, that the table has exactly the rows S1 to S23 and K1 to K7 with the killed-by cells it knows, that each `old` occurs exactly once in its file's blob at the candidate, and that each named case's title is in its test file. Each row applied its edit to the export, ran the command and restored the file (0 restore failures). Each row of the table below agrees with section 6 in row id, file and named case (checked at M7).
- **sha256 of the two mutated files in the export** (working-tree line endings; each restored after every row): `ProfileChatTab.tsx` `7BAC2AE069C7720C9758568D3BC367795D3E5BB67BF42FC42CF3103F1354EBCF`; `conversationController.ts` `B58E89CA8904C3952F88A72F51B1AC464918FECE2F0F6045273A401A0F8B1768`. M7 re-ran `Get-FileHash -Algorithm SHA256` on those two paths in this work tree at `3c7fe69e5` and the values are equal.
- **How a row is read.** A row counts as killed only when its named case is among the failing titles of its own log; a mutant may fail more cases than its named one (the table's last column).

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| S1 | ProfileChatTab.tsx | P9 | 1 failed, 26 passed | 0 |
| S2 | ProfileChatTab.tsx | P3 | 6 failed, 21 passed | 5 |
| S3 | ProfileChatTab.tsx | P1 | 6 failed, 21 passed | 5 |
| S4 | ProfileChatTab.tsx | P5 | 4 failed, 23 passed | 3 |
| S5 | ProfileChatTab.tsx | P8 | 1 failed, 26 passed | 0 |
| S6 | ProfileChatTab.tsx | P3 | 4 failed, 23 passed | 3 |
| S7 | ProfileChatTab.tsx | P4 | 1 failed, 26 passed | 0 |
| S8 | ProfileChatTab.tsx | P9 | 1 failed, 26 passed | 0 |
| S9 | ProfileChatTab.tsx | P7[call] | 1 failed, 26 passed | 0 |
| S10 | ProfileChatTab.tsx | P7[ordinary chat] | 1 failed, 26 passed | 0 |
| S11 | ProfileChatTab.tsx | P6[call] | 4 failed, 23 passed | 3 |
| S12 | ProfileChatTab.tsx | P6[call] | 4 failed, 23 passed | 3 |
| S13 | ProfileChatTab.tsx | P6[call] | 6 failed, 21 passed | 5 |
| S14 | ProfileChatTab.tsx | P6[call] | 2 failed, 25 passed | 1 |
| S15 | ProfileChatTab.tsx | P6[ordinary chat] | 2 failed, 25 passed | 1 |
| S16 | ProfileChatTab.tsx | P12 | 1 failed, 26 passed | 0 |
| S17 | ProfileChatTab.tsx | P10[ordinary chat] | 2 failed, 25 passed | 1 |
| S18 | ProfileChatTab.tsx | P11[call] | 1 failed, 26 passed | 0 |
| S19 | ProfileChatTab.tsx | P11[ordinary chat] | 1 failed, 26 passed | 0 |
| S20 | ProfileChatTab.tsx | P13[call] | 1 failed, 26 passed | 0 |
| S21 | ProfileChatTab.tsx | P13[ordinary chat] | 1 failed, 26 passed | 0 |
| S22 | ProfileChatTab.tsx | P14 | 1 failed, 26 passed | 0 |
| S23 | ProfileChatTab.tsx | P15 | 1 failed, 26 passed | 0 |
| K1 | conversationController.ts | C3 | 1 failed, 26 passed | 0 |
| K2 | conversationController.ts | C4 | 1 failed, 26 passed | 0 |
| K3 | conversationController.ts | C2 | 4 failed, 23 passed | 3 |
| K4 | conversationController.ts | C3 | 1 failed, 26 passed | 0 |
| K5 | conversationController.ts | C1 | 13 failed, 14 passed | 12 |
| K6 | conversationController.ts | C6 | 3 failed, 24 passed | 2 |
| K7 | conversationController.ts | C7 | 1 failed, 26 passed | 0 |

**The whole UI suite.** It has not run on the repaired tree. The partial run under "The whole UI suite" above is of `4c04e63c5`. The rest runs once, on the final candidate, in a window with no gate running, before the push, and its result goes in the PR body.

**Readings where this prompt or the brief was silent (the Builders' reports).**

- M5a-1 (File 1): the header comment's first paragraph was made to agree with CC-E1's doc comment (`live()` also needs that no speech-worker failure has cancelled the capture; after a failure `restart()` is the explicit arm; after a failed restart the arm captures nothing until it ends). `publish` is typed `typeof setTransformersSttStatus`. The titles of C6 and C7 are plain sentences, with `// C6:` and `// C7:` as the first line of each body. C7 does not assert `live()` before the failed restart, because the candidate reads true there.
- M5a-2 (File 2): "flush" is `await act(async () => { await flush(); })`; "+1 ms" and "+100 ms" are the file's `advance` helper; after each `captainSays` in P10, P11 and P12 the case advances 1,000 ms, as P1 to P4 do; P13's "unchanged" and "+1" arm counts are the literals 1 and 2; `release` takes a `Lease`, so File 2 imports `type Lease` and casts after `expect(lease).not.toBeNull()`; P14 also asserts one legacy arm and the state `inactive` after its press, which shows that the press opened a press capture and did not re-arm the open mic.
- M5b (production): it mapped each hunk to its block by comparing the `+` lines with the block's REPLACE text; the byte comparison above confirms the mapping. The profile folder run covered 75 of 76 files because the runner excludes `ConsultedEvidence.test.tsx` by design.

**Findings recorded.**

- F247 on #2034 (the wake-word gap above). The comment is `https://github.com/seangalliher/ProbOS/issues/2034#issuecomment-7861367771`; the pull request number and the merge commit are patched into it after the merge.
- Every run of File 2 prints one `[live-drop] stale_transcript dropped transcript_repair (... detail=fetch_failed)` line on stdout. It is console output of the harness's network double, not a failure, and the file printed it before the repair.

### Round-2 repair

Written at M10 on 2026-12-19. The parts above describe the candidate `4c04e63c5`, the round-1 repair `3c7fe69e5` and its documents commit `98c0a48f9`; they stay as they were written, except where a sentence there is marked superseded. This part records the repair of review round 2.

Review round 2 (a fresh `Diff Reviewer` on `gpt-6.1-sol`, 2026-12-19, about 14 minutes, a review of the delta from `4b80a2043` to `98c0a48f9`; it ran no test, type check, build or probe, only the three Python document checks its brief allowed, the DECISIONS entry check, the campaign table check and the ledger check, and all three passed; its report is not in the repository) returned **REQUEST CHANGES** with `Size findings: 0`. Its properties 1 to 5, 7 to 10, 12 and 13 held; 6 and 11 did not hold completely (R2-1 and R2-2). The Architect's repair ruling (a read-only consult, 2026-12-19, 05:51Z to 06:01Z) amended this prompt, and M8 built the repair. The Architect ruled that the repair changes no shared contract, so round 3 reviews the delta.

**The findings and the rulings.**

| Finding | What round 2 said | The Architect's ruling | Where it lives |
|---|---|---|---|
| R2-1 (P2, ordinary reach, a regression the round-1 repair introduced) | The round-1 repair removed the arm effect's unconditional reset of the cue, and nothing else clears it when the view switches to another agent: the cue is one unkeyed boolean, and no production mount keys the view by agent. So agent A's released cue shows on agent B whose first Conversation arm is queued behind a press-to-talk lease (a queued arm tells the view nothing), and B's press re-arms (queued again) instead of opening a press capture | Repaired: the cue belongs to the agent whose open mic was released, so the agent-switch hydration effect clears it (one added line, E4a). It runs only when `agentId` changes, so no same-agent re-run clears the cue (P13 stays green). Rejected, with reasons in section 2: a cue held per agent, and a reset in the arm effect that compares the previous run's agent | E4a; case P16; row S24; sections 2, 8 and 14 |
| R2-2 (P3, ordinary reach, a regression of the change's own wording) | `PROGRESS.md`'s Change bullet said the cue "stays until an open mic listens"; turning call audio off, or switching to press-to-talk, clears it with no open mic listening | Repaired: the PROGRESS bullet, the DECISIONS entry and section 10 say "until an open mic listens, the view arms none or the view switches to another agent" | `PROGRESS.md`, `DECISIONS.md`, sections 10 and 11 |
| Noted, no change (the reviewer's note on tests) | P14 and P15 stay green when the whole round-1 repair is reverted: they defend the relocated resets, not the candidate's unconditional reset | None needed: section 4 says so ("P14, P15 and P16 because every run of the candidate's arm effect clears the cue") | section 4 |
| Noted, recorded (the reviewer's note on slice 3's test) | `conversationSttRecovery.bf1029s3.test.ts:106` arms a scoped capture and calls it "the mic press"; since slice 2a the Conversation-mode press restarts the open mic's own capture, so that case is not an end-to-end test of the button (P10 is) | Not changed: it is slice 3's file, which this prompt forbids touching; recorded as F248 on #2034 (`https://github.com/seangalliher/ProbOS/issues/2034#issuecomment-7862231453`) | #2034 only |

**What was built.**

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `98c0a48f946940fac7431f34913b8a6928fe412a` | M7: the documents of the round-1 repair, the commit round 2 reviewed | `da6a185d15e6dc03c000563544e4372a087a0182` | `53aca5624cb597c38a3af52001405d5eb6122557` |
| `f15503ea13956009244138767c3df4acc626a844` | this prompt amended by the Architect's round-2 ruling, applied mechanically by the orchestrator's script (19 steps, each anchor matching once); no `ui` file changes | `09aed873f6b0e6eaedd427e85d2de42541e2b64c` | `53aca5624cb597c38a3af52001405d5eb6122557` |
| `b9db0f46d04198b6dd41ab67e60e7f61b2dc521f` | M8 (Builder `bf1025s2a-m8`): File 2's harness additions and case P16, then block E4a | `2874e4c482ef4f3abe4c8a1e8c9b44918108ee93` | `19ca3b47e1ce7a9a818d4d4bd68df0eb4e0a1d81` |

`git log --oneline 98c0a48f9..b9db0f46d`, at `b9db0f46d`, prints:

```
b9db0f46d BF-1025 slice 2a, M8: the round-2 repair: the released-open-mic cue is cleared when the view switches agent (E4a), with case P16
f15503ea1 BF-1025 slice 2a, round 2: the Architect's repair amendment to the contract
```

`git diff --name-status 98c0a48f9 b9db0f46d -- ui` prints:

```
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

`git diff --numstat 98c0a48f9 b9db0f46d -- ui` prints:

```
1	0	ui/src/components/profile/ProfileChatTab.tsx
54	4	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

The view is the amended blocks' result byte for byte: the orchestrator's script `s2a_apply_check.py` (not in the repository), run on 2026-12-19 against this work tree at `b9db0f46d` with `--no-s3 --compare`, printed `ok ... applies once` for all 18 blocks on the blobs of `46c88327b`, `ok compare` for both production files and `RESULT: ALL BLOCKS APPLY ON BOTH TREES`; its sibling `check_rows_oracle.py` (also not in the repository) printed `OK: 31 rows, every ... occurs exactly once ... (24 chat, 7 ctl)` against the same two files. The controller is unchanged since `3c7fe69e5`. Case P16 is the Architect's code unchanged (the orchestrator compared it with the text of his answer). Git blobs, first 12 hex digits (`git rev-parse b9db0f46d:<path>`):

| Path (under `ui/`) | at `b9db0f46d` | at `3c7fe69e5` |
|---|---|---|
| `src/audio/conversationController.ts` | `09d94eb9dc3c` | `09d94eb9dc3c` |
| `src/components/profile/ProfileChatTab.tsx` | `409ffaa1dbe2` | `04e32b74e5a6` |
| `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts` (File 1) | `c438724d12fe` | `c438724d12fe` |
| `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` (File 2) | `6d8f8f4925e0` | `d9a95456994a` |

**Red first.** File 2 was amended and run before E4a, on the unrepaired view (the candidate `98c0a48f9`'s, byte for byte): the Builder's run (M8, its report) and the orchestrator's replay on an export of `98c0a48f9` with the new File 2 (2026-12-19 06:31Z; its log is not in the repository).

| File | Tree it ran on | Red, and why | Green there |
|---|---|---|---|
| File 2 (the harness additions; P16 new) | the candidate's controller and view | P16, at its first assertion after its premises, `expect(cue()).toBeNull()`: agent B's view showed agent A's cue | P1 to P15 (20 runs) |

The orchestrator's replay of both files together on the candidate printed `Tests  1 failed | 27 passed (28)`, and its one failing title is P16, at the line above. After E4a both files pass whole (28 runs). Section 4's "Red on the candidate `98c0a48f9`" table states the same.

**Counts on the repaired tree.** Each is a Builder's guarded run (`--maxWorkers=1`) in M8, on the working tree that became `b9db0f46d`; the start charge is the host's commit charge when the run began, and `peakTreeMB` is the runner's peak reading of the run's process tree.

| What | Command (from `ui/`) | Result |
|---|---|---|
| types | `npx tsc -b` | exit 0 (start charge 87.7%, peakTreeMB 1,261, 22.7 s; three earlier tries were refused for a charge above the runner's bound, about three minutes in all) |
| the two amended files | File 1 and File 2 whole (the orchestrator's own run at 06:31Z agrees) | 28 passed (7 and 21) |
| audio folder | `src/audio/__tests__`, in 5 chunks | 58 files and 796 tests passed |
| profile folder | `src/components/profile/__tests__`, in 7 chunks | 75 of its 76 files and 954 tests passed; `ConsultedEvidence.test.tsx` is the 76th, the known cap culprit of the notes above, and runs once in the next window with no gate running |
| `src/__tests__` | the 16 `ProfileChatTab*` test files, in two runs | 112 tests passed |
| the consumers of the real controller | `conversationSttRecovery.bf1029s3`, `voiceE2E.preload.bf1029s2`, `voiceE2E.smoke`, `AgentProfilePanel.ad1074a`, `AgentProfilePanel.avatarPlacement` and `AgentProfilePanel.threadKeyed`, in one run | 53 tests passed |

**Campaign of record.** The orchestrator's campaign of record (section 6's rules), run in full on the repaired tree: **31 of 31 rows killed by the case each row names; 0 restore failures; baseline: `press` 28 passed.** It replaces the campaign of `3c7fe69e5` above, because the repair changed `ProfileChatTab.tsx` and added one row (S24).

- **Candidate.** `b9db0f46d04198b6dd41ab67e60e7f61b2dc521f` (tree `2874e4c482ef4f3abe4c8a1e8c9b44918108ee93`, `ui` tree `19ca3b47e1ce7a9a818d4d4bd68df0eb4e0a1d81`, both as in the table above), M8's commit, exported by `git archive` of `ui/` to a scratch directory (`node_modules` a junction into the build work tree's install) and run through the guarded runner one row at a time, 2026-12-19 06:32Z to 06:53Z; the runner refused 24 starts for the host's commit charge (above its 89% bound) and each was waited out for 30 s, about 12 of those 21 minutes. The commit that carries these notes changes no `ui` file.
- **Command.** One command for every row, `press` = File 1 and File 2 (section 6's Run line), with `--maxWorkers=1 --cache=false` and a 1,024 MB cap. The baseline passed first: `Tests  28 passed (28)`, 6.4 s.
- **Rows.** The orchestrator's spec generator (`make_mut_spec_bf1025s2a.py`, not in the repository) checked, before it wrote the spec, that the table has exactly the rows S1 to S24 and K1 to K7 with the killed-by cells it knows, that each `old` occurs exactly once in its file's blob at the candidate, and that each named case's title is in its test file. Each row applied its edit to the export, ran the command and restored the file (0 restore failures). Each row of the table below agrees with section 6 in row id, file and named case (checked at M10).
- **sha256 of the two mutated files in the export** (working-tree line endings; each restored after every row): `ProfileChatTab.tsx` `79ADD8C2706B3591E81213A385ADB0AD430E0AFAFC042802E2963AA8D55DCA1C`; `conversationController.ts` `B58E89CA8904C3952F88A72F51B1AC464918FECE2F0F6045273A401A0F8B1768`. The orchestrator re-ran `Get-FileHash -Algorithm SHA256` on those two paths in the export after the campaign and in this work tree at `b9db0f46d`, and the values are equal; M10 did so again in this work tree.
- **How a row is read.** A row counts as killed only when its named case is among the failing titles of its own log; a mutant may fail more cases than its named one (the table's last column). Row S24 (the E4a line deleted) fails P16 alone.

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| S1 | ProfileChatTab.tsx | P9 | 1 failed, 27 passed | 0 |
| S2 | ProfileChatTab.tsx | P3 | 6 failed, 22 passed | 5 |
| S3 | ProfileChatTab.tsx | P1 | 6 failed, 22 passed | 5 |
| S4 | ProfileChatTab.tsx | P5 | 4 failed, 24 passed | 3 |
| S5 | ProfileChatTab.tsx | P8 | 1 failed, 27 passed | 0 |
| S6 | ProfileChatTab.tsx | P3 | 4 failed, 24 passed | 3 |
| S7 | ProfileChatTab.tsx | P4 | 1 failed, 27 passed | 0 |
| S8 | ProfileChatTab.tsx | P9 | 1 failed, 27 passed | 0 |
| S9 | ProfileChatTab.tsx | P7[call] | 1 failed, 27 passed | 0 |
| S10 | ProfileChatTab.tsx | P7[ordinary chat] | 1 failed, 27 passed | 0 |
| S11 | ProfileChatTab.tsx | P6[call] | 4 failed, 24 passed | 3 |
| S12 | ProfileChatTab.tsx | P6[call] | 4 failed, 24 passed | 3 |
| S13 | ProfileChatTab.tsx | P6[call] | 7 failed, 21 passed | 6 |
| S14 | ProfileChatTab.tsx | P6[call] | 2 failed, 26 passed | 1 |
| S15 | ProfileChatTab.tsx | P6[ordinary chat] | 2 failed, 26 passed | 1 |
| S16 | ProfileChatTab.tsx | P12 | 1 failed, 27 passed | 0 |
| S17 | ProfileChatTab.tsx | P10[ordinary chat] | 2 failed, 26 passed | 1 |
| S18 | ProfileChatTab.tsx | P11[call] | 1 failed, 27 passed | 0 |
| S19 | ProfileChatTab.tsx | P11[ordinary chat] | 1 failed, 27 passed | 0 |
| S20 | ProfileChatTab.tsx | P13[call] | 1 failed, 27 passed | 0 |
| S21 | ProfileChatTab.tsx | P13[ordinary chat] | 1 failed, 27 passed | 0 |
| S22 | ProfileChatTab.tsx | P14 | 1 failed, 27 passed | 0 |
| S23 | ProfileChatTab.tsx | P15 | 1 failed, 27 passed | 0 |
| S24 | ProfileChatTab.tsx | P16 | 1 failed, 27 passed | 0 |
| K1 | conversationController.ts | C3 | 1 failed, 27 passed | 0 |
| K2 | conversationController.ts | C4 | 1 failed, 27 passed | 0 |
| K3 | conversationController.ts | C2 | 4 failed, 24 passed | 3 |
| K4 | conversationController.ts | C3 | 2 failed, 26 passed | 1 |
| K5 | conversationController.ts | C1 | 13 failed, 15 passed | 12 |
| K6 | conversationController.ts | C6 | 3 failed, 25 passed | 2 |
| K7 | conversationController.ts | C7 | 1 failed, 27 passed | 0 |

**The whole UI suite.** It has not run on the repaired tree. The partial run under "The whole UI suite" above is of `4c04e63c5`. The rest runs once, on the final candidate, in a window with no gate running, before the push, and its result goes in the PR body.

**Readings where this prompt or the brief was silent (the Builder's report and the orchestrator's).**

- M8: `type RenderResult` goes last in the import block, as the file's `type Lease` and `type TransformersSttStatus` do; the two constants sit directly after `MIC_KEY`; `mountDm`'s doc comment is left as it was. The red-first run was in the work tree, as the brief said, where this prompt's M8 row says "scratch export": the view there is byte-identical to the candidate's, because the two commits differ only in this prompt, and the orchestrator's replay ran on an export. The profile folder run covered 75 of 76 files because the runner excludes `ConsultedEvidence.test.tsx`; the Builder found in a search that it does not mention `ProfileChatTab`, `conversationController`, the cue or `armConversationMode`.
- The orchestrator ran all 31 rows of the campaign, not only S1 to S24: this prompt lets K1 to K7 carry over from the round-1 campaign when `conversationController.ts` and File 1 hash as that campaign recorded (they do), and they were run again anyway, so the campaign of record is one run of one table.
- The orchestrator made two edits to this prompt's own text after checking its citations against the tree, and nothing else in the text was changed. In section 15's new round-2 table, the row on tests that pin the hydration effect: its command prints three lines (two of them `[agentId]` array literals) and seven tests import `ProfileChatTab.tsx?raw`, none of which scans the hydration effect or the cue; the cell had listed one line. In section 2, the cue's last bullet: the controller's queued branch is `:372-386` and the release of a later grant `:342-352`, which the text had given as `:369-383` and `:338-350`. The view's line numbers in section 15's list are those of the candidate `98c0a48f9`, before E4a: at `b9db0f46d` every line after E4a's (`:699`) is one higher.

**Findings recorded.**

- F248 on #2034 (the slice 3 test comment above). The comment is `https://github.com/seangalliher/ProbOS/issues/2034#issuecomment-7862231453`; the pull request number and the merge commit are patched into it after the merge.
- Every run of File 2 prints one `[live-drop] stale_transcript dropped transcript_repair (... detail=fetch_failed)` line for each thread it mounts on stdout (P16 mounts two, so the two files print 22 in all). It is console output of the harness's network double, not a failure, as in the round-1 part.
