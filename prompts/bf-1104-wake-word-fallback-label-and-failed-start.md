# BF-1104 -- the wake-word loop's fallback reason survives its states, the label says what is true, and a recognition that fails to start turns the loop off visibly (#2034 F261, F262)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Status:** ready to build after BF-1103's merge. The blocks are written against the blobs in §15, at HEAD `7dde26a81` (tree `67deea5e4`: `origin/main` `71d1065c5` plus BF-1103's candidate). If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** BF-1103 merged (TF and T3 use its test file and its `controller` lines are context nearby).
**Estimated tests:** §4 (9 new cases in 2 new files; 6 blocks in 3 existing test files).
**Save as:** `prompts/bf-1104-wake-word-fallback-label-and-failed-start.md`

## 0. Scope

**In scope (UI only):**
- the loop keeps its fallback reason for its life and merges it into every `fallback-*` state's detail;
- the indicator's label says, in every fallback state, that the wake word runs on the browser's speech recognition and that some browsers send what it hears to their vendor; an off state keeps `Voice unavailable: <reason>`;
- the indicator's labels stack in one right-aligned column, at most 360 px wide, beside a dot that keeps its size;
- an error from the loop's recognition after which nothing listens (the recognizer's constructor or `start()` threw) sets the state `off` with the new reason `recognition_start_failed` and tears the loop down.

Files: `ui/src/audio/wakeWord.ts`, `ui/src/components/WakeWordIndicator.tsx`, `ui/public/models/wake-word/README.md`, three existing test files (§4), two new test files.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `speechInput.ts`, `speechRecognitionArbiter.ts`, `IntentSurface.tsx`, `useStore.ts`, `MicPermissionHint.tsx`;
- #2034 F254, F257, W5, and the second start while one is pending (BF-1103 §9).

## 1. Problem (anchors in HEAD `7dde26a81`)

1. **F261, the reason is lost.** Only `wakeWord.ts:272` puts `fallbackReason: 'onnx_load_failed'` on a fallback state.
   - `_setState` (`:620-633`) stores the detail it is given (`:625`) and passes it to the listeners (`:628`).
   - Every later fallback state is given a detail without the reason: re-arm `:428` (`{}`), park `:440` (`{heldBy}` or `{heldBy, commandDropped}`), capture `:467-469` (`{trigger}`), commit `:582` (`{}`), cancel `:589` (`{}`).
   - The indicator replaces its detail on each notification (`WakeWordIndicator.tsx:50-53`) and builds the label from `detail.fallbackReason` (`:89-91`), so the label disappears at the first capture or park while the loop still runs on the browser recognizer.
2. **F261, the label is false.** It reads `Voice unavailable: ONNX runtime failed to load` (`:31-32`, `:90`) while the loop works.
   - `_loadOnnxRuntime` returns false on each of its paths (`wakeWord.ts:342`, `:348`; a rejected import is caught at `:260-265`), because the detector's inference is not implemented. So every loop runs in the fallback, where the browser recognizer hears everything, before the wake phrase too.
   - The header's privacy note (`:10-13`) describes the ONNX path only.
   - The model README repeats the old label (`ui/public/models/wake-word/README.md:25-29`).
3. **F262, armed with nothing listening.** If the recognizer's constructor or `start()` throws, `spawn`'s `catch` cancels the invocation (releasing its lease) and calls `onError(message)` (`speechInput.ts:250-254`).
   - The loop's error callback acts only on `not-allowed`, `service-not-allowed` and `audio-capture` (`wakeWord.ts:371-389`), so the state stays `fallback-armed`.
   - Three paths reach that `catch`:
     - the first start, inside `startListening`, because the arbiter grants a free microphone at once (`speechRecognitionArbiter.ts:88-89`, `:158-171`), so `onError` runs before `_listening` is assigned (`wakeWord.ts:362`);
     - the restart after a session ends (`speechInput.ts:238-242`);
     - the re-arm after a holder releases (`wakeWord.ts:426-430`).

## 2. Solution (where another section restates a rule, this section governs)

1. **The fallback reason belongs to the loop.**
   - `_fallbackReason` is set where the loop announces the fallback, and cleared at teardown.
   - `_setState` merges it into the detail of every state whose name starts with `fallback-`. Every other state carries only the detail it is given, so an off state keeps its own reason.
   - The key `onnx_load_failed` is unchanged.
2. **The label says what is true.**
   - In a state whose name starts with `fallback-`: `Wake word on browser speech recognition (offline detector not running); some browsers send all it hears to their vendor`.
   - In the off state with a reason: `Voice unavailable: <reason>`.
   - `_REASON_LABEL.onnx_load_failed` becomes `offline detector not running`.
   - The header note of `wakeWord.ts` and the README say the same.
   - The labels (trigger, fallback, parked, in that order) stack in one right-aligned column, at most 360 px wide, beside the dot; each label starts on its own line, and the dot does not shrink. The text is unchanged and wraps inside the column.
3. **A failed start is a visible stop.**
   - In the loop's error callback, after the three existing branches, an error after which `isListening()` is false sets `off` with `recognition_start_failed`, warns in the console, and tears the loop down.
   - `isListening()` is false there exactly when `spawn`'s `catch` ran. `onerror` forwards an error only while its invocation is current and listening (`speechInput.ts:204`, `:231`, `:124-126`), and the `catch` cancels first (`:156`). The unsupported branch of `startListening` (`:92-95`) cannot reach the loop, whose start returns at `wakeWord.ts:224-231`.
   - The label reads `Voice unavailable: Speech recognition failed to start; switch wake-word listening off and on to retry`. Switching the toggle off is a no-op on an off loop (`:286`), as for a refused microphone; switching it on starts a new loop.

**Rejected:**
- The indicator naming a reason from the `fallback-` prefix alone: it would name a reason the loop never gave. The indicator uses the prefix only to choose the wording of a reason the loop sent (WI-E3, WI-E4).
- A sticky reason in the indicator: the loop owns the reason.
- An `onStartFailed` option in `speechInput`: it widens a shared contract that `isListening()` already answers.
- A retry: no evidence of a transient failure, and a persistent throw would spin.
- Keeping an armed state with a reason: it reads armed while nothing listens.
- A public detail getter or a subscription that reports the current state: deferred (§9).
- Shortening the fallback label: it must name the browser's speech recognition and say that some browsers send what it hears to their vendor; its width, not its words, ran across the screen.
- A tooltip in place of the text: the indicator has `pointer-events: none`, so a title never shows.

*Decided by the Architect within the delegated envelope:* no control is weakened; the change adds a disclosure, and a failed loop releases the microphone and its subscriptions.

## 3. The change

### 3.1 `ui/src/audio/wakeWord.ts`

**WW-E1** (`:10-14`)

SEARCH:
```ts
 * Privacy boundary: pre-wake audio is consumed in-browser by the ONNX
 * detector and NEVER leaves the browser. Only AFTER a wake-word fires does
 * the existing browser SpeechRecognition transcribe (which on some browsers
 * is cloud-routed by the vendor). See AD-705 prompt §1.
 */
```
REPLACE:
```ts
 * Privacy boundary: pre-wake audio is consumed in-browser by the ONNX
 * detector and NEVER leaves the browser. Only AFTER a wake-word fires does
 * the existing browser SpeechRecognition transcribe (which on some browsers
 * is cloud-routed by the vendor). See AD-705 prompt §1.
 *
 * BF-1104 (#2034 F261): that boundary holds on the ONNX path only. In the fallback (`_loadOnnxRuntime` returns false
 * on each path until the detector's inference exists) the browser recognizer hears everything, before the wake
 * phrase too, and the indicator says so in every fallback state.
 */
```

**WW-E2** (`:16-20`)

SEARCH:
```ts
import {
  startListening,
  isSpeechRecognitionSupported,
  type ListeningHandle,
} from './speechInput';
```
REPLACE:
```ts
import {
  startListening,
  isSpeechRecognitionSupported,
  isListening,
  type ListeningHandle,
} from './speechInput';
```

**WW-E3** (`:46-49`)

SEARCH:
```ts
export type WakeFallbackReason =
  | 'onnx_load_failed'
  | 'mic_permission_denied'
  | 'speech_recognition_unavailable';
```
REPLACE:
```ts
export type WakeFallbackReason =
  | 'onnx_load_failed'
  | 'mic_permission_denied'
  | 'speech_recognition_unavailable'
  // BF-1104 (#2034 F262): the loop's recognition failed to start (its constructor or start() threw); the loop is off.
  | 'recognition_start_failed';
```

**WW-E4** (`:143-145`)

SEARCH:
```ts
// BF-1099 (#2034): the loop's own recognition, which teardown cancels, and its subscription to the arbiter's holder.
let _listening: ListeningHandle | null = null;
let _holderUnsubscribe: (() => void) | null = null;
```
REPLACE:
```ts
// BF-1099 (#2034): the loop's own recognition, which teardown cancels, and its subscription to the arbiter's holder.
let _listening: ListeningHandle | null = null;
let _holderUnsubscribe: (() => void) | null = null;
// BF-1104 (#2034 F261): why the loop runs on the browser recognizer; every fallback state carries it until teardown.
let _fallbackReason: WakeFallbackReason | null = null;
```

**WW-E5** (`:271-273`)

SEARCH:
```ts
  } else {
    _setState('fallback-armed', { fallbackReason: 'onnx_load_failed' });
    _emitFallbackToast(
```
REPLACE:
```ts
  } else {
    _fallbackReason = 'onnx_load_failed'; // BF-1104 (#2034 F261): the loop's reason, for every fallback state
    _setState('fallback-armed');
    _emitFallbackToast(
```

**WW-E6** (`:384-389`)

SEARCH:
```ts
        _setState('off', { fallbackReason: 'speech_recognition_unavailable' });
        console.info('[wakeWord] audio-capture error; voice loop disabled');
        _teardown();
      }
      // Other errors are transient; speechInput auto-restarts.
    },
```
REPLACE:
```ts
        _setState('off', { fallbackReason: 'speech_recognition_unavailable' });
        console.info('[wakeWord] audio-capture error; voice loop disabled');
        _teardown();
      } else if (!isListening()) {
        // BF-1104 (#2034 F262): an error after which nothing listens: speechInput's spawn caught a throw from the
        // recognizer's constructor or start() (at the first start, the restart after a session ended, or a re-arm).
        // The loop stops visibly instead of reading armed.
        _setState('off', { fallbackReason: 'recognition_start_failed' });
        console.warn('[wakeWord] speech recognition failed to start; voice loop off', { error: err });
        _teardown(); // BF-1104 (#2034 F262): nothing listens, so the loop ends
      }
      // Other errors come from a running recognizer; speechInput starts a new session when this one ends.
    },
```

**WW-E7** (`:620-628`)

