# BF-1099 -- the wake-word loop shows its pause under press-to-talk or a conversation, drops a command cut by it, listens again after the release, and stops only its own recognition (#2034 F255, F256, F258, F259)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Status:** ready to build after BF-1098's merge (#2220). The blocks are written against the blobs in §15, at tree `69343d7e2c29a0cc311a6e9e91908c539f672da2` (BF-1098 merged with `origin/main` `0a9c0a363`). BF-1098 changes none of this change's files. If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code.
**Estimated tests:** §4.
**Save as:** `prompts/bf-1099-wake-word-loop-parks-visibly.md`

## 0. Scope

**In scope (UI only):**
- the loop's parked state and its re-arm (F255, F258, F259);
- the command in flight at a park (F256);
- the loop's teardown, which stops only its own recognition (W3, found while drafting);
- the indicator's parked label;
- moving `micHolderLabel` from `IntentSurface.tsx` to `WakeWordIndicator.tsx`.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`;
- `speechInput.ts`, `speechRecognitionArbiter.ts`, `conversationController.ts`, `ProfileChatTab.tsx`, `bargeInDetector.ts`;
- IntentSurface's wake-word effect (`IntentSurface.tsx:267-324`) and BF-1095's notice and yield;
- §9's deferrals, F254 and F257.

## 1. Problem (anchors in tree `69343d7e2`)

1. **F258.** A Web Speech press-to-talk (`IntentSurface.tsx:2544`, `ProfileChatTab.tsx:3368`) calls `startListening`, which stops the loop's invocation with `previous?.stopAndFlush()` (`speechInput.ts:97-101`). `cancel()` (`:150-166`) clears the callbacks and releases the lease, and calls neither `onPreempted` nor `onEnd`. The loop schedules its re-arm poll only from its `onPreempted` (`wakeWord.ts:369-376`, `:387-399`). The loop stays armed with nothing listening.
2. **F259.** `_startContinuousRecognition` returns when a holder above the wake word has the microphone (`wakeWord.ts:330-333`) and schedules no re-arm, so a loop started under such a holder never arms.
3. **F255.** The park at `:330-333` and after `onPreempted` keeps the state `armed` or `fallback-armed`. The indicator draws that state as listening (`WakeWordIndicator.tsx:53`, `:59-75`, `:118-120`).
4. **F256.** After a preemption the capture timers (`wakeWord.ts:479-491`) still reach `_commitUtterance` (`:501-541`), which calls `onWake`.
5. **W3.** `_teardown` calls the module-wide `stopListening()` (`wakeWord.ts:615-619`), which is `activeListening?.stopAndFlush()` (`speechInput.ts:258-260`). It stops whatever capture is active. A profile's browser capture (gap mode, `ProfileChatTab.tsx:3387`) is flushed, and its `onResult` sends the half-spoken text (`:3369-3375`). A press-to-talk loses its callbacks, so the main chat's `onEnd` (`IntentSurface.tsx:2554`) never runs.

## 2. Solution (where another section restates a rule, this section governs)

1. **The parked state.** `WakeWordState` gains `parked` and `fallback-parked` (the fallback twin, as for armed and capturing). The loop is parked while a speech-arbiter holder above `PRIORITY_WAKE_WORD` holds the microphone (BF-318's rule). The detail's `heldBy` names that holder. While parked, nothing listens for the wake phrase.
2. **Parking (F255, F258, F259).** The loop subscribes to `onHolderChange` when it starts and unsubscribes at teardown. It parks:
   - inside a holder notification that shows a holder above the wake word. A preemption of the loop's lease and a press-to-talk start that replaces its recognition both end in that holder's grant. A notification while parked that shows another such holder renames `heldBy`;
   - when it starts, or re-arms, while such a holder holds the microphone.
3. **Re-arming.** A notification while parked that shows no holder above the wake word queues a microtask. The microtask re-arms only if the loop is still parked and still no such holder has the microphone. It sets the armed state of the loop's twin, then starts the loop's recognition. Why it waits: `startListening` releases the current press-to-talk's lease before the next press-to-talk acquires its own (`speechInput.ts:97-100`), and a re-arm inside that release would take the microphone from the press-to-talk being started (L-G1).
4. **A command in flight (F256): dropped.** At a park, a command being captured has its timers and buffer cleared without `onWake`. The parked detail carries `commandDropped: true` until the loop re-arms. *Decided by the Architect within the delegated envelope:* BF-1095 drops a pending hands-free submit when a holder is granted (DECISIONS, BF-1095); a command cut by a preemption may be truncated; dropping weakens no control.
5. **The indicator.**
   - While parked: a dim dot, no glow, no animation, no outer ring.
   - A status label: "Wake word paused: `<holder>` has the microphone."
   - When `commandDropped` is true, the label continues with " The command after the wake phrase was not sent."
   - Holder names come from `micHolderLabel`, moved unchanged from `IntentSurface.tsx`.
6. **The loop's own recognition (W3).** The loop keeps the handle `startListening` returns. Teardown unsubscribes from the arbiter and cancels that handle only.
7. **Removed:** the 250 ms re-arm poll (`wakeWord.ts:381-399`) and the loop's `onPreempted` option (`:369-376`).

**Rejected:**
- `speechInput` telling a replaced invocation's owner: it fixes F258 only, in a module with three production callers.
- Keeping the poll: the arbiter's observer exists, and the poll is not cleared at teardown.
- Queuing the wake word in the arbiter: the queued invocation would be the module's active one while it does not listen.
- A park detail on the armed state: readers would still read "armed".
- Delivering the cut command: it may be truncated.

## 3. The change

### 3.1 `ui/src/audio/wakeWord.ts`

**WW-E1** (`:16-24`)

SEARCH:
```ts
import {
  startListening,
  stopListening,
  isSpeechRecognitionSupported,
} from './speechInput';
import {
  PRIORITY_WAKE_WORD,
  currentHolder as _arbiterCurrentHolder,
} from './speechRecognitionArbiter';
```
REPLACE:
```ts
import {
  startListening,
  isSpeechRecognitionSupported,
  type ListeningHandle,
} from './speechInput';
import {
  PRIORITY_WAKE_WORD,
  currentHolder as _arbiterCurrentHolder,
  onHolderChange as _arbiterOnHolderChange,
} from './speechRecognitionArbiter';
```

**WW-E2** (`:35-40`)

SEARCH:
```ts
export type WakeWordState =
  | 'off'
  | 'armed'
  | 'capturing'
  | 'fallback-armed'
  | 'fallback-capturing';
```
REPLACE:
```ts
export type WakeWordState =
  | 'off'
  | 'armed'
  | 'capturing'
  | 'fallback-armed'
  | 'fallback-capturing'
  // BF-1099 (#2034 F255): a holder above the wake word has the microphone; nothing listens for the wake phrase.
  | 'parked'
  | 'fallback-parked';
```

**WW-E3** (`:93-97`)

SEARCH:
```ts
export interface WakeWordStateDetail {
  fallbackReason?: WakeFallbackReason;
  /** For `capturing` states: which trigger fired. */
  trigger?: string;
}
```
REPLACE:
```ts
export interface WakeWordStateDetail {
  fallbackReason?: WakeFallbackReason;
  /** For `capturing` states: which trigger fired. */
  trigger?: string;
  /** BF-1099 (#2034 F255): for `parked` states, the speech-arbiter holder that has the microphone. */
  heldBy?: string;
  /** BF-1099 (#2034 F256): for `parked` states, a command was being captured at the park and was not sent. */
  commandDropped?: boolean;
}
```

**WW-E4** (`:133-134`)

SEARCH:
```ts
let _activeAgentCallsign: string | null = null;
let _lastFallbackToastAt = 0;
```
REPLACE:
```ts
let _activeAgentCallsign: string | null = null;
let _lastFallbackToastAt = 0;
// BF-1099 (#2034): the loop's own recognition, which teardown cancels, and its subscription to the arbiter's holder.
let _listening: ListeningHandle | null = null;
let _holderUnsubscribe: (() => void) | null = null;
```

**WW-E5** (`:186-193`)

SEARCH:
```ts
  // Subscribe to TTS lifecycle for barge-in suppression (D6).
  _bargeUnsubscribe = onSpeechEvent((e) => {
    if (e.type === 'start') {
      _bargedIn = true;
    } else if (e.type === 'end') {
      _bargedIn = false;
    }
  });
```
REPLACE:
```ts
  // Subscribe to TTS lifecycle for barge-in suppression (D6).
  _bargeUnsubscribe = onSpeechEvent((e) => {
    if (e.type === 'start') {
      _bargedIn = true;
    } else if (e.type === 'end') {
      _bargedIn = false;
    }
  });

  // BF-1099 (#2034 F258, F259): follow the arbiter's holder. The loop parks while a holder above it has the
  // microphone and re-arms after that holder releases (_onHolderChange).
  _holderUnsubscribe = _arbiterOnHolderChange(_onHolderChange);
