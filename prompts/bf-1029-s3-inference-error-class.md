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
   - A press arms a *scoped* capture and starts a new worker (`ProfileChatTab.tsx:3220`; `transformersStt.ts:855`). It takes no arbiter lease (the arbiter is imported only by `speechInput.ts`, `wakeWord.ts` and the controller: `git grep -l speechRecognitionArbiter -- ui/src ':!**/__tests__/**'`), so it never pre-empts or re-arms the controller.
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

- After arming the speech model, the arm watches the **status store**. It does not watch the speech module: test files factory-mock `transformersStt` (the census is in section 16), and the status store is mocked by none.
- When the status becomes `error`, the arm marks its capture lost.
- When the status next leaves `error` for a state with a worker (`resolving`, `loading` or `ready`), which only an explicit arm causes after a failure, the arm calls `armTransformersStt()` once.
  - The call runs in a microtask, because the new worker's status is published from inside the other arm's `_startInit`, before that arm's queue flush and tap (`transformersStt.ts:550-552`, `:855-858`).
  - In the microtask it re-checks that the arm is still the owner and that the status is neither `error` nor `idle`.
- **The arm never starts a worker after a failure itself.** The arm stays armed, the error line still says "Press the mic to retry", and a press both retries the model and brings conversation mode back.
- The watch ends at teardown, and teardown clears the mark.

### 2.4 Rejected

- **Disarm the controller on failure.** Nothing re-arms it until the view's effect re-runs, so the press still would not bring conversation mode back.
- **Re-arm automatically on the next speech.** It reloads a failing model on every utterance, and BF-1011 says only an explicit arm retries.
- **A new export from `transformersStt` for the controller.** A factory mock of that module throws on a name it does not list, so each test file that runs the real controller against one would need the name.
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
| `TransformersSttStatus` `error` and `errorClass`; `TransformersSttErrorClass` | `transformersStt.ts` (single writer) | Production: `ProfileChatTab.tsx` (`sttFailureText`, `transformersTitle`, the region at `:3420`), `CameraLiveIndicator.tsx:85` (reads `state === 'ready'` only), and, new, `conversationController.ts`, `sttErrorClass.ts` (type) and `transformersWorker.ts` (type). Tests: the test files that import `transformersSttStatus` (`git grep -l "transformersSttStatus'" -- ui/src`) |
| `TransformersJobEvent` `complete` and `errorClass` | `transformersWorker.ts` | `transformersStt.ts` `_wireWorker` (the only other file naming the type) |
| `_failWorker(session, failure, errorClass?)` | module-private | every call: `git grep -n "_failWorker(" -- ui/src/audio/transformersStt.ts`; only the `inference-failed` call passes a class |
| `sttFailureText` output | `ProfileChatTab.tsx` | the `bf1011-stt-error` region and the mic tooltip. Pinned by `ProfileChatTab.bf301.test.tsx:362-366` (P0, exact text, no class) and `voiceE2E.smoke.test.tsx:689` (`toContain('loaded but could not transcribe')`, still a substring) |
| The controller's status watch | `conversationController.ts` | the two arm sites in `ProfileChatTab.tsx` (`:2314`, `:2539`); `useConversationStore.ts:10` (type only). The existing test files that load the real controller are the five `conversationController.*.test.ts`, `ProfileChatTab.bf1088.test.tsx` and `ProfileChatTab.bf918.test.tsx`; each mocks the speech module, and `conversationController.test.ts` also has a describe that runs the real one with a fake worker (`vi.importActual`). The status stays `idle` where the module is mocked and moves through its load states in that describe; in none of them does a failure occur, so the watch is inert |
| The legacy (unscoped) capture | `transformersStt.ts` | shared by the controller, `IntentSurface.tsx:305` and `useMeetingMic.ts:69`. The new tap re-creates the shared owner as it was before the failure |

No factory mock of `transformersStt` needs a change: no production module imports a new name from it. Seven `?raw` scanners read `ProfileChatTab.tsx`; none pins `sttFailureText` (§16). None reads the three audio files.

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
- A mutant may fail more cases than its named one; record the named one. The Build notes' table gives, for each row, how many other cases its mutant also fails.
- **No row**, and why:
  - The `_owns` check at the top of `_onSttStatus`, and teardown's `_sttStatusUnsub()` call. Each makes the other unobservable: a leaked watch returns on `_owns`, and an unsubscribed one is never called. The reviewer checks both by reading (§11, property 5).
  - The alternatives `out of memory`, `allocation failed`, `failed to allocate` and `could not allocate`, and `not implemented` and `unsupported`. E1 and E2 pin them as cases.

## 7. No browser spec

- File 6 runs the real controller, speech module and status store; its doubles are the worker, the vessel's health read, the PCM tap, speech output and the two callbacks the view passes the controller (`submitTranscript` and `canListen`).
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
> 6. No production module imports a new name from `transformersStt`, so no factory mock of it needs a change.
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
> **Consumers.** Those named in §5: the status store's production importers (the writer `transformersStt.ts`, `ProfileChatTab.tsx` and `CameraLiveIndicator.tsx`, and the new `conversationController.ts`, `sttErrorClass.ts` and `transformersWorker.ts`), the job event's two files, the `_failWorker` callers, the two arm sites, the existing real-controller test files, the factory-mock files, the `?raw` scanners, and the two tests pinning the failure text.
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
   - **Rejected.** Disarming the controller on failure (nothing re-arms it); re-arming on the next speech (reloads a failing model unasked); a new export from the speech module (a factory mock throws on a name it does not list); posting the error text or the ORT code number.
4. **`docs/development/roadmap.md`:** no row. Its Bug Tracker sends bugs to GitHub issues, and its table is headed "Open, filed but deliberately not fixed"; this slice is a fix, and its issue is the record.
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

## Build notes