SEARCH:
```ts
function _setState(
  next: WakeWordState,
  detail: WakeWordStateDetail = {},
): void {
  _state = next;
  _stateDetail = detail;
  for (const fn of _stateListeners) {
    try {
      fn(next, detail);
```
REPLACE:
```ts
function _setState(
  next: WakeWordState,
  detail: WakeWordStateDetail = {},
): void {
  // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason; other states carry only their detail.
  const reason = next.startsWith('fallback-') ? _fallbackReason : null;
  const merged: WakeWordStateDetail = reason !== null ? { ...detail, fallbackReason: reason } : detail;
  _state = next;
  _stateDetail = merged;
  for (const fn of _stateListeners) {
    try {
      fn(next, merged);
```

**WW-E8** (`:660-662`)

SEARCH:
```ts
  _onWake = null;
  _options = undefined;
  if (_holderUnsubscribe) {
```
REPLACE:
```ts
  _onWake = null;
  _options = undefined;
  _fallbackReason = null; // BF-1104 (#2034 F261): the reason lives as long as the loop
  if (_holderUnsubscribe) {
```

### 3.2 `ui/src/components/WakeWordIndicator.tsx`

**WI-E1** (`:9-12`)

SEARCH:
```tsx
 *   fallback-armed, fallback-capturing → same visual as armed/capturing, plus a one-line
 *                      "Voice unavailable: <reason>" label.
 *   parked, fallback-parked → dim dot, no glow, no animation, and the label
 *                      "Wake word paused: <holder> has the microphone." (BF-1099)
```
REPLACE:
```tsx
 *   fallback-armed, fallback-capturing → same visual as armed/capturing, plus a label that the
 *                      wake word runs on the browser's speech recognition (BF-1104; fallback-parked shows it too).
 *   off with a reason → dim dot and the label "Voice unavailable: <reason>".
 *   parked, fallback-parked → dim dot, no glow, no animation, and the label
 *                      "Wake word paused: <holder> has the microphone." (BF-1099)
 *   The labels stack in one right-aligned column beside the dot, at most 360 px wide (BF-1104).
```

**WI-E2** (`:31-35`)

SEARCH:
```tsx
const _REASON_LABEL: Record<WakeFallbackReason, string> = {
  onnx_load_failed: 'ONNX runtime failed to load',
  mic_permission_denied: 'Microphone permission denied',
  speech_recognition_unavailable: 'Speech recognition not supported',
};
```
REPLACE:
```tsx
const _REASON_LABEL: Record<WakeFallbackReason, string> = {
  // BF-1104 (#2034 F261): the loop runs, on the browser's recognizer; the in-browser detector does not.
  onnx_load_failed: 'offline detector not running',
  mic_permission_denied: 'Microphone permission denied',
  speech_recognition_unavailable: 'Speech recognition not supported',
  // BF-1104 (#2034 F262): the loop is off; a new start is the retry.
  recognition_start_failed: 'Speech recognition failed to start; switch wake-word listening off and on to retry',
};
```

**WI-E3** (`:66-69`)

SEARCH:
```tsx
  const isFallback =
    state === 'fallback-armed' ||
    state === 'fallback-capturing' ||
    (state === 'off' && !!detail.fallbackReason);
```
REPLACE:
```tsx
  // BF-1104 (#2034 F261): the loop works on the browser's recognizer (parked or not).
  const isFallback = state.startsWith('fallback-');
```

**WI-E4** (`:89-91`)

SEARCH:
```tsx
  const label = detail.fallbackReason
    ? `Voice unavailable: ${_REASON_LABEL[detail.fallbackReason]}`
    : null;
```
REPLACE:
```tsx
  // BF-1104 (#2034 F261): in a fallback state the label says the browser's recognizer is in use and that some browsers
  // send what it hears, before the wake phrase too, to their vendor. An off state says why nothing listens.
  const label = !detail.fallbackReason
    ? null
    : isFallback
      ? `Wake word on browser speech recognition (${_REASON_LABEL[detail.fallbackReason]}); some browsers send all it hears to their vendor`
      : `Voice unavailable: ${_REASON_LABEL[detail.fallbackReason]}`;
```

**WI-E5** (`:129-132`)

SEARCH:
```tsx
        style={{
          filter: glow,
          animation,
        }}
```
REPLACE:
```tsx
        style={{
          filter: glow,
          animation,
          flexShrink: 0, // BF-1104 (#2034 F261): the dot keeps its size beside a wrapped label
        }}
```

**WI-E6** (`:140-164`)

SEARCH:
```tsx
      {triggerLabel && (
        <span
          data-testid="wake-word-trigger-label"
          style={{ color: _AMBER, fontSize: 11 }}
        >
          {triggerLabel}
        </span>
      )}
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
REPLACE:
```tsx
      {/* BF-1104 (#2034 F261): the labels stack in one right-aligned column beside the dot, at most 360 px wide, so a
          long label wraps there instead of running across the middle of the screen. */}
      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-end',
          gap: 2,
          maxWidth: 360,
          textAlign: 'right',
        }}
      >
        {triggerLabel && (
          <span
            data-testid="wake-word-trigger-label"
            style={{ color: _AMBER, fontSize: 11 }}
          >
            {triggerLabel}
          </span>
        )}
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
      </div>
```

### 3.3 `ui/public/models/wake-word/README.md`

**RM-E1** (`:25-29`)

SEARCH:
```md
If either the runtime or the model file is missing, the wake-word loop falls
through to a Tier-2 substring-match fallback over continuous browser
SpeechRecognition. The Captain sees a "Voice unavailable: ONNX runtime failed
to load" label on the indicator, and the loop still functions at degraded
accuracy.
```
REPLACE:
```md
The wake-word loop runs a Tier-2 substring-match fallback over continuous
browser SpeechRecognition. It does so even when a model file is present: the
in-browser detector's inference is not implemented, so `_loadOnnxRuntime`
returns false. In the fallback the browser's recognizer hears everything,
before the wake phrase too, and some browsers send that audio to their vendor.
The indicator says so in every fallback state (BF-1104): "Wake word on browser
speech recognition (offline detector not running); some browsers send all it
hears to their vendor".
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TF `ui/src/__tests__/wakeWord.fallbackReason.bf1104.test.ts` |
| TI `ui/src/__tests__/WakeWordIndicator.fallback.bf1104.test.tsx` |
| T1 `ui/src/__tests__/wakeWord.park.bf1099.test.ts` |
| T2 `ui/src/__tests__/WakeWordIndicator.test.tsx` |
| T3 `ui/src/__tests__/wakeWord.triggers.bf1103.test.ts` |

- **TF** (new, written whole): the real `wakeWord`, `speechInput` and arbiter. It uses a fake recognizer that can throw from `start()`, and a recognizer class whose constructor throws. `voice` is mocked, and its `onSpeechEvent` returns a spy, so the teardown's release of the barge-in subscription is observable. `fetch` is stubbed.
- **TI** (new, written whole): the same real modules, with `WakeWordIndicator` rendered.
- **T1, T2, T3**: blocks `T1-E1` to `T1-E4`, `T2-E1`, `T3-E1` below.
- **Releasing state after a failed assertion:** F-S3 and I-L2 release the conversation lease in a `finally`. Each `afterEach` resets the loop, the live recognition, the leases and the stubs. T3's T-R1 to T-R3 hold deferred gates and release them in a `finally` (unchanged).