```

**WW-E6** (`:325-334`)

SEARCH:
```ts
function _startContinuousRecognition(): void {
  // BF-318: if a higher-priority holder owns the mic (press-to-talk
  // or ConversationController), park rather than trying to acquire.
  // ``onReleased`` (registered via the arbiter lease below) will
  // re-arm us when the higher holder finishes.
  const holder = _arbiterCurrentHolder();
  if (holder && holder.priority > PRIORITY_WAKE_WORD) {
    return;
  }
  startListening(
```
REPLACE:
```ts
function _startContinuousRecognition(): void {
  // BF-318: if a higher-priority holder owns the mic (press-to-talk
  // or ConversationController), park rather than trying to acquire.
  // BF-1099 (#2034 F259): the park is a state, and _onHolderChange re-arms the loop when that holder releases.
  const heldBy = _holderAboveWakeWord();
  if (heldBy !== null) {
    _park(heldBy); // BF-1099 (#2034 F259): parked at the start
    return;
  }
  _listening = startListening(
```

**WW-E7** (`:366-399`)

SEARCH:
```ts
      // BF-318 — wake-word yields to press-to-talk + conversation.
      priority: PRIORITY_WAKE_WORD,
      holder: 'wake_word',
      onPreempted: () => {
        // A higher-priority holder grabbed the mic. Park; we'll be
        // notified to re-arm when they release. The arbiter notifies
        // queued waiters' ``onReleased`` on release; we don't enqueue
        // ourselves (which would block press-to-talk's re-acquire) —
        // instead we poll via _maybeRearmAfterRelease below.
        _scheduleRearmAfterRelease();
      },
    },
  );
}

/** BF-318: while a higher-priority holder owns the mic, wake-word
 *  polls the arbiter's currentHolder() and re-arms when it goes
 *  null. Polling (vs. enqueuing) keeps wake-word from blocking
 *  press-to-talk re-acquires. */
let _rearmPoll: ReturnType<typeof setTimeout> | null = null;

function _scheduleRearmAfterRelease(): void {
  if (_rearmPoll !== null) return;
  _rearmPoll = setTimeout(() => {
    _rearmPoll = null;
    if (_state === 'off') return;
    const holder = _arbiterCurrentHolder();
    if (holder === null) {
      _startContinuousRecognition();
    } else {
      _scheduleRearmAfterRelease();
    }
  }, 250);
}
```
REPLACE:
```ts
      // BF-318 — wake-word yields to press-to-talk + conversation.
      priority: PRIORITY_WAKE_WORD,
      holder: 'wake_word',
      // BF-1099 (#2034 F258): no onPreempted. A preemption and a press-to-talk start that replaces this recognition
      // both end in the grant of a holder above the wake word, which _onHolderChange sees.
    },
  );
}

/** BF-1099 (#2034): the holder above the wake word that has the microphone, or null (BF-318's rule). */
function _holderAboveWakeWord(): string | null {
  const holder = _arbiterCurrentHolder();
  return holder !== null && holder.priority > PRIORITY_WAKE_WORD ? holder.holder : null;
}

function _isParked(): boolean {
  return _state === 'parked' || _state === 'fallback-parked';
}

/** BF-1099 (#2034 F255, F258): runs inside the arbiter's holder notification. A holder above the wake word parks the
 *  loop at once. A parked loop that sees no such holder re-arms on a microtask, if it is still parked and no such
 *  holder has the microphone then. The re-arm waits because `startListening` releases the current press-to-talk's
 *  lease before the next press-to-talk acquires its own (`speechInput.ts`): a re-arm inside that release would take
 *  the microphone from the press-to-talk being started. */
function _onHolderChange(): void {
  if (_state === 'off') return;
  const heldBy = _holderAboveWakeWord();
  if (heldBy !== null) {
    _park(heldBy); // BF-1099 (#2034 F255, F258): a holder above the wake word was granted
    return;
  }
  if (!_isParked()) return;
  queueMicrotask(() => {
    if (!_isParked() || _holderAboveWakeWord() !== null) return;
    _setState(_state === 'fallback-parked' ? 'fallback-armed' : 'armed');
    _startContinuousRecognition();
  });
}

/** BF-1099 (#2034 F255, F256): park under ``heldBy``; nothing listens for the wake phrase until the loop re-arms. A
 *  command being captured is dropped, not sent, and the parked state's detail says so until the re-arm. */
function _park(heldBy: string): void {
  const fallback = _state === 'fallback-armed' || _state === 'fallback-capturing' || _state === 'fallback-parked';
  const commandDropped = _state === 'capturing' || _state === 'fallback-capturing'
    || (_isParked() && _stateDetail.commandDropped === true);
  _clearCaptureState();
  _setState(fallback ? 'fallback-parked' : 'parked', commandDropped ? { heldBy, commandDropped } : { heldBy });
}
```

**WW-E8** (`:543-558`)

SEARCH:
```ts
function _cancelCapture(): void {
  if (_state !== 'capturing' && _state !== 'fallback-capturing') return;
  const isFallback = _state === 'fallback-capturing';
  if (_captureTimer) {
    clearTimeout(_captureTimer);
    _captureTimer = null;
  }
  if (_silenceTimer) {
    clearTimeout(_silenceTimer);
    _silenceTimer = null;
  }
  _captureBuffer = '';
  _wakeWordFired = false;
  _activeAgentCallsign = null;
  _setState(isFallback ? 'fallback-armed' : 'armed');
}
```
REPLACE:
```ts
function _cancelCapture(): void {
  if (_state !== 'capturing' && _state !== 'fallback-capturing') return;
  const isFallback = _state === 'fallback-capturing';
  _clearCaptureState();
  _setState(isFallback ? 'fallback-armed' : 'armed');
}

/** The capture's timers and buffer, cleared without committing (Escape; BF-1099's park). */
function _clearCaptureState(): void {
  if (_captureTimer) {
    clearTimeout(_captureTimer);
    _captureTimer = null;
  }
  if (_silenceTimer) {
    clearTimeout(_silenceTimer);
    _silenceTimer = null;
  }
  _captureBuffer = '';
  _wakeWordFired = false;
  _activeAgentCallsign = null;
}
```

**WW-E9** (`:612-619`)

SEARCH:
```ts
  _bargedIn = false;
  _onWake = null;
  _options = undefined;
  try {
    stopListening();
  } catch {
    // Tier-1 swallow: stopListening is best-effort during teardown.
  }
```
REPLACE:
```ts
  _bargedIn = false;
  _onWake = null;
  _options = undefined;
  if (_holderUnsubscribe) {
    _holderUnsubscribe();
    _holderUnsubscribe = null;
  }
  // BF-1099 (#2034): cancel the loop's own recognition only; another capture (a press-to-talk, a profile's browser
  // capture) is not the loop's to stop or flush.
  const listening = _listening;
  _listening = null;
  try {
    listening?.cancel();
  } catch {
    // Tier-1 swallow: cancelling the loop's own recognition is best-effort during teardown.
  }
```

### 3.2 `ui/src/components/WakeWordIndicator.tsx`

**IND-E1** (`:3-10`)

SEARCH:
```ts
 * Three visual states map to three system states. Captain MUST never be
 * uncertain about whether the mic is hot.
 *
 *   off              → dim dot, no glow, no animation        (mic cold)
 *   armed            → amber stroke, low glow, slow breathing (mic listening)
 *   capturing        → amber stroke, high glow, fast pulse    (mic capturing)
 *   fallback-*       → same visual as armed/capturing, plus a one-line
 *                      "Voice unavailable: <reason>" label.
```
REPLACE:
```ts
 * Each visual state maps to a system state. Captain MUST never be
 * uncertain about whether the mic is hot.
 *
 *   off              → dim dot, no glow, no animation        (mic cold)
 *   armed            → amber stroke, low glow, slow breathing (mic listening)
 *   capturing        → amber stroke, high glow, fast pulse    (mic capturing)
 *   fallback-armed, fallback-capturing → same visual as armed/capturing, plus a one-line
 *                      "Voice unavailable: <reason>" label.
 *   parked, fallback-parked → dim dot, no glow, no animation, and the label
 *                      "Wake word paused: <holder> has the microphone." (BF-1099)
```

**IND-E2** (`:29-33`)

SEARCH:
```ts
const _REASON_LABEL: Record<WakeFallbackReason, string> = {
  onnx_load_failed: 'ONNX runtime failed to load',
  mic_permission_denied: 'Microphone permission denied',
  speech_recognition_unavailable: 'Speech recognition not supported',
};
```
REPLACE:
```ts
const _REASON_LABEL: Record<WakeFallbackReason, string> = {
  onnx_load_failed: 'ONNX runtime failed to load',
  mic_permission_denied: 'Microphone permission denied',
  speech_recognition_unavailable: 'Speech recognition not supported',
};

/** BF-1095: a speech-arbiter holder as the HXI names it. BF-1099 moved it here from `IntentSurface.tsx`, so the main
 *  chat's pause notice and this indicator name a holder alike. */
export function micHolderLabel(holder: string): string {
  if (holder === 'conversation') return 'a conversation';
  if (holder === 'press_to_talk') return 'press-to-talk';
  return holder; // BF-1095: named as the arbiter knows it
}
```

**IND-E3** (`:51-53`)

SEARCH:
```ts
  const isCapturing =
    state === 'capturing' || state === 'fallback-capturing';
  const isArmed = state === 'armed' || state === 'fallback-armed';
```
REPLACE:
```ts
  const isCapturing =
    state === 'capturing' || state === 'fallback-capturing';
  const isArmed = state === 'armed' || state === 'fallback-armed';
  // BF-1099 (#2034 F255): parked under a holder above the wake word: dim, still, no outer ring, and labelled.
  const isParked = state === 'parked' || state === 'fallback-parked';
