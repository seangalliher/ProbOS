# BF-1029 slice 3 -- an inference failure names its class, and conversation mode hears again after a press reloads the model (#1964)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Status:** ready to build after BF-1029 slice 2 (A, branch `fix/bf-1029-s2-speech-model-preload-20261217`) merges, on that day's `origin/main`. Drafted against the work tree `4f6fc747f` (A's M3; tree `c175ff23`). Re-verify on the day it is claimed (§16, Builder steps). **Dependencies:** BF-1011, BF-1029 S1 (#2185), S2 (A), BF-1088 (#2188), BF-1032 (#2190). **Tests:** §4, Counts. **Numbers:** BF-1029 is the issue's own; no new AD or BF. **This slice does not close #1964**: S4 remains.

**The issue's acceptance lines:** "Diagnosable inference failure: keep the fixed failure codes, but record a bounded, sanitized error class ... shown to the Captain" and "Recover from a stuck mic: an inference failure releases the mic and returns it to a clear, re-armable state." (#1964, fix items 3 and 5)

**License posture.** No new dependency and no copied code.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- The worker classifies the error its pipeline call threw into one of five fixed words and posts only the word.
- The status keeps the word; the failure line and the mic tooltip say it.
- A conversation arm whose capture a worker failure cancelled taps the next worker that an explicit arm (a mic press) starts.

**Not in scope. Changing any of these is a hard stop:**
- Every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`.
- The four failure codes and the texts of `load-failed`, `worker-failed` and `invalid-model`.
- The status regions' layout. The failure region keeps `whiteSpace: 'nowrap'` (`ProfileChatTab.tsx:3428`).
- The press path (`ProfileChatTab.tsx:3107-3260`), BF-300's gate and the call-open preload (S2).
- `voiceActivity.ts`, `speechMicDevice.ts`, `useMeetingMic.ts`, `IntentSurface.tsx`.
- Device and dtype (S4). A server log line (deferred; §10).
- The live vessel's `D:\ProbOS\ui\dist`: never built into.

## 1. Problem (anchors at `4f6fc747f`)

1. **The cause of an inference failure cannot be read.**
   - The worker's `catch` drops the error (`transformersWorker.ts:154-155`) and posts `reason: 'inference'` only (`:157`, `:122`).
   - The status carries no cause (`transformersSttStatus.ts:35`). The line says only "loaded but could not transcribe" (`ProfileChatTab.tsx:168-169`).
   - BF-1011 measured medium's failure as a bare number, `"1291151464"`, on 82 of 82 clips (`prompts/bf-1011-hxi-stt-configured-model.md:196`). It left the upstream cause open (`:738`).
2. **A worker failure leaves conversation mode deaf, even after the model loads again.**
   - `_failWorker` cancels every capture (`transformersStt.ts:706-707`). That includes the controller's unscoped capture, armed once at `conversationController.ts:365`.
   - The controller keeps its state (`listening`, or `silence_pending` with its release timer) and is never told.
   - A press arms a *scoped* capture and starts a new worker (`ProfileChatTab.tsx:3220`; `transformersStt.ts:855`). It takes no arbiter lease (the arbiter is used only by `speechInput.ts` and the controller), so it never pre-empts or re-arms the controller.
   - Conversation mode hears nothing until the mic mode changes or the view re-arms (`ProfileChatTab.tsx:2548`).
   - The press path's own release on failure works (`ProfileChatTab.tsx:597-606`).

## 2. Solution

### 2.1 The class (`ui/src/audio/sttErrorClass.ts`, a new leaf module)

`TransformersSttErrorClass = 'out-of-memory' | 'unsupported-op' | 'native-exception' | 'backend-error' | 'unknown'`. The type lives in the status module, which owns the status shape. The rules read the error's `name` and the first 2000 characters of its `message` (a thrown string is read as the message). The first rule that matches wins:

| Order | Class | Matches |
|---|---|---|
| 1 | `out-of-memory` | the message names `out of memory`, `bad_alloc`, `allocation failed`, `failed to allocate`, `could not allocate` or `Aborted(OOM)` (case-insensitive) |
| 2 | `unsupported-op` | ORT code 9 (`ORT_NOT_IMPLEMENTED`), or the message names `not implemented`, `could not find an implementation` or `unsupported` |
| 3 | `native-exception` | a thrown number, or a message that is only digits (BF-1011's measured shape) |
| 4 | `backend-error` | any other ORT run error (`ERROR_CODE: <n>`), or a WebAssembly trap (`name === 'RuntimeError'`) |
| 5 | `unknown` | anything else, and any object whose property read throws |

The classifier never throws, because the worker calls it inside a `finally` that must complete the job.

### 2.2 The path

- **Worker:** the class is posted in `complete` as `errorClass` with `reason: 'inference'`, never the error's text (BF-1011 A1 is kept).
- **Speech module:** it keeps the word only when `isSttErrorClass` accepts it. `_failWorker` writes it into the `error` status.
- **Status store:** `errorClass` is present only with `inference-failed`, and only when valid. `_sameStatus` compares it.
- **View:** `inference-failed` with a class says `loaded but could not transcribe (<cause>).`. Without a class it is BF-1011's text, unchanged.

| Class | The words in parentheses |
|---|---|
| `out-of-memory` | the browser ran out of memory |
| `unsupported-op` | the browser cannot run one of its operations |
| `native-exception` | its engine stopped with an internal error |
| `backend-error` | its engine reported an error |
| `unknown` | the cause was not recognized |

### 2.3 Conversation mode after a failure (`conversationController.ts`)

- After arming the speech model, the arm watches the **status store**. It does not watch the speech module: 28 test files factory-mock `transformersStt`, and the status store is mocked by none.
- When the status becomes `error`, the arm marks its capture lost.
- When the status next leaves `error` for a state with a worker (`resolving`, `loading` or `ready`), which only an explicit arm causes after a failure, the arm calls `armTransformersStt()` once.
  - The call runs in a microtask, because the new worker's status is published from inside the other arm's `_startInit`, before that arm's queue flush and tap (`transformersStt.ts:550-552`, `:855-858`).
  - In the microtask it re-checks that the arm is still the owner and that the status is neither `error` nor `idle`.
- **The arm never starts a worker after a failure itself.** The arm stays armed, the error line still says "Press the mic to retry", and a press both retries the model and brings conversation mode back.
- The watch ends at teardown, and teardown clears the mark.

### 2.4 Rejected

- **Disarm the controller on failure.** Nothing re-arms it until the view's effect re-runs, so the press still would not bring conversation mode back.
- **Re-arm automatically on the next speech.** It reloads a failing model on every utterance, and BF-1011 says only an explicit arm retries.
- **A new export from `transformersStt` for the controller.** 28 factory mocks.
- **Keep the legacy capture alive through the failure** inside `transformersStt`. A deep change to the capture lifecycle (BF-320, BF-1011).
- **Post the error text, or the ORT code number, to the main thread.** Breaks A1 for little gain; the class already separates the cases S4 needs.
- **A server log line.** No route exists (§16); deferred (§10).

## 3. The change

**File map:** `ss` = `ui/src/audio/transformersSttStatus.ts`; `cl` = `ui/src/audio/sttErrorClass.ts` (new); `wk` = `ui/src/audio/transformersWorker.ts`; `ts` = `ui/src/audio/transformersStt.ts`; `pct` = `ui/src/components/profile/ProfileChatTab.tsx`; `cc` = `ui/src/audio/conversationController.ts`.

### 3.1 `ss`

**SS-a.** SEARCH
```ts
export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed';
```
REPLACE
```ts
export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed';

/** BF-1029 slice 3 (#1964): why the model could not transcribe, from a fixed set (``./sttErrorClass``); never the error's text. */
export type TransformersSttErrorClass = 'out-of-memory' | 'unsupported-op' | 'native-exception' | 'backend-error' | 'unknown';
```

**SS-b.** SEARCH
```ts
  | { readonly state: 'error'; readonly model: string | null; readonly failure: TransformersSttFailure };
```
REPLACE
```ts
  /** BF-1029 S3: ``errorClass`` only with ``inference-failed``, and only when the worker named a class of the fixed set. */
  | {
    readonly state: 'error'; readonly model: string | null; readonly failure: TransformersSttFailure;
    readonly errorClass?: TransformersSttErrorClass;
  };
```

**SS-c.** SEARCH
```ts
  bytes?: number;
  fallback?: string;
}
```
REPLACE
```ts
  bytes?: number;
  fallback?: string;
  errorClass?: string;
}
```

**SS-d.** SEARCH
```ts
    a.bytes === b.bytes && a.fallback === b.fallback;
```
REPLACE
```ts
    a.bytes === b.bytes && a.fallback === b.fallback && a.errorClass === b.errorClass;