Written at M4 on 2026-12-18 from the tree at `10ea69bb7` (M3's commit, branch `fix/bf-1029-s3-inference-error-class-20261218`), the Builders' reports and the orchestrator's own runs. Counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree.

### What was built

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `165c296f68ba1a3bb4be18e9b4548ccd66b9caba` | this prompt: the Architect's 2026-12-18 draft (`Drafted by: claude-architect`), written against `4f6fc747f` (slice 2's M3); its SEARCH blocks and mutation rows were re-verified on `origin/main` `1aee7b8ee` before M1 | `5df604613ee2889a80f14374aef43f157d38c314` | the base's |
| `04c370c14153fa028cc6ed6a35107c04971bece2` | M1 (Builder `bf1029s3-m1`): File 1 `ui/src/audio/__tests__/sttErrorClass.bf1029s3.test.ts`, the new module `ui/src/audio/sttErrorClass.ts` (section 3.2) and `transformersSttStatus.ts` (SS-a to SS-d) | `13476545c1dcf8b4ffa90f79ce22c367df50bdb8` | `450a7c374b5ad017149a905ae41ca86db99e23b1` |
| `98ab5da59651ab5cee1ce3dede86a4c2b8455253` | M2 (Builder `bf1029s3-m2`): Files 2 and 3 (`ui/src/__tests__/transformersStt.bf1011.test.tsx`, `ui/src/__tests__/transformersStt.bf301.test.tsx`), `transformersWorker.ts` (WK-a to WK-e) and `transformersStt.ts` (TS-a to TS-d) | `7118df5bda3c3197181e26f2c29635bf959d8242` | `c16b9e667d0516aa170e18cc5f20a7537d65ee53` |
| `10ea69bb7d141c2b52d638f43d2d46b3ddb3439f` | M3 (Builder `bf1029s3-m3`): File 4 (`ui/src/__tests__/ProfileChatTab.bf301.test.tsx`), Files 5 and 6 (`ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`, `ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts`), `ProfileChatTab.tsx` (P-a to P-c) and `conversationController.ts` (C-a to C-e) | `6de65f16127c2589928c1feb863b8243797cb208` | `122736a0ac9ee6bebfa3653295cec1c64cb58c0c` |

`origin/main` is `1aee7b8ee3046ecb25cf61c5d86b42aa46cca82d`, the merge of PR #2194 (slice 2 of this lane; tree `696e8f85164d21a38a88671662de123e7446b2ed`, its `ui` tree `3f30380a16af66b9ddfd5cee03d01634d4aa5fcb`), and is this change's base. At `10ea69bb7`, `git log --oneline origin/main..HEAD` prints the commits of the table, newest first:

```
10ea69bb7 BF-1029 slice 3, M3: the view says the class and the controller taps the next worker (Files 4, 5 and 6 first, then P-a to P-c and C-a to C-e)
98ab5da59 BF-1029 slice 3, M2: the worker names the class and the speech module keeps it (Files 2 and 3 first, then WK-a to WK-e and TS-a to TS-d)
04c370c14 BF-1029 slice 3, M1: the inference error class module and the status field (File 1 first, then the module and SS-a to SS-d)
165c296f6 BF-1029 slice 3: the build prompt (drafted 2026-12-18 against 4f6fc747f; its 26 SEARCH blocks and 30 mutation rows re-verified on origin/main 1aee7b8ee)
```

M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. `docs/development/roadmap.md` gets no row (section 12 item 4). The red-first runs, the whole-suite run and the mutation campaign are the orchestrator's, run after M3 (Readings).

The code and the tests are the blocks of sections 3 and 4 byte for byte: the orchestrator's script `s3_apply_check2.py` (not in the repository) applied the Architect's SEARCH/REPLACE blocks to the base files, took the new files from their code blocks and compared the results with the tree; every path below reads `ok` at `10ea69bb7`. Git blobs, first 12 hex digits (`git rev-parse HEAD:ui/<path>` and `git rev-parse origin/main:ui/<path>`):

| Path (under `ui/`) | at `10ea69bb7` | at `origin/main` |
|---|---|---|
| `src/audio/sttErrorClass.ts` | `553c00dcbdd9` | (new) |
| `src/audio/transformersSttStatus.ts` | `74e51f3593bb` | `535c6f72fe85` |
| `src/audio/transformersWorker.ts` | `e803bc179961` | `ac6954ee8e3b` |
| `src/audio/transformersStt.ts` | `f43d9cb2f28b` | `9473c59e3417` |
| `src/components/profile/ProfileChatTab.tsx` | `a0502ea52cf9` | `1424ac3578aa` |
| `src/audio/conversationController.ts` | `76b6d5a92b79` | `a79415052485` |
| `src/audio/__tests__/sttErrorClass.bf1029s3.test.ts` (File 1) | `a4775865942e` | (new) |
| `src/__tests__/transformersStt.bf1011.test.tsx` (File 2) | `2c7af43ad8d5` | `82a3f86a4253` |
| `src/__tests__/transformersStt.bf301.test.tsx` (File 3) | `724e206cf63e` | `de97927a1f39` |
| `src/__tests__/ProfileChatTab.bf301.test.tsx` (File 4) | `deba7682ac9a` | `69e7258a74dc` |
| `src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts` (File 5) | `f89b8617fc02` | (new) |
| `src/__tests__/conversationSttRecovery.bf1029s3.test.ts` (File 6) | `dbc1cc0a2124` | (new) |

`git diff --name-status origin/main HEAD -- ui`, at `10ea69bb7`:

```
M	ui/src/__tests__/ProfileChatTab.bf301.test.tsx
A	ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts
M	ui/src/__tests__/transformersStt.bf1011.test.tsx
M	ui/src/__tests__/transformersStt.bf301.test.tsx
A	ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts
A	ui/src/audio/__tests__/sttErrorClass.bf1029s3.test.ts
M	ui/src/audio/conversationController.ts
A	ui/src/audio/sttErrorClass.ts
M	ui/src/audio/transformersStt.ts
M	ui/src/audio/transformersSttStatus.ts
M	ui/src/audio/transformersWorker.ts
M	ui/src/components/profile/ProfileChatTab.tsx
```

`git diff --numstat origin/main HEAD -- ui`, at `10ea69bb7`:

```
19	0	ui/src/__tests__/ProfileChatTab.bf301.test.tsx
119	0	ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts
21	0	ui/src/__tests__/transformersStt.bf1011.test.tsx
26	1	ui/src/__tests__/transformersStt.bf301.test.tsx
173	0	ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts
107	0	ui/src/audio/__tests__/sttErrorClass.bf1029s3.test.ts
40	0	ui/src/audio/conversationController.ts
56	0	ui/src/audio/sttErrorClass.ts
10	5	ui/src/audio/transformersStt.ts
10	2	ui/src/audio/transformersSttStatus.ts
13	6	ui/src/audio/transformersWorker.ts
15	3	ui/src/components/profile/ProfileChatTab.tsx
```

### Red first

Each file was run, before the production change of its milestone, on the tree of the preceding commit with the new test file copied in: the orchestrator's runs on scratch exports, through the capped runner (`--maxWorkers=2 --cache=false --reporter=verbose`); the Builders' runs, in their commit messages, agree. The orchestrator's logs are not in the repository. The Parts are section 6's commands.

| File | Tree it ran on | On that tree | Red, and why | Green there |
|---|---|---|---|---|
| File 1 (Part E) | the base `ui` (the export of `165c296f6`) | the file failed when it was loaded; `Tests  no tests` | all of its cases, for that one reason: `Failed to resolve import "../sttErrorClass"` (the module does not exist) | none |
| Files 2 and 3 (Part T) | the M1 tree `04c370c14` | 3 failed, 92 passed | T1 (`expected { state: 'error', ...(2) } to deeply equal { state: 'error', ...(3) }`: the status takes no class); W0, the existing case modified in File 3 (`expected undefined to be 'native-exception'`); W1 (`expected { captureId: '90', jobId: '91', ...(4) } to match object { outcome: 'error', ...(2) }`): the worker's reply has no class | T2, three rows (a class outside the fixed set is dropped: today's behaviour) |
| File 4 (Part P) | the M2 tree `98ab5da59` | 5 failed, 19 passed | P1, five rows (one per class): `expected 'Speech model Xenova/whisper-medium.en...' to be 'Speech model Xenova/whisper-medium.en...'`: the text has no cause | the 19 others, among them the existing P0 |
| Files 5 and 6 (Part C) | the M2 tree `98ab5da59` | 7 failed, 5 passed | C1, C2 (two rows), C6, C7 and C9: `expected "vi.fn()" to be called 2 times, but got 1 times` (no tap after a failure); X1: `expected [ ... ] to have a length of 4 but got 3` | C3, C4, C5, C8 and C10 (nothing taps on the base) |

After the change each part passes whole on the M3 tree (the campaign's baselines, below). Section 4's Counts holds: each of its rows names the same red and green cases, at the same milestone and for the same reason, as this table.

### Counts on the built tree

Each is a Builder's run at the milestone named (from their reports and commit messages), except that the orchestrator also ran `npx tsc -b` at M3.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `04c370c14` (M1), `98ab5da59` (M2) and `10ea69bb7` (M3) | exit 0 each time (the orchestrator's run at M3 agrees: exit 0) |
| M1's command | the existing test files that import `transformersSttStatus`: `git grep -l "transformersSttStatus'" origin/main -- ui/src` lists them at the base, less its production files (File 1 imports it too and is not among them), run at `04c370c14` | 10 files and 164 tests passed |
| M2's command | the seven files of section 8's M2 row, at `98ab5da59` | 7 files and 158 tests passed |
| M2, audio folder | `npx vitest run src/audio/__tests__` at `98ab5da59` | 56 files and 778 tests passed |
| M3, Files 4, 5 and 6 | the three files, at `10ea69bb7` | 3 files and 36 tests passed |
| M3, profile folder | `npx vitest run src/components/profile/__tests__` at `10ea69bb7` | 75 files and 952 tests passed |
| M3, audio folder | `npx vitest run src/audio/__tests__` at `10ea69bb7` | 57 files and 789 tests passed |
| M3, perception folder | `npx vitest run src/components/perception/__tests__` at `10ea69bb7` | 12 files and 180 tests passed |
| M3, `src/__tests__` | `npx vitest run src/__tests__` at `10ea69bb7`, run as five disjoint parts by the first letter of the file name (184 test files) | 43 + 44 + 36 + 41 + 20 files and 395 + 378 + 317 + 507 + 141 tests passed |
| named results inside those runs | the seven `?raw` scanner files of section 5 (`voice.balancedEnd` 10, `audioControl` 42, `ad1075` 7, `a2ui` 14, `ad1062` 12, `voicewave` 11, `threadTranscript` 92 tests) and `voiceE2E.smoke` (14); the seven real-controller files (`conversationController.test` 59, `.group` 6, `.hangover.bf1025` 1, `.replyHold.bf1025` 10, `.heldTurn.bf1088` 16, `ProfileChatTab.bf1088` 4, `ProfileChatTab.bf918` 28) | all passed (the first eight files together 202 tests; the seven together 124) |

### The whole UI suite

The orchestrator's run in this work tree on the M3 commit `10ea69bb7`, `npx vitest run --maxWorkers=2` through the capped runner, 2026-12-18 (started 11:51 local): exit 0; 556 test files passed; 6,586 tests passed and 1 skipped (6,587 in all); 538.94 s in Vitest (540.3 s wall; `peakTreeMB` 1,749). The previous change's last measurement, on this change's base `ui` tree (its M5 `523b3c819`, whose `ui` tree is `3f30380a16af66b9ddfd5cee03d01634d4aa5fcb`): 553 files, 6,538 passed and 1 skipped (that change's Build notes, "The whole UI suite"); the difference, 3 files and 48 tests, is section 4's Counts. `src/` and `tests/` (Python) are not part of this suite. This is a measurement of this work tree, not the broad gate.

### Campaign of record

The orchestrator's campaign of record (section 6's rules), run in full on the built tree: **30 of 30 rows killed by the case each row names; 0 restore failures; baselines: Part C 12, Part E 26, Part P 24, Part T 95 passed.**