```

**IND-E4** (`:77-79`)

SEARCH:
```ts
  const label = detail.fallbackReason
    ? `Voice unavailable: ${_REASON_LABEL[detail.fallbackReason]}`
    : null;
```
REPLACE:
```ts
  const label = detail.fallbackReason
    ? `Voice unavailable: ${_REASON_LABEL[detail.fallbackReason]}`
    : null;

  // BF-1099 (#2034 F255, F256): the holder that has the microphone, and whether a command was dropped at the park.
  const parkedLabel = isParked
    ? `Wake word paused: ${micHolderLabel(detail.heldBy ?? 'another holder')} has the microphone.`
      + (detail.commandDropped ? ' The command after the wake phrase was not sent.' : '')
    : null;
```

**IND-E5** (`:130-137`)

SEARCH:
```tsx
      {label && (
        <span
          data-testid="wake-word-fallback-label"
          style={{ color: _LABEL, fontSize: 11 }}
        >
          {label}
        </span>
      )}
```
REPLACE:
```tsx
      {label && (
        <span
          data-testid="wake-word-fallback-label"
          style={{ color: _LABEL, fontSize: 11 }}
        >
          {label}
        </span>
      )}
      {parkedLabel && (
        <span
          data-testid="wake-word-parked-label"
          role="status"
          style={{ color: _LABEL, fontSize: 11 }}
        >
          {parkedLabel}
        </span>
      )}
```

### 3.3 `ui/src/components/IntentSurface.tsx`

**IS-E1** (`:27-28`)

SEARCH:
```ts
} from '../audio/wakeWord';
import { WakeWordIndicator } from './WakeWordIndicator';
```
REPLACE:
```ts
} from '../audio/wakeWord';
import { WakeWordIndicator, micHolderLabel } from './WakeWordIndicator';
```

**IS-E2** (`:47-57`)

SEARCH:
```ts
  return holder !== null && holder.priority > PRIORITY_WAKE_WORD ? holder.holder : null;
}

/** BF-1095: the holder as the pause notice names it. */
function micHolderLabel(holder: string): string {
  if (holder === 'conversation') return 'a conversation';
  if (holder === 'press_to_talk') return 'press-to-talk';
  return holder; // BF-1095: named as the arbiter knows it
}

/* ── spring easing ── */
```
REPLACE:
```ts
  return holder !== null && holder.priority > PRIORITY_WAKE_WORD ? holder.holder : null;
}

/* ── spring easing ── */
```

## 4. Tests

Two new files, written whole. **TL** = `ui/src/__tests__/wakeWord.park.bf1099.test.ts`: the real `speechInput` and arbiter, with a faked browser recognizer in the form of `speechInput.test.ts:23-42`. **TI** = `ui/src/__tests__/WakeWordIndicator.park.bf1099.test.tsx`: `speechInput` mocked as in `WakeWordIndicator.test.tsx:6-15`, the real arbiter. **Ten cases:** nine are red on the base, one is a green guard.

**What the fake proves.**
- **Surface:** it has the members `speechInput` uses (`speechInput.ts:23-34`). Results come in the shape its `onresult` reads (`:205-213`).
- **What it does not model:** a real recognizer's asynchronous `error('aborted')` and `end` after `abort`. `speechInput` detaches the handlers before `abort`, so those events cannot reach the loop.
- **Release when an assertion fails:** every case's live recognitions, leases and the loop are released in `afterEach`, which also runs after a failure.
- **Timers:** Vitest 4.1's fake timers leave `queueMicrotask` real. `await vi.advanceTimersByTimeAsync(...)` flushes it.

| Case | File | Base | The first assertion that fails on the base |
|---|---|---|---|
| L-R1 (F258) | TL | red | `currentHolder()` is null, not the wake word |
| L-R2 (F259) | TL | red | `currentHolder()` is null, not the wake word |
| L-P1 (F255) | TL | red | the state is `fallback-armed`, not `fallback-parked` |
| L-D1 (F256) | TL | red | `onWake` was called once |
| L-T1 (W3) | TL | red | `onResult` was called with "half a sentence" |
| L-G1 | TL | red | the state is `fallback-armed`, not `fallback-parked` |
| L-G2 (F255, F256) | TL | red | the detail is `{trigger}`, not `{heldBy: 'conversation', commandDropped: true}` |
| L-G3 | TL | green | (guard: teardown cancels its own recognition) |
| I-P1 (F255) | TI | red | `data-state` is `fallback-armed` |
| I-D1 (F256) | TI | red | `data-state` is `fallback-capturing` |

**T-L (new file `ui/src/__tests__/wakeWord.park.bf1099.test.ts`):**
```ts
// BF-1099 (#2034 F255, F256, F258, F259): the wake-word loop parks under a holder above it, visibly, drops a command
// being captured, re-arms after the holder releases, and its teardown stops only its own recognition.
// Real speechInput and arbiter; a faked browser recognizer.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => () => undefined),
}));

import {
  startWakeWordLoop,
  stopWakeWordLoop,
  getWakeWordState,
  _getStateDetail,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
import { startListening, stopListening } from '../audio/speechInput';
import {
  acquire,
  release,
  currentHolder,
  PRIORITY_CONVERSATION,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_WAKE_WORD,
  _resetForTests as _resetArbiter,
} from '../audio/speechRecognitionArbiter';

interface FakeRecognizer {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: unknown) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  onspeechend: (() => void) | null;
  start: ReturnType<typeof vi.fn>;
  abort: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
}

const recognizers: FakeRecognizer[] = [];

function fakeRecognizerClass() {
  // A regular function, so `new` works (speechInput.test.ts:24-27).
  return vi.fn(function () {
    const recognizer: FakeRecognizer = {
      continuous: false,
      interimResults: false,
      lang: '',
      onresult: null,
      onerror: null,
      onend: null,
      onspeechend: null,
      start: vi.fn(),
      abort: vi.fn(),
      stop: vi.fn(),
    };
    recognizers.push(recognizer);
    return recognizer;
  });
}

/** A final result, as the browser's recognizer delivers it to `onresult`. */
function hear(recognizer: FakeRecognizer, transcript: string): void {
  recognizer.onresult!({ results: { length: 1, 0: { 0: { transcript }, isFinal: true } } });
}

const WAKE = { holder: 'wake_word', priority: PRIORITY_WAKE_WORD };
const PTT = { holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK };
const CONVERSATION = { holder: 'conversation', priority: PRIORITY_CONVERSATION };