```

### 3.2 `cl` (new file, whole)

```ts
/**
 * BF-1029 slice 3 (#1964) — the class of an in-browser speech-model inference failure.
 *
 * The worker (./transformersWorker) classifies the error its pipeline call threw and posts only the class, one
 * of a fixed set; the error's own text never leaves the worker (BF-1011 A1). ./transformersStt keeps a posted
 * class only when it is one of the set. A leaf module, so both can import it and it can be tested directly,
 * as ./transcriptFilter is.
 *
 * What the rules read:
 * - onnxruntime-web reports a failed run as an Error whose message ends
 *   "ERROR_CODE: <n>, ERROR_MESSAGE: <text>" (lib/wasm/wasm-utils.ts, checkLastError); <n> is an
 *   OrtErrorCode, and 9 is ORT_NOT_IMPLEMENTED (include/onnxruntime/core/session/onnxruntime_error_code.h).
 * - A native exception the WASM build does not convert reaches JavaScript as a bare number, or as an Error
 *   whose message is only that number: BF-1011 measured "1291151464" for Xenova/whisper-medium.en.
 * - A WebAssembly trap is a WebAssembly.RuntimeError, whose name is "RuntimeError".
 */
import type { TransformersSttErrorClass } from './transformersSttStatus';

const ERROR_CLASSES: readonly TransformersSttErrorClass[] = [
  'out-of-memory', 'unsupported-op', 'native-exception', 'backend-error', 'unknown',
];
/** Only the first this-many characters of a message are read. */
const MESSAGE_SCAN_LIMIT = 2000;
const MEMORY_PATTERN = /out of memory|bad_alloc|allocation failed|failed to allocate|could not allocate|aborted\(oom\)/i;
const UNSUPPORTED_PATTERN = /not implemented|could not find an implementation|unsupported/i;
const ORT_CODE_PATTERN = /ERROR_CODE: (\d+)/;
const ORT_NOT_IMPLEMENTED = 9;
const NATIVE_POINTER_PATTERN = /^\d+$/;

/** True for exactly the five classes. */
export function isSttErrorClass(value: unknown): value is TransformersSttErrorClass {
  return typeof value === 'string' && (ERROR_CLASSES as readonly string[]).includes(value);
}

/** The class of what a pipeline call threw. The first rule that matches wins: memory, then an unsupported
 *  operation, then a bare native exception, then any other ORT error or WebAssembly trap; anything else is
 *  unknown. Never throws: the worker calls it while completing the job. */
export function classifyInferenceError(error: unknown): TransformersSttErrorClass {
  if (typeof error === 'number') return 'native-exception';
  let name: unknown;
  let raw: unknown = error;
  if (typeof error === 'object' && error !== null) {
    try {
      ({ name, message: raw } = error as { name?: unknown; message?: unknown });
    } catch {
      return 'unknown'; // a throwing getter: the worker must still complete the job
    }
  }
  const message = typeof raw === 'string' ? raw.slice(0, MESSAGE_SCAN_LIMIT) : '';
  if (MEMORY_PATTERN.test(message)) return 'out-of-memory';
  const code = ORT_CODE_PATTERN.exec(message);
  if ((code !== null && Number(code[1]) === ORT_NOT_IMPLEMENTED) || UNSUPPORTED_PATTERN.test(message)) return 'unsupported-op';
  if (NATIVE_POINTER_PATTERN.test(message.trim())) return 'native-exception';
  if (code !== null || name === 'RuntimeError') return 'backend-error';
  return 'unknown';
}
```

### 3.3 `wk`

**WK-a.** SEARCH
```ts
 *     A ``complete`` whose pipeline call threw carries ``reason: 'inference'``
 *     (BF-1011).
```
REPLACE
```ts
 *     A ``complete`` whose pipeline call threw carries ``reason: 'inference'``
 *     (BF-1011) and the error's class, one of a fixed set (``errorClass``,
 *     BF-1029 S3); never the error's text.