- **Candidate.** `10ea69bb7d141c2b52d638f43d2d46b3ddb3439f` (tree `6de65f16127c2589928c1feb863b8243797cb208`; `ui` tree `122736a0ac9ee6bebfa3653295cec1c64cb58c0c`), M3's commit, exported by `git archive` of `ui/` to a scratch directory (`node_modules` a junction into the build work tree's install), run through the capped runner one command at a time, each part a Vitest command (`--maxWorkers=2 --cache=false`) naming the files section 6 gives. Part C is `conversationController.sttRecovery.bf1029s3.test.ts` with `conversationSttRecovery.bf1029s3.test.ts`, Part E is `sttErrorClass.bf1029s3.test.ts`, Part P is `ProfileChatTab.bf301.test.tsx` and Part T is `transformersStt.bf1011.test.tsx` with `transformersStt.bf301.test.tsx`. The commit that carries these notes changes no `ui` file.
- **Rows.** The orchestrator's spec generator (`make_mut_spec_bf1029s3.py`, not in the repository) checked, before it wrote the spec, that each `old` occurs exactly once in its file's blob at the candidate and that each named case's title is in its test file. Each row applied its edit to the export, ran its part's command and restored the file (0 restore failures).
- **sha256 of the mutated files in the export** (working-tree line endings; each restored after every row; M4 re-ran `Get-FileHash -Algorithm SHA256` on those paths in this work tree at `10ea69bb7` and the values are equal): `sttErrorClass.ts` `748d7c6829acabdee132bcc0cdffff840c41a93aaeecee0a3712a52322eadf48`; `transformersSttStatus.ts` `5f09f08733dd402808180b2b8b30030b8f32aaf9cbf864b2c02ab72133ccf632`; `transformersWorker.ts` `aceb1bfa0ae82508de95e64565f349b123b39a27d8ffde571028e7ace27fab05`; `transformersStt.ts` `f62640ce1d7ca8448ff3ab30ec2fd4344006f16b2e338ef0a1f7d2d60cf4b4e0`; `ProfileChatTab.tsx` `c19cf196198698fe4cbf7942f46afa9a6a902a6edfc4aa3c9bb8270c9fa81b87`; `conversationController.ts` `562506ee782b91d996949156331ca75e6adbab90df210bde3566ddbed1b8de05`.
- **How a row is read.** A row counts as killed only when its named case is among the failing titles of its own log; a mutant may fail more cases than its named one (the table's last column).

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| CL1 | sttErrorClass.ts | E1 (bad_alloc row) | 4 failed, 22 passed | 3 |
| CL2 | sttErrorClass.ts | E1 (Emscripten row) | 1 failed, 25 passed | 0 |
| CL3 | sttErrorClass.ts | E2 (code 9 row) | 1 failed, 25 passed | 0 |
| CL4 | sttErrorClass.ts | E2 (missing kernel row) | 1 failed, 25 passed | 0 |
| CL5 | sttErrorClass.ts | E3 (thrown number row) | 1 failed, 25 passed | 0 |
| CL6 | sttErrorClass.ts | E3 (Error row) | 1 failed, 25 passed | 0 |
| CL7 | sttErrorClass.ts | E4 (trap row) | 1 failed, 25 passed | 0 |
| CL8 | sttErrorClass.ts | E4 (ORT row) | 1 failed, 25 passed | 0 |
| CL9 | sttErrorClass.ts | E7 | 1 failed, 25 passed | 0 |
| CL10 | sttErrorClass.ts | E8 | 1 failed, 25 passed | 0 |
| CL11 | sttErrorClass.ts | E5 (getter row) | 1 failed, 25 passed | 0 |
| SS1 | transformersSttStatus.ts | ST1 | 1 failed, 25 passed | 0 |
| WK1 | transformersWorker.ts | W1 | 2 failed, 93 passed | 1 |
| WK2 | transformersWorker.ts | W0 (its init half) | 2 failed, 93 passed | 1 |
| WK3 | transformersWorker.ts | W1 | 2 failed, 93 passed | 1 |
| WK4 | transformersWorker.ts | W1 | 2 failed, 93 passed | 1 |
| TS1 | transformersStt.ts | T2 (`OOM` row) | 3 failed, 92 passed | 2 |
| TS2 | transformersStt.ts | T1 | 2 failed, 93 passed | 1 |
| TS3 | transformersStt.ts | T1 | 2 failed, 93 passed | 1 |
| PC1 | ProfileChatTab.tsx | P1 | 5 failed, 19 passed | 0 |
| PC2 | ProfileChatTab.tsx | P1 (native-exception row) | 1 failed, 23 passed | 0 |
| CC1 | conversationController.ts | C1 | 7 failed, 5 passed | 6 |
| CC2 | conversationController.ts | C4 | 3 failed, 9 passed | 2 |
| CC3 | conversationController.ts | C6 | 1 failed, 11 passed | 0 |
| CC4 | conversationController.ts | C7 | 4 failed, 8 passed | 3 |
| CC5 | conversationController.ts | C8 | 1 failed, 11 passed | 0 |
| CC6 | conversationController.ts | C9 | 1 failed, 11 passed | 0 |
| CC7 | conversationController.ts | C3 | 1 failed, 11 passed | 0 |
| CC8 | conversationController.ts | C1 | 7 failed, 5 passed | 6 |
| CC9 | conversationController.ts | C10 | 1 failed, 11 passed | 0 |

baselines: C: Tests  12 passed (12) (4.1 s); E: Tests  26 passed (26) (4.0 s); P: Tests  24 passed (24) (5.7 s); T: Tests  95 passed (95) (6.2 s); rows: 30; restore failures: 0
rows per mutated file: ProfileChatTab.tsx: 2; conversationController.ts: 9; sttErrorClass.ts: 11; transformersStt.ts: 3; transformersSttStatus.ts: 1; transformersWorker.ts: 4

### Departures

None in code, cases, rows or measurements. Statements of the Architect's text that the orchestrator found false, or true of the base and false of the built tree, are amended in this change (items 1 to 7); each amendment is the orchestrator's (items 1 and 2 were applied by the M4 Builder from the orchestrator's brief, items 3 and 4 by the orchestrator after reading the Builder's report, items 5 and 6 by the orchestrator after review round 1 (item 5 is the review's F2, item 6 the orchestrator's own search for statements of its kind) and item 7 by the orchestrator after review round 2 (its own search for lists introduced by "only"); items 3 and 6 were refined after round 2: Findings recorded, 7), and nothing else of the Architect's text was changed.

**1. Section 5's `_failWorker` row (the orchestrator's).** The row named the calls by their lines at the base and said which one passes a class. Before:

```
| `_failWorker(session, failure, errorClass?)` | module-private | callers at `transformersStt.ts:765`, `:777`, `:799`; only `:777` passes a class |
```

After:

```
| `_failWorker(session, failure, errorClass?)` | module-private | every call: `git grep -n "_failWorker(" -- ui/src/audio/transformersStt.ts`; only the `inference-failed` call passes a class |
```

`git grep -n "_failWorker(" -- ui/src/audio/transformersStt.ts`, at `10ea69bb7`:

```
ui/src/audio/transformersStt.ts:478:    else _failWorker(session, 'invalid-model');
ui/src/audio/transformersStt.ts:487:      _failWorker(session, 'invalid-model'); // the fallback stood in for an id that is not valid
ui/src/audio/transformersStt.ts:549:    _failWorker(session, 'worker-failed');
ui/src/audio/transformersStt.ts:702:function _failWorker(session: WorkerSession, failure: TransformersSttFailure, errorClass?: TransformersSttErrorClass): void {
ui/src/audio/transformersStt.ts:770:        _failWorker(session, 'load-failed');
ui/src/audio/transformersStt.ts:782:      _failWorker(session, 'inference-failed', isSttErrorClass(msg.errorClass) ? msg.errorClass : undefined);
ui/src/audio/transformersStt.ts:804:  const failure = (): void => _failWorker(session, 'worker-failed');
```

`git grep -n "_failWorker(" origin/main -- ui/src/audio/transformersStt.ts`, at the base:

```
origin/main:ui/src/audio/transformersStt.ts:476:    else _failWorker(session, 'invalid-model');
origin/main:ui/src/audio/transformersStt.ts:485:      _failWorker(session, 'invalid-model'); // the fallback stood in for an id that is not valid
origin/main:ui/src/audio/transformersStt.ts:547:    _failWorker(session, 'worker-failed');
origin/main:ui/src/audio/transformersStt.ts:700:function _failWorker(session: WorkerSession, failure: TransformersSttFailure): void {
origin/main:ui/src/audio/transformersStt.ts:765:        _failWorker(session, 'load-failed');
origin/main:ui/src/audio/transformersStt.ts:777:      _failWorker(session, 'inference-failed');
origin/main:ui/src/audio/transformersStt.ts:799:  const failure = (): void => _failWorker(session, 'worker-failed');
```

The old row's lines (`:765`, `:777`, `:799`) are lines of the base, and the printed lines show calls it did not name (the `invalid-model` calls and a `worker-failed` call, all above `:765` at the base). The claim that only the `inference-failed` call passes a class holds: in the first block it is the one call with a third argument.

**2. Section 12 item 4's Bug Tracker sentence (the orchestrator's).** The sentence said the Bug Tracker table stops at BF-927. Before:

```
4. **`docs/development/roadmap.md`:** no row (the Bug Tracker table stops at BF-927; the issue is the record).
```

After:

```
4. **`docs/development/roadmap.md`:** no row. Its Bug Tracker sends bugs to GitHub issues, and its table is headed "Open, filed but deliberately not fixed"; this slice is a fix, and its issue is the record.
```

At `10ea69bb7` (`git diff --stat origin/main HEAD -- docs/development/roadmap.md` prints nothing, so the base prints the same; the `-o` flag keeps the printed text ASCII, where the plain command prints the whole AD-753 row):

```
git grep -n -o -E "^\| AD-753|BF-927" -- docs/development/roadmap.md
docs/development/roadmap.md:730:| AD-753
docs/development/roadmap.md:730:BF-927

git grep -n -E "^## Bug Tracker|^OSS bugs are tracked as GitHub issues|^\*\*Open, filed but deliberately not fixed" -- docs/development/roadmap.md
docs/development/roadmap.md:1131:## Bug Tracker
docs/development/roadmap.md:1133:OSS bugs are tracked as GitHub issues with the `bug` label:
docs/development/roadmap.md:1139:**Open, filed but deliberately not fixed:**
```

BF-927 occurs in the roadmap only in an AD-753 row, and the table under `## Bug Tracker` is the one headed "Open, filed but deliberately not fixed". The conclusion stands (no row is added; the issue is the record) and nothing in the roadmap was changed. The previous change's contract had the same false sentence (`prompts/bf-1029-s2-speech-model-preload.md`, section 12 item 4, as repaired there).

**3. Counts of test files that the built tree made false (the orchestrator's).** The Architect's text stated the base's census of test files as present-tense facts: 28 factory mocks of `transformersStt` (sections 2.3, 2.4, 5, 11 and 12 and the copy in `DECISIONS.md`), "the 10 files that import `transformersSttStatus`" and "Seven test files load the real controller" (section 5). On the built tree the first is 29 and the other two grow with this change's own test files (Findings recorded, 2, prints each census at the base and at `10ea69bb7`); and "are untouched" (section 5; section 11, property 6) was false of File 4, a factory-mock file that this change edits (its mock factory needs no change). Each statement is amended to say what it means, with no count: section 2.3 (the census is in section 16) and the rejected option of section 2.4 (a factory mock throws on a name it does not list, so each test file that runs the real controller against one would need the name); the status row of section 5 (the command that lists the importing test files), its controller row ("The existing test files that load the real controller ...") and the paragraph below its table ("No factory mock of `transformersStt` needs a change"); section 11's property 6 and Consumers paragraph (the status store's importers are named, not counted); and section 12 item 3 with its copy in `DECISIONS.md` ("(28 mocks)" became "(a factory mock throws on a name it does not list)"). Sections 2.4 and 12 first read "every factory mock of it", slice 2's wording; review round 2's R2-4 found that wider than the test files the new export would reach, and the mechanism is stated instead (Findings recorded, 7). The check script that compares the two copies prints OK. The occurrences of 28 that remain are a comment inside the code of section 3.6 (Findings recorded, 5), section 16's dated census and verify-first step (each labelled with its day and base), and figures of these notes.