describe('BF-1099 the wake-word loop under a holder above it', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    vi.useFakeTimers();
  });
  afterEach(() => {
    // Runs after a failed assertion too: the loop, the live recognition and every lease are released here.
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('L-R1: a press-to-talk start that replaces the loop\'s recognition re-arms the loop when the press-to-talk ends (#2034 F258)', async () => {
    await startWakeWordLoop(() => undefined);
    // Premise: the loop listens through the first recognizer and holds the wake-word lease.
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(recognizers).toHaveLength(1);
    expect(currentHolder()).toEqual(WAKE);
    const onResult = vi.fn();
    startListening(onResult); // the main chat's microphone button (IntentSurface.tsx), press-to-talk priority
    // Premise: speechInput replaced the loop's recognition (aborted, detached), and press-to-talk holds the microphone.
    expect(recognizers).toHaveLength(2);
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(recognizers[0].onresult).toBeNull();
    expect(currentHolder()).toEqual(PTT);
    // The press-to-talk hears its sentence and its single-shot session ends.
    hear(recognizers[1], 'status report');
    recognizers[1].onend!();
    expect(onResult).toHaveBeenCalledExactlyOnceWith('status report');
    await vi.advanceTimersByTimeAsync(1000); // four times the base's 250 ms poll
    // On the base: no holder and no third recognizer, while the state reads armed.
    expect(currentHolder()).toEqual(WAKE);
    expect(recognizers).toHaveLength(3);
    expect(recognizers[2].start).toHaveBeenCalledTimes(1);
    expect(getWakeWordState()).toBe('fallback-armed');
    // The new recognition feeds the loop.
    hear(recognizers[2], 'computer what is the time');
    expect(getWakeWordState()).toBe('fallback-capturing');
  });

  it('L-R2: a loop started while a conversation holds the microphone arms after the release (#2034 F259)', async () => {
    const conversation = acquire({ ...CONVERSATION });
    expect(conversation).not.toBeNull();
    await startWakeWordLoop(() => undefined);
    // Premise: the loop did not take the microphone.
    expect(recognizers).toHaveLength(0);
    expect(currentHolder()).toEqual(CONVERSATION);
    release(conversation!);
    await vi.advanceTimersByTimeAsync(1000);
    // On the base: nothing ever arms.
    expect(currentHolder()).toEqual(WAKE);
    expect(recognizers).toHaveLength(1);
    hear(recognizers[0], 'computer what is the time');
    expect(getWakeWordState()).toBe('fallback-capturing');
  });

  it('L-P1: a conversation that preempts the loop parks it under the conversation\'s name, and the release re-arms it on a microtask (#2034 F255)', async () => {
    await startWakeWordLoop(() => undefined);
    expect(recognizers).toHaveLength(1);
    const conversation = acquire({ ...CONVERSATION });
    // Premise: the arbiter preempted the loop's lease and speechInput aborted its recognition.
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(currentHolder()).toEqual(CONVERSATION);
    // On the base: the state stays fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('fallback-parked');
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation' });
    release(conversation!);
    expect(getWakeWordState()).toBe('fallback-parked'); // the re-arm waits for a microtask
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({});
    expect(currentHolder()).toEqual(WAKE);
    expect(recognizers).toHaveLength(2);
  });

  it('L-D1: a command being captured when a conversation preempts the loop is not sent, and the parked state says so (#2034 F256)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake);
    hear(recognizers[0], 'computer open the pod bay');
    // Premise: the wake phrase reached the loop through speechInput; the command is being captured.
    expect(getWakeWordState()).toBe('fallback-capturing');
    const conversation = acquire({ ...CONVERSATION });
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(11000); // past the silence (1.5 s) and maximum (10 s) timers
    // On the base: the silence timer sends "open the pod bay" to the main chat.
    expect(onWake).not.toHaveBeenCalled();
    expect(getWakeWordState()).toBe('fallback-parked');
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true });
    release(conversation!);
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({});
    expect(onWake).not.toHaveBeenCalled();
  });

  it('L-T1: stopping the loop leaves another capture listening and unflushed', async () => {
    await startWakeWordLoop(() => undefined);
    const onResult = vi.fn();
    const onEnd = vi.fn();
    // A profile's browser capture (ProfileChatTab.tsx): continuous, with a 1.5 s end-of-speech gap.
    startListening(onResult, onEnd, undefined, { continuous: true, interimResults: true, endOfSpeechGapMs: 1500 });
    hear(recognizers[1], 'half a sentence');
    // Premise: the capture holds the microphone and keeps its words until its gap ends.
    expect(currentHolder()).toEqual(PTT);
    expect(onResult).not.toHaveBeenCalled();
    stopWakeWordLoop(); // what IntentSurface's effect cleanup does
    // On the base: the teardown stops whatever listens, so the half sentence is delivered now.
    expect(onResult).not.toHaveBeenCalled();
    expect(recognizers[1].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(PTT);
    expect(getWakeWordState()).toBe('off');
    hear(recognizers[1], 'and the rest');
    await vi.advanceTimersByTimeAsync(1500);
    expect(onResult).toHaveBeenCalledExactlyOnceWith('half a sentence and the rest');
    expect(onEnd).not.toHaveBeenCalled();
  });

  it('L-G1: a press-to-talk that replaces another press-to-talk while the loop is parked keeps the microphone', async () => {
    await startWakeWordLoop(() => undefined);
    startListening(vi.fn());
    expect(currentHolder()).toEqual(PTT);
    // Premise: the first press-to-talk replaced the loop's recognition, and the loop is parked under it.
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(getWakeWordState()).toBe('fallback-parked');
    const second = vi.fn();
    startListening(second); // e.g. a profile's browser capture started while the main chat's button listens
    await vi.advanceTimersByTimeAsync(1000);
    // Premise: the second press-to-talk's recognizer started and replaced the first.
    expect(recognizers).toHaveLength(3);
    expect(recognizers[1].abort).toHaveBeenCalledTimes(1);
    // The guard: the loop did not take the microphone back between the two, and it is still parked.
    expect(recognizers[2].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(PTT);
    expect(getWakeWordState()).toBe('fallback-parked');
    hear(recognizers[2], 'second sentence');
    expect(second).toHaveBeenCalledExactlyOnceWith('second sentence');
  });

  it('L-G2: a press-to-talk that preempts the conversation the loop is parked under renames the holder and keeps the dropped-command notice (#2034 F255, F256)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake);
    hear(recognizers[0], 'computer open the pod bay');
    // Premise: the wake phrase reached the loop through speechInput; the command is being captured.
    expect(getWakeWordState()).toBe('fallback-capturing');
    const conversation = acquire({ ...CONVERSATION });
    expect(conversation).not.toBeNull();
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    // On the base: the detail is still the capture's, while nothing listens.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true });
    const onResult = vi.fn();
    startListening(onResult);
    // Premise: press-to-talk preempted the conversation.
    expect(currentHolder()).toEqual(PTT);
    expect(getWakeWordState()).toBe('fallback-parked');
    expect(_getStateDetail()).toEqual({ heldBy: 'press_to_talk', commandDropped: true });
    hear(recognizers[1], 'one sentence');
    recognizers[1].onend!();
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({});
    expect(currentHolder()).toEqual(WAKE);
    expect(onWake).not.toHaveBeenCalled();
  });

  it('L-G3: stopping the loop stops its own recognition, frees the microphone, and a later release re-arms nothing', async () => {
    await startWakeWordLoop(() => undefined);
    expect(currentHolder()).toEqual(WAKE);
    stopWakeWordLoop();
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(currentHolder()).toBeNull();
    expect(getWakeWordState()).toBe('off');
    const conversation = acquire({ ...CONVERSATION });
    release(conversation!);
    await vi.advanceTimersByTimeAsync(1000);
    expect(recognizers).toHaveLength(1);
    expect(getWakeWordState()).toBe('off');
  });
});
```

**T-I (new file `ui/src/__tests__/WakeWordIndicator.park.bf1099.test.tsx`):**
```tsx
// BF-1099 (#2034 F255, F256): the indicator shows the loop parked under a holder above it, and a dropped command.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, act, cleanup } from '@testing-library/react';

vi.mock('../audio/speechInput', () => ({
  startListening: vi.fn(),
  stopListening: vi.fn(),
  isSpeechRecognitionSupported: vi.fn(() => true),
}));
vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => () => undefined),
}));

import { WakeWordIndicator } from '../components/WakeWordIndicator';
import {
  startWakeWordLoop,
  _simulateWakeFire,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
import {
  acquire,
  release,
  PRIORITY_CONVERSATION,
  PRIORITY_PRESS_TO_TALK,
  _resetForTests as _resetArbiter,
  type Lease,
} from '../audio/speechRecognitionArbiter';

const indicator = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-indicator"]');
const parkedLabel = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-parked-label"]');

describe('BF-1099 the wake-word indicator while the loop is parked', () => {
  beforeEach(() => {
    _resetWakeWord();
    _resetArbiter();
  });
  afterEach(() => {
    // Runs after a failed assertion too: the loop, its timers and every lease are released here.
    cleanup();
    _resetWakeWord();
    _resetArbiter();
  });

  it('I-P1: parked under a conversation shows a still dim dot and the holder\'s name; the release re-arms it (#2034 F255)', async () => {
    const conversation = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(conversation).not.toBeNull();
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    // On the base: the indicator shows the loop armed (outer ring, breathing) while it does not listen.
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-parked');
    expect(parkedLabel(container)?.textContent).toBe('Wake word paused: a conversation has the microphone.');
    expect(container.querySelectorAll('circle')).toHaveLength(1);
    await act(async () => {
      release(conversation!);
      await Promise.resolve();
    });
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    expect(parkedLabel(container)).toBeNull();
    expect(container.querySelectorAll('circle')).toHaveLength(2);
  });

  it('I-D1: a command dropped at the park is said after the holder\'s name (#2034 F256)', async () => {
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
      _simulateWakeFire({ trigger: 'computer', cleanedText: 'open the pod bay' });
    });
    // Premise: the loop is capturing a command.
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-capturing');
    let lease: Lease | null = null;
    act(() => {
      lease = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    });
    expect(lease).not.toBeNull();
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-parked');
    expect(parkedLabel(container)?.textContent).toBe(
      'Wake word paused: press-to-talk has the microphone. The command after the wake phrase was not sent.',
    );
  });
});
```

**Green guards (existing files, unchanged):** the files of Run A and Run B (§7) other than TL and TI. BF-1095's notice text is pinned at `IntentSurface.audioRender.test.tsx:320-321` and `:404-405`; `_cancelCapture`'s Escape path by `wakeWord.escape.test.ts`.

## 5. Enumeration (for the reviewer)

- **`startListening`'s production callers:** `wakeWord.ts:334`, `IntentSurface.tsx:2544`, `ProfileChatTab.tsx:3368` (§15).
- **`startWakeWordLoop`'s production caller:** `IntentSurface.tsx:319` only (Absence row 5).
- **Readers of `WakeWordState` values in production:** `wakeWord.ts`, `IntentSurface.tsx:598-602` (Escape: capturing only), `WakeWordIndicator.tsx` (Absence row 6).
- **Mocks:** Absence row 4.
- **Readers as text** (`Grep "import\.meta\.glob|\?raw['\"]|readFileSync" ui/src`):
  - `wakeWord.lazyLoad.test.ts:5`, `:26-31` matches only the `onnxruntime-web` import lines, which §3 leaves alone.
  - `singleEntry.guard.ad1308.test.ts:9-11`, `:17-18` matches `openAgentProfile|openGroupChatThread|openWardRoom`, which §3 does not write.
- **The cap-culprit file:** `IntentSurface.tsx` changes only by IS-E1 and IS-E2.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and the sha256 of each mutated file; this is the campaign of record.

**Files:** `wake` = `wakeWord.ts`; `ind` = `WakeWordIndicator.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| W1 | wake | `  queueMicrotask(() => {` | `  ((rearm: () => void) => rearm())(() => {` | L-G1, L-P1 (TL) |
| W2 | wake | `  _holderUnsubscribe = _arbiterOnHolderChange(_onHolderChange);` | (empty) | L-R1 (TL) |
| W3 | wake | `    _park(heldBy); // BF-1099 (#2034 F259): parked at the start` | (empty) | L-R2 (TL) |
| W4 | wake | `  _setState(fallback ? 'fallback-parked' : 'parked', commandDropped ? { heldBy, commandDropped } : { heldBy });` | `  _setState(fallback ? 'fallback-parked' : 'parked', { heldBy });` | L-D1 (TL) |
| W5 | wake | `    if (!_isParked() \|\| _holderAboveWakeWord() !== null) return;` | `    if (_isParked() \|\| _holderAboveWakeWord() !== null) return;` | L-P1 (TL) |
| W6 | wake | `    listening?.cancel();` | (empty) | L-G3 (TL) |
| W7 | wake | `    _park(heldBy); // BF-1099 (#2034 F255, F258): a holder above the wake word was granted` | (empty) | L-P1 (TL) |
| W8 | wake | `    \|\| (_isParked() && _stateDetail.commandDropped === true);` | `    \|\| false;` | L-G2 (TL) |
| I1 | ind | `  const isParked = state === 'parked' \|\| state === 'fallback-parked';` | `  const isParked = false;` | I-P1 (TI) |
| I2 | ind | `      + (detail.commandDropped ? ' The command after the wake phrase was not sent.' : '')` | `      + ''` | I-D1 (TI) |