```

**WK-b.** SEARCH
```ts
import type { TransformersJobEvent, TransformersJobIdentity } from './transformersStt';
// AD-1378 S1-H (S-2): the BF-309/BF-315 filter lives in its own module so it can be tested directly.
import { isMeaningfulTranscript } from './transcriptFilter';
```
REPLACE
```ts
import type { TransformersJobEvent, TransformersJobIdentity } from './transformersStt';
import type { TransformersSttErrorClass } from './transformersSttStatus';
// AD-1378 S1-H (S-2): the BF-309/BF-315 filter lives in its own module so it can be tested directly.
import { isMeaningfulTranscript } from './transcriptFilter';
// BF-1029 S3 (#1964): the fixed set of inference error classes, and the rules that pick one.
import { classifyInferenceError } from './sttErrorClass';
```

**WK-c.** SEARCH
```ts
    const finish = (outcome: 'success' | 'error', reason?: 'inference'): void => {
      if (finished) return;
      send({ type: 'transcribing', active: false });
      // BF-1011 A1: a fixed code, never library or exception text.
      send(reason ? { type: 'complete', outcome, reason } : { type: 'complete', outcome });
```
REPLACE
```ts
    const finish = (outcome: 'success' | 'error', errorClass?: TransformersSttErrorClass): void => {
      if (finished) return;
      send({ type: 'transcribing', active: false });
      // BF-1011 A1: a fixed code, never library or exception text. BF-1029 S3 (#1964): a failed pipeline call
      // also carries its class, from the fixed set in ./sttErrorClass.
      send(errorClass ? { type: 'complete', outcome, reason: 'inference', errorClass } : { type: 'complete', outcome });
```

**WK-d.** SEARCH
```ts
    let inferring = false;
    try {
```
REPLACE
```ts
    let inferring = false;
    let thrown: unknown; // BF-1029 S3: what the pipeline call threw, classified below and never posted
    try {
```

**WK-e.** SEARCH
```ts
    } catch {
      console.warn('Local STT inference or initialization failed; completing the job without recognized text.');
    } finally {
      finish(outcome, outcome === 'error' && inferring ? 'inference' : undefined);
    }
```
REPLACE
```ts
    } catch (error) {
      thrown = error;
      console.warn('Local STT inference or initialization failed; completing the job without recognized text.');
    } finally {
      finish(outcome, outcome === 'error' && inferring ? classifyInferenceError(thrown) : undefined);
    }
```

### 3.4 `ts`

**TS-a.** SEARCH
```ts
import { registerSpeechModelPreloader } from './speechModelPreload';
import {
  IDLE,
  getTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttFailure,
  type TransformersSttFallback,
} from './transformersSttStatus';
```
REPLACE
```ts
import { registerSpeechModelPreloader } from './speechModelPreload';
import { isSttErrorClass } from './sttErrorClass';
import {
  IDLE,
  getTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttErrorClass,
  type TransformersSttFailure,
  type TransformersSttFallback,
} from './transformersSttStatus';
```

**TS-b.** SEARCH
```ts
  | { type: 'complete'; outcome: 'success' | 'error'; reason?: 'inference' }
```
REPLACE
```ts
  | { type: 'complete'; outcome: 'success' | 'error'; reason?: 'inference'; errorClass?: TransformersSttErrorClass }
```

**TS-c.** SEARCH
```ts
function _failWorker(session: WorkerSession, failure: TransformersSttFailure): void {
  if (_session !== session) return;
  _session = null;
  session.detach();
  _cancelRetry(); // a failed session retries nothing
  setTransformersSttStatus({ state: 'error', model: session.model, failure });
```
REPLACE
```ts
function _failWorker(session: WorkerSession, failure: TransformersSttFailure, errorClass?: TransformersSttErrorClass): void {
  if (_session !== session) return;
  _session = null;
  session.detach();
  _cancelRetry(); // a failed session retries nothing
  // BF-1029 S3 (#1964): only an inference failure passes a class, and only one of the fixed set.
  setTransformersSttStatus(errorClass === undefined
    ? { state: 'error', model: session.model, failure }
    : { state: 'error', model: session.model, failure, errorClass });
```

**TS-d.** SEARCH
```ts
      // every later job, so the worker is retired whichever job it was; the next arm retries
      // with a fresh worker for the configured model.
      _failWorker(session, 'inference-failed');
```
REPLACE
```ts
      // every later job, so the worker is retired whichever job it was; the next arm retries
      // with a fresh worker for the configured model. BF-1029 S3: a class outside the fixed set is dropped.
      _failWorker(session, 'inference-failed', isSttErrorClass(msg.errorClass) ? msg.errorClass : undefined);
```

### 3.5 `pct`

**P-a.** SEARCH
```ts
import {
  getTransformersSttStatus, onTransformersSttStatus, type TransformersSttStatus,
} from '../../audio/transformersSttStatus';
```
REPLACE
```ts
import {
  getTransformersSttStatus, onTransformersSttStatus, type TransformersSttErrorClass, type TransformersSttStatus,
} from '../../audio/transformersSttStatus';
```

**P-b.** SEARCH
```ts
/** BF-1011: the visible text for a failed in-browser speech model; also the tooltip's error line. */
function sttFailureText(status: Extract<TransformersSttStatus, { state: 'error' }>): string {
```
REPLACE
```ts
/** BF-1029 slice 3 (#1964): what each inference error class says, in the failure line's parentheses. */
const STT_ERROR_CLASS_TEXT: Record<TransformersSttErrorClass, string> = {
  'out-of-memory': 'the browser ran out of memory',
  'unsupported-op': 'the browser cannot run one of its operations',
  'native-exception': 'its engine stopped with an internal error',
  'backend-error': 'its engine reported an error',
  unknown: 'the cause was not recognized',
};

/** BF-1011: the visible text for a failed in-browser speech model; also the tooltip's error line. */
function sttFailureText(status: Extract<TransformersSttStatus, { state: 'error' }>): string {
```

**P-c.** SEARCH
```ts
    case 'inference-failed':
      return `Speech model ${model} loaded but could not transcribe. Press the mic to retry, or configure another model (cognitive.transformers_model).`;
```
REPLACE
```ts
    case 'inference-failed': {
      // BF-1029 S3: a status with no class (none named, or one outside the fixed set) keeps BF-1011's text.
      const cause = status.errorClass === undefined ? '' : ` (${STT_ERROR_CLASS_TEXT[status.errorClass]})`;
      return `Speech model ${model} loaded but could not transcribe${cause}. Press the mic to retry, or configure another model (cognitive.transformers_model).`;
    }
```

### 3.6 `cc`

**C-a.** SEARCH
```ts
  onTransformersTranscript as _onWhisperTranscript,
} from './transformersStt';
```
REPLACE
```ts
  onTransformersTranscript as _onWhisperTranscript,
} from './transformersStt';
// BF-1029 S3 (#1964): the status store, not the speech module, so the 28 factory mocks of that module stay as they are.
import { getTransformersSttStatus, onTransformersSttStatus } from './transformersSttStatus';
```

**C-b.** SEARCH
```ts
let _bargeInDisarm: (() => void) | null = null;
let _ownershipGeneration = 0;
```
REPLACE
```ts
let _bargeInDisarm: (() => void) | null = null;
let _sttStatusUnsub: (() => void) | null = null; // BF-1029 S3: this arm's watch on the speech model's status
let _sttCaptureLost = false; // BF-1029 S3: a speech-worker failure cancelled this arm's capture
let _ownershipGeneration = 0;
```

**C-c.** SEARCH
```ts
  // STT.
  _whisperUnsubArmed = armWhisperStt();
  if (!_owns(owner)) return;
```
REPLACE
```ts
  // STT.
  _whisperUnsubArmed = armWhisperStt();
  if (!_owns(owner)) return;
  // BF-1029 S3 (#1964): a failed worker cancels this capture; the arm taps the next worker an explicit arm starts.
  _sttStatusUnsub = onTransformersSttStatus(() => _onSttStatus(owner));
  if (!_owns(owner)) return;
```

**C-d.** SEARCH
```ts
  _vadUnsub = _subscribePcm(vadHandler);
  if (!_owns(owner)) return;
  _setState(owner, 'listening');
}
```
REPLACE
```ts
  _vadUnsub = _subscribePcm(vadHandler);
  if (!_owns(owner)) return;
  _setState(owner, 'listening');
}

/** BF-1029 slice 3 (#1964): a failed speech worker cancels every capture, this arm's too (transformersStt's
 *  ``_failWorker``), and the arm went on listening and heard nothing, even after a mic press loaded the model
 *  again. The failure is marked here. When an explicit arm elsewhere (a mic press) starts a new worker, the
 *  status leaves ``error`` and this arm taps that worker once. The arm never starts a worker after a failure
 *  itself: only an explicit arm retries a failed model (BF-1011). */
function _onSttStatus(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (getTransformersSttStatus().state === 'error') {
    _sttCaptureLost = true;
    return;
  }
  if (!_sttCaptureLost) return;
  _sttCaptureLost = false; // one tap per failure
  // The new worker's status is published from inside the other arm's session start (transformersStt.ts
  // ``_startInit``, before its queue flush), so this arm taps after that arm returns.
  queueMicrotask(() => _retapAfterFailure(owner));
}

function _retapAfterFailure(owner: ControllerOwner): void {
  const state = getTransformersSttStatus().state;
  if (!_owns(owner) || state === 'error' || state === 'idle') return;
  try {
    _whisperUnsubArmed = armWhisperStt();
  } catch {
    console.warn('Conversation mode could not tap the restarted speech model; switching the mic mode arms it again.');
  }
}
```

**C-e.** SEARCH
```ts
  if (_vadUnsub) {
    try { _vadUnsub(); } catch { /* Tier-2 */ }
    _vadUnsub = null;
  }
  _opts = null;
```
REPLACE
```ts
  if (_vadUnsub) {
    try { _vadUnsub(); } catch { /* Tier-2 */ }
    _vadUnsub = null;
  }
  if (_sttStatusUnsub) {
    try { _sttStatusUnsub(); } catch { /* Tier-2 */ }
    _sttStatusUnsub = null;
  }
  _sttCaptureLost = false; // BF-1029 S3: a failure seen by this arm is not the next arm's
  _opts = null;
```

## 4. Tests

### File 1 (new): `ui/src/audio/__tests__/sttErrorClass.bf1029s3.test.ts`

```ts
/**
 * BF-1029 slice 3 (#1964): the class of an in-browser speech-model inference failure, and the status field
 * that carries it. The messages are the shapes the rules name: onnxruntime-web's run error, a WebAssembly
 * trap, a bare native exception (BF-1011 measured "1291151464" for whisper-medium.en) and a JavaScript
 * allocation error.
 */
import { describe, expect, it, vi } from 'vitest';
import { classifyInferenceError, isSttErrorClass } from '../sttErrorClass';
import {
  getTransformersSttStatus,
  onTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
} from '../transformersSttStatus';

const MEDIUM = 'Xenova/whisper-medium.en';
const ort = (code: number, text: string): Error =>
  new Error(`failed to call OrtRun(). ERROR_CODE: ${code}, ERROR_MESSAGE: ${text}`);

describe('BF-1029 S3 classifyInferenceError', () => {
  it.each<[string, unknown]>([
    ['an ORT run error naming bad_alloc', ort(6, 'std::bad_alloc')],
    ['a JavaScript allocation error', new RangeError('Array buffer allocation failed')],
    ['an Emscripten out-of-memory abort', new WebAssembly.RuntimeError('Aborted(OOM). Build with -sASSERTIONS for more info.')],
    ['an ORT allocator failure', ort(1, 'Failed to allocate memory for requested buffer of size 6553600')],
    ['a plain out-of-memory message', new Error('Out of memory')],
    ['a could-not-allocate message', new Error('could not allocate 268435456 bytes')],
    ['a thrown string naming bad_alloc', 'std::bad_alloc'],
  ])('E1 out-of-memory: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('out-of-memory');
  });

  it.each<[string, unknown]>([
    ['ORT code 9 (ORT_NOT_IMPLEMENTED) with no text', ort(9, '')],
    ['a missing kernel', ort(1, "Could not find an implementation for ConvInteger(10) node with name '/conv/ConvInteger'")],
    ['a not-implemented message', new Error('Operator Gelu is not implemented on this backend')],
    ['an unsupported data type', ort(2, 'Unsupported data type: float16')],
  ])('E2 unsupported-op: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('unsupported-op');
  });

  it.each<[string, unknown]>([
    ['a thrown number', 1291151464],
    ['an Error whose message is only the number', new Error('1291151464')],
  ])('E3 native-exception: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('native-exception');
  });

  it.each<[string, unknown]>([
    ['an ORT run error of another kind', ort(6, 'Non-zero status code returned while running Softmax node.')],
    ['a WebAssembly trap', new WebAssembly.RuntimeError('memory access out of bounds')],
  ])('E4 backend-error: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('backend-error');
  });

  it.each<[string, unknown]>([
    ['an Error of no known shape', new Error('controlled inference failure')],
    ['a thrown string of no known shape', 'boom'],
    ['null', null],
    ['undefined', undefined],
    ['an object with no message', {}],
    ['a non-string message', { message: 42 }],
    ['an object whose message getter throws', Object.defineProperty({}, 'message', { get: () => { throw new Error('getter'); } })],
  ])('E5 unknown: %s', (_label, error) => {
    expect(classifyInferenceError(error)).toBe('unknown');
  });

  it('E6 memory wins over ORT code 9', () => {
    expect(classifyInferenceError(ort(9, 'std::bad_alloc'))).toBe('out-of-memory');
  });

  it('E7 reads only the first 2000 characters of a message', () => {
    expect(classifyInferenceError(new Error(`${'x'.repeat(1980)} bad_alloc`))).toBe('out-of-memory');
    expect(classifyInferenceError(new Error(`${'x'.repeat(2000)} bad_alloc`))).toBe('unknown');
  });

  it('E8 isSttErrorClass accepts exactly the five classes', () => {
    for (const value of ['out-of-memory', 'unsupported-op', 'native-exception', 'backend-error', 'unknown']) {
      expect(isSttErrorClass(value)).toBe(true);
    }
    for (const value of ['OOM', 'Out-of-memory', '', undefined, null, 1, {}]) {
      expect(isSttErrorClass(value)).toBe(false);
    }
  });
});

describe('BF-1029 S3 the status field', () => {
  it('ST1 the status store tells its listeners when only the class changes', () => {
    _resetTransformersSttStatus();
    const listener = vi.fn();
    const unsubscribe = onTransformersSttStatus(listener);
    try {
      setTransformersSttStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed' });
      expect(listener).toHaveBeenCalledTimes(1);
      setTransformersSttStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'unknown' });
      expect(listener).toHaveBeenCalledTimes(2);
      expect(getTransformersSttStatus()).toEqual({
        state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'unknown',
      });
      setTransformersSttStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'unknown' });
      expect(listener).toHaveBeenCalledTimes(2);
    } finally {
      unsubscribe();
      _resetTransformersSttStatus();
    }
  });
});
```

### File 2 (edit): `ui/src/__tests__/transformersStt.bf1011.test.tsx`, inside `describe('BF-1011 A1 inference failure')`

SEARCH
```ts
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
  });
});