**4. Section 6's note on other failing cases (the orchestrator's).** The note under the row table named other cases that some mutants fail ("CL1 also fails E7's first assertion; WK1 and WK3 also fail W0; CC8 also fails X1"). The campaign's logs show CL1 failing four cases (E1 twice, E6 and E7) and CC8 seven (C1, C2 twice, C6, C7, C9 and X1), as the table above says ("4 failed" and "7 failed"), so the sentence was true but incomplete for those two rows. It now refers to that table, whose last column gives the number of other cases each mutant fails.

**5. Section 5's claim about the status in the existing controller tests (the orchestrator's; review round 1, F2).** The controller row said that in each existing test file that loads the real controller with the speech module mocked "the status stays `idle`, so the watch is inert". `conversationController.test.ts` also has a describe that gets the real speech module with `vi.importActual` and a fake worker, where the status moves through its load states (the review's evidence). Before:

```
The existing test files that load the real controller with the speech module mocked are the five `conversationController.*.test.ts`, `ProfileChatTab.bf1088.test.tsx` and `ProfileChatTab.bf918.test.tsx`. In each the status stays `idle`, so the watch is inert |
```

After:

```
The existing test files that load the real controller are the five `conversationController.*.test.ts`, `ProfileChatTab.bf1088.test.tsx` and `ProfileChatTab.bf918.test.tsx`; each mocks the speech module, and `conversationController.test.ts` also has a describe that runs the real one with a fake worker (`vi.importActual`). The status stays `idle` where the module is mocked and moves through its load states in that describe; in none of them does a failure occur, so the watch is inert |
```

The three commands that support the new sentence, at `6915bcff9` (the `ui` tree is the one of `10ea69bb7`), over the seven files named in the row (the first prints the mocks and the one `importActual`; the second and the third print nothing, so none of the seven names a failure code, an inference reason, an `error` status or the status store):

```
git grep -n -E "vi\.mock\([^)]*transformersStt|importActual[^)]*transformersStt" -- ui/src/audio/__tests__/conversationController.test.ts ui/src/audio/__tests__/conversationController.group.test.ts ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts ui/src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx
ui/src/audio/__tests__/conversationController.group.test.ts:27:vi.mock('../transformersStt', () => ({
ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts:11:vi.mock('../transformersStt', () => ({
ui/src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts:23:vi.mock('../transformersStt', () => ({
ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts:21:vi.mock('../transformersStt', () => ({
ui/src/audio/__tests__/conversationController.test.ts:27:vi.mock('../transformersStt', () => ({
ui/src/audio/__tests__/conversationController.test.ts:139:    const stt = await vi.importActual<typeof import('../transformersStt')>('../transformersStt');
ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx:49:vi.mock('../../../audio/transformersStt', () => ({
ui/src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx:33:vi.mock('../../../audio/transformersStt', () => ({

git grep -n -E "worker-failed|inference-failed|load-failed|invalid-model|reason: 'inference'|state: 'error'" -- <the same seven paths>
(prints nothing)

git grep -n -E "transformersSttStatus|TransformersSttStatus" -- <the same seven paths>
(prints nothing)
```

**6. Section 7's list of File 6's doubles (the orchestrator's; found by the orchestrator's own search, after review round 1, for statements of the kind of F2: what a test file doubles; completed after review round 2, R2-1).** Section 7 said File 6 runs the real controller, speech module and status store "with doubles only at the worker, the tap and speech output". File 6 also doubles the vessel's health read, which the speech module takes from a source that the test sets, and it passes the controller two callbacks of its own, `submitTranscript` and `canListen`, which the view supplies in a call. Before:

```
- File 6 runs the real controller, speech module and status store, with doubles only at the worker, the tap and speech output.
```

After:

```
- File 6 runs the real controller, speech module and status store; its doubles are the worker, the vessel's health read, the PCM tap, speech output and the two callbacks the view passes the controller (`submitTranscript` and `canListen`).
```

The two commands that support the new sentence, at `d46fe5053` (the `ui` tree is the one of `10ea69bb7`). The first prints every mock, function double, override and callback of the file and the assertion on one of them; the second prints nothing, so the file has no fake timers, spies, `fetch`, clock or global stubs:

```
git grep -n -E "vi\.mock\(|vi\.fn|_setTransformersHealthSource|_setTransformersWorkerOverride|submitTranscript|canListen" -- ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:12:  const subscribePcm = vi.fn((handler: PcmTapHandler) => {
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:20:vi.mock('../audio/voiceActivity', () => ({ subscribePcm: hoisted.subscribePcm }));
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:21:vi.mock('../audio/voice', () => ({ stopSpeaking: () => undefined }));
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:33:  _setTransformersHealthSource,
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:34:  _setTransformersWorkerOverride,
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:80:  _setTransformersHealthSource(() => Promise.resolve({ engine: 'transformers', model: MEDIUM }));
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:82:  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:93:    const submitTranscript = vi.fn(async (_text: string, _history: Array<{ role: string; content: string }>) => undefined);
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:94:    armConversationMode({ agentId: 'ezri', submitTranscript, canListen: () => true });
ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts:117:    await vi.waitFor(() => expect(submitTranscript).toHaveBeenCalledWith('still here', []));

git grep -n -E "useFakeTimers|vi\.spyOn|fetch|Date\.now|vi\.stubGlobal|vi\.setSystemTime|spyOn" -- ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts
(prints nothing)
```

File 6's header comment (lines 2 to 4 of the file) carries the Architect's original list; it is code, it equals the contract's block byte for byte, and it is not edited here (finding 5).

**7. Section 1's list of the modules that import the arbiter (the orchestrator's; found by the orchestrator's own search, after review round 2, for statements of the kind of R2-1: a list introduced by "only").** Section 1 said the local press takes no arbiter lease and gave the arbiter's users as "only `speechInput.ts` and the controller". `wakeWord.ts` also imports the arbiter module. Before:

```
It takes no arbiter lease (the arbiter is used only by `speechInput.ts` and the controller), so it never pre-empts or re-arms the controller.
```

After:

```
It takes no arbiter lease (the arbiter is imported only by `speechInput.ts`, `wakeWord.ts` and the controller: `git grep -l speechRecognitionArbiter -- ui/src ':!**/__tests__/**'`), so it never pre-empts or re-arms the controller.
```

`git grep -l speechRecognitionArbiter -- ui/src ':!**/__tests__/**'` prints the same three files at `4f6fc747f` (the tree the Architect drafted against), at the base and at `d46fe5053`:

```
ui/src/audio/conversationController.ts
ui/src/audio/speechInput.ts
ui/src/audio/wakeWord.ts
```

The claim that a local press takes no lease is the Architect's (section 16, "Absence Verified"); only its list is amended.

### Readings where this prompt was silent

M1 (Builder report):

- Each new file ends with a single CRLF after PROMPT's last line, as the existing files of `ui/src/audio` do.
- The module's header comment holds one non-ASCII character (an em dash), kept as UTF-8.
- `isSttErrorClass` and `classifyInferenceError` have only test consumers at M1; their production consumers arrive in M2's blocks (not a leftover).
- SS-a to SS-d were applied one block at a time, in order.

M2 (Builder report):

- The SEARCH/REPLACE blocks were counted in memory in PowerShell on CRLF-normalised text (no Node or `grep -c`).
- Blob hashes were read with `git hash-object --path=<p> -- <p>`.
- A supplementary run of `src/audio/__tests__` (Counts on the built tree) was the Builder's addition.

M3 (Builder report):

- `--reporter=verbose` was added to every part except the profile folder, to name the files per case.
- Applying File 4's Import REPLACE leaves its SEARCH text in the file once, because the SEARCH is a suffix of the REPLACE.
- The `src/__tests__` folder was run as five parts split by the first letter of the file name (Counts on the built tree).

The orchestrator:

- The red-first runs, the whole-suite run and the mutation campaign are the orchestrator's, run after M3 and before this phase (section 8's M4 row gives the campaign to M4; slice 2 did the same).
- The three Builders were each given one milestone and the commands of section 8; the Builders did not run the whole suite.