- Totals: 10 rows (8 wake, 2 ind).
- The `\|` in the table is markdown escaping; the text has a bare `|`.
- Do not add a mutant that removes the re-arm's `_setState` line.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run M1 (2 files):** TL, TI.

**Run A (12 files):**
- `src/__tests__/wakeWord.park.bf1099.test.ts`
- `src/__tests__/WakeWordIndicator.park.bf1099.test.tsx`
- `src/__tests__/wakeWord.stateMachine.test.ts`
- `src/__tests__/wakeWord.escape.test.ts`
- `src/__tests__/wakeWord.fallback.test.ts`
- `src/__tests__/wakeWord.bargeIn.test.ts`
- `src/__tests__/wakeWord.perAgent.test.ts`
- `src/audio/__tests__/wakeWord.micPermission.test.ts`
- `src/__tests__/wakeWord.lazyLoad.test.ts`
- `src/__tests__/WakeWordIndicator.test.tsx`
- `src/__tests__/speechInput.test.ts`
- `src/__tests__/IntentSurface.audioRender.test.tsx`

**Run B (3 files):**
- `src/__tests__/IntentSurface.engage.test.tsx`
- `src/audio/__tests__/speechRecognitionArbiter.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TL and TI (stage `tests`), then apply §3's blocks (stage `final`), each SEARCH matched once on the working-tree (CRLF) form; check each §6 `old` once in stage `final` | the base tree; the five files' sha256 per stage |
| M1 | Builder | T-L, T-I | Write the two files on the base; run Run M1. §4's table must hold; a departure from it is a hard stop. | each case's result and its first failing assertion; the two files' sha256 against stage `tests` |
| M2 | Builder | WW-E1 to WW-E9, IND-E1 to IND-E5, IS-E1, IS-E2 | Run A, then Run B: all green | each run's counts and warning lines; the three production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
- **Re-runs:** if a mutated file's sha256 changes after the campaign, rerun that file's rows. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- **`speechInput.ts`, `speechRecognitionArbiter.ts`, `conversationController.ts`, `ProfileChatTab.tsx`:** the priorities, grant, queue and preemption are unchanged.
- **IntentSurface's wake-word effect and its dependencies** (`:267-324`); BF-1095's notice, its yield and `micHolderAboveWakeWord`.
- **Wake detection, routing, Escape, the barge-in suppression, the microphone-permission states.**
- **The fallback label's text.**
- **The server and every file under `src/`.**

## 9. Follow-ups

**Settled here:** #2034 F255, F256, F258, F259 (repaired); W3, the loop's teardown stopping another capture (found while drafting, repaired).

**Considered, deferred (the orchestrator records each on #2034 as a new item after a duplicate search; §11 step 8; the PR lists them):**
- **The loop restarts on every replacement of the store's agents map.** The effect depends on `agentsMap` (`IntentSurface.tsx:324`), and `agent_state` and `trust_update` replace the Map (`useStore.ts:3647`, `:3685`).
  - Each restart drops a command being captured, with no notice, and turns the indicator off and on.
  - A second restart during the asynchronous start (`wakeWord.ts:213-248`) races the first.
  - The next wave on #2034.
- **The fallback label.** "Voice unavailable: ONNX runtime failed to load" shows while the loop works in fallback mode. It disappears at the first capture or park, because each state change replaces the detail (`wakeWord.ts:425-427`, `:540`, §3's `_park`).
- **A recognition that fails to start leaves the loop armed.** If the recognizer's constructor or `start()` throws, `speechInput` cancels the invocation and reports the message (`speechInput.ts:250-254`). The loop treats that message as transient (`wakeWord.ts:343-361`), so its state stays armed with nothing listening.

**Stated limits (not deferred):**
- The browser recognizer's own restart timing is the Captain's check (§12).
- With offline speech-to-text and wake-word mode on, BF-1095's notice and this label both show while a holder has the microphone. They describe two captures.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1099 (#2034 F255, F256, F258, F259, and W3 found while drafting), UI only. The wake-word loop follows the speech arbiter's holder. It parks, visibly, while a holder above the wake word has the microphone, drops a command it was capturing at the park, and re-arms on a microtask after the release. Its teardown cancels only its own recognition. `micHolderLabel` moves from `IntentSurface.tsx` to `WakeWordIndicator.tsx`. Contract: `prompts/bf-1099-wake-word-loop-parks-visibly.md`, section 2.
>
> **Verify these properties:**
> 1. The loop is `parked` or `fallback-parked` while a holder above `PRIORITY_WAKE_WORD` holds the microphone. This includes a start under such a holder, a preemption, and a press-to-talk start that replaces the loop's recognition. `heldBy` follows the current holder (L-P1, L-G2).
> 2. The re-arm runs on a microtask, only while the loop is still parked and no such holder has the microphone. It never cancels a press-to-talk that replaces another press-to-talk (L-G1, L-P1). No path leaves the loop parked through its own grant.
> 3. A command being captured at a park never reaches `onWake`. The parked detail carries `commandDropped: true` until the re-arm, and the indicator says so (L-D1, I-D1).
> 4. The loop's teardown unsubscribes from the arbiter and cancels only the loop's own handle. Another capture keeps listening and is not flushed (L-T1, L-G3).
> 5. While parked the indicator shows a dim dot with no outer ring and the label of §2.5. Re-armed, it shows the armed visual with no parked label. BF-1095's notice text is unchanged (I-P1, `IntentSurface.audioRender.test.tsx`).
> 6. Each new case asserts its premise first, its title starts with its case id, and every recognition and lease it holds is released in `afterEach`.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1099 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1099 (<date>), #2034 -- the wake-word loop shows its pause under press-to-talk or a conversation, drops a command cut by it, and listens again after.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F255, F256, F258 and F259 of #2034 repaired; the loop's teardown no longer stops another capture";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1099 -- the wake-word loop parks visibly under press-to-talk or a conversation, drops a command cut by it, and re-arms after the release (`<date>`, #2034 F255, F256, F258, F259)
   - **The rule.** The wake-word loop is parked while a speech-arbiter holder above PRIORITY_WAKE_WORD has the microphone (BF-318's rule). It learns this from the arbiter's holder observer (BF-1095), not from its own preemption hook. It parks at the grant of such a holder, whether that holder preempted its lease or a press-to-talk start replaced its recognition, and when it starts or re-arms under one. It re-arms on a microtask after a notification that shows no such holder, if it is still parked then and no such holder has the microphone. A command being captured at the park is dropped, not sent. The indicator shows the park as a still, dim dot with "Wake word paused: `<holder>` has the microphone." and, after a drop, "The command after the wake phrase was not sent." The loop's teardown cancels only its own recognition.
   - **Why.** #2034: a press-to-talk start left the loop armed with nothing listening (F258); a loop started under a holder never armed (F259); the park showed as armed (F255); a command cut by a preemption was still sent (F256); the loop's teardown stopped and flushed another capture.
   - **Not covered.** The loop's restart on every change of the agents map; the fallback label; a recognition that fails to start (recorded on #2034).
   - **Rejected.** Telling a replaced recognition's owner from speechInput; the 250 ms poll; queuing the wake word in the arbiter; a park detail on the armed state; delivering the cut command.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. No Speech and voice row is overdue on 2026-12-21 (interval 180 days; last reviewed 2026-11-29 to 2026-12-19), and none was examined.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1099 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - In the comments that hold F255 and F256 (BF-1095's follow-up) and F258 and F259, change each `- [ ]` to `- [x]` in place. Add: `  - Done: repaired by BF-1099 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1099-wake-word-loop-parks-visibly.md.`
   - File W3 as a new item, already checked, with the same Done line. File §9's three deferrals as new items, numbered after #2034's highest item id, after a duplicate search, under its filing policy.

## 12. PR text rules and the live check

**Title:** `HXI voice: hands-free listening shows when it pauses for press-to-talk or a conversation, and listens again after` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect:
  - the loop follows the arbiter's holder observer;
  - a command cut by a preemption is dropped, visibly (section 2.4);
  - the loop's teardown stops only its own recognition.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: §9's deferrals, as recorded on #2034.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**The live check (the Captain's actions, after the merge).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge: the main chat's microphone button shows only where browser speech recognition exists (`IntentSurface.tsx:2535`). The HXI's microphone permission is granted.
3. Wake-word listening on: Bridge, Environment, the toggle titled 'Enable wake-word listening ("Computer…")' (`BridgeEnvironment.tsx:265`).
4. **Part A:** offline speech-to-text off (`cognitive.offline_stt_enabled` false).
5. **Part B:** offline speech-to-text on, with prerequisites 2 to 4 and 6 of BF-1095's live check (`prompts/bf-1095-main-chat-yields-the-microphone.md`, §12). Conversation mode needs the local speech model.

The indicator sits at the bottom right of the main chat. At first it may also show "Voice unavailable: ONNX runtime failed to load". That label goes away after the first capture or pause, as it does today after a capture; it is §9's second item.

Steps, Part A:
1. Say "Computer, what time is it." Expected: the amber ring breathes, pulses with "→ computer", and the question is sent in the main chat.
2. Click the main chat's microphone button. Expected: the dot turns dim and still, with "Wake word paused: press-to-talk has the microphone." Say "Status report." Expected: it is sent. The amber breathing ring returns and the label goes.
3. Say "Computer, what time is it." again. Expected: it is sent.
4. Say "Computer, open the pod bay doors". When the indicator pulses with "→ computer", click the microphone button within a second. Expected: "Wake word paused: press-to-talk has the microphone. The command after the wake phrase was not sent." and nothing is sent in the main chat. Let the button stop.

Steps, Part B:
5. In Ezri's chat, right-click the microphone and pick **Conversation mode**. Expected: "Wake word paused: a conversation has the microphone." BF-1095's top notice shows too.
6. Toggle wake-word listening off and on (prerequisite 3) while Conversation mode stays on. Expected: the indicator comes back paused with the same label, not breathing.
7. Turn Conversation mode off. Expected: the amber breathing ring returns. Say "Computer, what time is it." Expected: it is sent.
8. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 7 as expected | BF-1099 holds |
| Step 1: nothing sent | check prerequisites 2 and 3; until step 1 holds, the steps say nothing about this change |
| Steps 2, 4, 5, 6: the ring keeps breathing | defect |
| Step 3 or 7: the question is not sent | defect |
| Step 4: the command is sent | defect; if the click came after the pulse ended, the command was already committed, so repeat with an earlier click |
| Step 5: no paused label but BF-1095's notice shows | defect |

**Without the Captain:** the orchestrator can run the same states in Playwright against a worktree build.
- Serve it with `npx vite preview`; its proxy defaults to `server.proxy` (`vite.config.ts:8-14`).
- Use Chromium launched with `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream` and the microphone granted.
- Install a fake `window.SpeechRecognition` with `page.addInitScript`.
- Stub `POST /api/chat` (`IntentSurface.tsx:928`) with `page.route`, so no command reaches the vessel.

Only the Captain's voice and microphone show Chrome's real recognizer restarting after an abort and its timing of final results.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the 3 production files, the 2 §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1099 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [Android, "Respecting Audio Focus"](https://android-developers.googleblog.com/2013/08/respecting-audio-focus.html?hl=fi) and [Manage audio focus](https://developer.android.com/media/optimize/audio-focus). On a transient loss an app suspends its use of audio until focus returns, and records that the loss was transient. **Absorbed:** a park is its own state, not off, and the loop re-arms when it observes the holder's release.
- [Vitest `vi.useFakeTimers`](https://vitest.dev/api/vi.html): `queueMicrotask` is not faked by default. **Used** in §4.
- [MDN `SpeechRecognition.abort()`](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/abort): the page does not say which events follow `abort`. `speechInput` detaches the handlers before `abort`, so the fake leaves them out.
- [Home Assistant Assist pipeline](https://www.home-assistant.io/integrations/assist_pipeline/): no documented behaviour for wake-word detection while another stream holds the microphone. Considered; nothing to adopt.
- `docs/research/reference-projects.md`, judged on 2026-12-21: no Speech and voice row is overdue.
- Internal: BF-318 (the arbiter; the wake word yields), BF-1095 (`onHolderChange`; the drop at a grant), #683 (BF-318's original race).
- Blind spots settled: a press-to-talk replacing a press-to-talk while parked (L-G1); a holder change while parked (L-G2); the teardown's reach into another capture (L-T1). Deferred: §9.

## 15. Verified Against Codebase (2026-12-21 at tree `69343d7e2c29a0cc311a6e9e91908c539f672da2`)

```
git diff --stat 0a9c0a363 HEAD -- ui/src/audio ui/src/components/IntentSurface.tsx ui/src/components/WakeWordIndicator.tsx ui/src/__tests__   (nothing)
git ls-tree HEAD <files>
  885a41214ec5dbca23e80e5899bb495841c0d6db ui/src/audio/wakeWord.ts
  609607f73eaacac2503765ebd7691d83f5dc7a75 ui/src/audio/speechInput.ts
  69aa290afa3d96b3ede4f77ad0ef9421629e8fcb ui/src/audio/speechRecognitionArbiter.ts
  42903f903504238c4437d78b840be50f66b8b5ad ui/src/components/WakeWordIndicator.tsx
  a28f3d45c62ef65e6ca57b408d69c731d2de94b5 ui/src/components/IntentSurface.tsx
  94f8d0c82fde47ac6c14deb6155e2155a040a654 ui/src/__tests__/WakeWordIndicator.test.tsx
  617cf3f9f8adc49e78149a53e8908dc53e2d6e03 ui/src/__tests__/IntentSurface.audioRender.test.tsx