describe('BF-1011 transformersSttStatus store', () => {
```
REPLACE
```ts
    expect(FakeWorker.instances[1].posted[0]).toEqual({ type: 'init', model: MEDIUM });
    expect(getTransformersSttStatus()).toEqual(loading(MEDIUM));
  });

  // BF-1029 slice 3 (#1964): the worker's class reaches the status, and only from the fixed set.
  it('T1 an inference failure with a class keeps it in the status', async () => {
    const { worker, job } = await armedWithJob();
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: MEDIUM });
    worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference', errorClass: 'out-of-memory' });
    expect(getTransformersSttStatus()).toEqual({
      state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass: 'out-of-memory',
    });
    expect(worker.terminated).toBe(true);
  });

  it.each<[string, unknown]>([['an unknown word', 'OOM'], ['a number', 42], ['an empty string', '']])(
    'T2 a class outside the fixed set is dropped: %s', async (_label, errorClass) => {
      const { worker, job } = await armedWithJob();
      worker.reply(job, 2, { type: 'complete', outcome: 'error', reason: 'inference', errorClass });
      const status = getTransformersSttStatus();
      expect(status).toEqual({ state: 'error', model: MEDIUM, failure: 'inference-failed' });
      expect('errorClass' in status).toBe(false);
    },
  );
});

describe('BF-1011 transformersSttStatus store', () => {
```
The SEARCH spans `transformersStt.bf1011.test.tsx:769-774`. The Builder confirms it occurs once (§16 step 2).

### File 3 (edit): `ui/src/__tests__/transformersStt.bf301.test.tsx`

**W0 (an existing case, modified).** This existing test pinned the reply's key list as BF-1011 A1's "no exception text" contract. A fixed class word is not exception text, so the key list grows by one and the test records why.

SEARCH
```ts
      expect(complete.reason).toBe('inference');
      expect(Object.keys(complete).sort()).toEqual(['captureId', 'jobId', 'outcome', 'reason', 'sequence', 'type']);
```
REPLACE
```ts
      expect(complete.reason).toBe('inference');
      // BF-1029 S3 (#1964): the reply also carries the error's class (a fixed word), never the error's text.
      expect(complete.errorClass).toBe('native-exception');
      expect(Object.keys(complete).sort()).toEqual(['captureId', 'errorClass', 'jobId', 'outcome', 'reason', 'sequence', 'type']);
```

**W1 (new).** SEARCH
```ts
      expect('reason' in complete).toBe(false);
    } finally { await init.cleanup(); }
  });
});
```
REPLACE
```ts
      expect('reason' in complete).toBe(false);
    } finally { await init.cleanup(); }
  });

  it('W1 an out-of-memory pipeline failure reaches the status as its class, and its text stays in the worker', async () => {
    const asr = Object.assign(vi.fn(async () => {
      throw new Error('failed to call OrtRun(). ERROR_CODE: 6, ERROR_MESSAGE: std::bad_alloc');
    }), { dispose: vi.fn(async () => {}) });
    hoisted.pipeline.mockReset().mockResolvedValue(asr);
    const harness = await actualWorkerHarness();
    try {
      armTransformersStt(Symbol());
      const tap = hoisted.captured.handler;
      tap.onSpeechStart(0);
      tap.onFrame(new Float32Array([1, 2]), 16000);
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1));
      expect(asr).toHaveBeenCalledTimes(1);
      const complete = harness.replies.find(reply => reply.type === 'complete')!;
      expect(complete).toMatchObject({ outcome: 'error', reason: 'inference', errorClass: 'out-of-memory' });
      expect(JSON.stringify(harness.replies)).not.toContain('bad_alloc');
      expect(getTransformersSttStatus()).toMatchObject({
        state: 'error', failure: 'inference-failed', errorClass: 'out-of-memory',
      });
    } finally { await harness.cleanup(); }
  });
});
```

### File 4 (edit): `ui/src/__tests__/ProfileChatTab.bf301.test.tsx`

Import, SEARCH
```ts
  type TransformersSttFailure,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';
```
REPLACE
```ts
  type TransformersSttErrorClass,
  type TransformersSttFailure,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';
```

P1, SEARCH
```ts
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · ${text})`);
    expect(screen.queryByTestId('bf301-progress')).toBeNull();
  });

  it('error badge hidden while the mic menu is open', async () => {
```
REPLACE
```ts
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · ${text})`);
    expect(screen.queryByTestId('bf301-progress')).toBeNull();
  });

  // BF-1029 slice 3 (#1964): an inference failure with a class names it in the failure line and the tooltip.
  const CLASSED: Array<{ errorClass: TransformersSttErrorClass; cause: string }> = [
    { errorClass: 'out-of-memory', cause: 'the browser ran out of memory' },
    { errorClass: 'unsupported-op', cause: 'the browser cannot run one of its operations' },
    { errorClass: 'native-exception', cause: 'its engine stopped with an internal error' },
    { errorClass: 'backend-error', cause: 'its engine reported an error' },
    { errorClass: 'unknown', cause: 'the cause was not recognized' },
  ];

  it.each(CLASSED)('P1 inference-failed with class $errorClass says why', async ({ errorClass, cause }) => {
    const micButton = await renderTransformersTab(TINY);
    setStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass });
    const text = `Speech model ${MEDIUM} loaded but could not transcribe (${cause}). ` +
      'Press the mic to retry, or configure another model (cognitive.transformers_model).';
    expect(screen.getByTestId('bf1011-stt-error').textContent).toBe(text);
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · ${text})`);
  });

  it('error badge hidden while the mic menu is open', async () => {
```
The existing `FAILURES` row `inference-failed` (`:362-366`, no class) is case **P0**: BF-1011's text when no class is present.

### File 5 (new): `ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`

```ts
/**
 * BF-1029 slice 3 (#1964): a failed speech worker cancels the conversation arm's capture. The arm taps the
 * next worker that an explicit arm starts, once, and never starts a worker itself after a failure.
 *
 * The speech module is mocked at the import boundary, as conversationController.heldTurn.bf1088.test.ts does;
 * the status store is the real module, written here the way transformersStt writes it.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const _stt = vi.hoisted(() => ({
  arm: vi.fn((): (() => void) => () => undefined),
}));

vi.mock('../transformersStt', () => ({
  armTransformersStt: _stt.arm,
  disarmTransformersStt: () => undefined,
  onTransformersTranscript: () => () => undefined,
}));

vi.mock('../voiceActivity', () => ({
  subscribePcm: () => () => undefined,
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
} from '../conversationController';
import { _resetForTests as _resetArbiter } from '../speechRecognitionArbiter';
import {
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttStatus,
} from '../transformersSttStatus';

const MODEL = 'Xenova/whisper-medium.en';
const FAILED: TransformersSttStatus = {
  state: 'error', model: MODEL, failure: 'inference-failed', errorClass: 'native-exception',
};
const LOADING: TransformersSttStatus = { state: 'loading', model: MODEL, fraction: null };
const READY: TransformersSttStatus = { state: 'ready', model: MODEL };

/** Arm conversation mode for one agent and prove it tapped the speech model once. */
function armConversation(): void {
  armConversationMode({ agentId: 'ezri' });
  expect(getConversationState()).toBe('listening');
  expect(_stt.arm).toHaveBeenCalledTimes(1);
}

/** Lets a microtask queued during the last status change run. */
async function flushMicrotasks(): Promise<void> {
  await Promise.resolve();
}

beforeEach(() => {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersSttStatus();
  _stt.arm.mockClear();
});

afterEach(() => {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersSttStatus();
});

describe('BF-1029 S3 conversation mode after a speech-worker failure', () => {
  it('C1 the arm stays armed through a failure and taps the worker a press starts', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    await flushMicrotasks();
    expect(getConversationState()).toBe('listening');
    expect(_stt.arm).toHaveBeenCalledTimes(1);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it.each<[string, TransformersSttStatus]>([
    ['resolving', { state: 'resolving' }],
    ['ready', READY],
  ])('C2 a new worker first seen as %s is tapped', async (_label, next) => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(next);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C3 a failure followed by a page teardown (idle) taps nothing', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C4 a model load with no failure before it taps nothing', async () => {
    armConversation();
    setTransformersSttStatus(LOADING);
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C5 a disarmed controller does not react to a failure and a new worker', async () => {
    armConversation();
    disarmConversationMode();
    expect(getConversationState()).toBe('inactive');
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C6 one failure gives one tap, however many states the new worker passes through', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C7 the tap waits until the status change that announced the new worker has returned', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    expect(_stt.arm).toHaveBeenCalledTimes(1);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C8 a disarm before the tap runs cancels it', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    disarmConversationMode();
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C9 a second failure before the tap runs cancels it, and the next worker is still tapped', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    setTransformersSttStatus(FAILED);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C10 a new arm after a failure taps once, at its own arm, and not again when the worker loads', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    disarmConversationMode();
    armConversationMode({ agentId: 'ezri' });
    expect(_stt.arm).toHaveBeenCalledTimes(2);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });
});
```