### Findings recorded

**1. Line anchors.** The `file:line` citations of repository files in sections 1 to 16 are lines of `4f6fc747f`, the tree the Architect drafted against (sections 1 and 16 say so). At the base, `git diff --name-status 4f6fc747f origin/main -- ui` prints:

```
M	ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx
```

Of the paths in section 16's blob table only `ProfileChatTab.tsx` is among them; the other two are slice 2's preload tests. `git log --oneline 4f6fc747f..origin/main -- ui/src/components/profile/ProfileChatTab.tsx` prints `523b3c819` (slice 2's review repair) and no other commit. Between the two trees `git diff --numstat` of the file prints 7 added and 4 deleted lines, and `git diff -U0` has the hunks `@@ -1044,2 +1044,5 @@`, `@@ -1047 +1050 @@` and `@@ -1049 +1052 @@`, so a `ProfileChatTab.tsx` line cited after 1055 is three higher at the base than at `4f6fc747f` (the M1 Builder found it with `git diff 4f6fc747f -- <section 16's paths>`). The SEARCH blocks are anchored on content, so only prose line numbers shift, and the built tree moves the lines after every edit. Find an anchor by its content.

**2. The census at the base and on the built tree.** Section 16's "Absence Verified" commands that count test files, run as `git grep -l -E "<regex>" origin/main -- ui/src` (the base) and `git grep -l -E "<regex>" -- ui/src` (this work tree, `ui` as of `10ea69bb7`); each count is the number of files the command printed. Every file printed at the base is printed at `10ea69bb7`; the last column names the files printed only at `10ea69bb7`.

| What | `<regex>` | at `origin/main` | at `10ea69bb7` | printed only at `10ea69bb7` |
|---|---|---|---|---|
| factory mocks of `transformersStt` | `vi\.mock\([^)]*transformersStt'` | 28 | 29 | File 5 |
| factory mocks of `conversationController` | `vi\.mock\([^)]*conversationController'` | 22 | 22 | none |
| factory mocks of `transformersSttStatus` | `vi\.mock\([^)]*transformersSttStatus` | 0 | 0 | none |
| `?raw` scanners | `(conversationController\|transformersWorker\|transformersStt\|transformersSttStatus\|ProfileChatTab)(\.tsx?)?\?raw` | 7 | 7 | none |
| importers of `conversationController` | `from '[^']*conversationController'` | 9 | 11 | Files 5 and 6 |
| importers of `transformersSttStatus` | `transformersSttStatus'` | 13 | 19 | Files 1, 5 and 6, and the production files `conversationController.ts`, `sttErrorClass.ts` and `transformersWorker.ts` |

Every file printed only at `10ea69bb7` is listed in the name-status block under "What was built": Files 1, 5 and 6 and `sttErrorClass.ts` are new and `conversationController.ts` and `transformersWorker.ts` are edited; the production files among them are the new importers that section 5 names. The M1 and M3 Builders' step 0 found no difference from section 5 at the base.

**3. A comment the type does not enforce.** SS-b's comment in `transformersSttStatus.ts` says `errorClass` is present "only with `inference-failed`"; neither the union nor the store enforces it (an `error` status of any `failure` may carry the optional field). The writer keeps it so: only the `inference-failed` call of `_failWorker` passes a class (TS-c and TS-d; the first block of Departures item 1). PROMPT's text was kept (the M1 Builder's observation, for the reviewer). `git grep -n "inference-failed" -- ui/src/audio/transformersSttStatus.ts`, at `10ea69bb7`:

```
ui/src/audio/transformersSttStatus.ts:16:export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed';
ui/src/audio/transformersSttStatus.ts:38:  /** BF-1029 S3: ``errorClass`` only with ``inference-failed``, and only when the worker named a class of the fixed set. */
```

**4. Recorded on #1964.** The two scope decisions of this slice (the server log line is deferred; the double-send lead of section 10 is recorded, not changed) are the comment `https://github.com/seangalliher/ProbOS/issues/1964#issuecomment-7849896795`; `DECISIONS.md` cites them as "recorded on #1964".

**5. Two code comments that state a census or a list inexactly.** (a) The Architect's code for `conversationController.ts` carries the comment "the status store, not the speech module, so the 28 factory mocks of that module stay as they are" (section 3.6, and the file at `10ea69bb7`: `git grep -n "28 factory mocks" -- ui/src/audio/conversationController.ts`). The census at the base printed 28, and File 5, a new test file of this change, makes it 29 (finding 2). (b) File 6's header comment lists its doubles as "the worker, the PCM tap and speech output", and the file also doubles the vessel's health read and passes the controller two callbacks of its own (Departures, item 6). Both comments are code: each equals the contract's block byte for byte, and the file of (a) carries the sha256 of the campaign above, so neither is edited here. They are comment-only, and slice 2's comment finding (F244 on #2034) was left the same way; they are recorded as F246 on #2034 (`https://github.com/seangalliher/ProbOS/issues/2034#issuecomment-7852763734`).

**6. Review round 1.** A fresh `Diff Reviewer` (`gpt-6.1-sol`) read the whole candidate `refs/review/bf1029s3-c1` = `6915bcff908faccb01c417dc2c709b1623eff733` (M4's commit) against the base `1aee7b8ee3046ecb25cf61c5d86b42aa46cca82d`: two findings, `Size findings: 0`. Its report held properties 1 to 9 and 12 of its brief (property 4 with F1 as its stated limit) and properties 10 and 11 except F2.

| Finding | Tags | What | Disposition |
|---|---|---|---|
| F1 | P2; injected-only reach; not a regression; size: no | `_onSttStatus` clears the failure mark at the first status that is not `error`, before `_retapAfterFailure` knows that a worker can be tapped, and `_retapAfterFailure` returns for `idle` without restoring the mark; so when the queued retap runs while the status is `idle`, a later worker taps nothing: `error`, `idle`, the microtask, then `loading` and `ready`; and `error`, `loading`, `idle`, the microtask, then `loading` (the reviewer executed both on the extracted function bodies, not in a browser). If the worker's status arrives before that microtask runs (`error`, `idle`, `loading` in one synchronous run), the retap finds it and taps (round 2's probe of four sequences) | Not repaired; recorded as F245 on #2034 (`https://github.com/seangalliher/ProbOS/issues/2034#issuecomment-7852763734`) with its reach: `idle` is published by `terminateTransformersStt` and by the status module's test seam `_resetTransformersSttStatus`; the non-test callers of the first are the `beforeunload` handler and the test reset `_resetTransformersStt`, and that same test reset is the only non-test caller of the second (`git grep -n -w -e terminateTransformersStt -e _resetTransformersStt -e _resetTransformersSttStatus -- ui/src ':!**/__tests__/**'` prints only lines of `transformersStt.ts` and the one definition in `transformersSttStatus.ts`). The base has no tap at all after a capture the speech module cancelled. Case C3 pins that `idle` taps nothing at that moment and stays true under the fix F245 names. |
| F2 | P3; ordinary reach (documentation); not a regression; size: no | Section 5's controller row said the status stays `idle` in each existing controller test file; `conversationController.test.ts` also runs the real speech module in one describe | Repaired in this change: Departures, item 5. |

The reviewer also noted that T2's three rows and C3, C4, C5, C8 and C10 stay green on reverted production: they are the guards that section 4's Counts names, not recovery evidence.

**7. Review round 2.** A fresh `Diff Reviewer` (`gpt-6.1-sol`) read the delta of round 1's repair (`refs/review/bf1029s3-c1` to `refs/review/bf1029s3-c2` = `d46fe5053637d6a5ec267ecf0c6c27460fa3603e`, the contract only): four findings, each P3, ordinary reach (documentation), none a runtime regression; R2-2 was tagged a documentation-only regression (finding 6's first wording, from round 1's repair, dropped a condition) and the other three were not regressions; `Size findings: 0`. Its mechanical checks held (each Before and After block, each printed command output, the ASCII and CRLF of the added lines, both validators and the closing-keyword scan), and so did F245's reach and anchors. Each finding is repaired in the commit that carries these notes.

| Finding | What | Repair |
|---|---|---|
| R2-1 | Section 7 and Departures item 6 listed File 6's doubles with "only"; the file also passes the controller two callbacks, `submitTranscript` and `canListen` | Section 7 and item 6 name them, with the commands; F246 updated |
| R2-2 | Finding 6 dropped the ordering that makes F1 fail: the queued retap must run while the status is `idle` (otherwise the retap taps the later worker) | Finding 6 states both orderings; F245's lead-in qualified |
| R2-3 | The M1 row of Counts described its run as the test files that import the status module at `04c370c14`; a census at that commit also lists File 1 | The row names the base's test importers, less File 1; the measurement is unchanged |
| R2-4 | "Every factory mock" would need the controller's new export (section 2.4, section 12 item 3, `DECISIONS.md`): a test file that mocks both the speech module and the controller needs none | The mechanism is stated (a factory mock throws on a name it does not list; each test file that runs the real controller against one would need the name); Departures item 3 |

The orchestrator's own search for statements of the kinds of these four found one more, Departures item 7 (section 1's list of the modules that import the arbiter).

**8. Review round 3.** A fresh `Diff Reviewer` (`gpt-6.1-sol`) read the delta of round 2's repair (`refs/review/bf1029s3-c2` to `refs/review/bf1029s3-c3` = `593a5091fd7f657f81fb94dc26746ba5a97483b9`, the contract and `DECISIONS.md`): two findings, each P3, ordinary reach (documentation), neither a regression, `Size findings: 0`. R3-1 (the producers of `idle`: finding 6 and the F245 record named one of two) and R3-2 (finding 7 did not keep R2-2's regression tag) are repaired in the commit that carries these notes; F245's reach is unchanged. The round-three brake was applied; the Architect's decision was rescope: the two repairs, each the reviewer's smallest fix, land without a fourth review round, and the code and test paths are unchanged since M3.