| Case | File | Base | The first assertion that fails on the base |
|---|---|---|---|
| F-R1 | TF | red | the capture's detail is `{ trigger: 'computer' }`, without `fallbackReason` |
| F-G1 | TF | green | (guard: an off state keeps its own reason; a stop leaves `{}`) |
| F-S1 | TF | red | the state is `fallback-armed`, not `off` (after the premise: the constructor was called once and no recognizer exists) |
| F-S2 | TF | red | the state is `fallback-armed`, not `off` (after the premise: the second recognizer's `start()` threw) |
| F-S3 | TF | red | the state is `fallback-armed`, not `off` (after the premise: the re-arm's recognizer's `start()` threw) |
| F-G2 | TF | green | (guard: an error from a running recognizer leaves the loop armed and listening) |
| I-L1 | TI | red | the label is `Voice unavailable: ONNX runtime failed to load` |
| I-L2 | TI | red | no fallback label while parked (`undefined`) |
| I-S1 | TI | red | `data-state` is `fallback-armed`, not `off` (after the premise: the constructor was called once) |
| L-P1 | T1 | red | `:145`, the parked detail lacks `fallbackReason` |
| L-D1 | T1 | red | `:167`, the same |
| L-G2 | T1 | red | `:228`, the same |
| 17 | T2 | red | the label text differs |
| T-K1 | T3 | red | `:186`, the capture's detail lacks `fallbackReason` |

Totals: 9 new cases (7 red, 2 green); 5 edited cases, all red on the base. The other cases of T1 (L-R1, L-R2, L-T1, L-G1, L-G3), T2 (16, 18) and T3 (T-R1, T-R2, T-R3) stay green.

**TF (new file `ui/src/__tests__/wakeWord.fallbackReason.bf1104.test.ts`):**
```ts
// BF-1104 (#2034 F261, F262): every fallback state carries the loop's fallback reason until teardown, and a
// recognition that fails to start ends the loop visibly.
// Real speechInput and arbiter; a faked browser recognizer; fetch stubbed (the model probe answers "no model").
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

const h = vi.hoisted(() => ({ bargeUnsubscribe: vi.fn() }));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => h.bargeUnsubscribe),
}));

import {
  startWakeWordLoop,
  stopWakeWordLoop,
  getWakeWordState,
  _getStateDetail,
  _cancelCurrentCapture,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
import { stopListening } from '../audio/speechInput';
import {
  acquire,
  release,
  currentHolder,
  PRIORITY_CONVERSATION,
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
// Recognizers created at this index or later throw from start(), as a browser's start() can (InvalidStateError).
let startThrowsFrom = Number.POSITIVE_INFINITY;

function fakeRecognizerClass() {
  // A regular function, so `new` works (speechInput.test.ts:24-27).
  return vi.fn(function () {
    const index = recognizers.length;
    const recognizer: FakeRecognizer = {
      continuous: false,
      interimResults: false,
      lang: '',
      onresult: null,
      onerror: null,
      onend: null,
      onspeechend: null,
      start: vi.fn(() => {
        if (index >= startThrowsFrom) throw new Error('InvalidStateError: recognition could not start');
      }),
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
const CONVERSATION = { holder: 'conversation', priority: PRIORITY_CONVERSATION };
const ONNX = { fallbackReason: 'onnx_load_failed' };
const START_FAILED = { fallbackReason: 'recognition_start_failed' };

describe('BF-1104 the wake-word loop\'s fallback reason, and a recognition that fails to start', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    startThrowsFrom = Number.POSITIVE_INFINITY;
    h.bargeUnsubscribe.mockClear();
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false })));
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

  it('F-R1: the fallback reason stays on the loop\'s state through a capture, its commit and an Escape (#2034 F261)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake);
    // Premise: the loop runs on the browser recognizer, and its announcement carries the reason.
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    hear(recognizers[0], 'computer status report');
    expect(getWakeWordState()).toBe('fallback-capturing');
    // On the base: the capture's detail is { trigger: 'computer' } alone.
    expect(_getStateDetail()).toEqual({ trigger: 'computer', ...ONNX });
    await vi.advanceTimersByTimeAsync(1500); // the silence timer commits the command
    expect(onWake).toHaveBeenCalledExactlyOnceWith({ surface: 'system', cleanedText: 'status report' });
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    hear(recognizers[0], 'computer belay that');
    expect(getWakeWordState()).toBe('fallback-capturing');
    _cancelCurrentCapture(); // Escape
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
  });

  it('F-G1: a refused microphone ends the loop with its own reason, and a stop leaves an empty detail (#2034 F261)', async () => {
    await startWakeWordLoop(() => undefined);
    expect(_getStateDetail()).toEqual(ONNX);
    recognizers[0].onerror!({ error: 'not-allowed' });
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'mic_permission_denied' });
    await startWakeWordLoop(() => undefined);
    expect(getWakeWordState()).toBe('fallback-armed');
    stopWakeWordLoop();
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual({});
  });

  it('F-S1: a recognizer whose constructor throws at the start leaves the loop off with the failed-start reason and its subscriptions released (#2034 F262)', async () => {
    const ctor = vi.fn(function () {
      throw new Error('SpeechRecognition could not be constructed');
    });
    vi.stubGlobal('SpeechRecognition', ctor);
    await startWakeWordLoop(() => undefined);
    // Premise: speechInput tried to build the loop's recognizer once, and it threw.
    expect(ctor).toHaveBeenCalledTimes(1);
    expect(recognizers).toHaveLength(0);
    expect(currentHolder()).toBeNull();
    // On the base: the state reads fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual(START_FAILED);
    expect(h.bargeUnsubscribe).toHaveBeenCalledTimes(1); // the teardown ran
    // The Captain switches wake-word listening off and on; with a working recognizer the loop arms again.
    stopWakeWordLoop();
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    await startWakeWordLoop(() => undefined);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    expect(recognizers).toHaveLength(1);
    expect(currentHolder()).toEqual(WAKE);
  });

  it('F-S2: a recognizer whose start() throws when the session restarts after it ended leaves the loop off the same way (#2034 F262)', async () => {
    await startWakeWordLoop(() => undefined);
    // Premise: the loop listens through its first recognizer.
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(currentHolder()).toEqual(WAKE);
    startThrowsFrom = 1;
    recognizers[0].onend!(); // the browser ended the session; speechInput starts a continuous one again
    // Premise: speechInput built a second recognizer and its start() threw.
    expect(recognizers).toHaveLength(2);
    expect(recognizers[1].start.mock.results[0]?.type).toBe('throw');
    expect(currentHolder()).toBeNull();
    // On the base: the state reads fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual(START_FAILED);
    expect(h.bargeUnsubscribe).toHaveBeenCalledTimes(1);
  });

  it('F-S3: a recognizer whose start() throws at the re-arm after a holder releases leaves the loop off the same way (#2034 F262)', async () => {
    await startWakeWordLoop(() => undefined);
    const conversation = acquire({ ...CONVERSATION });
    try {
      // Premise: the conversation parked the loop.
      expect(getWakeWordState()).toBe('fallback-parked');
      startThrowsFrom = 1;
    } finally {
      release(conversation!);
    }
    await vi.advanceTimersByTimeAsync(0); // the re-arm runs on a microtask
    // Premise: the re-arm built a second recognizer and its start() threw.
    expect(recognizers).toHaveLength(2);
    expect(recognizers[1].start.mock.results[0]?.type).toBe('throw');
    // On the base: the state reads fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual(START_FAILED);
    expect(currentHolder()).toBeNull();
  });

  it('F-G2: an error from a running recognizer leaves the loop armed and listening (#2034 F262)', async () => {
    await startWakeWordLoop(() => undefined);
    expect(getWakeWordState()).toBe('fallback-armed');
    recognizers[0].onerror!({ error: 'network' });
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    expect(recognizers[0].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(WAKE);
    expect(h.bargeUnsubscribe).not.toHaveBeenCalled();
  });
});
```

**TI (new file `ui/src/__tests__/WakeWordIndicator.fallback.bf1104.test.tsx`):**
```tsx
// BF-1104 (#2034 F261, F262): the indicator says the wake word runs on the browser's speech recognition in every
// fallback state, and shows a recognition that failed to start as off with that reason.
// Real wakeWord, speechInput and arbiter; a faked browser recognizer; fetch stubbed.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, act, cleanup } from '@testing-library/react';

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => () => undefined),
}));

import { WakeWordIndicator } from '../components/WakeWordIndicator';
import { startWakeWordLoop, _simulateCommit, _resetForTests as _resetWakeWord } from '../audio/wakeWord';
import { stopListening } from '../audio/speechInput';
import {
  acquire,
  release,
  PRIORITY_CONVERSATION,
  _resetForTests as _resetArbiter,
  type Lease,
} from '../audio/speechRecognitionArbiter';

const FALLBACK_LABEL =
  'Wake word on browser speech recognition (offline detector not running); some browsers send all it hears to their vendor';
const START_FAILED_LABEL =
  'Voice unavailable: Speech recognition failed to start; switch wake-word listening off and on to retry';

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

function hear(recognizer: FakeRecognizer, transcript: string): void {
  recognizer.onresult!({ results: { length: 1, 0: { 0: { transcript }, isFinal: true } } });
}

const indicator = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-indicator"]');
const fallbackLabel = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-fallback-label"]');

describe('BF-1104 the wake-word indicator\'s fallback label, and a recognition that fails to start', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false })));
  });
  afterEach(() => {
    // Runs after a failed assertion too: the render, the loop, the live recognition and every lease are released here.
    cleanup();
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    vi.unstubAllGlobals();
  });

  it('I-L1: the label says the browser\'s speech recognition is in use, and stays through a capture and its commit (#2034 F261)', async () => {
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    // Premise: the loop runs on the browser recognizer.
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    // On the base: "Voice unavailable: ONNX runtime failed to load".
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
    act(() => {
      hear(recognizers[0], 'computer status report');
    });
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-capturing');
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
    act(() => {
      _simulateCommit();
    });
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
  });

  it('I-L2: the label stays while the loop is parked under a conversation and after the re-arm (#2034 F261)', async () => {
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    let conversation: Lease | null = null;
    act(() => {
      conversation = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    });
    try {
      // Premise: the conversation parked the loop.
      expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-parked');
      // On the base: no fallback label while parked.
      expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
    } finally {
      await act(async () => {
        if (conversation) release(conversation);
        await Promise.resolve(); // the re-arm runs on a microtask
      });
    }
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
  });

  it('I-S1: a recognizer whose constructor throws leaves the indicator off and dim, with the failed-start label (#2034 F262)', async () => {
    const ctor = vi.fn(function () {
      throw new Error('SpeechRecognition could not be constructed');
    });
    vi.stubGlobal('SpeechRecognition', ctor);
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    // Premise: speechInput tried to build the loop's recognizer once, and it threw.
    expect(ctor).toHaveBeenCalledTimes(1);
    // On the base: data-state is fallback-armed (amber, breathing) while nothing listens.
    expect(indicator(container)!.getAttribute('data-state')).toBe('off');
    expect(indicator(container)!.getAttribute('data-fallback-reason')).toBe('recognition_start_failed');
    expect(fallbackLabel(container)?.textContent).toBe(START_FAILED_LABEL);
    expect(container.querySelectorAll('circle')).toHaveLength(1); // no outer ring: nothing listens
  });
});
```

**T1-E1** (`wakeWord.park.bf1099.test.ts:144-150`)

SEARCH:
```ts
    expect(getWakeWordState()).toBe('fallback-parked');
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation' });
    release(conversation!);
    expect(getWakeWordState()).toBe('fallback-parked'); // the re-arm waits for a microtask
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({});
```
REPLACE:
```ts
    expect(getWakeWordState()).toBe('fallback-parked');
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', fallbackReason: 'onnx_load_failed' });
    release(conversation!);
    expect(getWakeWordState()).toBe('fallback-parked'); // the re-arm waits for a microtask
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'onnx_load_failed' });
```

**T1-E2** (`:166-171`)

SEARCH:
```ts
    expect(getWakeWordState()).toBe('fallback-parked');
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true });
    release(conversation!);
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({});
```
REPLACE:
```ts
    expect(getWakeWordState()).toBe('fallback-parked');
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true, fallbackReason: 'onnx_load_failed' });
    release(conversation!);
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'onnx_load_failed' });
```

**T1-E3** (`:227-229`)

SEARCH:
```ts
    // On the base: the detail is still the capture's, while nothing listens.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true });
    const onResult = vi.fn();
```
REPLACE:
```ts
    // On the base: the detail is still the capture's, while nothing listens.
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true, fallbackReason: 'onnx_load_failed' });
    const onResult = vi.fn();
```

**T1-E4** (`:233-239`)

SEARCH:
```ts
    expect(getWakeWordState()).toBe('fallback-parked');
    expect(_getStateDetail()).toEqual({ heldBy: 'press_to_talk', commandDropped: true });
    hear(recognizers[1], 'one sentence');
    recognizers[1].onend!();
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({});
```
REPLACE:
```ts
    expect(getWakeWordState()).toBe('fallback-parked');
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'press_to_talk', commandDropped: true, fallbackReason: 'onnx_load_failed' });
    hear(recognizers[1], 'one sentence');
    recognizers[1].onend!();
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'onnx_load_failed' });
```

**T2-E1** (`WakeWordIndicator.test.tsx:49-55`)

SEARCH:
```tsx
    // In test env (no onnxruntime-web), state is fallback-armed and the
    // fallback label is rendered.
    expect(ind!.getAttribute('data-state')).toBe('fallback-armed');
    const lbl = container.querySelector(
      '[data-testid="wake-word-fallback-label"]',
    );
    expect(lbl?.textContent).toContain('ONNX runtime failed to load');
```
REPLACE:
```tsx
    // In test env (no onnxruntime-web), state is fallback-armed and the
    // fallback label is rendered.
    expect(ind!.getAttribute('data-state')).toBe('fallback-armed');
    const lbl = container.querySelector(
      '[data-testid="wake-word-fallback-label"]',
    );
    // BF-1104 (#2034 F261): the label says the browser's speech recognition is in use.
    expect(lbl?.textContent).toBe(
      'Wake word on browser speech recognition (offline detector not running); some browsers send all it hears to their vendor',
    );
```

**T3-E1** (`wakeWord.triggers.bf1103.test.ts:184-186`)

SEARCH:
```ts
    hear(recognizers[0], 'hello nova report');
    expect(getWakeWordState()).toBe('fallback-capturing');
    expect(_getStateDetail()).toEqual({ trigger: 'hello nova' });
```
REPLACE:
```ts
    hear(recognizers[0], 'hello nova report');
    expect(getWakeWordState()).toBe('fallback-capturing');
    expect(_getStateDetail()).toEqual({ trigger: 'hello nova', fallbackReason: 'onnx_load_failed' }); // BF-1104 (#2034 F261)
```

## 5. Enumeration (for the reviewer)

- **`_setState` calls (HEAD):** `wakeWord.ts:226`, `:247`, `:270`, `:272`, `:288`, `:374`, `:384`, `:428`, `:440`, `:467`, `:582`, `:589`, `:708`, `:739`. After §3 the merge acts on the `fallback-*` ones (`:428`, `:440`, `:467`, `:582`, `:589`, `:708` when the loop is in fallback, and WW-E5's announcement).
- **Production readers of the detail or reason:** `WakeWordIndicator.tsx` (`:47`, `:50-53`, `:57`, `:89-91`, `:106`) only. `getWakeWordState` is also read at `IntentSurface.tsx:601` (Escape; the state only). `MicPermissionHint.tsx` reads only `onMicPermissionState` (`:30`).
- **Mounts:** `<WakeWordIndicator` only at `IntentSurface.tsx:1022`; `<IntentSurface` only at `App.tsx:130`.
- **Tests that assert a detail or the label:** `wakeWord.fallback.test.ts:39`, `:49` (one property each; unchanged); `wakeWord.park.bf1099.test.ts:145`, `:150`, `:167`, `:171`, `:228`, `:234`, `:239` (T1); `wakeWord.triggers.bf1103.test.ts:132` (off; unchanged), `:186` (T3); `WakeWordIndicator.test.tsx:55` (T2). `WakeWordIndicator.park.bf1099.test.tsx` asserts the parked label and circle counts only.
- **`isListening` readers:** `speechInput.test.ts` only, before this change. After it, also `wakeWord.ts` (WW-E6).
- **Tests that mock `speechInput` and run the loop:** `WakeWordIndicator.test.tsx`, `WakeWordIndicator.park.bf1099.test.tsx`, `wakeWord.bargeIn`, `.escape`, `.fallback`, `.perAgent`, `.stateMachine` (each `startListening: vi.fn()`, which calls no callback) and `wakeWord.micPermission.test.ts`, whose mock calls the loop's `onError` once, with `'not-allowed'` (`:90`), which WW-E6's earlier branch takes. So no mocked factory needs `isListening`.
- **Readers as text** (Absence row 7):
  - `wakeWord.lazyLoad.test.ts:5` (`?raw`; matches the `onnxruntime-web` import, which §3 leaves alone).
  - `singleEntry.guard.ad1308.test.ts:9-11`: a glob over every production `.ts`/`.tsx` file under `src/`, `wakeWord.ts` and `WakeWordIndicator.tsx` among them. It matches only the three `open*` initializer names, which neither file holds.
  - `scripts/wave-close-precheck.ps1:172` maps `audio/wakeWord` to `ui/src/audio/wakeWord.ts`; its `Get-ExportedSymbols` (`:55-88`) extracts the exported names by regular expression. `tests/test_wave_close_precheck.py:49` writes a fixture `wakeWord.ts` for it, and `:73` mocks the module.
  - The change keeps the export names of both files: `git diff <base> <candidate> -- ui/src/audio/wakeWord.ts ui/src/components/WakeWordIndicator.tsx | grep -n -E "^[-+][[:space:]]*export"` prints nothing (`WakeFallbackReason` gains a union member; `isListening` is an import).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and the sha256 of each mutated file; this is the campaign of record.

**Files:** `wake` = `wakeWord.ts`; `ind` = `WakeWordIndicator.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| W1 | wake | `    _fallbackReason = 'onnx_load_failed'; // BF-1104 (#2034 F261): the loop's reason, for every fallback state` | (empty) | F-R1 (TF) |
| W2 | wake | `  const reason = next.startsWith('fallback-') ? _fallbackReason : null;` | `  const reason = null;` | F-R1 (TF) |
| W3 | wake | `  const reason = next.startsWith('fallback-') ? _fallbackReason : null;` | `  const reason = _fallbackReason;` | F-G1 (TF) |
| W4 | wake | `      } else if (!isListening()) {` | `      } else if (false) {` | F-S1, F-S2, F-S3 (TF) |
| W5 | wake | `      } else if (!isListening()) {` | `      } else {` | F-G2 (TF) |
| W6 | wake | `        _teardown(); // BF-1104 (#2034 F262): nothing listens, so the loop ends` | (empty) | F-S1 (TF) |
| W7 | wake | `        _setState('off', { fallbackReason: 'recognition_start_failed' });` | `        _setState('off');` | F-S1 (TF) |
| I1 | ind | `    : isFallback` | `    : false` | I-L1 (TI) |
| I2 | ind | `  const isFallback = state.startsWith('fallback-');` | `  const isFallback = !state.endsWith('parked') && state.startsWith('fallback-');` | I-L2 (TI) |
| I3 | ind | `  onnx_load_failed: 'offline detector not running',` | `  onnx_load_failed: 'ONNX runtime failed to load',` | I-L1 (TI) |
| I4 | ind | `  recognition_start_failed: 'Speech recognition failed to start; switch wake-word listening off and on to retry',` | `  recognition_start_failed: 'Speech recognition not supported',` | I-S1 (TI) |

- Totals: 11 rows (7 wake, 4 ind).
- **No row for WI-E5 and WI-E6:** jsdom computes no layout, and a case reading their inline style would restate the code. §12's layout run is their check; the existing cases keep the three label test ids and the circle count.
- W2 and W3, and W4 and W5, each mutate the same line from stage `final`, so they do not interact.
- **Equivalent under the production callbacks, not run:** removing `  _fallbackReason = null; // BF-1104 (#2034 F261): the reason lives as long as the loop`. In a new loop, every fallback state comes after WW-E5's assignment, which runs again in each start (the fallback writes `:428`, `:440`, `:467`, `:582`, `:589` and `:708` are reached after the announcement), and off states are not merged. One ordering can show the difference: `_commitUtterance` calls `onWake` and then announces `fallback-armed` without a check (HEAD `:574-582`), so an `onWake` that stops the loop gets a late `fallback-armed` with `{}` here, and with `onnx_load_failed` without the clear. The production `onWake` does not stop the loop: `Grep "stopWakeWordLoop" ui/src --glob "!**/__tests__/**"` prints, at c1, `wakeWord.ts:123`, `:188` (comments), `:209`, `:295` (the definition), `:378`, and `IntentSurface.tsx:24` (the import) and `:305` (the effect cleanup); `IntentSurface.tsx` never calls `setWakeWordEnabled`. That ordering is older than this change and is recorded on #2034 (§9). The line keeps the reason's lifetime explicit.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (5 files):** TF, TI, `src/__tests__/wakeWord.park.bf1099.test.ts`, `src/__tests__/WakeWordIndicator.test.tsx`, `src/__tests__/wakeWord.triggers.bf1103.test.ts`.

**Run A (12 files):**
- `src/__tests__/wakeWord.fallbackReason.bf1104.test.ts`
- `src/__tests__/WakeWordIndicator.fallback.bf1104.test.tsx`
- `src/__tests__/wakeWord.park.bf1099.test.ts`
- `src/__tests__/wakeWord.triggers.bf1103.test.ts`
- `src/__tests__/WakeWordIndicator.test.tsx`
- `src/__tests__/WakeWordIndicator.park.bf1099.test.tsx`
- `src/__tests__/wakeWord.fallback.test.ts`
- `src/__tests__/wakeWord.stateMachine.test.ts`
- `src/__tests__/wakeWord.escape.test.ts`
- `src/__tests__/wakeWord.bargeIn.test.ts`
- `src/__tests__/wakeWord.perAgent.test.ts`
- `src/audio/__tests__/wakeWord.micPermission.test.ts`

**Run B (6 files):**
- `src/__tests__/wakeWord.lazyLoad.test.ts`
- `src/__tests__/IntentSurface.wakeWordLoop.bf1103.test.tsx`
- `src/__tests__/IntentSurface.engage.test.tsx`
- `src/__tests__/IntentSurface.audioRender.test.tsx`
- `src/__tests__/speechInput.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TF and TI (the new files), apply T1-E1 to T1-E4, T2-E1, T3-E1 (staged as test blocks: their ids begin with the keys T1, T2, T3 of §4's table), then WW-E1 to WW-E8, WI-E1 to WI-E6 and RM-E1 (stage `final`). Each SEARCH must match once on the working-tree (CRLF) form; check each §6 `old` once in stage `final`. | the base tree; the sha256 of the six edited files at `base` and at stage `final`, and of the two new files |
| M1 | Builder | TF, TI, T1-E1 to T1-E4, T2-E1, T3-E1 | Write and apply on the base; run Run M1. §4's table must hold; a departure is a hard stop. | each case's result and its first failing assertion; the sha256 of the five test files against the oracle |
| M2 | Builder | WW-E1 to WW-E8, WI-E1 to WI-E6, RM-E1 | Run A, then Run B: all green | each run's counts and warning lines; the three production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
- **Re-runs:** if a mutated file's sha256 changes after the campaign, rerun that file's rows; if a named killer's case changes, rerun the rows it kills. If a review round changes a block, emit the oracle again before the Builder applies it. If BF-1103's merged text differs from HEAD `7dde26a81` in `wakeWord.ts` or `wakeWord.triggers.bf1103.test.ts`, re-anchor before M1.

## 8. What does not change

- **`speechInput.ts`, `speechRecognitionArbiter.ts`, `IntentSurface.tsx`, `useStore.ts`, `MicPermissionHint.tsx`:** unchanged.
- **The reason keys** `onnx_load_failed`, `mic_permission_denied`, `speech_recognition_unavailable`, and the off-state labels for the last two: unchanged.
- **Parking and re-arming (BF-1099), the start's abort checks (BF-1103), wake detection, routing, Escape, barge-in, the microphone-permission states:** their mechanics are unchanged. Two outcomes change, as §2 governs: every `fallback-*` state they announce carries the loop's reason (§2.1), and a re-arm whose recognition fails to start ends `off` with `recognition_start_failed` (§2.3).
- **The console text** of the fallback toast (`wakeWord.ts:273-275`): unchanged (operator console only).

## 9. Follow-ups

**Settled here:** #2034 F261, F262.

**Considered, deferred:**
- **A mount in the middle of a loop shows the state without its detail** (`WakeWordIndicator.tsx:47`). Nothing in production reaches it (§5, mounts). If a second mount appears, report the current state on subscribe, as `onMicPermissionState` does (`wakeWord.ts:64-78`), or add a public detail getter.
- **A completion callback that stops the loop is followed by a late armed announcement** (`_commitUtterance`, HEAD `:574-582`; older than this change). Only a callback that production does not pass reaches it (§6); it is recorded on #2034 after the merge.
- **On-device recognition (`SpeechRecognition.processLocally`)** would keep fallback audio in the browser where it is supported. It is a new capability, not this repair.

**Stated limits (not deferred):**
- After a failed start, switching the toggle off leaves the off label shown until the next start, as a refused microphone does today (`stopWakeWordLoop` returns on an off loop, `:286`).
- After a failed first start or a failed re-arm, `_listening` keeps the cancelled invocation after the teardown. A later recognition start overwrites it (`wakeWord.ts:362`) and a later teardown clears it. A later loop start can return before that assignment (it parks under a holder above the wake word, or the browser has no recognition or no audio input), so the handle stays until one of the two happens. `cancel()` on it does nothing (`speechInput.ts:151`).
- On a narrow window (390 px in §12's layout run) the label column still overlaps the centre pill; nothing is blocked (`pointer-events: none`).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1104 (#2034 F261, F262), UI only. The wake-word loop keeps its fallback reason for its life and merges it into every `fallback-*` state's detail. The indicator's label in a fallback state says the wake word runs on the browser's speech recognition and that some browsers send what it hears to their vendor. An error after which `isListening()` is false (the recognizer's constructor or `start()` threw) sets the loop `off` with `recognition_start_failed` and tears it down. Contract: `prompts/bf-1104-wake-word-fallback-label-and-failed-start.md`, section 2.
>
> **Verify these properties:**
> 1. Every state whose name starts with `fallback-` carries `fallbackReason` while the loop runs. Every other state carries only the detail its call gives; an off state keeps its own reason (F-R1, F-G1, T1, T3).
> 2. In the loop's error callback, `!isListening()` holds only after `spawn`'s `catch` (`speechInput.ts:250-254`); an error forwarded by `onerror` (`:230-232`) finds it true (F-G2). The three existing branches keep precedence.
> 3. On a failed start, at the first start, after a session ends or at a re-arm, the state is `off` with `recognition_start_failed`, no lease is held, and the teardown ran (F-S1, F-S2, F-S3). A later start arms normally (F-S1).
> 4. The label strings in §2 match the code byte for byte; the off-state label for the other reasons is unchanged (I-L1, I-L2, I-S1, T2).
> 5. Each new case asserts its premise first and its title starts with its case id. Every lease taken in a case is released in a `finally` or by `afterEach`.
> 6. The indicator's labels stack in one right-aligned column at most 360 px wide beside a dot with `flexShrink: 0`; the three label test ids, their order and the circles are unchanged (WI-E5, WI-E6). No unit case holds the layout (jsdom has none); §12's layout run does.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1104 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, §12's layout run and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1104 (<date>), #2034 -- the wake-word indicator keeps saying the browser's speech recognition is in use, and a recognizer that cannot start turns the loop off visibly.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F261 and F262 of #2034 repaired";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1104 -- the wake-word loop owns its fallback reason, the fallback label discloses the browser recognizer, and a failed recognition start is a visible stop (`<date>`, #2034 F261, F262)
   - **The rule.** The loop sets its fallback reason when it announces the fallback and clears it at teardown; every fallback state's detail carries it. In a fallback state the indicator says the wake word runs on the browser's speech recognition and that some browsers send what it hears to their vendor. After the three existing error branches (permission refused, service refused, no audio capture), an error from the loop's recognition after which nothing listens sets the loop off with recognition_start_failed and tears it down.
   - **Why.** #2034 F261: the label vanished at the first capture or park while the browser recognizer kept listening, and its text ("ONNX runtime failed to load") was false. F262: a recognizer whose constructor or start() threw left the loop reading armed with nothing listening.
   - **Not covered.** A mount of the indicator in the middle of a loop (unreachable today); on-device recognition (processLocally).
   - **Rejected.** The indicator naming a reason from the fallback- prefix alone (it uses the prefix only to word a reason the loop sent); a sticky reason in the indicator; an onStartFailed option in speechInput; a retry; an armed state with a reason.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The Speech and voice rows (interval 180 days, lines 83-92) were last reviewed between 2026-11-29 and 2026-12-19; none is overdue on 2026-12-21, and none was examined.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1104 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).** In comment `7924417616`, change F261's and F262's `- [ ]` to `- [x]` in place, and add under each: `  - Done: repaired by BF-1104 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1104-wake-word-fallback-label-and-failed-start.md.`

## 12. PR text rules and the live check

**Title:** `HXI voice: the hands-free listening label stays while the browser's recognizer is in use, and a recognizer that cannot start turns listening off visibly` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: the loop owns the fallback reason; the label's wording; a failed start is a visible stop (section 2).
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**The live check (the Captain's actions, after the merge).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with the HXI's microphone permission granted.
3. Wake-word listening off at first: Bridge, Environment, the toggle titled 'Enable wake-word listening ("Computer…")'.
4. The vessel running.
5. Before steps 1 and 4, nothing else holds the microphone: no press-to-talk listening and no voice conversation open. A holder above the wake word parks the loop at its start (`_startContinuousRecognition`), so no recognizer is built and those steps say nothing about this change.
6. After each toggle, close the Bridge before looking at the indicator. The open Bridge covers the right 380 px of the window (`BridgePanel.tsx:402`, z-index `z.bridge` 26) above the indicator (z-index 12) at the bottom right.

Steps:
1. Turn wake-word listening on, then close the Bridge. Expected: the indicator at the bottom right breathes amber with the label "Wake word on browser speech recognition (offline detector not running); some browsers send all it hears to their vendor", wrapped in a narrow column right of the dot; on a window at least 1,280 px wide the label stays clear of the centre "Ask ProbOS..." box.
2. Say "Computer, what time is it." Expected: it is sent, and the label is still shown afterwards.
3. Click the main chat's microphone button and say a sentence. Expected: while it listens, the dim dot shows the label with "Wake word paused: press-to-talk has the microphone." on its own line beneath it; after it ends, the amber dot returns with the label.
4. Injected failed start (this is the loop's handling of a constructor that throws, not a real browser fault): turn wake-word listening off. In DevTools (F12) Console, run `window.SpeechRecognition = function () { throw new Error('test'); }; window.webkitSpeechRecognition = window.SpeechRecognition;`, then turn wake-word listening on and close the Bridge. Expected: a dim dot with no ring and "Voice unavailable: Speech recognition failed to start; switch wake-word listening off and on to retry". Hard-refresh (Ctrl+Shift+R) to restore the browser's recognizer. The toggle is kept across the reload (local storage `hxi_wake_word_enabled`, `useStore.ts:1972-1978`), so the loop starts on load and step 1's state returns; if it does not, turn wake-word listening off and on and close the Bridge.
5. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 4 as expected | BF-1104 holds |
| Step 1: the indicator does not show | check prerequisites 2, 3, 5 and 6; until step 1 holds, the steps say nothing about this change |
| Step 2 or 3: the label is gone while the dot is amber or parked | defect |
| Step 4: the dot is amber, or no label | defect |
| Step 1 or 3, on a window at least 1,280 px wide: the label runs across the centre "Ask ProbOS..." box, or the two labels share one line | defect |

**What the Captain cannot see:** a real browser's own start failure (`InvalidStateError` from `start()`, or a recognizer that cannot be built). It cannot be caused on demand; step 4 injects it.

**Without the Captain:** the orchestrator can run this in Playwright against the worktree on the dev server `npx vite`, where `window.__store` exists.
- Use Chromium with `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream`, microphone granted. Stub `POST /api/chat` with `page.route`.
- With `page.addInitScript`, install a fake `window.SpeechRecognition` that records each instance on `window.__recognizers`. If `window.__srMode === 'ctor-throws'`, its constructor throws.
- **Label through a command:** `__store.getState().setWakeWordEnabled(true)`; wait for `[data-testid="wake-word-indicator"][data-state="fallback-armed"]`.
  - Assert the `wake-word-fallback-label` text equals §2's fallback label.
  - Call the last recognizer's `onresult` with a final result `computer status report`. Assert `data-state="fallback-capturing"` and the same label.
  - Wait 2 s. Assert one `/api/chat` request, `data-state="fallback-armed"` and the same label.
  - On the base: the label reads "Voice unavailable: ONNX runtime failed to load" and is absent once capturing.
- **Failed start:** a new page with `__srMode = 'ctor-throws'` set before load; `setWakeWordEnabled(true)`; wait 1 s.
  - Assert `data-state="off"`, `data-fallback-reason="recognition_start_failed"` and the failed-start label.
  - Set `__srMode = 'ok'`. Call `setWakeWordEnabled(false)` in one awaited `page.evaluate` and assert `__store.getState().wakeWordEnabled` is false; wait 300 ms; then call `setWakeWordEnabled(true)` in a second awaited `page.evaluate`. Two calls in one turn may render only the last value, and the loop's effect runs only when the boolean it reads changes (`IntentSurface.tsx:262-307`). Assert `data-state="fallback-armed"`.
  - On the base: `data-state="fallback-armed"` with nothing listening.
- **Layout (WI-E5, WI-E6):** viewports 1280 x 720, 1920 x 1080 and 390 x 844. States: `fallback-armed`, and `fallback-parked` under a press-to-talk started from the page (`(await import('/src/audio/speechInput.ts')).startListening(...)`, the app's module instance). Read the bounding boxes of the indicator, the two labels, the dot (`svg`) and the collapsed pill whose text is `Ask ProbOS...` (`IntentSurface.tsx:2659`).
  - Premise: the pill's box is found and is not empty.
  - At 1280 and 1920, in both states: the indicator's left edge is right of the pill's right edge.
  - Parked: the fallback label's bottom is at or above the parked label's top.
  - At 390: the indicator lies inside the viewport, and the dot's box is 16 x 16.
  - On c1 (the orchestrator's run of 2026-12-22): at 1280 the armed label runs from x 544, across the pill (about x 560 to 720); parked, the two labels share one line; at 390 the dot is about 8 px wide.
  - Record the boxes in the build notes.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `wakeWord.ts`, `WakeWordIndicator.tsx`, `ui/public/models/wake-word/README.md`, the five §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1104 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. §12's layout run holds at 1280, 1920 and 390 px; the build notes record its boxes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [MDN, `SpeechRecognition.start()`](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/start): `start()` throws `InvalidStateError` (already started, document not fully active, bad audio track). **Absorbed:** a throw from `start()` is a real path, so F-S2 and F-S3 model it.
- [MDN, Using the Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API): "Depending on the browser, your audio might be sent to a server-based recognition service". **Absorbed** as the label's disclosure. `processLocally` on-device recognition: **considered, deferred** (§9).
- `docs/research/reference-projects.md`, judged on 2026-12-21: no Speech and voice row is overdue; none examined.
- Internal: AD-705 (the loop and indicator), AD-736 (the permission states and the report-on-subscribe pattern), BF-1099 (parking), BF-1103 (the start's controller).
- Blind spots settled: the re-arm path (F-S3); the barge-in and holder subscriptions after a failure (F-S1); an ordinary error (F-G2); an off state with its own reason (F-G1); the label in a parked fallback state (I-L2); the README's text; the label's width, found by the orchestrator's browser run on c1 (the column, §2.2; §12's layout run).

## 15. Verified Against Codebase (2026-12-21 at HEAD `7dde26a81228d5e79ee748a4d27d28a55e06e616`, tree `67deea5e4924e9e9c332cee7f530be5f965621d1`)

```
git rev-parse origin/main   71d1065c58957579b934a09e917ffe95f850ebd0
git diff --stat origin/main HEAD   BF-1103's 6 files (prompt, engage test, IntentSurface.wakeWordLoop.bf1103, wakeWord.triggers.bf1103, wakeWord.ts, IntentSurface.tsx)
git rev-parse HEAD:<f>
  12c06405546a6900bffc2c59d05d433095902627 ui/src/audio/wakeWord.ts
  4cdd42eb76d7c1665bacbb5dfb3f60ed7f2958c3 ui/src/components/WakeWordIndicator.tsx
  609607f73eaacac2503765ebd7691d83f5dc7a75 ui/src/audio/speechInput.ts
  69aa290afa3d96b3ede4f77ad0ef9421629e8fcb ui/src/audio/speechRecognitionArbiter.ts
  66dd0b29d59a5159d192a9f262637fe28e053498 ui/public/models/wake-word/README.md
  cc8d88a88bac04142612e56fa93fe0c45f4f054b ui/src/__tests__/wakeWord.park.bf1099.test.ts
  94f8d0c82fde47ac6c14deb6155e2155a040a654 ui/src/__tests__/WakeWordIndicator.test.tsx
  38587f5d7efed6c4c2b6496b647496be85ef4f3d ui/src/__tests__/wakeWord.triggers.bf1103.test.ts
wakeWord.ts (Read, whole): 10-13 privacy note; 16-20 import; 46-49 WakeFallbackReason; 97-105 detail; 129-145 state;
  161-168 onWakeWordState; 181-282 start (190-193 controller, 224-231 unsupported, 243, 267 checks, 271-276 announcement);
  285-289 stop (286 guard); 306-349 _loadOnnxRuntime (342, 348 return false); 353-401 _startContinuousRecognition
  (362 _listening =, 371-389 error callback, 388 "Other errors are transient"); 418-431 _onHolderChange (425, 426-430);
  435-441 _park; 620-633 _setState (625, 628); 635-681 _teardown (652-655 abort, 660-661, 668-674 cancel, 678-680 permission)
Grep wakeWord.ts "_setState\("   226, 247, 270, 272, 288, 374, 384, 428, 440, 467, 582, 589, 620 (definition), 708, 739
WakeWordIndicator.tsx (Read, whole): 9-12 header; 31-35 _REASON_LABEL; 46-47 initial state and detail; 50-53 subscription;
  57-59 null when off without reason; 66-69 isFallback (unused); 89-91 label; 106 data-fallback-reason; 136-138 outer ring
speechInput.ts (Read, whole): 85-103 startListening (92-95 unsupported); 124-126 listening; 128-148 acquire; 150-166 cancel (151, 156);
  190-255 spawn (204 current, 230-232 onerror, 238-242 respawn, 250-254 catch); 262-264 isListening
speechRecognitionArbiter.ts (Read): 86-106 acquire (88-89 free grant); 110-129 release; 158-171 _grantSync; 178-182 notify
README.md (Read, whole): 23-29 Fallback section
wakeWord.park.bf1099.test.ts (Read, whole): 30-68 fake recognizer; 74-90 hooks; 145, 150, 167, 171, 228, 234, 239 detail assertions
wakeWord.triggers.bf1103.test.ts (Read, whole): 132 (off), 184-186
WakeWordIndicator.test.tsx (Read, whole): 49-55
WakeWordIndicator.park.bf1099.test.tsx (Read, whole): parked label and circle assertions only
wakeWord.fallback.test.ts (Read, whole): 39, 49 property reads
wakeWord.micPermission.test.ts (Read, whole): 13-26 mock capturing onError; 90 'not-allowed'
IntentSurface.tsx (Read): 262-307 loop effect; 601 getWakeWordState (Escape); 1022 <WakeWordIndicator />
App.tsx (Read): 130 <IntentSurface />
MicPermissionHint.tsx (Grep): 30 onMicPermissionState, 33
IntentSurface.audioRender.test.tsx (Grep): 77-78 spies on start and stop
docs/research/reference-projects.md (Grep): 79 Speech and voice (180 days); 83-92 last reviewed 2026-11-29 to 2026-12-19
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433; NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-11[0-9]{2}"   BF-1103 (3), BF-1102 (15)
git log --all --format= --name-only -- "prompts/bf-11*"   bf-1100, bf-1101, bf-1102, bf-1103, bf-114b
git branch --list -a *bf-11*   bf-1100, bf-1101 (main lane), bf-1102, bf-1103
gh issue list --state all --search "BF-1100 OR ... BF-1107 in:title"   no BF-110x title
git log origin/main --since="3 days ago" -- ui/src/audio ui/src/components ui/src/store ui/public/models
  BF-1102, BF-1099, BF-1098, BF-1097, BF-1095, BF-1091, BF-1090, BF-1025, BF-1023 commits; none touches WakeWordIndicator.tsx or the README after BF-1099
```

### Absence Verified (2026-12-21, HEAD `7dde26a81`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | Production readers of the loop's detail and reason are `wakeWord.ts` and `WakeWordIndicator.tsx` | `Grep "getWakeWordState\|isWakeWordActive\|WakeWordStateDetail\|onWakeWordState\|_getStateDetail\|WakeFallbackReason\|WakeWordIndicator\|fallbackReason" ui/src --glob "!**/__tests__/**"` | `wakeWord.ts`; `WakeWordIndicator.tsx`; `IntentSurface.tsx:26`, `:29`, `:601`, `:1022` | yes |
| 2 | Tests asserting a detail or the label are those of §5 | `Grep "fallbackReason\|Voice unavailable\|onnx_load_failed\|_REASON_LABEL\|_getStateDetail\|fallback-label\|ONNX runtime failed" ui/src` | the lines listed in §5 | yes |
| 3 | Nothing outside the indicator reads `data-fallback-reason`; the new names are free | `Grep "fallback-reason\|recognition_start_failed\|_fallbackReason\|BF-1104\|offline detector" . --glob "!**/node_modules/**"` | `WakeWordIndicator.tsx:106`; BF-1104 only as a search term in the BF-1102 and BF-1103 prompts | yes |
| 4 | Outside `ui/src`, only the model README holds the old label text | `Grep "Voice unavailable\|ONNX runtime\|fallback-label\|fallback-reason\|wake-word-indicator" ui --glob "!ui/src/**"` | `ui/public/models/wake-word/README.md:27` | yes |
| 5 | `isListening` has no production reader before this change (re-run at c1 `87fd2db25`, 2026-12-22) | `Grep "\bisListening\b" ui/src` | `speechInput.ts:262` (the definition); `wakeWord.ts:23`, `:397` (this change: WW-E2, WW-E6); `speechInput.test.ts:6`, `:116`, `:119`, `:126`, `:290`, `:308`, `:371`, `:382`, `:393`. Without the word bound the search also prints the unrelated `isListeningChanged` (`hearingApi.ts`, `useHearingStore.ts`) | yes |
| 6 | In tests, only `wakeWord.micPermission.test.ts:90` calls a captured `onError` of the loop, with `'not-allowed'` | `Grep "onError\?\.\(\|onError\(" ui/src --glob "**/__tests__/**"`; `Grep "startListening: vi\.fn\(\s*(\(\|function\|async)" ui/src` (multiline) | `micPermission:90`; `agentVRM.test.tsx:110` (a model loader, not speech); a Python string in `ownedStepsApi.test.ts:252`; the second: `voiceE2E.preload.bf1029s2.test.tsx:32` (returns a handle, calls nothing) and `micPermission:14` | yes |
| 7 | Text readers of the changed files: `?raw`, `import.meta.glob`, and readers outside `ui/src` (re-run at c1 `87fd2db25`, 2026-12-22) | `Grep "(wakeWord\|WakeWordIndicator\|README).*\?raw\|import\.meta\.glob" ui/src`; `Grep "wakeWord\|WakeWordIndicator\|wake-word/README" . --glob "{scripts/**,tests/**,ui/e2e/**,ui/*.ts,ui/*.js,ui/*.mjs,.github/workflows/**}"` | `wakeWord.lazyLoad.test.ts:5`; `singleEntry.guard.ad1308.test.ts:9` (its glob takes both changed production files and matches only the `open*` names, §5); `scripts/wave-close-precheck.ps1:172`; `tests/test_wave_close_precheck.py:49`, `:73`; no reader of the README | yes |
| 8 | The indicator mounts only inside IntentSurface, which mounts once | `Grep "<IntentSurface\b\|<WakeWordIndicator\b" ui/src --glob "!**/__tests__/**"` | `App.tsx:130`; `IntentSurface.tsx:1022` | yes |

### Round 1 repair, verified at c1 `87fd2db25` (2026-12-22)

```
Grep "width: 380|z\.bridge" ui/src/components/BridgePanel.tsx   402 width: 380; 408 zIndex: z.bridge
Grep "bridge:" ui/src/components/ui/tokens.ts   30 bridge: 26
Read wakeWord.ts 363-372   367 heldBy = _holderAboveWakeWord(); 368-371 park and return; 372 _listening = startListening(
Grep wakeWord.ts "_onWake\(routed\)|_setState\(isFallback"   484 and 729 (the capture announcements, in `_ingestTranscript` and in `_simulateWakeFire`); 593 (the callback); 599 and 606 (the re-arm announcements of the commit and of the cancel)
Grep wakeWord.ts "_listening = null"   690 (teardown)
Grep "stopWakeWordLoop" ui/src --glob "!**/__tests__/**"   wakeWord.ts:123, 188, 209, 295, 378; IntentSurface.tsx:24, 305
Grep IntentSurface.tsx "setWakeWordEnabled|startWakeWordLoop\("   302 only
Grep IntentSurface.tsx "Ask ProbOS"   2438 (placeholder), 2659 (the collapsed pill)
Read useStore.ts 1971-1978   wakeWordEnabled read from localStorage 'hxi_wake_word_enabled'
git rev-parse <base>:ui/src/components/WakeWordIndicator.tsx   4cdd42eb76d7c1665bacbb5dfb3f60ed7f2958c3 (the §15 blob)
git show <base>:ui/src/components/WakeWordIndicator.tsx | grep -n   129-132 the dot's style; 140-164 the three labels
Grep "wake-word-(indicator|fallback-label|parked-label|trigger-label)" . (no node_modules)   the indicator; TI; WakeWordIndicator.test.tsx; WakeWordIndicator.park.bf1099.test.tsx; the BF-1099, BF-1103, BF-1104 prompts
Grep "openAgentProfile|openGroupChatThread|openWardRoom" wakeWord.ts, WakeWordIndicator.tsx   no match in either
Grep scripts/wave-close-precheck.ps1 "wakeWord|function Get-ExportedSymbols"   55, 172
git show <c1>:TF | grep -n   72-73 the helper; 79 hear's docstring; 145 its one call
git diff <base> <c1> -- wakeWord.ts WakeWordIndicator.tsx | grep -n -E "^[-+][[:space:]]*export"   nothing
```

## Build notes

Written at M3 on 2026-12-22 from the tree at `5c1daba2c` (branch `fix/bf-1104-wake-word-fallback-label-and-failed-start-20261221`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (9 new cases in 2 new files and 5 edited cases in 3 existing files, 12 of the 24 cases in the five files red on the base; 21 blocks; 11 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-21, written against BF-1103's first candidate (`7dde26a81`) and re-anchored at this change's base, the head of BF-1103's pull request (`ebce6048a`, merged as `52a97a8fc`): the six blobs it edits are the same there. The number BF-1104 was re-checked on 2026-12-22 at 06:2xZ with the orchestrator's enumeration (`enum_bf.ps1`: no BF number above 1103 on its sources; BF-1104 appears only as this branch's name). One line of the draft was corrected before it was saved (section 6's `Files` line names the two mutated files by their base names, as the campaign's runner reads it). The build took three review rounds: round 1 (the whole candidate) returned `NOT READY` with eleven P3 findings and none in the loop's production code, round 2 (the delta of the repair) returned `NOT READY` with one P3 finding in an evidence line, and round 3 (the one-line delta of that repair) returned `READY` with no findings and `Size findings: 0`.

### What was built

- `e2c7d6dec` BF-1104: the build prompt (the wake-word loop's fallback reason survives its states, the label says what is true, and a recognition that fails to start turns the loop off visibly)
- `adc725b86` BF-1104 M1: the tests first (twelve of the 24 cases in the five files are red on the base)
- `87fd2db25` BF-1104 M2: the loop owns its fallback reason, the fallback label discloses the browser recognizer, and a recognition that fails to start turns the loop off (candidate c1, reviewed in round 1)
- `295ca8349` BF-1104: the contract after review round 1 (the Architect's 35 pairs on the findings R1 to R11 and the label's layout)
- `f8b61caad` BF-1104 c2: the indicator's labels stack in one right-aligned column and the one-caller test helper is inlined (candidate c2, reviewed in round 2)
- `7272add9c` BF-1104: the contract after review round 2 (R12: one evidence line of section 15 recorded three of the five matches of its own search; no code change: the `ui` tree equals c2's)
- `5c1daba2c` Merge origin/main (52a97a8fc) into the BF-1104 branch before its broad gate (a clean merge that changes no file: the merged tree equals the branch's own tree, `c8c1e7edd`; main moved with this lane's pull request 2229, whose head is this change's base)

The base of this change is `ebce6048a`. `git diff --numstat ebce6048a f8b61caad -- ui` (465 insertions, 54 deletions in 8 files; the `ui` tree is `cbe04c1ba7a982f9fab57e15b9faebf569877f9b` at c2 and at the commit after it):

```
8	5	ui/public/models/wake-word/README.md
151	0	ui/src/__tests__/WakeWordIndicator.fallback.bf1104.test.tsx
4	1	ui/src/__tests__/WakeWordIndicator.test.tsx
208	0	ui/src/__tests__/wakeWord.fallbackReason.bf1104.test.ts
11	7	ui/src/__tests__/wakeWord.park.bf1099.test.ts
1	1	ui/src/__tests__/wakeWord.triggers.bf1103.test.ts
26	5	ui/src/audio/wakeWord.ts
56	35	ui/src/components/WakeWordIndicator.tsx
```

The three production files are the contract's 15 production blocks (WW-E1 to WW-E8 in `wakeWord.ts`; WI-E1 to WI-E6 in `WakeWordIndicator.tsx`, of which WI-E5 and WI-E6 were added after round 1; RM-E1 in the model README), the six edit blocks of three existing test files are T1-E1 to T1-E4, T2-E1 and T3-E1, and the two new test files are its two whole-file blocks (TF and TI). The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied the blocks to the base's files in memory (each SEARCH once at its step; each `old` line of section 6 once) and emitted the expected files, for the draft, for the contract as saved (19 blocks) and after the round 1 repair (21 blocks; `oracle-bf1104` and `oracle-bf1104-r1`); its companion `emit_newfile_blocks.py` wrote the two whole-file blocks, and `tsc_oracle.ps1` type-checked the first emission in a scratch work tree before the Builder started (exit 0, 29.9 s). The sha256 of each file (working-tree line endings), which the files in the tree equal after each commit:

| File | Base (`ebce6048a`) | At c2 |
|---|---|---|
| `wakeWord.ts` | `175DC9081A5F5AEFE725C369A7AE21E0474D81B47304F3805C5B5F126EF4080C` | `D513706A82876EC493367A042D6B57D56187E11DB804E39BCB7E4EB66B41ADFA` (29,427 bytes; unchanged since c1) |
| `WakeWordIndicator.tsx` | `1828B9128C9C2E3DAE366C3A73B68AF79352E18FB61B6A3EB814AC7793F29686` | `A06750937587756A13EF10B58F338FF3DF00316A8FA0E1DDE74DD3325BC83035` (7,524 bytes; at c1 `9FFD3BFCAF6898FAB35F29605E933BA5E30C910930230B73E2134C22F00B1D61`, 6,838 bytes) |
| `wake-word/README.md` | `7ACA87A239C97EF3621AD8612CD3DBDDB9BCD2494D260EB7D9FD85FA5519CBC4` | `166D17BB8732D9DF0BDE148C152A2D0CAA45F71555BC9B718AC86C999A008C48` (1,697 bytes; unchanged since c1) |
| `wakeWord.park.bf1099.test.ts` | `4DC4BA63E1E391F55010AB470B26B3A608B877A15C6D2A576F00070784201301` | `6608633AE3496FF3AE72F0C2A0A5956AF6755EC35E9F4AE35425F10AC8487253` (12,635 bytes; unchanged since c1) |
| `WakeWordIndicator.test.tsx` | `5A24304EA375200A621F3AE59A422B67A80A0278FCEF6C1B420DBDF66EAD294C` | `B058B49C6A75919734216AD1A40BB63836D0DF63C52F6BE08F965D62844AB6AE` (2,655 bytes; unchanged since c1) |
| `wakeWord.triggers.bf1103.test.ts` | `4846DCDF07091F3F08957CD8AB8B3F8BD8C445449832698759F0841E7055A3DB` | `691ADAC44CB85519C70D563298ABACA87A3A802DE6B209F4A17A0EC88839DCB5` (8,697 bytes; unchanged since c1) |
| `wakeWord.fallbackReason.bf1104.test.ts` (new) | none | `F2D9D76CF3074ADE7D923446209B9F2D951F5199A7205E4C295E0A0ACBC2288F` (9,123 bytes; at c1 `AE37E220516427CA41CC3ECA275167740E6C1E9B7F15A6CCDD4B242044B613C8`, 9,252 bytes) |
| `WakeWordIndicator.fallback.bf1104.test.tsx` (new) | none | `812809AD9B20314ACBD1A64991097DC7238E06FCC1077B4E4EF3F3B458003AF0` (6,382 bytes; unchanged since c1) |

### Red first (M1) and the focused set (M2)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`), and the orchestrator's own runs:

| Run | Tree | Files | Tests |
|---|---|---|---|
| Base A (the ten existing files of Run A; the Builder) | base | 10 | 39 passed; 0 `not wrapped in act` lines |
| Base B (Run B, 6 files; the Builder) | base | 6 | 71 passed; 69 act lines and 26 "Approval capability queue read failed" lines |
| Run M1 (the five test files; the Builder, `m1-bf1104-red`) | the base's production files, M1's tests | 5 | 12 failed, 12 passed (24) |
| The same five test files (the orchestrator, `bf1104-c1-tests-on-base`) | the base's production files, c1's tests | 5 | 12 failed, 12 passed (24) |
| Run A (12 files; the Builder, `m2-bf1104-runA`) | c1 | 12 | 48 passed; 0 act lines |
| Run B (6 files; the Builder, `m2-bf1104-runB`) | c1 | 6 | 71 passed; 69 act lines and 26 approval lines (the same as the base) |
| TF alone (the orchestrator, `bf1104-c2-tf`) | c2 | 1 | 6 passed |
| Run A (12 files; the orchestrator, `bf1104-c2-runA`) | c2 | 12 | 48 passed; 0 act lines |
| Run B (6 files; the orchestrator, `bf1104-c2-runB`) | c2 | 6 | 71 passed; 69 act lines and 26 approval lines |

M1's 12 failures were each an assertion failure at the first assertion the contract's section 4 table names (line numbers at c1): F-R1 (TF:119, the capture's detail is `{ trigger: 'computer' }` without `fallbackReason`), F-S1, F-S2 and F-S3 (TF:153, :178 and :198, the state is `fallback-armed`, not `off`, after each case's premise: the constructor was called once and no recognizer exists; the second recognizer's `start()` threw; the re-arm's recognizer's `start()` threw), I-L1 (TI:97, the label is `Voice unavailable: ONNX runtime failed to load`), I-L2 (TI:123, no fallback label while parked), I-S1 (TI:146, `data-state` is `fallback-armed`, not `off`), the three edited cases of the park file L-P1, L-D1 and L-G2 (park:146, :169 and :231, the parked detail lacks `fallbackReason`), case 17 of the indicator file (:56, the label text differs) and T-K1 of the triggers file (:186, the capture's detail lacks `fallbackReason`); the new guards F-G1 and F-G2 and the other ten cases of the five files are green on the base. Round 1's repair (c2) changed TF's F-S1 only by inlining a one-caller helper: its red/green status is unchanged (TF alone is green on c2's production files, red at the same first assertion on the base).

### Campaign of record

The orchestrator's runner `run_rows_generic2.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of the test file section 6 names per row, the file restored and hashed after each run, on the candidate's tree (the production files equal the oracle's emission). First on c1 (labels `b1104-`, 06:45:43 to 06:47:22Z on 2026-12-22), then, because round 1's repair changed TF (the killer of W4, W6 and W7) and the indicator (the mutated file of I1 to I4), those seven rows and the baseline again on c2 (labels `b1104r1-`, 09:21:23 to 09:22:29Z; `wakeWord.ts` is unchanged, so W1, W2, W3 and W5 stand):

| Row | File mutated | Test file run | On c1: failed of total, cases | On c2: failed of total, cases |
|---|---|---|---|---|
| BASE (the new test files, unedited code; on c2 the four test files of section 6) | none | TF and TI (c2: TF, TI, T1, T2) | 0 of 9 | 0 of 20 |
| W1 | `wakeWord.ts` | TF | 4 of 6: F-G1, F-G2, F-R1, F-S1 | not rerun |
| W2 | `wakeWord.ts` | TF | 4 of 6: F-G1, F-G2, F-R1, F-S1 | not rerun |
| W3 | `wakeWord.ts` | TF | 4 of 6: F-G1, F-S1, F-S2, F-S3 | not rerun |
| W4 | `wakeWord.ts` | TF | 3 of 6: F-S1, F-S2, F-S3 | 3 of 6: F-S1, F-S2, F-S3 |
| W5 | `wakeWord.ts` | TF | 1 of 6: F-G2 | not rerun |
| W6 | `wakeWord.ts` | TF | 2 of 6: F-S1, F-S2 | 2 of 6: F-S1, F-S2 |
| W7 | `wakeWord.ts` | TF | 3 of 6: F-S1, F-S2, F-S3 | 3 of 6: F-S1, F-S2, F-S3 |
| I1 | `WakeWordIndicator.tsx` | TI | 2 of 3: I-L1, I-L2 | 2 of 3: I-L1, I-L2 |
| I2 | `WakeWordIndicator.tsx` | TI | 1 of 3: I-L2 | 1 of 3: I-L2 |
| I3 | `WakeWordIndicator.tsx` | TI | 2 of 3: I-L1, I-L2 | 2 of 3: I-L1, I-L2 |
| I4 | `WakeWordIndicator.tsx` | TI | 1 of 3: I-S1 | 1 of 3: I-S1 |

0 restore failures in the 12 runs on c1 and in the 8 on c2; every run ended as expected (the runner's `expect_ok`), and every named killer is among the failed cases of its row (the table lists all the failed cases: several rows also fail others, which follow from the code: W1 and W2 remove the reason that F-G1, F-G2 and F-S1's retry read). The equivalent mutant of section 6 (removing the reason's clear at teardown) is not run: the contract scopes its equivalence to the production callbacks (a completion callback that stops the loop, see S1 below, is the one ordering that shows the difference). The layout repair has no row: jsdom computes no layout, and a case reading its inline style would restate the code; the browser layout run below is its check.

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1` (milestones `bf1104-c1` and `bf1104-c2`): **exit 0 on c1** in 23.1 s (peak 1,352 MB) and **exit 0 on c2** in 20.1 s (peak 1,332 MB). The guarded vitest runs strip types, so the first emission of the new test files was also type-checked before the Builder started (`tsc_oracle.ps1`, the lesson of BF-1102).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards): on c1 in a scratch work tree (07:00 to 07:21Z, no gate running): shard 1 285 files, 3518 passed (654.3 s, peak 1,384 MB), shard 2 284 files, 3277 passed and 1 skipped (597.3 s, peak 1,475 MB): **569 files, 6795 passed and 1 skipped** (BF-1103's run: 567 files, 6786 and 1; the difference is this change's 2 new files and 9 new cases); the operator's live archive was unchanged after each shard. The repair (c2) changed the indicator and TF, so the suite ran again on c2 (09:25 to 09:44Z, the same way: one worker, two shards, no gate running, the nightly's capture on the host): shard 1 285 files, 3518 passed (606.0 s, peak 1,375 MB), shard 2 284 files, 3277 passed and 1 skipped (547.7 s, peak 1,448 MB): **569 files, 6795 passed and 1 skipped**, the same counts as c1; the operator's live archive was unchanged after each shard.
- Two real-browser checks by the orchestrator (record `live-bf1104-chromium.md`, outside the repository): Chromium through Playwright against vite dev servers (the store is reachable as `window.__store` only in a dev build), every `/api/**` request answered inside the browser, both sockets stubbed and the model route answering 404, so nothing reached a vessel; a fake `SpeechRecognition` counts constructions, starts and aborts and throws from its constructor on request. The stored toggle is set before the page loads (the lesson of BF-1103's first run) and each page asserts its premise first (toggle off, no recognizer, no model request, no indicator): true on all four pages of the first check and on all three of the layout run. **The label and the failed start (c1 against the base):** the candidate's label read "Wake word on browser speech recognition (offline detector not running); some browsers send all it hears to their vendor" when armed, while capturing a command and when armed again, and the command was posted once; the base read "Voice unavailable: ONNX runtime failed to load" when armed and showed no label while capturing and afterwards. With a recognizer whose constructor throws, the candidate ended `off` with the reason `recognition_start_failed`, the failed-start label, one circle and no recognizer (the store's toggle still on; switching it off left the label shown, the contract's stated limit; switching it on again armed in 103 ms with the fallback label), and the base stayed `fallback-armed` with two circles and no recognizer. **The layout (found by this check on c1, repaired in c2):** the first candidate's label was one 720 px line, so at 1280 px it ran across the centre "Ask ProbOS..." pill, parked it shared one 1,056 px line with the parked label (no separator; crossing the pill at 1920 px as well), and at 390 px the dot shrank to about 8 px; the Architect ruled one right-aligned column at most 360 px wide beside a dot that keeps its size (WI-E5, WI-E6), and the run on c2 (viewports 1280 x 720, 1920 x 1080 and 390 x 844, both states, the pill found by its text, boxes read from the page) shows the indicator's left edge at 882 px at 1280 and 1522 px at 1920 against the pill's right edge at 720 and 1040 px, the parked label on its own line beneath the three-line fallback label, and at 390 px the indicator inside the viewport with a 16 x 16 dot (the column still overlaps the pill there: a stated limit). The checks do not show the Captain's live check of section 12 (a real microphone and a vessel), a real browser's own start failure (it cannot be caused on demand: the probe makes the constructor throw, as step 4 of the live check does in the console), the recognition's own `onend` restart (the fake never fires it; the unit case F-S2 covers it), or Edge and Firefox.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), by reading.

- **Round 1** (the whole candidate c1, 57 minutes): `NOT READY`, `Size findings: 1`, eleven P3 findings and none in the loop's production code: the label strings, the reason's lifetime, the failed-start branch on its three paths, the blocks and the campaign all held. R1: the Captain's steps lacked two prerequisites (nothing else may hold the microphone, or the loop parks at its start; the open Bridge covers the indicator). R2: the browser recipe's retry could be two store writes in one JavaScript turn. R3: the equivalent-mutant claim ("no test can observe a stale reason") was false: `_commitUtterance` calls `onWake` and then announces armed without a check. R4: section 8's "unchanged" list contradicted section 2. R5: the rejected-alternative sentence rejected the indicator reading the `fallback-` prefix, which the implementation does to choose wording. R6: "no case holds a deferred promise" was false for the triggers file. R7: the readers-as-text inventory omitted the single-entry guard's real glob and `scripts/wave-close-precheck.ps1`. R8: Absence row 5's search also matched `isListeningChanged`. R9: the stale handle's lifetime. R10: the decision entry's rule dropped "after the three existing branches". R11 (size): `throwingRecognizerClass` had one caller. S1 (pre-existing, injected-only): the same `_commitUtterance` ordering. The orchestrator's own browser run added the layout defect (L1). The Architect's repair: 35 pairs on the contract (A1 to A35), the blocks WI-E5 and WI-E6 and a changed WI-E1 comment, and TF's helper inlined (R11 deleted in this round, with the round's other repairs).
- **Round 2** (the delta c1 to c2: the contract's 35 pairs, the indicator and TF; 20.6 minutes): `NOT READY`, `Size findings: 0`, one P3 finding. R1 to R11 and L1 resolved; the deferral of S1 accepted. R12: the appended evidence line for the search `_onWake\(routed\)|_setState\(isFallback` recorded three of the five matches the search prints (484 and 729, the two capture announcements, were missing); the orchestrator verified it by command, re-ran the other lines of that evidence block against their own searches (they agree) and corrected the one line.
- **Round 3** (the one-line delta c2 to c3): `READY`, `Size findings: 0`, no findings (a narrow re-read, 9 minutes). R12 is resolved: the stated search prints exactly the five lines the repaired line records (484 and 729 the two capture announcements, 593 the callback, 599 and 606 the re-arm announcements of the commit and of the cancel; each role was read in `wakeWord.ts`); the delta is one line of the contract and the `ui` tree equals c2's; the other lines of that evidence block reproduce at their stated revision (the Bridge's width and z-index, the `_listening` clear, the `stopWakeWordLoop` list, the files that name the four test ids, the precheck script's two lines, TF's helper lines); no other sentence cites the old record; the commit message ends with `Refs #2034`. Like every round it ran nothing; it noted that the committed blobs are LF while the working tree is CRLF (`core.autocrlf`), which is not a defect of the candidate.

### Departures

None in the production code: its files at c2 equal the oracle's final stage. The contract's text changed after the build: 35 pairs after round 1 (A1 to A35: the Architect's; his own expected count of `flexShrink: 0` in the contract was 1 and is 2, WI-E5 and the section 10 brief, which no sentence of the contract depends on), and one line of section 15's appended evidence after round 2 (the orchestrator's correction of the Architect's record, R12). TF and the indicator changed after round 1 (c2). The first oracle's runner copy for c2 (`hashes.runner.json`) was written by hand from the emission and cross-checked against it (8 of 8 hashes equal). The delta Builder made the two files' edits only (no test run: a gate held the host), and the orchestrator ran the focused set, the campaign rows, `tsc -b` and the browser on c2.

### Findings recorded

- **S1** (section 9), to be filed on #2034 as a new item after the merge, after a duplicate search: `_commitUtterance` announces `armed` or `fallback-armed` unconditionally after `onWake`; if the callback stops the loop, the late announcement leaves the state armed with no listening invocation, lease or `onWake`, and the next `startWakeWordLoop` returns at once (it refuses a start while the state is not `off`) until a stop runs. The ordering is older than this change, and no production callback stops the loop (the only production call of `stopWakeWordLoop` outside the module is the effect cleanup, `IntentSurface.tsx:305`).
- **An empty label column** (the state with no label at all, for instance armed on the ONNX path, which `_loadOnnxRuntime` never reaches) leaves a 6 px gap beside the dot: noted by round 2, no reachable state.
- **Stated limits** (section 9): a mount of the indicator in the middle of a loop shows the state without its detail (nothing in production reaches it); on-device recognition is a new capability and is not in this change; after a failed start, switching the toggle off leaves the off label shown until the next start (as a refused microphone does today); the stale `_listening` handle after a failed first start or re-arm is harmless; on a narrow window (390 px) the label column still overlaps the centre pill, and nothing is blocked (`pointer-events: none`).
- **The Captain's live check** (section 12, optional, after the merge): a free microphone and the Bridge closed are now prerequisites; it needs Chrome or Edge, his microphone and a vessel.