### File 6 (new): `ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts`, the chain across the seam

```ts
/**
 * BF-1029 slice 3 (#1964): conversation mode hears again after a speech-worker failure once a mic press has
 * loaded the model again. The real controller, speech module and status store; doubles only at the worker,
 * the PCM tap and speech output.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { PcmTapHandler } from '../audio/voiceActivity';

const hoisted = vi.hoisted(() => {
  const taps: PcmTapHandler[] = [];
  const active = new Set<PcmTapHandler>();
  const subscribePcm = vi.fn((handler: PcmTapHandler) => {
    taps.push(handler);
    active.add(handler);
    return () => { active.delete(handler); };
  });
  return { taps, active, subscribePcm };
});

vi.mock('../audio/voiceActivity', () => ({ subscribePcm: hoisted.subscribePcm }));
vi.mock('../audio/voice', () => ({ stopSpeaking: () => undefined }));

import {
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../audio/conversationController';
import { _resetForTests as _resetArbiter } from '../audio/speechRecognitionArbiter';
import {
  armTransformersStt,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
} from '../audio/transformersStt';
import { getTransformersSttStatus } from '../audio/transformersSttStatus';

const MEDIUM = 'Xenova/whisper-medium.en';

class FakeWorker {
  static instances: FakeWorker[] = [];
  posted: Array<Record<string, unknown>> = [];
  private listeners = new Map<string, Set<(event: MessageEvent) => void>>();
  constructor() { FakeWorker.instances.push(this); }
  postMessage(message: Record<string, unknown>): void { this.posted.push(message); }
  addEventListener(type: string, listener: (event: MessageEvent) => void): void {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(listener);
  }
  removeEventListener(type: string, listener: (event: MessageEvent) => void): void {
    this.listeners.get(type)?.delete(listener);
  }
  terminate(): void { /* the session is fenced by the speech module */ }
  emit(data: Record<string, unknown>): void {
    for (const listener of [...this.listeners.get('message') ?? []]) listener({ data } as MessageEvent);
  }
  lastJob(): Record<string, unknown> {
    const jobs = this.posted.filter(message => message.type === 'transcribe');
    expect(jobs.length).toBeGreaterThan(0);
    return jobs[jobs.length - 1];
  }
  reply(job: Record<string, unknown>, sequence: number, event: Record<string, unknown>): void {
    this.emit({ captureId: job.captureId, jobId: job.jobId, sequence, ...event });
  }
}

function speak(tap: PcmTapHandler): void {
  tap.onSpeechStart?.(0);
  tap.onFrame(new Float32Array([1, 2]), 16000);
  tap.onSpeechEnd?.(1);
}

beforeEach(async () => {
  FakeWorker.instances = [];
  hoisted.taps.length = 0;
  hoisted.active.clear();
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersStt();
  _setTransformersHealthSource(() => Promise.resolve({ engine: 'transformers', model: MEDIUM }));
  await _primeTransformersModel();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
});

afterEach(() => {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersStt();
});

describe('BF-1029 S3 conversation mode across a speech-worker failure', () => {
  it('X1 after a failure and a press that reloads the model, the conversation arm hears and submits again', async () => {
    const submitTranscript = vi.fn(async (_text: string, _history: Array<{ role: string; content: string }>) => undefined);
    armConversationMode({ agentId: 'ezri', submitTranscript, canListen: () => true });
    expect(getConversationState()).toBe('listening');
    const [first] = FakeWorker.instances;
    expect(first.posted[0]).toEqual({ type: 'init', model: MEDIUM });
    first.emit({ type: 'progress', event: { status: 'ready', name: MEDIUM } });
    const conversationTap = hoisted.taps[0];
    speak(conversationTap);
    first.reply(first.lastJob(), 1, { type: 'complete', outcome: 'error', reason: 'inference', errorClass: 'native-exception' });
    expect(getTransformersSttStatus()).toMatchObject({ state: 'error', failure: 'inference-failed' });
    expect(hoisted.active.has(conversationTap)).toBe(false);
    expect(getConversationState()).toBe('listening');

    armTransformersStt(Symbol()); // the mic press: an explicit arm starts a new worker
    expect(FakeWorker.instances).toHaveLength(2);
    const second = FakeWorker.instances[1];
    second.emit({ type: 'progress', event: { status: 'ready', name: MEDIUM } });
    await vi.waitFor(() => expect(hoisted.taps).toHaveLength(4));
    const retapped = hoisted.taps[3];
    expect(hoisted.active.has(retapped)).toBe(true);
    speak(retapped);
    const job = second.lastJob();
    second.reply(job, 1, { type: 'transcript', text: 'still here', isPartial: false });
    second.reply(job, 2, { type: 'complete', outcome: 'success' });
    await vi.waitFor(() => expect(submitTranscript).toHaveBeenCalledWith('still here', []));
  });
});
```
Taps, in order: `[0]` the conversation arm's speech capture, `[1]` its VAD, `[2]` the press's scoped capture, `[3]` the capture tapped again (`conversationController.ts:365` then `:383`; `transformersStt.ts:855-857`).

### Counts

**48 new cases and 1 modified.**