wakeWord.ts (Read, whole): 16-24 imports; 35-40 WakeWordState; 93-97 detail; 121-134 state; 162-254 start (186-193, 253); 325-379 _startContinuousRecognition (330-333, 334, 343-361, 369-376); 381-399 poll; 401-439 ingest (425-427); 479-491 timers; 501-541 commit (540); 543-558 _cancelCapture; 573-586 _setState; 588-626 _teardown (615-619); 671-674; 677-679 _getStateDetail; 682-690 _resetForTests
speechInput.ts (Read, whole): 23-34 instance; 41 activeListening; 43-45 ListeningHandle; 85-103 startListening (97-101); 128-148 acquire (141-146); 150-166 cancel; 168-175 stopAndFlush; 183-188 detach; 190-255 spawn (205-229, 238-248, 250-254); 258-260 stopListening
speechRecognitionArbiter.ts (Read, whole): 21-24, 29-31 priorities; 86-106 acquire; 110-129 release (128); 132-135 currentHolder; 142-145 onHolderChange; 148-155 _resetForTests; 158-171 _grantSync (169); 191-196 _preemptActive
WakeWordIndicator.tsx (Read, whole): 3-10; 29-33; 51-57; 59-75; 77-79; 118-120; 130-137
IntentSurface.tsx (Read): 17-28 imports; 43-55; 105 agentsMap; 137-151 BF-1095 observer; 267-324 loop effect (319, 322, 324); 337-365; 593-602 Escape; 928 POST /api/chat; 1015-1068 indicator and notice (1046, 1066); 2535-2556 press-to-talk (2544, 2554)
conversationController.ts (Read): 417-450 acquire (436-449)
ProfileChatTab.tsx (Read): 3367-3391 startBrowserCapture (3369-3375, 3387)
useStore.ts (Read): 3644-3679 agent_state (3647); 3681-3693 trust_update (3685)
wakeWord.router.ts (Grep): 11 STATIC_WAKE_PHRASES = ['computer']
BridgeEnvironment.tsx (Grep): 265 the toggle's title
vite.config.ts (Read): 8-14 server.proxy
ui/tsconfig.json (grep): 5 lib ES2020, DOM; 15 noUnusedLocals false
ui/package.json (grep): 46 vitest 4.1.12
speechInput.test.ts (Read): 23-42 fake class; 257-271 hooks; 312-325
WakeWordIndicator.test.tsx (Read, whole): 6-15 mocks
wakeWord.stateMachine.test.ts (Read): 14-33
wakeWord.micPermission.test.ts (Read): 7-61
IntentSurface.audioRender.test.tsx (Read): 77-78 spies; (Grep) 320-321, 404-405 notice text
IntentSurface.engage.test.tsx (Read): 16-25 the wakeWord mock
wakeWord.lazyLoad.test.ts (Read, whole): 5, 26-31
singleEntry.guard.ad1308.test.ts (Read): 9-11, 17-18
Grep "^let _activeAgentCallsign|^  _options = undefined;|^  // Subscribe to TTS lifecycle|^function _cancelCapture|BF-318 — wake-word yields|^  const holder = _arbiterCurrentHolder\(\);|^export interface WakeWordStateDetail|^export type WakeWordState =" wakeWord.ts   (each once: 133, 614, 186, 543, 366, 330, 93, 35)
Grep IntentSurface.tsx "from '\.\./audio/wakeWord';|spring easing|PRIORITY_WAKE_WORD \? holder\.holder : null;"   (27, 57, 47)
Grep WakeWordIndicator.tsx "const label = detail\.fallbackReason|wake-word-fallback-label|const isCapturing =|Three visual states|fallback-\*"   (77, 132, 51, 3, 9)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   (2026-12-21): CEILING AD-1433; NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-1(09[6-9]|1[0-9][0-9])" | grep -v -E "BF-109[68]$"   (BF-1097 only)
git log --all --format=%s | grep -c -E "BF-1096|BF-1098"   (4)
gh issue list --state all --search "in:title BF-1099"   ([]); the BF-1096 to BF-1101 title search printed #2214 (BF-1096) only
prompts/bf-1*.md (Glob): up to bf-1098; roadmap.md (Grep "BF-1(099|1[0-9][0-9])\b"): nothing
git log origin/main --since="3 days ago" -- ui/src/components/IntentSurface.tsx ui/src/audio/wakeWord.ts ui/src/audio/speechInput.ts ui/src/components/WakeWordIndicator.tsx   (BF-1090 and BF-1095 commits only)
gh pr list --state open   (#2220 only)
```

### Absence Verified (2026-12-21, tree `69343d7e2`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 2 | The poll's names live only in `wakeWord.ts` | `Grep "_scheduleRearmAfterRelease\|_rearmPoll\|_maybeRearmAfterRelease" . --glob "!prompts/**" -l` | `ui/src/audio/wakeWord.ts` | yes |
| 3 | No test asserts that the loop calls `stopListening` | `Grep "stopListening\)?\.(toHaveBeenCalled\|mock)\|expect\(stopListening" ui/src` | `ProfileChatTabVoice.test.tsx:187` (`stopListeningMock`, a profile case) | yes |
| 4 | Nothing mocks the arbiter or `WakeWordIndicator` | `Grep "vi\.mock\([^)]*(WakeWordIndicator\|/wakeWord\|/speechRecognitionArbiter\|/speechInput)['\"]" ui/src` | `wakeWord`: `MicPermissionHint.test.tsx:10`, `useMeetingMic.test.tsx:35`, `IntentSurface.engage.test.tsx:16`; the rest mock `speechInput` | yes |
| 5 | `startWakeWordLoop` has one production caller | `Grep "startWakeWordLoop\(" ui/src --glob "!**/*.test.*"` | `wakeWord.ts:162` (definition), `IntentSurface.tsx:319` | yes |
| 6 | Production readers of the state values are three files | `Grep "fallback-armed\|'capturing'\|getWakeWordState\|onWakeWordState\|isWakeWordActive\|WakeWordState\b" ui/src --count` | non-test: `wakeWord.ts`, `IntentSurface.tsx`, `WakeWordIndicator.tsx` | yes |
| 7 | `micHolderLabel` is defined and used only in `IntentSurface.tsx` | `Grep "has the microphone\|micHolderLabel\|stt-main-chat-yielded" ui/src` | `IntentSurface.tsx:51`, `:1066` for the name | yes |
| 8 | The real loop runs in no IntentSurface render test | `Grep "wakeWordEnabled: true" ui/src -l`, then each file | `audioRender` spies `startWakeWordLoop` (`:77`); `engage` mocks the module (`:16`); `BridgeEnvironmentFeed.ad1202.test.tsx` names no IntentSurface or wakeWord import | yes |
| 9 | No issue covers W3 or §9's first deferral | `gh search issues "wake word loop restart agentsMap"`, `"stopListening wake word teardown"`, `"wake word restarts every agent state"` | `[]` each | yes |

## Build notes

Written at M3 on 2026-12-21 from the tree at `67096300c` (branch `fix/bf-1099-wake-word-loop-parks-visibly-20261221`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's; the figures below are measurements, each labelled with its command and tree. The contract is the Architect's ranking and draft of 2026-12-21 (after BF-1098's merge). Before the build the orchestrator found prose defects in the draft (a census of the mocks of `wakeWord` that missed a third one, an Absence row whose claim the identifier `heldBy` contradicts, a section 8 bullet that section 9 contradicts, a consequence sentence nothing checks, and a false sentence of the Architect's own), and the Architect corrected it with five pairs, applied before the contract was saved. Review round 1 found eleven findings and no defect in the production code: nine in the contract's text and two gaps in the new test file; the Architect repaired them with 27 pairs and two revised cases, and round 2 re-reviewed that delta and found them resolved and one more finding in the contract's live-check wording, repaired with one deletion and re-reviewed in round 3: `READY`, `Size findings: 0` and no finding.

### What was built

- `9e5f0f876` BF-1099: the build prompt (the wake-word loop shows its pause under press-to-talk or a conversation, drops a command cut by it, listens again after the release, and stops only its own recognition)
- `2b1c0b2a6` BF-1099, M1: the two new test files (red first on the base)
- `80e373ef9` BF-1099, M2: the wake-word loop follows the arbiter's holder, parks visibly, re-arms on a microtask and cancels only its own recognition (candidate c1, reviewed in round 1)
- `e28c36553` BF-1099: the contract after round 1 (the Architect's 27 pairs on the findings R1 to R11)
- `7bbf616b7` BF-1099: the two repaired cases of the new test file (L-G1 asserts its parked premise, L-G2 keeps the dropped-command notice across a holder rename)
- `6f02716a0` Merge origin/main into the branch (the main lane's #2221, BF-1096: no file of this branch and no file under `ui/`)
- `67096300c` BF-1099: the contract after round 2 (the Architect's pair on the finding R12)

The base of this change is `a107af5dd` (the merge of #2220 into `origin/main`). `git diff --numstat a107af5dd 6f02716a0 -- ui` (449 insertions, 46 deletions; the `ui` tree is `134bf295a7d7dbdaaa751b8bec0a0438586f201a` at c2 and after the merge of `origin/main`):

```
84	0	ui/src/__tests__/WakeWordIndicator.park.bf1099.test.tsx
257	0	ui/src/__tests__/wakeWord.park.bf1099.test.ts
78	36	ui/src/audio/wakeWord.ts
1	8	ui/src/components/IntentSurface.tsx
29	2	ui/src/components/WakeWordIndicator.tsx
```

The three production files are the contract's 16 blocks (WW-E1 to WW-E9 in `wakeWord.ts`; IND-E1 to IND-E5 in `WakeWordIndicator.tsx`; IS-E1 and IS-E2 in `IntentSurface.tsx`) and the two test files are its two whole-file blocks (T-L and T-I). The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied the 16 blocks to the base's files in memory (each SEARCH once at its step; each `old` line of section 6 once) and emitted the expected files, for the draft, for the contract as saved after the first corrections and again after round 1's repair (the three production files' hashes are identical in all three emissions); its companion `emit_newfile_blocks.py` wrote the two whole-file blocks as CRLF files. The sha256 of each file (working-tree line endings), which the files in the tree equal after each commit, with the git blob id at the merge commit:

| File | Base (`a107af5dd`) | After M2 (blob) |
|---|---|---|
| `wakeWord.ts` | `B25C65F5DAD20E9ABE4AB2FA986671811EA0BE254AD8A8FA8086C8D44F7FE23A` | `B865980CCC200CAF6A00F522C1CFC5F69F176D92B2CDA07CD33FCC3B17B65D0A` (`6a8d77e14be5`) |
| `WakeWordIndicator.tsx` | `14DC11FB84383F584D92B77888F23343D102CD811459575E5D2DDA60D89B88FB` | `1828B9128C9C2E3DAE366C3A73B68AF79352E18FB61B6A3EB814AC7793F29686` (`4cdd42eb76d7`) |
| `IntentSurface.tsx` | `949FA7136E6EDE85626A2DC630DCF5770591924C4C2004A31F13B7512563C200` | `148678D3CD70B939E38891A396DA8D876C41EFEF29CF54F93F59A098F385A035` (`a15c534fc665`) |
| `wakeWord.park.bf1099.test.ts` (new) | none | at M1 and c1: `81B31AEB129DA13BE4E68EEC11AD9DE9D02302F7EB93E0EA9A027F44E48CFA87` (11,178 bytes); after round 1's repair (c2): `4DC4BA63E1E391F55010AB470B26B3A608B877A15C6D2A576F00070784201301` (12,035 bytes; `cc8d88a88bac`) |
| `WakeWordIndicator.park.bf1099.test.tsx` (new) | none | `5406DD9366D4DAAE8A3339215C810D5956FDAAEC78BFBAA7D7E69B0BDA4C684D` (3,568 bytes; `252c0e0f43c4`) |

### Red first (M1) and the focused set (M2)

The Builder's guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`, labels `m1-bf1099-baseA`, `m1-bf1099-baseB`, `m1-bf1099-red`, `m2-bf1099-runA` and `m2-bf1099-runB`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Base A (the ten existing files of Run A) | base | 10 | 85 passed |
| Base B (Run B) | base | 3 | 22 passed |
| Run M1 (the two new files) | the base's production files, M1's tests (c1's text) | 2 failed | 8 failed, 2 passed (10) |
| Run A (12 files) | c1 | 12 | 95 passed |
| Run B (3 files) | c1 | 3 | 22 passed |

M1's 8 failures were each an assertion failure with the first assertion the contract's section 4 table names: L-R1 and L-R2 (`currentHolder()` is null, not the wake-word lease), L-P1 (the state is `fallback-armed`), L-D1 (`onWake` was called once), L-T1 (`onResult` was called with `half a sentence`), L-G2 (the detail is `{fallbackReason}`), I-P1 (`data-state` is `fallback-armed`) and I-D1 (`data-state` is `fallback-capturing`); L-G1 and L-G3 were green guards. Run A's warning lines were the base's plus one "[wakeWord] Voice unavailable: ONNX runtime failed to load" line for each of the 10 new cases (26 against 16), with no `act(` warning; Run B's were identical to the base's.

After round 1's repair (L-G1 asserts that the loop is parked before and after the second press-to-talk starts, so it no longer passes on the base; L-G2 captures a command first and asserts the dropped-command notice under both holder names) the Builder's guarded runs (`r1-bf1099-m1`, `r1-bf1099-runA`) passed 10 of 10 and 95 of 95 (the warning lines unchanged), and the orchestrator measured the revised cases on a scratch work tree holding the base's three production files and c2's two test files (`r1-bf1099-basemeasure`): 9 failed and 1 passed (10). Red: L-R1, L-R2, L-P1, L-D1, L-T1, L-G1 (the first assertion that fails is `expect(getWakeWordState()).toBe('fallback-parked')`, which receives `fallback-armed`), L-G2 (the detail is `{ trigger: 'computer' }`, not `{ heldBy: 'conversation', commandDropped: true }`), I-P1 and I-D1; green: L-G3.

### Campaign of record

The orchestrator's runner `run_rows_generic2.py` (not in the repository; a row counts as killed only when every case id its cell names fails; its logs carry the label prefix `b1099r1-`), run on c2's tree (the production files equal the oracle's final stage), 17:18:28 to 17:19:51Z on 2026-12-21: each row one guarded run (one worker) of the test file section 6 names, the file restored and hashed after each run. The baseline passes first; each row is killed by every case it names:

| Run | File mutated | Test file run | Failed of total | Failed cases |
|---|---|---|---|---|
| BASE (the two new files, unedited code) | none | both files | 0 of 10 | none |
| W1 | `wakeWord.ts` | `wakeWord.park.bf1099.test.ts` | 2 of 8 | L-G1, L-P1 |
| W2 | `wakeWord.ts` | the same | 6 of 8 | L-D1, L-G1, L-G2, L-P1, L-R1, L-R2 |
| W3 | `wakeWord.ts` | the same | 1 of 8 | L-R2 |
| W4 | `wakeWord.ts` | the same | 2 of 8 | L-D1, L-G2 |
| W5 | `wakeWord.ts` | the same | 5 of 8 | L-D1, L-G2, L-P1, L-R1, L-R2 |
| W6 | `wakeWord.ts` | the same | 1 of 8 | L-G3 |
| W7 | `wakeWord.ts` | the same | 5 of 8 | L-D1, L-G1, L-G2, L-P1, L-R1 |
| W8 | `wakeWord.ts` | the same | 1 of 8 | L-G2 |
| I1 | `WakeWordIndicator.tsx` | `WakeWordIndicator.park.bf1099.test.tsx` | 2 of 2 | I-D1, I-P1 |
| I2 | `WakeWordIndicator.tsx` | the same | 1 of 2 | I-D1 |

0 restore failures in the 11 runs; every run ended as expected (the runner's `expect_ok`). The first campaign run, on c1 with 9 rows before round 1's repair (`b1099-`, 16:15:38 to 16:17:04Z), killed every row too; W8, the row for the retained dropped-command notice, is round 1's addition.

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1` (milestones `bf1099-c1` and `bf1099-c2`): exit 0 on c1 in 19.3 s (peak 1,376 MB, 16:53Z) and on c2 in 18.8 s (peak 1,454 MB, 17:20Z).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards) on c1, 16:53 to 17:12Z: shard 1 282 files, 3499 passed (vitest, exit 0 in 587.8 s with a peak tree memory of 1,385 MB); shard 2 281 files, 3263 passed and 1 skipped (exit 0 in 532.4 s, peak 1,447 MB); total 563 files, 6762 passed and 1 skipped (the previous change's run: 561 files, 6752 and 1; the difference is this change's 2 new files and 10 new cases); the operator's live archive was unchanged after each shard. c2's `ui` tree differs from the suite's by the repaired test file only (the focused runs above cover it); the commits after c2 change the documents and merge `origin/main` (no path under `ui/`).
- A real-browser check by the orchestrator (record `live-bf1099-chromium.md`, outside the repository): Chromium through Playwright on a production build of the candidate's `ui` tree, with a fake `SpeechRecognition` and every `/api` request answered 404 (no vessel was listening). With wake-word mode on, clicking the main chat's microphone button gave `fallback-parked` with one circle and "Wake word paused: press-to-talk has the microphone." (the loop's recognizer aborted, the press-to-talk's live); after that session ended the indicator returned to `fallback-armed` with two circles and a new loop recognizer started; a wake phrase followed by a click gave the label with "The command after the wake phrase was not sent." and no POST to `/api` in the 12 seconds that follow (past both capture timers); switching wake-word listening off while a press-to-talk was active left its recognizer unaborted and live. The check does not show Chrome's real recognizer, a real voice, or Part B (a conversation holding the microphone).

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), by reading.

- **Round 1** (c1 = `80e373ef9`, the whole candidate including this contract's text): `NOT READY`, `Size findings: 0`. No defect in the production code: the state machine, the microtask re-arm (traced through press-to-talk, press-to-talk replacing press-to-talk, a conversation, a queued same-priority promotion and a profile's browser capture), the teardown, the deletions and the indicator with its consumers all held. Eleven findings, all ordinary reach and introduced by this change: R1 (P2, text) section 11 required the BF enumeration to still give BF-1099 as free, which the change's own commits falsify; R2 the documents commit's message clause; R3 the exclusion of the two cap-culprit files from every run against the whole-suite requirement, and a broad-gate claim (the gate is the Python suite); R4 "exactly while" for a state that changes on a microtask; R5 L-G1 never asserted the parked state and passed on the base; R6 no test of the retained dropped-command notice across a holder rename; R7 four false descriptions of the tests; R8 an Absence row's Found cell; R9 live-check step 3's "before this change nothing happened"; R10 section 8's "the commit paths"; R11 placeholders outside code spans. The orchestrator verified each by command.
- **Repair of round 1.** The Architect answered `Design: holds` with 27 pairs (`c1b` = `e28c36553`: deletions and pointers, one added condition in the DECISIONS rule, new L-G1 and L-G2 text, the mutation row W8 and its totals) and the Builder applied the two cases (`c2` = `7bbf616b7`; the file equals the oracle emitted from the repaired contract).
- **Round 2** (the delta c1 to c2, with the records): `NOT READY`, `Size findings: 0`. R1 to R11 resolved (each re-searched on c2), the repaired cases traced against the real `speechInput` and the arbiter and against the base, W8 and the other nine rows' replacement texts checked against what the runner writes, no contract hunk unaccounted for by a pair, production blobs unchanged. One finding, **R12** (P3, ordinary, text, present at c1): live-check step 2 said "when the button stops listening, the amber breathing ring returns", but the main chat's button leaves the listening state when the sentence arrives and the loop re-arms only when the recognition session ends (the orchestrator's browser record shows both moments).
- **Repair of round 2 and round 3.** The Architect answered `Design: holds` with one deletion (`c3` = `67096300c`): live-check step 2 now ends "Expected: it is sent. The amber breathing ring returns and the label goes."; steps 3, 4 and 7 needed no change. **Round 3** (the delta from the merge `6f02716a0` to c3, with the records): `READY`, `Size findings: 0`, no finding. R12 resolved: the deleted clause has 0 occurrences in the contract and no remaining assertion in section 12 makes the button's state the cue for the re-arm; the expectation that remains matches the release chain (the session's `onend` cancels and releases its lease, the arbiter notifies, the loop re-arms on a microtask, the indicator returns to breathing and drops the label); steps 3 to 7 and the decision table's "keeps breathing" row read correctly with it. Nothing else changed: the delta lists one file, the contract, and its word diff is the one clause (`[-When the button stops listening, the-]{+The+}`); the `ui` tree is the same at c2, the merge and c3 (`134bf295a7d7dbdaaa751b8bec0a0438586f201a`); section 4's and section 6's normalised hashes are equal across the three commits; the two new commit messages end with `Refs #2034` and hold no closing keyword. A production-file diff from `e28c36553` to c3 prints nothing.

### Departures

None in code. The contract's text changed after the build: five pairs before it was saved, 27 pairs after round 1 and one deletion after round 2 (each recorded above); the new test file's L-G1 and L-G2 changed after round 1 (c2). The production files equal the oracle's final stage at every commit.

### Findings recorded

- **Section 9's deferrals**, to be filed on #2034 as new items after the merge, each after a duplicate search: the loop restarts on every replacement of the store's agents map (`IntentSurface.tsx:324`, `useStore.ts:3647` and `:3685`: the next change on #2034); the "Voice unavailable: ONNX runtime failed to load" label disappears at the first park or capture (each state change replaces the detail); a recognition that fails to start leaves the loop armed with nothing listening (`speechInput.ts` `spawn`'s `catch` and the loop's `onError`).
- **W3** (the loop's teardown stopped whichever capture was active) was found by the Architect while drafting and is repaired here; it is filed on #2034 as an item already checked.