| File | Cases | Red before its milestone's production edit (why) | Green from the start |
|---|---|---|---|
| 1 | E1 ×7, E2 ×4, E3 ×2, E4 ×2, E5 ×7, E6, E7, E8, ST1 = 26 | all 26 at M1: the module `../sttErrorClass` does not exist | none |
| 2 | T1, T2 ×3 = 4 | T1 at M2: the status has no `errorClass` | T2 ×3 (a status with no class is today's behaviour) |
| 3 | W1 = 1, plus W0 modified | W0 and W1 at M2: the reply has no `errorClass` | none |
| 4 | P1 ×5 = 5 | all at M3: the text has no cause | none (P0 is an existing case) |
| 5 | C1, C2 ×2, C3 to C10 = 11 | C1, C2 ×2, C6, C7 and C9 at M3: no tap after a failure | C3, C4, C5, C8, C10 (nothing taps on the base) |
| 6 | X1 = 1 | at M3: `taps` never reaches 4 | none |

ST1 runs against M1's status edit, so it is red on the base.

## 5. Enumeration (for the reviewer)

| Contract | Producer | Consumers (command, §16) |
|---|---|---|
| `TransformersSttStatus` `error` and `errorClass`; `TransformersSttErrorClass` | `transformersStt.ts` (single writer) | Production: `ProfileChatTab.tsx` (`sttFailureText`, `transformersTitle`, the region at `:3420`), `CameraLiveIndicator.tsx:85` (reads `state === 'ready'` only), and, new, `conversationController.ts`, `sttErrorClass.ts` (type) and `transformersWorker.ts` (type). Tests: the 10 files that import `transformersSttStatus` (§16) |
| `TransformersJobEvent` `complete` and `errorClass` | `transformersWorker.ts` | `transformersStt.ts` `_wireWorker` (the only other file naming the type) |
| `_failWorker(session, failure, errorClass?)` | module-private | callers at `transformersStt.ts:765`, `:777`, `:799`; only `:777` passes a class |
| `sttFailureText` output | `ProfileChatTab.tsx` | the `bf1011-stt-error` region and the mic tooltip. Pinned by `ProfileChatTab.bf301.test.tsx:362-366` (P0, exact text, no class) and `voiceE2E.smoke.test.tsx:689` (`toContain('loaded but could not transcribe')`, still a substring) |
| The controller's status watch | `conversationController.ts` | the two arm sites in `ProfileChatTab.tsx` (`:2314`, `:2539`); `useConversationStore.ts:10` (type only). Seven test files load the real controller with the speech module mocked: the five `conversationController.*.test.ts`, `ProfileChatTab.bf1088.test.tsx` and `ProfileChatTab.bf918.test.tsx`. In each the status stays `idle`, so the watch is inert |
| The legacy (unscoped) capture | `transformersStt.ts` | shared by the controller, `IntentSurface.tsx:305` and `useMeetingMic.ts:69`. The new tap re-creates the shared owner as it was before the failure |

The 28 files that factory-mock `transformersStt` are untouched: no production module imports a new name from it. Seven `?raw` scanners read `ProfileChatTab.tsx`; none pins `sttFailureText` (§16). None reads the three audio files.

## 6. Mutation table (M4)

**Rules:**
- Count each `old` with `grep -c -F`; it must print 1 in its file.
- The baseline passes first. Restore the file after every row.
- A kill counts only when the failing test is the row's named case.
- Record the base tree and each file's sha256: this is the campaign of record. Rerun a row only when its file's sha256 differs.

**Commands** (from `ui/`):
- Part E = `npx vitest run src/audio/__tests__/sttErrorClass.bf1029s3.test.ts`
- Part T = `npx vitest run src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf301.test.tsx`
- Part P = `npx vitest run src/__tests__/ProfileChatTab.bf301.test.tsx`
- Part C = `npx vitest run src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts src/__tests__/conversationSttRecovery.bf1029s3.test.ts`

**30 rows:**

| Row | File | `old` | `new` | Part | Killed by |
|---|---|---|---|---|---|
| CL1 | cl | `const MEMORY_PATTERN = /out of memory\|bad_alloc\|allocation failed\|failed to allocate\|could not allocate\|aborted\(oom\)/i;` | the same without `bad_alloc\|` | E | E1 (bad_alloc row) |
| CL2 | cl | CL1's `old` | the same without `\|aborted\(oom\)` | E | E1 (Emscripten row) |
| CL3 | cl | `const ORT_NOT_IMPLEMENTED = 9;` | `const ORT_NOT_IMPLEMENTED = 10;` | E | E2 (code 9 row) |
| CL4 | cl | `const UNSUPPORTED_PATTERN = /not implemented\|could not find an implementation\|unsupported/i;` | the same without `could not find an implementation\|` | E | E2 (missing kernel row) |
| CL5 | cl | `  if (typeof error === 'number') return 'native-exception';` | (empty) | E | E3 (thrown number row) |
| CL6 | cl | `  if (NATIVE_POINTER_PATTERN.test(message.trim())) return 'native-exception';` | (empty) | E | E3 (Error row) |
| CL7 | cl | `  if (code !== null \|\| name === 'RuntimeError') return 'backend-error';` | `  if (code !== null) return 'backend-error';` | E | E4 (trap row) |
| CL8 | cl | CL7's `old` | `  if (name === 'RuntimeError') return 'backend-error';` | E | E4 (ORT row) |
| CL9 | cl | `  const message = typeof raw === 'string' ? raw.slice(0, MESSAGE_SCAN_LIMIT) : '';` | `  const message = typeof raw === 'string' ? raw : '';` | E | E7 |
| CL10 | cl | `  'out-of-memory', 'unsupported-op', 'native-exception', 'backend-error', 'unknown',` | `  'out-of-memory', 'unsupported-op', 'native-exception', 'backend-error',` | E | E8 |
| CL11 | cl | `      return 'unknown'; // a throwing getter: the worker must still complete the job` | `      throw new Error('getter');` | E | E5 (getter row) |
| SS1 | ss | `    a.bytes === b.bytes && a.fallback === b.fallback && a.errorClass === b.errorClass;` | `    a.bytes === b.bytes && a.fallback === b.fallback;` | E | ST1 |
| WK1 | wk | `      finish(outcome, outcome === 'error' && inferring ? classifyInferenceError(thrown) : undefined);` | `      finish(outcome, undefined);` | T | W1 |
| WK2 | wk | WK1's `old` | `      finish(outcome, outcome === 'error' ? classifyInferenceError(thrown) : undefined);` | T | W0 (its init half) |
| WK3 | wk | `      thrown = error;` | (empty) | T | W1 |
| WK4 | wk | `      send(errorClass ? { type: 'complete', outcome, reason: 'inference', errorClass } : { type: 'complete', outcome });` | `      send(errorClass ? { type: 'complete', outcome, reason: 'inference' } : { type: 'complete', outcome });` | T | W1 |
| TS1 | ts | `      _failWorker(session, 'inference-failed', isSttErrorClass(msg.errorClass) ? msg.errorClass : undefined);` | `      _failWorker(session, 'inference-failed', msg.errorClass);` | T | T2 (`OOM` row) |
| TS2 | ts | TS1's `old` | `      _failWorker(session, 'inference-failed');` | T | T1 |
| TS3 | ts | `    : { state: 'error', model: session.model, failure, errorClass });` | `    : { state: 'error', model: session.model, failure });` | T | T1 |
| PC1 | pct | `      const cause = status.errorClass === undefined ? '' : ` + "`" + ` (${STT_ERROR_CLASS_TEXT[status.errorClass]})` + "`" + `;` | `      const cause = '';` | P | P1 |
| PC2 | pct | `  'native-exception': 'its engine stopped with an internal error',` | `  'native-exception': 'its engine reported an error',` | P | P1 (native-exception row) |
| CC1 | cc | `    _sttCaptureLost = true;` | (empty) | C | C1 |
| CC2 | cc | `  if (!_sttCaptureLost) return;` | (empty) | C | C4 |
| CC3 | cc | `  _sttCaptureLost = false; // one tap per failure` | (empty) | C | C6 |
| CC4 | cc | `  queueMicrotask(() => _retapAfterFailure(owner));` | `  _retapAfterFailure(owner);` | C | C7 |
| CC5 | cc | `  if (!_owns(owner) \|\| state === 'error' \|\| state === 'idle') return;` | `  if (state === 'error' \|\| state === 'idle') return;` | C | C8 |
| CC6 | cc | CC5's `old` | `  if (!_owns(owner) \|\| state === 'idle') return;` | C | C9 |
| CC7 | cc | CC5's `old` | `  if (!_owns(owner) \|\| state === 'error') return;` | C | C3 |
| CC8 | cc | `  _sttStatusUnsub = onTransformersSttStatus(() => _onSttStatus(owner));` | (empty) | C | C1 |
| CC9 | cc | `  _sttCaptureLost = false; // BF-1029 S3: a failure seen by this arm is not the next arm's` | (empty) | C | C10 |

- `\|` is a table escape: the files hold a plain `|`. PC1's `old` is the whole P-c `const cause` line as written in §3.5. The table splices its backticks only so it can show them; take the line from §3.5.
- A mutant may fail more cases than its named one; record the named one. CL1 also fails E7's first assertion; WK1 and WK3 also fail W0; CC8 also fails X1.
- **No row**, and why:
  - The `_owns` check at the top of `_onSttStatus`, and teardown's `_sttStatusUnsub()` call. Each makes the other unobservable: a leaked watch returns on `_owns`, and an unsubscribed one is never called. The reviewer checks both by reading (§11, property 5).
  - The alternatives `out of memory`, `allocation failed`, `failed to allocate` and `could not allocate`, and `not implemented` and `unsupported`. E1 and E2 pin them as cases.

## 7. No browser spec

- File 6 runs the real controller, speech module and status store, with doubles only at the worker, the tap and speech output.
- A browser spec would need a real failing model, or the same fake worker.
- The Captain's live check (§13) is the real-model evidence for the class. Recovery after a failure cannot be triggered live with a model that fails every time, so File 6 is its proof.

## 8. Milestones (each Builder delegation at about 150 tool calls or fewer; tests first)

Run from `ui/`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | File 1, then `cl` (§3.2) and SS-a to SS-d | On the base, Part E: all 26 red for §4's reason. Then the blocks; Part E green; `npx tsc -b` | each case's red or green and its reason |
| M2 | File 2, File 3, then WK-a to WK-e and TS-a to TS-d | On the M1 tree: T1, W0 and W1 red, T2 green. Then the blocks; green; `npx tsc -b`; `npx vitest run src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/__tests__/transformersStt.bf1029.test.tsx src/audio/__tests__/transformersStt.test.ts src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts src/audio/__tests__/sttErrorClass.bf1029s3.test.ts src/components/perception/__tests__/CameraLiveIndicator.bf1011.test.tsx` | the same, plus the count |
| M3 | Files 4, 5 and 6, then P-a to P-c and C-a to C-e | On the M2 tree: P1 ×5, C1, C2 ×2, C6, C7, C9 and X1 red; C3, C4, C5, C8 and C10 green. Then the blocks; green; `npx tsc -b`; `npx vitest run src/audio/__tests__ src/__tests__ src/components/profile/__tests__ src/components/perception/__tests__`; then the whole UI suite, `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M4 | Build notes, `PROGRESS.md`, `DECISIONS.md`, the ledger pair | the §6 campaign; §12; `gen_ad_ledger.py --check` | the campaign of record and the tracking |

**Notes for the Builder:**
- **Leftovers (AD-1359).** Nothing becomes unused. The old `reason?: 'inference'` parameter of `finish` is replaced, not kept: `grep -c "reason?: 'inference'" ui/src/audio/transformersWorker.ts` prints 0.
- **Silence in this prompt.** List every judgement you made where this prompt is silent.
- **Readings already fixed for you:**
  - If File 5's `armConversation` finds the state is not `listening`, the arbiter grant is synchronous (`speechRecognitionArbiter.ts:85-87`). Check that `_resetArbiter` ran before you change the case.
  - If X1's first `lastJob()` finds no transcribe, the worker's ready event was not applied. Check the progress payload against `transformersStt.ts:719-721` (the name must equal the model).
  - A departure that changes a §4 case or a §6 row amends it in the same edit, and the Build notes record it.

## 9. What does not change

- **The press path** and its own release on failure (`ProfileChatTab.tsx:597-606`). BF-300.
- **BF-1011's retry rule:** only an explicit arm starts a worker after a failure. The controller only taps a worker someone else started (C1).
- **The four failure codes,** the three other texts, and the regions' layout and precedence (S1 §3.5).
- **The call-open preload** (S2): it still does nothing after a failure, so the class stays shown until a press.
- **No server change.**

## 10. Follow-ups and inheritance

**Considered and left:**
- **A server log line for the class (#1964 fix 3).** No route takes a client error (§16). The class is on screen and in the tooltip. Recorded on #1964 as deferred; reopen trigger: a failure the Captain did not see or could not report.
- **Posting the ORT code number.** It would separate more cases. Revisit in S4 if the classes prove too coarse.
- **The failure region's `nowrap`** with a longer line (about 40 more characters). Unchanged; a layout change belongs with S1's F2.

**Lead, not verified (the orchestrator checks it before #1959 S2a is drafted).** In conversation mode, a local press and the conversation arm both tap the PCM and each dispatches its own job (`ProfileChatTab.tsx:3220`; `transformersStt.ts:593-595`). A local press takes no arbiter lease, despite the comment at `ProfileChatTab.tsx:3108-3115`. One utterance may therefore be sent twice. A focused ProfileChatTab test settles it; if it holds, it is a BF. S3 does not change it: after a recovery, the tap restores the state before the failure.

**Inherited by S4:** the class the Captain sees on medium chooses between a memory fix (dtype or WebGPU) and a backend fix (device). S4 may extend `TransformersSttErrorClass` only with a matching wording row.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1029 slice 3 (#1964), UI only.
> - The worker classifies what a failed pipeline call threw into one of five fixed words, through the new leaf module `ui/src/audio/sttErrorClass.ts`, and posts only the word as `errorClass`. Never the error's text.
> - `transformersStt.ts` keeps the word only when `isSttErrorClass` accepts it. `_failWorker` puts it in the `error` status, and `_sameStatus` compares it.
> - `ProfileChatTab`'s failure line and tooltip say it in parentheses. With no class, BF-1011's text is unchanged.
> - `conversationController.ts` watches the status store. A failure marks the arm's capture lost. The next transition to a state with a worker taps it once, in a microtask, re-checking ownership and that the status is not `error` or `idle`. The arm never starts a worker itself after a failure.
>
> Contract: `prompts/bf-1029-s3-inference-error-class.md`.
>
> **Properties.**
> 1. Production lines change only in §3.
> 2. No error text, stack or ORT message leaves the worker. A posted class is one of five words. `classifyInferenceError` never throws for any input, including objects with throwing getters, `null` and numbers.
> 3. `errorClass` appears in the status only with `inference-failed`, and only from `_wireWorker`'s inference branch.
> 4. After a failure, the controller calls `armTransformersStt` at most once per failure, only after the status reached `resolving`, `loading` or `ready`, never synchronously inside a status notification, and never once its arm has ended.
> 5. Teardown removes the status watch and clears the mark on every path: disarm, pre-emption, re-arm and the test reset.
> 6. No production module imports a new name from `transformersStt`, so the 28 factory mocks are untouched.
> 7. Each §6 `old` occurs exactly once.
>
> **Ask the reviewer to:**
> - check every status sequence that can follow `_failWorker` (`terminateTransformersStt`'s `idle`; a press's `_createSession` publishing `loading`; a model switch; the call-open preload, which does nothing in `error`) against `_onSttStatus` and `_retapAfterFailure`;
> - check the tap against the shared legacy capture owner used by `IntentSurface.tsx:305` and `useMeetingMic.ts:69` (the owner is idempotent at `transformersStt.ts:838-839`);
> - check a controller that is queued for the lease (`conversationController.ts:342-356`) and a pre-emption (`:327-340`) against the watch's lifetime;
> - check the classifier's rule order against §2.1's table for every case in File 1, and check that a thrown string is read as a message;
> - check that `sttFailureText` is exhaustive over `TransformersSttFailure` with the new block case.
>
> **Tags.** Severity, reach, regression and size, as before.
>
> **Consumers.** Those named in §5: the status store's three production readers and three new importers, the job event's two files, the `_failWorker` callers, the two arm sites, the seven real-controller test files, the 28 factory-mock files, the seven `?raw` scanners, and the two tests pinning the failure text.
>
> **Live probes.** None.

## 12. Tracking (M4, in this order)

**Verify-first on the base of the day.**
- `PROGRESS.md:3` starts with `**BF-1029 slice 2 (` once A has merged.
- `DECISIONS.md` has `## Era V` near the top.
- If either check fails, put the entries at the top and report it.

1. **This prompt:** append `## Build notes` with the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry, using the host's local date: `**BF-1029 slice 3 (<date>), #1964 -- an inference failure names its class, and conversation mode hears again after a press reloads the model.**` Bullets:
   - Cause: §1.
   - Change: §2. Rebuild `ui/dist`; no restart.
   - Tests: "§4's counts; the mutation campaign of record".
   - The Captain sees: a failed model says why in parentheses, and a press brings conversation mode back.
   - #1964 stays open for S4; the server log line is deferred.
   - The contract path.
3. **`DECISIONS.md`:** directly under the Era V heading, above the current top entry. ASCII:

   ### BF-1029 slice 3 -- an inference failure carries a fixed error class; a conversation arm taps the next worker an explicit arm starts (<date>, #1964)
   - **The rule.** The speech worker classifies a failed pipeline call into one of five words (out-of-memory, unsupported-op, native-exception, backend-error, unknown) and posts only the word; the error's text never leaves the worker. The status keeps a valid word and the HXI says it. A conversation arm whose capture a worker failure cancelled taps the next worker once the status leaves error for a state with a worker; it never starts a worker itself.
   - **Why.** #1964 asked for a diagnosable failure and a mic that recovers. BF-1011 measured medium's failure as a bare native number, so that shape has its own class. A press retried the model but left conversation mode deaf, because a local press takes no arbiter lease and the controller was never told of the failure.
   - **Not covered.** A server log line (deferred, no route exists). Device and dtype per model (S4). A press in conversation mode may also be heard by the conversation arm (a lead, recorded on #1964).
   - **Rejected.** Disarming the controller on failure (nothing re-arms it); re-arming on the next speech (reloads a failing model unasked); a new export from the speech module (28 mocks); posting the error text or the ORT code number.
4. **`docs/development/roadmap.md`:** no row (the Bug Tracker table stops at BF-927; the issue is the record).
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

**Subject:**
- No `AD-` or `BF-`, and none of close, fix or resolve.
- Example: `HXI speech: a failed speech model says why, and conversation mode hears again after a press`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect:
  - a fixed class, never the error's text;
  - the conversation arm taps the next worker an explicit arm starts, and never starts one itself;
  - the server log line is deferred;
  - the press-in-conversation-mode lead is recorded, not changed.
- Review rounds and `Size findings: <n>`.
- The broad gate's label `bf-1029-s3`, its kind and its worker count.
- The Captain's live check (below).
- **This slice does not close #1964.** The body ends with exactly `Refs #1964.` No closing keyword appears anywhere in the title, body or commits.

**Commit messages** end with `Refs #1964`.

**Pre-push scan (the orchestrator).** Each must print nothing:
- `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`
- the same `grep` over the PR title, and over the whole PR body file.

**The Captain** (actions, not decisions):
1. Before the merge, the orchestrator runs `scripts/nightly_status.py --check-merge`. After the merge, rebuild `ui/dist` in `D:\ProbOS` (`cd ui; npm run build`) and hard-refresh; no restart.
2. **On `whisper-small.en` (his model today): nothing changes visibly.** Talking in conversation mode and in a call works as before.
3. **Optional, and it is S4's evidence (costs two vessel restarts).**
   - Set `cognitive.transformers_model: Xenova/whisper-medium.en` the way small was set on 2026-11-29 (`config/system.yaml:71`, then a restart).
   - On Ezri's profile, in conversation mode, say one sentence. The mic corner shows `Speech model Xenova/whisper-medium.en loaded but could not transcribe (<words>). Press the mic to retry, ...`.
   - Post the words in parentheses on #1964.
   - Set small back and restart.

## 14. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file. Each SEARCH block of §3 and §4 occurs once in its file. Applying §3 to the base gives the files byte for byte.
2. `git diff --name-only origin/main...HEAD` lists only:
   - `ui/src/audio/sttErrorClass.ts`
   - `ui/src/audio/transformersSttStatus.ts`
   - `ui/src/audio/transformersWorker.ts`
   - `ui/src/audio/transformersStt.ts`
   - `ui/src/audio/conversationController.ts`
   - `ui/src/components/profile/ProfileChatTab.tsx`
   - the six §4 test files
   - `prompts/bf-1029-s3-inference-error-class.md`
   - `PROGRESS.md` and `DECISIONS.md`
   - the ledger pair
3. All M1 to M3 commands exit 0, and §4's cases pass. Report the whole-suite count measured at M3.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1029 slice 3 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1029-s3 --receipt logs/gates/bf-1029-s3.receipt.json`.
7. The §13 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Prior art:**
- **Internal.**
  - BF-1011 A1, a fixed code and never exception text (`transformersWorker.ts:121`). Kept; the class is a fixed word.
  - BF-1011's measured failure, `"1291151464"`, 82 of 82 clips (`prompts/bf-1011-hxi-stt-configured-model.md:196`, `:738`). Adopted as the `native-exception` rule.
  - The leaf-module pattern of `transcriptFilter.ts` (`transformersWorker.ts:31`) and S2's `speechModelPreload.ts`. Adopted for `sttErrorClass.ts`.
  - BF-1011 R1's "publish after init; a synchronous subscriber may re-enter" (`transformersStt.ts:550`). The reason for the microtask.
- **External** (three searches, two fetches).
  - transformers.js issue #732: `failed to call OrtRun(). error code = 6` on whisper-medium (WASM); the maintainer says code 6 "is usually related to out-of-memory issues". Adapted: we classify memory from the message, not from code 6 alone, because code 6 is `ORT_RUNTIME_EXCEPTION`, which is general ([issue](https://github.com/xenova/transformers.js/issues/732)).
  - onnxruntime-web's `checkLastError` formats `"<message> ERROR_CODE: <n>, ERROR_MESSAGE: <text>"`. Read in the installed 1.19.2 source (`lib/wasm/wasm-utils.ts:60`; `wasm-core-impl.ts:600` for `OrtRun`). transformers 4.3.2 pins `onnxruntime-web` `1.31.0-dev.20260914-8d85527a0`, whose source I did not read. If the format changed, the rules fall back to `backend-error` or `unknown`.
  - `OrtErrorCode`: 9 is `ORT_NOT_IMPLEMENTED` ([header](https://raw.githubusercontent.com/microsoft/onnxruntime/main/include/onnxruntime/core/session/onnxruntime_error_code.h)).
  - Considered, deferred to S4: a report of q8 Whisper decoders producing gibberish on WebGPU, from transformers.js issue #1317 as summarised in a search result; I did not fetch it.
- **`docs/research/reference-projects.md`:** judged on 2026-12-18. No speech row is overdue (all reviewed 2026-11-29 or 2026-12-04, 180-day interval). transformers.js and onnxruntime-web are not listed; adding them is considered and deferred to S4. No row is updated.

**Blind spots found and settled:**
1. A classifier that throws inside the worker's `finally` would hang the job. Settled by the try around property reads (E5, CL11).
2. Error text leaking. Only a word crosses (W1 asserts no `bad_alloc` in any reply).
3. A re-entrant arm inside another arm's session start. Settled by the microtask (C7).
4. An automatic retry loop. The arm never starts a worker after a failure (C1).
5. Page teardown starting a worker. `idle` taps nothing (C3).
6. A press in conversation mode heard twice. A lead (§10).

## 16. Verified Against Codebase (2026-12-18, work tree `4f6fc747f`, tree `c175ff23`; `ui/` equals HEAD)

Blobs at `4f6fc747f`:

| File | Blob |
|---|---|
| `transformersStt.ts` | `9473c59e` |
| `conversationController.ts` | `a7941505` |
| `transformersWorker.ts` | `ac6954ee` |
| `transformersSttStatus.ts` | `535c6f72` |
| `ProfileChatTab.tsx` | `6b662977` |
| `transformersStt.bf1011.test.tsx` | `82a3f86a` |
| `transformersStt.bf301.test.tsx` | `de97927a` |
| `ProfileChatTab.bf301.test.tsx` | `69e7258a` |

```
git diff --stat 4f6fc747f -- ui/                     (nothing printed)
transformersWorker.ts:17-18     A complete ... reason: 'inference' (BF-1011).
transformersWorker.ts:30-32     the type import from ./transformersStt; the transcriptFilter import
transformersWorker.ts:118-125   const finish = (outcome, reason?: 'inference') ... send(reason ? ...)
transformersWorker.ts:129-130   let inferring = false; try {
transformersWorker.ts:154-158   } catch { console.warn(...) } finally { finish(outcome, ... 'inference' ...) }
transformersSttStatus.ts:16     export type TransformersSttFailure = ...
transformersSttStatus.ts:35     | { readonly state: 'error'; readonly model: string | null; readonly failure: TransformersSttFailure };
transformersSttStatus.ts:39-54  StatusFields; _sameStatus
transformersStt.ts:60-68        the speechModelPreload import; the status import block
transformersStt.ts:138          | { type: 'complete'; outcome: 'success' | 'error'; reason?: 'inference' }
transformersStt.ts:540-566      _startInit publishes after init (BF-1011 R1, :550); _createSession
transformersStt.ts:593-595      dispatch eligibility by scope
transformersStt.ts:700-710      _failWorker sets the error status, then cancels every capture
transformersStt.ts:773-777      the inference branch: _failWorker(session, 'inference-failed')
transformersStt.ts:836-868      armTransformersStt: legacy idempotent at :838-839; _createSession at :855; subscribePcm at :857
transformersStt.ts:887-892      terminateTransformersStt sets IDLE
conversationController.ts:51-55   the transformersStt import (arm, disarm, onTransformersTranscript)
conversationController.ts:144-145 let _bargeInDisarm ...; let _ownershipGeneration = 0;
conversationController.ts:362-386 _wireSubscriptionsAndListen: armWhisperStt() at :365, _subscribePcm(vadHandler) at :383
conversationController.ts:504-506 _turnPending returns false with no replyActive
conversationController.ts:690-737 _teardownInvalidatedOwner; the _vadUnsub block at :722-725
speechRecognitionArbiter.ts:83-87 acquire grants synchronously when free
ProfileChatTab.tsx:44-46        the transformersSttStatus import
ProfileChatTab.tsx:158-171      sttFailureText; inference-failed at :168-169
ProfileChatTab.tsx:597-606      the press path's release on a worker error
ProfileChatTab.tsx:3108-3115    the empty conversation-mode branch and its pre-emption comment
ProfileChatTab.tsx:3220         retain(armWhisperStt(scope))
ProfileChatTab.tsx:3420-3438    the bf1011-stt-error region (nowrap at :3428)
transformersStt.bf1011.test.tsx:707-772  BF-1011 A1 describe; armedWithJob; the test at :760-771
transformersStt.bf301.test.tsx:819-857   the reason-inference test; key list at :837; init half at :848-855; file end :857
ProfileChatTab.bf301.test.tsx:66-69, :83-85, :344-378   the status import; setStatus; FAILURES and its it.each
config.py:508                   conversation_barge_in_enabled (unread by ui/src: 0 hits)
```

### Absence Verified (2026-12-18)

```
CLAIM: no server route takes a client error (the server log is not buildable here)
RUN:   Grep "client[_-]?(error|log|event|telemetry)|@router\.post\(" src/probos/routers/voice.py; Grep "client[_-]?(error|log|telemetry)|/api/(client|ui)[-_]?(log|error|telemetry)" src/probos
FOUND: voice.py:117, :163 (wake word); src/probos: no files
HOLDS: yes

CLAIM: transformersSttStatus is mocked by no test; transformersStt is factory-mocked in 28 files; conversationController in 22
RUN:   Grep "vi\.mock\([^)]*transformersSttStatus" ui; Grep "vi\.mock\([^)]*transformersStt'" ui/src; Grep "vi\.mock\([^)]*conversationController'" ui/src
FOUND: no files; 28 files (includes S2's ProfileChatTab.preload.bf1029s2.test.tsx); 22 files
HOLDS: yes (the orchestrator's "27" predates A's new file)

CLAIM: seven test files load the real controller with the speech module mocked
RUN:   Grep "from '...conversationController'" ui/src, minus the 22 controller mocks
FOUND: conversationController.{test,group,hangover.bf1025,replyHold.bf1025,heldTurn.bf1088}, ProfileChatTab.bf1088, ProfileChatTab.bf918; useConversationStore.ts:10 is a type import
HOLDS: yes

CLAIM: no ?raw scanner reads the three audio files, and none pins sttFailureText
RUN:   Grep "(conversationController|transformersWorker|transformersStt|transformersSttStatus|ProfileChatTab)(\.tsx?)?\?raw" ui; Grep "could not transcribe|inference-failed|sttFailureText" ui
FOUND: seven ProfileChatTab scanners only; the text pinned at ProfileChatTab.bf301.test.tsx:363-365 and voiceE2E.smoke.test.tsx:689 (toContain)
HOLDS: yes

CLAIM: only two files name TransformersJobEvent; errorClass is a new name
RUN:   Grep "TransformersJobEvent" ui; Grep "ErrorClass|errorClass|sttErrorClass" ui/src
FOUND: transformersStt.ts, transformersWorker.ts; 0 hits
HOLDS: yes

CLAIM: a local press takes no arbiter lease (it neither pre-empts nor re-arms the controller)
RUN:   Grep "speechRecognitionArbiter|PRIORITY_PRESS_TO_TALK" ui/src (non-test)
FOUND: conversationController.ts:7,50; speechInput.ts:3,11,13,65,132; speechRecognitionArbiter.ts; wakeWord.ts:24; ProfileChatTab.tsx:3110 (a comment)
HOLDS: yes

CLAIM: no #2034 follow-up names a file or symbol this slice edits
RUN:   gh issue view 2034 --comments --json comments --jq '[.comments[]|select(.body|test("transformersWorker|transformersSttStatus|conversationController"))|.url]'; the same for "transformersStt|sttFailureText|bf1011-stt-error"
FOUND: [] and []
HOLDS: yes
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. A is merged: `ui/src/audio/speechModelPreload.ts` exists, and `grep -c "registerSpeechModelPreloader(_preloadModel);" ui/src/audio/transformersStt.ts` prints 1.
2. Every SEARCH anchor in §3 and §4 occurs exactly once.
3. `git diff 4f6fc747f -- ui/src/audio/transformersStt.ts ui/src/audio/transformersSttStatus.ts ui/src/audio/transformersWorker.ts ui/src/audio/conversationController.ts ui/src/components/profile/ProfileChatTab.tsx ui/src/__tests__/transformersStt.bf1011.test.tsx ui/src/__tests__/transformersStt.bf301.test.tsx ui/src/__tests__/ProfileChatTab.bf301.test.tsx` prints nothing, or only A's review repairs. If it shows anything else, re-check §16's line numbers and report before editing.
4. Re-run the mock counts (28, 22) and the `?raw` list (7). Report any new file.
