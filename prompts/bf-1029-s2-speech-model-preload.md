# BF-1029 slice 2 -- the speech model loads when a call opens; the first mic press only listens (#1964)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 1: A1 F1 the preload waits for the settled call role, A2 F2 the cost and capture statements, A3 F3 the census and record statements; §1, §2, §3.3 P-c, §4 Files 3 and 4, §5, §6, §7, §8, §10, §11, §12, §13, §14, §15, §16)
**Status:** ready to build after #1979 (BF-1032) merges, on that day's `origin/main`. It was drafted against `52c848b4c` (`origin/main` `3cb726247` plus BF-1032's M1 and M2), tree `4a29614e`. Re-verify on the day it is claimed (§16, Builder steps). **Dependencies (merged or merging):** BF-1029 slice 1 (#2185), BF-1027, BF-1088 (#2188), BF-1032 (#1979). **Tests:** §4, Counts. **Numbers:** BF-1029 is the issue's own number; no new AD or BF. **This slice does not close #1964**: S3 and S4 remain.

**The Captain's words (the acceptance line):** "If I'm doing a call with Ezri it should just load, I shouldn't have to load the model every time by clicking the mic icon." (#1964, 2026-11-29)

**License posture.** No new dependency and no copied code.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- A new leaf module, `ui/src/audio/speechModelPreload.ts`: a registry that holds one loader and a request call.
- `transformersStt.ts`: `_preloadModel`, registered at import.
- `ProfileChatTab.tsx`: a call open in this view requests the preload; the press and the preload share one local-engine test.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/` (Python), `config/`, `scripts/` and `desktop/`.
- `conversationController.ts`, `voiceActivity.ts`, `transformersSttStatus.ts`, `IntentSurface.tsx`, `useMeetingMic.ts`, `whisperStt.ts` and `transformersWorker.ts`.
- `armTransformersStt`, `disarmTransformersStt`, `terminateTransformersStt`, the fallback retry schedule, and the S1 status texts.
- Every existing test file.
- The live vessel's `D:\ProbOS\ui\dist`: never built into.

## 1. Problem (anchors at `52c848b4c`)

1. **A press-to-talk call loads the model at the first press.**
   - The press arms with a scope (`ProfileChatTab.tsx:3204`) only on the local branch (`:3218-3223`).
   - `armTransformersStt` starts the worker then (`transformersStt.ts:839`) and reads the configured model (`:851`).
   - Nothing loads the model when a call opens (`meeting_active`, set by Start at `:1382` and read at `:1024-1026`) in press-to-talk mode.
2. **Conversation mode loads at call open only part of the time.**
   - The meeting branch arms only when `callAudioEnabled` is on (`:2287`) and this tab plays the call (`:2293`).
   - It arms only after the arbiter grants the lease (`conversationController.ts:308-326` → `:365`).
3. **Already true, kept as is:**
   - The worker survives disarm, re-arm and later calls (BF-320, `transformersStt.ts:814-818`, `:861-864`).
   - The S1 notice is driven by the status store (`ProfileChatTab.tsx:560-584`, `:3424-3428`), so a load started by anyone is shown.
4. **Why a new module.**
   - 27 test files replace `transformersStt` with a factory mock (§5).
   - A vitest factory mock throws when a name it does not list is accessed. If `ProfileChatTab` called a new `transformersStt` export, every rendered call with local health in those files would throw inside an effect.

## 2. Solution

1. **Registry.** `speechModelPreload.ts` holds at most one loader:
   - `registerSpeechModelPreloader(fn)`: the last registration wins. It returns a remover that clears the loader only while it is still the registered one.
   - `requestSpeechModelPreload()`: runs the loader, or does nothing when none is registered. It never throws: a failure is logged at Tier-2 and the next press tries again.
   - It imports nothing.
2. **Loader.** `transformersStt.ts` registers `_preloadModel` when the module is imported:
   - when the status is `error`, it does nothing (an explicit arm retries a failure, as the failure text says);
   - otherwise, when no worker is resident, it starts one (`_createSession(_knownModel)`, exactly as an arm does);
   - then it starts the configured-model read or joins the one in flight.
   - It subscribes no PCM tap and registers no capture.
   - The worker module imports only types from `transformersStt` (`transformersWorker.ts:30`), so the registration never runs inside the worker.
3. **Trigger.** A `ProfileChatTab` effect with dependencies `[meetingActive, callPlaysElsewhere, voiceHealth]` requests the preload when all three hold:
   - a call is live on this view's thread;
   - this tab plays it (BF-1027);
   - `localSttHealthy(voiceHealth)` is true, the same test the press's local branch now uses.
4. **What one request costs.** A request that passes the gate starts at most one worker (only when none is resident and the status is not `error`). It starts at most one health read in the speech module, or joins the read in flight. The effect runs only when one of its three dependencies changes. `voiceHealth` is set by the view's fetch effect (`:542-556`), once per `agentId`, or never if that fetch fails.
5. **The arm after a preload.** An arm after a call-open preload creates no worker and posts no `init`. Two exceptions, both unchanged:
   - nothing is resident (no preload ran, or the model failed since);
   - the arm's own read names another model and the worker is idle (BF-1011 hot reload).
   The arm still makes its one read, as before.

**Rejected (one line each):**
- Export a preload from `transformersStt` and edit the 27 mocks: churn across 27 files, and every future mock would have to list it.
- Make arming skip its health read: it would drop BF-1011's hot reload of the configured model.
- Preload at HXI start when the model is cached: it costs memory on every HXI open with no call, and checking the cache couples us to the library's cache name. Deferred (§10).
- Retry a failed model from the preload: it would reload a failing model with no action by the Captain and contradict "Press the mic to retry".
- Preload in every tab that shows the call: it loads a second copy of the model in a tab that keeps no open mic (BF-1027).

## 3. The change

### 3.1 New file `ui/src/audio/speechModelPreload.ts` (M1)

```ts
/**
 * BF-1029 slice 2 (#1964): a view asks for the speech model to load before the mic is pressed.
 *
 * The Captain (#1964, 2026-11-29): "If I'm doing a call with Ezri it should just load, I shouldn't have to
 * load the model every time by clicking the mic icon."
 *
 * A leaf module, so ProfileChatTab asks without importing a new name from ``./transformersStt``: test files
 * replace that module with a factory mock that lists only the names they use. ``./transformersStt`` registers
 * its loader here when it is imported. With no loader registered (that module mocked, or not imported) a
 * request does nothing.
 */

/** Loads the speech model with no capture. Called once per request; it decides what a repeat does. */
export type SpeechModelPreloader = () => void;

let _preloader: SpeechModelPreloader | null = null;

/** Register the loader; the last registration wins. The returned function removes it while it is still the one registered. */
export function registerSpeechModelPreloader(preloader: SpeechModelPreloader): () => void {
  _preloader = preloader;
  return () => {
    if (_preloader === preloader) _preloader = null;
  };
}

/** Ask the registered loader to load the speech model. Never throws (Tier-2): a failure is logged, and the next
 *  mic press tries again. */
export function requestSpeechModelPreload(): void {
  const preloader = _preloader;
  if (preloader === null) return;
  try {
    preloader();
  } catch {
    console.warn('Speech model preload failed; the next mic press tries again.');
  }
}
```

### 3.2 `ui/src/audio/transformersStt.ts` (M2)

**T-a** (`:56-59`):

SEARCH:
```ts
import {
  subscribePcm,
  type PcmTapHandler,
} from './voiceActivity';
```
REPLACE:
```ts
import {
  subscribePcm,
  type PcmTapHandler,
} from './voiceActivity';
import { registerSpeechModelPreloader } from './speechModelPreload';
```

**T-b** (`:809-811`):

SEARCH:
```ts
/**
 * Arm the legacy domain, or the supplied optional capture scope.
 * Repeated active calls are idempotent. A scoped return cancels only its
```
REPLACE:
```ts
/**
 * BF-1029 slice 2 (#1964): load the configured model with no capture, so the first arm after it only listens.
 * Starts a worker when none is resident and re-reads the configured model, as an arm does: a model the vessel
 * names since the last read replaces an idle worker now, not at the next arm. A failed model is not retried
 * here; an explicit arm retries it, as the failure text says. Registered with ./speechModelPreload, which
 * ProfileChatTab calls when a call opens.
 */
function _preloadModel(): void {
  if (getTransformersSttStatus().state === 'error') return; // only an explicit arm retries a failure (BF-1011)
  if (_session === null) _createSession(_knownModel);
  void _resolveConfiguredModel(); // BF-1029 S2: the call open reads the vessel, as an arm does
}

registerSpeechModelPreloader(_preloadModel);

/**
 * Arm the legacy domain, or the supplied optional capture scope.
 * Repeated active calls are idempotent. A scoped return cancels only its
```

Neither block touches BF-1032's lines (`:672-677`), so both match the tree before and after #1979.

### 3.3 `ui/src/components/profile/ProfileChatTab.tsx` (M3)

**P-a** (`:44-46`):

SEARCH:
```tsx
import {
  getTransformersSttStatus, onTransformersSttStatus, type TransformersSttStatus,
} from '../../audio/transformersSttStatus';
```
REPLACE:
```tsx
import {
  getTransformersSttStatus, onTransformersSttStatus, type TransformersSttStatus,
} from '../../audio/transformersSttStatus';
import { requestSpeechModelPreload } from '../../audio/speechModelPreload';
```

**P-b** (`:211-214`):

SEARCH:
```tsx
    default:
      return 'Voice input (transformers · model not loaded yet)';
  }
}
```
REPLACE:
```tsx
    default:
      return 'Voice input (transformers · model not loaded yet)';
  }
}

/** BF-1029 slice 2 (#1964): the vessel's voice health sends a press to the in-browser model (AD-826's local-first
 *  branch). The press's local branch and the call-open preload read this one test, so they cannot disagree. */
function localSttHealthy(health: VoiceHealth | null): boolean {
  const primary = health?.primary_stt ?? 'browser';
  return (primary === 'transformers' || primary === 'whisper') &&
    health?.healthy === true && health?.backend_available === true;
}
```

**P-c** (`:1031-1033`):

SEARCH:
```tsx
  const outputAudioToggleRef = useRef<HTMLButtonElement>(null);
  const callSpeakerRole = useCallSpeaker(activeThreadId ?? null, meetingActive, callTakeOverRef);
  const callPlaysElsewhere = !mayPlayCallAudio(callSpeakerRole);
```
REPLACE:
```tsx
  const outputAudioToggleRef = useRef<HTMLButtonElement>(null);
  const callSpeakerRole = useCallSpeaker(activeThreadId ?? null, meetingActive, callTakeOverRef);
  const callPlaysElsewhere = !mayPlayCallAudio(callSpeakerRole);
  // BF-1029 slice 2 (#1964): a call open in this view loads the speech model, so the first mic press only listens.
  // Only when a press here would use that model, and only once this tab has won the call's election (BF-1027): an
  // election still unanswered ('none') or a takeover in flight ('claiming') asks for nothing, so a tab that then
  // loses the call has started no load. Without Web Locks ('unsupported') every tab showing the call asks, as every
  // tab plays it. A tab that loses the call later keeps its model (BF-320); the loader keeps one session per page.
  const callOwnsPlayback = callSpeakerRole === 'speaker' || callSpeakerRole === 'unsupported';
  useEffect(() => {
    if (!meetingActive || !callOwnsPlayback || !localSttHealthy(voiceHealth)) return;
    requestSpeechModelPreload();
  }, [meetingActive, callOwnsPlayback, voiceHealth]);
```

**P-d** (`:3220-3223`):

SEARCH:
```tsx
                const whisperHealthy =
                  voiceHealth?.healthy === true && voiceHealth?.backend_available === true;

                if (isLocalEngine && whisperHealthy) {
```
REPLACE:
```tsx
                const whisperHealthy =
                  voiceHealth?.healthy === true && voiceHealth?.backend_available === true;

                if (localSttHealthy(voiceHealth)) {
```

`isLocalEngine` and `whisperHealthy` stay in use in the unhealthy branch (`:3240`).

## 4. Tests

**Counts.** Four new files, 22 cases:

| File | Cases | Red-first tree | Red there, and why | Green there (guards) |
|---|---|---|---|---|
| 2 `ui/src/audio/__tests__/speechModelPreload.bf1029s2.test.ts` | L1-L4 | base | all four: the module does not exist (the import fails) | — |
| 1 `ui/src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts` | S1-S6 | after M1 | S1, S2, S3, S4, S6: no loader is registered, so a request starts nothing | S5 |
| 3 `ui/src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx` | P1-P9 | the candidate `8816fdab` (M5) | P3, P8: the candidate's gate (`callPlaysElsewhere`) admits role `'none'`, so the view asks while the election is unanswered | P1, P2, P4, P5, P6, P7, P9 |
| 4 `ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx` | C1-C3 | the candidate `8816fdab` (M5) | C3: the same gate admits `'none'`, so a worker starts while the lock answer is held | C1, C2 |

- M3 ran the first forms of File 3 (P1-P7) and File 4 (C1, C2) red-first on the M2 tree; that record stays in the Build notes.

- vitest does not type-check, so a red run fails at runtime.
- The issue's three requested tests map to C1, P1 and P2 (a call open loads the model); C2 and S2 (the first arm only listens); S3 and S4 (disarm, re-arm and the next call reload nothing).

### File 2 (`speechModelPreload.bf1029s2.test.ts`, full)

```ts
/** BF-1029 slice 2 (#1964): the speech-model preload registry (File 2 of the build prompt, section 4).
 *
 * The real ``../speechModelPreload`` with loaders written here. ``../transformersStt`` is not imported, so no
 * other loader is registered. Each case removes what it registered. The first line of each case's comment names
 * the case; the second, its premise.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { registerSpeechModelPreloader, requestSpeechModelPreload } from '../speechModelPreload';

const removers: Array<() => void> = [];

function register(loader: () => void): () => void {
  const remove = registerSpeechModelPreloader(loader);
  removers.push(remove);
  return remove;
}

afterEach(() => {
  for (const remove of removers.splice(0).reverse()) remove();
  vi.restoreAllMocks();
});

describe('BF-1029 S2 the speech-model preload registry', () => {
  // L1 (§4): a request with no loader registered does nothing and does not throw.
  // Premise: a registered loader runs on a request, so the registry is live before the loader is removed.
  it('a_request_with_no_loader_registered_does_nothing', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const loader = vi.fn();
    const remove = register(loader);
    requestSpeechModelPreload();
    expect(loader, 'the registered loader ran').toHaveBeenCalledTimes(1);

    remove();
    expect(() => requestSpeechModelPreload()).not.toThrow();
    expect(loader).toHaveBeenCalledTimes(1);
    expect(warn).not.toHaveBeenCalled();
  });

  // L2 (§4): a registered loader runs once per request.
  // Premise: the loader has not run before the first request.
  it('a_registered_loader_runs_once_per_request', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const loader = vi.fn();
    register(loader);
    expect(loader).not.toHaveBeenCalled();

    requestSpeechModelPreload();
    requestSpeechModelPreload();
    expect(loader).toHaveBeenCalledTimes(2);
    expect(warn).not.toHaveBeenCalled();
  });

  // L3 (§4): a loader that throws is logged once and the request returns normally.
  // Premise: the loader ran, so the throw happened inside the request.
  it('a_throwing_loader_is_logged_and_the_request_does_not_throw', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const loader = vi.fn(() => { throw new Error('worker factory failed'); });
    register(loader);

    expect(() => requestSpeechModelPreload()).not.toThrow();
    expect(loader, 'the loader ran and threw').toHaveBeenCalledTimes(1);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(warn).toHaveBeenCalledWith('Speech model preload failed; the next mic press tries again.');
  });

  // L4 (§4): removing an earlier registration keeps the later one.
  // Premise: while both are registered, a request runs the later loader only.
  it('removing_an_earlier_registration_keeps_the_later_one', () => {
    const earlier = vi.fn();
    const later = vi.fn();
    const removeEarlier = register(earlier);
    const removeLater = register(later);
    requestSpeechModelPreload();
    expect(later, 'the later loader runs').toHaveBeenCalledTimes(1);
    expect(earlier).not.toHaveBeenCalled();

    removeEarlier();
    requestSpeechModelPreload();
    expect(later).toHaveBeenCalledTimes(2);
    removeLater();
    requestSpeechModelPreload();
    expect(later).toHaveBeenCalledTimes(2);
    expect(earlier).not.toHaveBeenCalled();
  });
});
```

### File 1 (`transformersStt.preload.bf1029s2.test.ts`, full)

```ts
/** BF-1029 slice 2 (#1964): a preload loads the speech model with no capture, and the first arm after it only
 * listens (File 1 of the build prompt, section 4).
 *
 * The real ``../transformersStt``, its status store and ``../speechModelPreload``, with the FakeWorker and the
 * counted health source of ``src/__tests__/transformersStt.bf1029.test.tsx`` (copied below). ``../voiceActivity``
 * is mocked so the PCM taps are counted. The preload is requested the way the view requests it, through
 * ``requestSpeechModelPreload``. Every assertion reads a ``postMessage`` payload, the status store, a counted
 * health read or a counted tap, never the source. The first line of each case's comment names the case; the
 * second, its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const hoisted = vi.hoisted(() => {
  const taps: any[] = [];
  const subscribePcmMock = vi.fn((handler: any) => {
    taps.push(handler);
    return () => {
      const index = taps.indexOf(handler);
      if (index >= 0) taps.splice(index, 1);
    };
  });
  return { taps, subscribePcmMock };
});

vi.mock('../voiceActivity', () => ({
  subscribePcm: hoisted.subscribePcmMock,
}));

import {
  armTransformersStt,
  disarmTransformersStt,
  _isArmed,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
} from '../transformersStt';
import { requestSpeechModelPreload } from '../speechModelPreload';
import { getTransformersSttStatus } from '../transformersSttStatus';

const SMALL = 'Xenova/whisper-small.en';
const MEDIUM = 'Xenova/whisper-medium.en';

/** Request-derived fake worker (copied from transformersStt.bf1029.test.tsx). */
class FakeWorker {
  static instances: FakeWorker[] = [];
  posted: any[] = [];
  terminated = false;
  listeners = new Map<string, Set<(event: MessageEvent) => void>>();

  constructor() {
    FakeWorker.instances.push(this);
  }

  postMessage(message: any, _transfer?: any[]): void {
    this.posted.push(message);
  }

  addEventListener(type: string, listener: (e: MessageEvent) => void): void {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(listener);
  }

  removeEventListener(type: string, listener: (e: MessageEvent) => void): void {
    this.listeners.get(type)?.delete(listener);
  }

  terminate(): void {
    this.terminated = true;
  }

  /** Simulate a worker → main thread message. */
  emit(data: any, type = 'message'): void {
    const event = { data } as MessageEvent;
    for (const listener of [...this.listeners.get(type) ?? []]) listener(event);
  }
}

let reads = 0;
// The model the vessel names; read at each call, so a case can change it.
let configured = SMALL;

function vessel(): Promise<unknown> {
  reads += 1;
  return Promise.resolve({ engine: 'transformers', model: configured });
}

function inits(worker: FakeWorker): unknown[] {
  return worker.posted.filter(message => message.type === 'init');
}

/** Preloads with nothing resident; returns the one worker once its model has reported ready. */
async function preloadReady(): Promise<FakeWorker> {
  requestSpeechModelPreload();
  await _primeTransformersModel();
  expect(FakeWorker.instances).toHaveLength(1);
  const worker = FakeWorker.instances[0];
  expect(worker.posted).toEqual([{ type: 'init', model: configured }]);
  worker.emit({ type: 'progress', event: { status: 'ready', name: configured } });
  expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: configured });
  return worker;
}

beforeEach(() => {
  FakeWorker.instances = [];
  hoisted.taps.length = 0;
  hoisted.subscribePcmMock.mockClear();
  _resetTransformersStt();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
  _setTransformersHealthSource(vessel);
  reads = 0;
  configured = SMALL;
});

afterEach(() => {
  _resetTransformersStt();
  vi.restoreAllMocks();
});

describe('BF-1029 S2 the preload and the arm after it', () => {
  // S1 (§4): a preload with nothing resident starts one worker for the configured model and subscribes no tap.
  // Premise: nothing is resident, the status is idle and the vessel has not been read.
  it('a_preload_with_nothing_resident_loads_the_configured_model_and_listens_to_nothing', async () => {
    expect(FakeWorker.instances).toHaveLength(0);
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
    expect(reads).toBe(0);

    requestSpeechModelPreload();

    expect(FakeWorker.instances).toHaveLength(1);
    expect(reads, 'the preload read the vessel').toBe(1);
    expect(getTransformersSttStatus()).toEqual({ state: 'resolving' });
    await _primeTransformersModel();
    expect(reads, 'priming joined the read in flight').toBe(1);
    expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: SMALL }]);
    expect(getTransformersSttStatus()).toEqual({ state: 'loading', model: SMALL, fraction: null });
    expect(hoisted.subscribePcmMock).not.toHaveBeenCalled();
    expect(_isArmed()).toBe(false);
  });

  // S2 (§4): the first arm after a preloaded model starts no worker and posts no init; it subscribes its tap.
  // Premise: the preloaded model reported ready on the one worker, and no tap is subscribed.
  it('the_first_arm_after_a_preload_only_listens', async () => {
    const worker = await preloadReady();
    expect(hoisted.subscribePcmMock).not.toHaveBeenCalled();

    const disarm = armTransformersStt();
    await _primeTransformersModel();

    expect(FakeWorker.instances).toHaveLength(1);
    expect(inits(worker)).toHaveLength(1);
    expect(hoisted.subscribePcmMock).toHaveBeenCalledTimes(1);
    expect(_isArmed()).toBe(true);
    expect(reads, 'the arm re-read the vessel, which named the resident model').toBe(2);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
    disarm();
  });

  // S3 (§4): disarming and arming again after a preload reloads nothing, and the worker stays resident.
  // Premise: the first arm after the preload subscribed one tap.
  it('disarm_and_rearm_after_a_preload_reload_nothing', async () => {
    const worker = await preloadReady();
    armTransformersStt();
    expect(hoisted.subscribePcmMock).toHaveBeenCalledTimes(1);

    disarmTransformersStt();
    expect(_isArmed()).toBe(false);
    armTransformersStt();
    await _primeTransformersModel();

    expect(hoisted.subscribePcmMock).toHaveBeenCalledTimes(2);
    expect(FakeWorker.instances).toHaveLength(1);
    expect(inits(worker)).toHaveLength(1);
    expect(worker.posted.some(message => message.type === 'shutdown')).toBe(false);
    expect(worker.terminated).toBe(false);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
    disarmTransformersStt();
  });

  // S4 (§4): a second preload with the model resident (the next call) reads the vessel once and loads nothing.
  // Premise: the first preload's model reported ready after one read.
  it('a_second_preload_with_the_model_resident_reads_the_vessel_once_and_loads_nothing', async () => {
    const worker = await preloadReady();
    expect(reads).toBe(1);

    requestSpeechModelPreload();
    expect(reads, 'the second preload read the vessel').toBe(2);
    await _primeTransformersModel();

    expect(reads).toBe(2);
    expect(FakeWorker.instances).toHaveLength(1);
    expect(inits(worker)).toHaveLength(1);
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
  });

  // S5 (§4): a preload after a failed load starts nothing and reads nothing: an explicit arm retries.
  // Premise: the arm's load failed, so the status is the error and its worker was terminated.
  it('a_preload_after_a_failed_load_does_nothing', async () => {
    armTransformersStt();
    await _primeTransformersModel();
    const worker = FakeWorker.instances[0];
    worker.emit({ type: 'progress', event: { status: 'error', name: SMALL } });
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: SMALL, failure: 'load-failed' });
    expect(worker.terminated).toBe(true);
    const readsBefore = reads;

    requestSpeechModelPreload();

    expect(FakeWorker.instances).toHaveLength(1);
    expect(reads).toBe(readsBefore);
    expect(getTransformersSttStatus()).toEqual({ state: 'error', model: SMALL, failure: 'load-failed' });
  });

  // S6 (§4): a preload after the vessel names another model replaces the idle worker then, not at the next arm.
  // Premise: the first model reported ready and nothing is armed.
  it('a_preload_after_the_configured_model_changed_loads_the_new_model', async () => {
    const first = await preloadReady();
    expect(_isArmed()).toBe(false);
    configured = MEDIUM;

    requestSpeechModelPreload();
    await _primeTransformersModel();

    expect(FakeWorker.instances).toHaveLength(2);
    expect(first.posted).toContainEqual({ type: 'shutdown' });
    expect(FakeWorker.instances[1].posted).toEqual([{ type: 'init', model: MEDIUM }]);
    expect(getTransformersSttStatus()).toEqual({ state: 'loading', model: MEDIUM, fraction: null });
    expect(hoisted.subscribePcmMock).not.toHaveBeenCalled();
  });
});
```

### File 3 (`ProfileChatTab.preload.bf1029s2.test.tsx`, full)

```tsx
/** BF-1029 slice 2 (#1964): a call open in the profile chat asks for the speech model, with no mic press
 * (File 3 of the build prompt, section 4).
 *
 * The real ProfileChatTab and the real ``speechModelPreload`` registry, with a loader written here. The audio
 * modules are mocked as in ProfileChatTab.bf1027.test.tsx; ``transformersStt`` is mocked, so no other loader is
 * registered. ``useCallSpeaker`` is replaced by a small store holding this tab's role in the call's player election
 * (BF-1027), so a case can set any role and move between roles. Each case first proves that the view applied the
 * vessel's voice health (the mic's title leaves "Voice input" only then), whether it shows a live call, and, where
 * the role changes, that the view shows the change. The first line of each case's comment names the case (§4); the
 * second, its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import type { CallSpeakerRole } from '../../../audio/callSpeaker';

const mocks = vi.hoisted(() => ({
  startListening: vi.fn(),
  stopListening: vi.fn(),
  armConversationMode: vi.fn(() => () => {}),
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  armTransformersStt: vi.fn(() => () => {}),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  stopSpeakingFor: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(),
  stopCameraStream: vi.fn(),
}));

// This tab's role in the call's player election (callSpeaker.ts): 'speaker' plays the call here; 'unsupported' has
// no Web Locks, so every tab plays it; 'none' is an election not yet answered; 'elsewhere' is another tab;
// 'claiming' is a takeover in flight.
const call = vi.hoisted(() => {
  let role: CallSpeakerRole = 'none';
  const listeners = new Set<() => void>();
  return {
    role: (): CallSpeakerRole => role,
    set(next: CallSpeakerRole): void {
      role = next;
      for (const listener of [...listeners]) listener();
    },
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
  };
});

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  stopSpeakingFor: mocks.stopSpeakingFor,
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));
vi.mock('../../../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationMode,
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: mocks.armTransformersStt,
  disarmTransformersStt: vi.fn(),
  onTransformersTranscript: vi.fn(() => () => {}),
  onTransformersTranscribing: vi.fn(() => () => {}),
  onTransformersProgress: vi.fn(() => () => {}),
}));
vi.mock('../../../audio/useCallSpeaker', async () => {
  const { useSyncExternalStore } = await import('react');
  return { useCallSpeaker: () => useSyncExternalStore(call.subscribe, call.role) };
});
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: mocks.speakMeetingReplies, speakingAgentId: null }),
}));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: mocks.startCameraStream,
  stopCameraStream: mocks.stopCameraStream,
}));
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { registerSpeechModelPreloader } from '../../../audio/speechModelPreload';
import { _resetTransformersSttStatus } from '../../../audio/transformersSttStatus';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const AGENT_ID = 'bf1029s2-ezri';
const THREAD_ID = 'bf1029s2-thread';
const SMALL = 'Xenova/whisper-small.en';
// The mic's title once the view has the vessel's health and the in-browser model is its engine (nothing loaded).
const LOCAL_TITLE = 'Voice input (transformers · model not loaded yet)';

interface Health { primary_stt: string; engine: string; backend_available: boolean; healthy: boolean; model?: string }
const LOCAL: Health = { primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: SMALL };
let health: Health = LOCAL;

const preload = vi.fn();
let removePreload: () => void = () => {};

/** ``repairThreadMessages`` reads ``text()``, not ``json()`` (as ProfileChatTab.bf1027.test.tsx). */
function response(body: unknown): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: true,
    status: 200,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as Response;
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url === '/api/voice/health') return Promise.resolve(response(health));
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (url.endsWith('/profile')) return Promise.resolve(response({ voiceProfile: null }));
    const transcriptOf = /\/api\/threads\/([^/?]+)\/messages\?limit=200$/.exec(url);
    if (transcriptOf !== null) {
      return Promise.resolve(response({ thread_id: decodeURIComponent(transcriptOf[1]), messages: [] }));
    }
    return Promise.resolve(response({}));
  }));
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function mkThread(meetingActive: boolean): AD791aChatThreadView {
  return {
    id: THREAD_ID, title: THREAD_ID, participants: ['captain', AGENT_ID], created_at: 1, last_active_at: 1,
    metadata: { is_default: true, ...(meetingActive ? { meeting_active: true } : {}) },
  };
}

function seed(meetingActive: boolean): void {
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Ezri')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, THREAD_ID]]),
    chatThreads: new Map([[THREAD_ID, mkThread(meetingActive)]]),
    threadMessages: new Map(),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: true,
  });
}

async function mount(): Promise<HTMLElement> {
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  await waitFor(() => { expect(useStore.getState().threadMessages.has(THREAD_ID)).toBe(true); });
  return screen.getByLabelText('Voice input');
}

async function settle(): Promise<void> {
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
}

// The view has applied the vessel's health: the mic's title leaves "Voice input" only once it has.
async function healthApplied(mic: HTMLElement, title: string): Promise<void> {
  await waitFor(() => { expect(mic.getAttribute('title')).toBe(title); });
  await settle();
}

// The control a tab shows while another tab plays the call (BF-1027).
function playHere(): HTMLElement | null {
  return screen.queryByRole('button', { name: 'Play here instead' });
}

beforeEach(() => {
  vi.clearAllMocks();
  preload.mockClear();
  call.set('none');
  health = LOCAL;
  installNetwork();
  removePreload = registerSpeechModelPreloader(preload);
  _resetTransformersSttStatus();
  localStorage.clear();
  if (!(Element.prototype as any).scrollIntoView) (Element.prototype as any).scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  removePreload();
  vi.unstubAllGlobals();
  _resetTransformersSttStatus();
  localStorage.clear();
});

describe('BF-1029 S2 a call open asks for the speech model', () => {
  // P1 (§4): a call open in this view with the in-browser engine asks for the speech model, with no mic press.
  // Premise: this tab plays the call ('speaker'), and the view shows the live call and has local, healthy voice health.
  it('a_call_open_requests_the_speech_model_with_no_mic_press', async () => {
    call.set('speaker');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);

    expect(preload).toHaveBeenCalledTimes(1);
    expect(mocks.armTransformersStt).not.toHaveBeenCalled();
    expect(mocks.startListening).not.toHaveBeenCalled();
  });

  // P2 (§4): a call that opens while the view is open asks for the speech model then, where Web Locks are absent.
  // Premise: the role is 'unsupported' before and after the call goes live (the real hook's value without
  // navigator.locks); with no call the view has the local health and has asked for nothing.
  it('a_call_that_opens_after_the_view_requests_the_model_then', async () => {
    call.set('unsupported');
    seed(false);
    const mic = await mount();
    await healthApplied(mic, LOCAL_TITLE);
    expect(screen.queryByTestId('meeting-view-stub')).toBeNull();
    expect(preload).not.toHaveBeenCalled();

    act(() => { useStore.getState().setChatThread(mkThread(true)); });
    await screen.findByTestId('meeting-view-stub');
    await settle();
    expect(call.role()).toBe('unsupported');

    expect(preload).toHaveBeenCalledTimes(1);
    expect(mocks.armTransformersStt).not.toHaveBeenCalled();
  });

  // P3 (§4): a call whose election is unanswered and then lost asks for nothing until this tab takes the call.
  // Premise: the view shows the live call and has the local health while the role is 'none', then 'elsewhere'.
  it('a_call_another_tab_wins_requests_nothing_until_this_tab_takes_it', async () => {
    call.set('none');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);
    expect(call.role()).toBe('none');
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('elsewhere'); });
    await settle();
    expect(playHere()).toBeTruthy();
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('speaker'); });
    await settle();
    expect(playHere()).toBeNull();

    expect(preload).toHaveBeenCalledTimes(1);
  });

  // P4 (§4): a chat with no call asks for nothing before a mic press.
  // Premise: the view has the local health and shows no call, with role 'unsupported' (a role that lets a live call ask).
  it('a_chat_with_no_call_requests_nothing', async () => {
    call.set('unsupported');
    seed(false);
    const mic = await mount();
    await healthApplied(mic, LOCAL_TITLE);
    expect(screen.queryByTestId('meeting-view-stub')).toBeNull();

    expect(preload).not.toHaveBeenCalled();
  });

  // P5 (§4): a browser speech engine asks for nothing in a call.
  // Premise: this tab plays the call ('speaker'); the view shows it and has browser-engine health, healthy and available.
  it('a_browser_speech_engine_requests_nothing', async () => {
    call.set('speaker');
    health = { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true };
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, 'Voice input (browser)');

    expect(preload).not.toHaveBeenCalled();
  });

  // P6 (§4): an unhealthy in-browser engine asks for nothing in a call.
  // Premise: this tab plays the call ('speaker'); the view shows it and has in-browser-engine health with healthy false.
  it('an_unhealthy_local_engine_requests_nothing', async () => {
    call.set('speaker');
    health = { ...LOCAL, healthy: false };
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);

    expect(preload).not.toHaveBeenCalled();
  });

  // P7 (§4): an in-browser engine without its backend asks for nothing in a call.
  // Premise: this tab plays the call ('speaker'); the view shows it and has in-browser-engine health with backend_available false.
  it('a_local_engine_without_its_backend_requests_nothing', async () => {
    call.set('speaker');
    health = { ...LOCAL, backend_available: false };
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);

    expect(preload).not.toHaveBeenCalled();
  });

  // P8 (§4): a call whose election is unanswered asks for nothing, then asks once when this tab wins it.
  // Premise: the view shows the live call and has the local health while the role is 'none'.
  it('an_unanswered_election_requests_nothing_until_this_tab_wins_it', async () => {
    call.set('none');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);
    expect(call.role()).toBe('none');
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('speaker'); });
    await settle();

    expect(preload).toHaveBeenCalledTimes(1);
  });

  // P9 (§4): a takeover in flight asks for nothing; the call asks once when the takeover lands.
  // Premise: the view shows the live call and has the local health while another tab plays it ('elsewhere').
  it('a_takeover_in_flight_requests_nothing_until_it_lands', async () => {
    call.set('elsewhere');
    seed(true);
    const mic = await mount();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
    await healthApplied(mic, LOCAL_TITLE);
    expect(playHere()).toBeTruthy();
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('claiming'); });
    await settle();
    expect(playHere()?.getAttribute('aria-busy')).toBe('true');
    expect(preload).not.toHaveBeenCalled();

    act(() => { call.set('speaker'); });
    await settle();
    expect(playHere()).toBeNull();

    expect(preload).toHaveBeenCalledTimes(1);
  });
});
```

### File 4 (`voiceE2E.preload.bf1029s2.test.tsx`, full)

```tsx
/** BF-1029 slice 2 (#1964): opening a call loads the speech model, and the first mic press only listens
 * (File 4 of the build prompt, section 4).
 *
 * The chain from the view to the worker: the real ProfileChatTab, the real ``speechModelPreload`` registry and the
 * real ``transformersStt`` with the FakeWorker of voiceE2E.smoke.test.tsx (copied below). The vessel's voice
 * health is the fetch stub, read by both the view and the speech module. ``voiceActivity`` is mocked so the taps
 * are counted; the other audio modules are mocked as in ProfileChatTab.bf1027.test.tsx. The call-speaker election
 * is the real one: without Web Locks (jsdom) in C1 and C2, and in C3 with BF-1027's Web Locks fake and a second
 * coordinator standing for another tab. The first line of each case's comment names the case (§4); the second,
 * its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

const pcm = vi.hoisted(() => {
  const handlers: any[] = [];
  const subscribePcmMock = vi.fn((handler: any) => {
    handlers.push(handler);
    return () => {
      const i = handlers.indexOf(handler);
      if (i >= 0) handlers.splice(i, 1);
    };
  });
  return { handlers, subscribePcmMock };
});

vi.mock('../audio/voiceActivity', () => ({
  subscribePcm: pcm.subscribePcmMock,
}));

const mocks = vi.hoisted(() => ({
  startListening: vi.fn(() => ({ cancel: () => {} })),
  stopListening: vi.fn(),
  armConversationMode: vi.fn(() => () => {}),
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  stopSpeakingFor: vi.fn(),
  speakMeetingReplies: vi.fn(),
}));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  stopSpeakingFor: mocks.stopSpeakingFor,
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));
vi.mock('../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));
vi.mock('../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationMode,
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
vi.mock('../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: mocks.speakMeetingReplies, speakingAgentId: null }),
}));
vi.mock('../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(),
  stopCameraStream: vi.fn(),
}));
vi.mock('../components/profile/MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../components/workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import {
  _isArmed,
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersWorkerOverride,
} from '../audio/transformersStt';
import { getTransformersSttStatus } from '../audio/transformersSttStatus';
import { callSpeaker, callSpeakerLockName, createCallSpeaker, type CallSpeaker } from '../audio/callSpeaker';
import { fakeLockManager } from '../audio/__tests__/fakeLockManager';
import { ProfileChatTab } from '../components/profile/ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../store/useStore';
import type { Agent } from '../store/types';

const AGENT_ID = 'bf1029s2-ezri';
const THREAD_ID = 'bf1029s2-call';
const SMALL = 'Xenova/whisper-small.en';

/** Minimal MessageChannel-free fake Worker (copied from voiceE2E.smoke.test.tsx). */
class FakeWorker {
  static instances: FakeWorker[] = [];
  posted: any[] = [];
  terminated = false;
  listeners = new Map<string, Set<(event: MessageEvent) => void>>();

  constructor() {
    FakeWorker.instances.push(this);
  }

  postMessage(message: any, _transfer?: any[]): void {
    this.posted.push(message);
  }

  addEventListener(type: string, listener: (event: MessageEvent) => void): void {
    const listeners = this.listeners.get(type) ?? new Set();
    listeners.add(listener);
    this.listeners.set(type, listeners);
  }

  removeEventListener(type: string, listener: (event: MessageEvent) => void): void {
    this.listeners.get(type)?.delete(listener);
  }

  terminate(): void {
    this.terminated = true;
  }

  /** Simulate a worker → main thread message. */
  emit(data: any, type: string = 'message'): void {
    const event = { data } as MessageEvent;
    for (const listener of [...this.listeners.get(type) ?? []]) listener(event);
  }
}

function response(body: unknown): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: true,
    status: 200,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as Response;
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: SMALL,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (url.endsWith('/profile')) return Promise.resolve(response({ voiceProfile: null }));
    const transcriptOf = /\/api\/threads\/([^/?]+)\/messages\?limit=200$/.exec(url);
    if (transcriptOf !== null) {
      return Promise.resolve(response({ thread_id: decodeURIComponent(transcriptOf[1]), messages: [] }));
    }
    return Promise.resolve(response({}));
  }));
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function liveCall(): AD791aChatThreadView {
  return {
    id: THREAD_ID, title: THREAD_ID, participants: ['captain', AGENT_ID], created_at: 1, last_active_at: 1,
    metadata: { is_default: true, meeting_active: true },
  };
}

/** Opens the view on a live 1:1 call; returns once the view has the vessel's health and its effects ran. */
async function mountCall(): Promise<void> {
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Ezri')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, THREAD_ID]]),
    chatThreads: new Map([[THREAD_ID, liveCall()]]),
    threadMessages: new Map(),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: true,
  });
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  const mic = screen.getByLabelText('Voice input');
  await waitFor(() => { expect(mic.getAttribute('title')).toMatch(/^Voice input \(transformers · /); });
  await act(async () => { await Promise.resolve(); });
}

function sttTapSubscribed(): boolean {
  return pcm.handlers.some(handler => typeof handler.onSpeechStart === 'function');
}

beforeEach(() => {
  FakeWorker.instances = [];
  pcm.handlers.length = 0;
  pcm.subscribePcmMock.mockClear();
  vi.clearAllMocks();
  localStorage.clear();
  _resetTransformersStt();
  _setTransformersWorkerOverride(() => new FakeWorker() as unknown as Worker);
  installNetwork();
  if (!(Element.prototype as any).scrollIntoView) (Element.prototype as any).scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  _resetTransformersStt();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('BF-1029 S2 a call open loads the speech model (view to worker)', () => {
  // C1 (§4): opening a call loads the configured speech model with no mic press, and the view says so.
  // Premise: nothing is loaded before the view mounts, and the view shows the live call.
  it('a_call_open_loads_the_speech_model_and_says_so_with_no_mic_press', async () => {
    expect(FakeWorker.instances).toHaveLength(0);
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
    await mountCall();
    expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();

    await act(async () => { await _primeTransformersModel(); });

    expect(FakeWorker.instances).toHaveLength(1);
    expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: SMALL }]);
    expect(_isArmed()).toBe(false);
    expect(sttTapSubscribed()).toBe(false);
    expect(screen.getByRole('status', { name: 'Speech model status' }).textContent)
      .toBe(`Loading speech model ${SMALL}…`);
  });

  // C2 (§4): the first mic press in a call whose model is ready starts listening and loads nothing.
  // Premise: the call open loaded the model on one worker, and it reported ready.
  it('the_first_press_after_a_call_open_only_listens', async () => {
    await mountCall();
    await act(async () => { await _primeTransformersModel(); });
    expect(FakeWorker.instances).toHaveLength(1);
    const worker = FakeWorker.instances[0];
    act(() => { worker.emit({ type: 'progress', event: { status: 'ready', name: SMALL } }); });
    expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: SMALL });
    expect(sttTapSubscribed()).toBe(false);

    fireEvent.click(screen.getByLabelText('Voice input'));
    await act(async () => { await _primeTransformersModel(); });

    expect(FakeWorker.instances).toHaveLength(1);
    expect(worker.posted.filter(message => message.type === 'init')).toHaveLength(1);
    expect(_isArmed()).toBe(true);
    expect(sttTapSubscribed()).toBe(true);
    expect(screen.getByRole('button', { name: 'Stop listening' })).toBeTruthy();
  });

  // C3 (§4): with Web Locks, a call whose election is unanswered and then lost loads nothing until this tab takes it.
  // Premise: another tab holds the call's lock; this tab's lock answers are held while the view gets the vessel's
  // health (role 'none'); once released, the role is 'elsewhere'.
  it('a_call_another_tab_wins_loads_nothing_until_this_tab_takes_it', async () => {
    const fake = fakeLockManager();
    Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fake.manager });
    const otherTab: CallSpeaker = createCallSpeaker(fake.manager);
    try {
      otherTab.join(THREAD_ID);
      await waitFor(() => { expect(otherTab.role(THREAD_ID)).toBe('speaker'); });
      expect(fake.held(callSpeakerLockName(THREAD_ID))).toBe(1);
      fake.pauseGrants();

      await mountCall();
      expect(screen.getByTestId('meeting-view-stub')).toBeTruthy();
      expect(callSpeaker().role(THREAD_ID)).toBe('none');
      expect(FakeWorker.instances).toHaveLength(0);

      await act(async () => { fake.resumeGrants(); });
      await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere'); });
      const playHere = await screen.findByRole('button', { name: 'Play here instead' });
      expect(FakeWorker.instances).toHaveLength(0);

      await act(async () => { fireEvent.click(playHere); });
      await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });
      await act(async () => { await _primeTransformersModel(); });

      expect(FakeWorker.instances).toHaveLength(1);
      expect(FakeWorker.instances[0].posted).toEqual([{ type: 'init', model: SMALL }]);
      expect(_isArmed()).toBe(false);
    } finally {
      cleanup();
      otherTab.releaseAll();
      delete (window.navigator as { locks?: unknown }).locks;
    }
  });
});
```

## 5. Enumeration (for the reviewer)

**The new contract (`speechModelPreload`).**
- Command: Grep `speechModelPreload|registerSpeechModelPreloader|requestSpeechModelPreload` over `ui` (0 hits on the base).
- After the change there is one producer (`transformersStt.ts`, registering at import) and one requester (`ProfileChatTab.tsx`, the P-c effect), plus Files 1 to 4.

**The real `transformersStt` (it now registers at import).**
- Command: Grep `from '...transformersStt'` over `ui`.
- Production importers: `conversationController.ts:51-55`, `ProfileChatTab.tsx:38-43`, `IntentSurface.tsx:12` and `useMeetingMic.ts:21-22`.
- `transformersWorker.ts:30` uses `import type` only, so nothing of `transformersStt` is evaluated in the worker.
- Test files that run the real module: `transformersStt.test.ts`, `transformersStt.bf1011`, `transformersStt.bf1029`, `transformersStt.bf301`, `voiceActivity.inflight`, `voiceActivity.loopStop.bf1032` and `voiceE2E.smoke`. All are in M2's command. Registering touches no timer, fetch or status.

**Factory mocks.**
- `vi.mock(...transformersStt)` appears in 27 files at `52c848b4c` (Grep `vi\.mock\(['"][./]*(audio/)?transformersStt['"]`).
- In those files no loader is registered, so the view's request does nothing, which is their behaviour today. No mock changes.
- `vi.mock(...voiceActivity)`: 20 files; `useCallSpeaker`, `transformersSttStatus` and `speechModelPreload`: 0 each.

**Tests that render the real `ProfileChatTab` with the real `transformersStt`** (the only ones where a preload could run for real).
- Command: test files that import `ProfileChatTab` and are not in the mock list, cross-checked with Grep `primary_stt` and `meeting_active: true` in tests.
- `voiceE2E.smoke` has local health but no call, so no preload.
- `bf664`, `ad984b`, `crewSession`, `bf720`, `ProfileChatTab.test`, `ProfileChatTabVoice`, `screenShare`, `liveToolProgress.shells`, `innerLayers.focusReturn` and the `CompactApp`/shell tests have browser health or no `primary_stt`, so `localSttHealthy` is false.
- No existing case can trigger a real preload.

**`?raw` scanners of `ProfileChatTab.tsx`.**
- Seven files: `voice.balancedEnd`, `audioControl`, `ad1075`, `a2ui`, `ad1062`, `voicewave` and `threadTranscript`.
- `voicewave.test.tsx:40/45/72-74` match `if (meetingActive)` and the arm effect's dependency array. The new effect writes `if (!meetingActive ||`, which neither pattern matches.
- `threadTranscript:542`'s emoji scan: the additions are ASCII apart from the `·` already present in P-b's SEARCH context.
- `audioControl:1067-1068` and `a2ui:104`: no match with the additions.

**Browser specs.**
- Grep `primary_stt|voice/health` in `ui/e2e`: only `meeting-avatars.spec.ts:244-246` (issue1367) answers with local health, and it is a 1:1 with no call (`activeProfileThreadId: null`, `:294`).
- `bf1029-speech-model-status.spec.ts` opens no call. No spec changes behaviour.

## 6. Mutation table (M4)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; it must print 1 in its file. Rows may share an `old`.
- The baseline passes first. Restore the file after every row.
- A kill counts only when a failing test is the row's named case.
- Record the base tree and each file's sha256: this is the campaign of record.

**Commands** (from `ui/`):
- Part L = `npx vitest run src/audio/__tests__/speechModelPreload.bf1029s2.test.ts`
- Part S = `npx vitest run src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts`
- Part P = `npx vitest run src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx`

**21 rows:**

| Row | File | `old` | `new` | Part | Killed by |
|---|---|---|---|---|---|
| SP1 | sp | `  if (preloader === null) return;` | `  if (preloader === null) throw new Error('no preloader');` | L | L1 |
| SP2 | sp | `    preloader();` | `    void preloader;` | L | L2 |
| SP3 | sp | `    console.warn('Speech model preload failed; the next mic press tries again.');` | `    throw new Error('preload failed');` | L | L3 |
| SP4 | sp | `    if (_preloader === preloader) _preloader = null;` | `    _preloader = null;` | L | L4 |
| TS1 | ts | `registerSpeechModelPreloader(_preloadModel);` | (empty) | S | S1 |
| TS2 | ts | `  if (getTransformersSttStatus().state === 'error') return; // only an explicit arm retries a failure (BF-1011)` | (empty) | S | S5 |
| TS3 | ts | `  if (_session === null) _createSession(_knownModel);` | `  _createSession(_knownModel);` | S | S4 |
| TS4 | ts | `  void _resolveConfiguredModel(); // BF-1029 S2: the call open reads the vessel, as an arm does` | (empty) | S | S1 |
| TAB1 | pct | `    requestSpeechModelPreload();` | (empty) | P | P1 |
| TAB2 | pct | `    if (!meetingActive \|\| !callOwnsPlayback \|\| !localSttHealthy(voiceHealth)) return;` | `    if (!callOwnsPlayback \|\| !localSttHealthy(voiceHealth)) return;` | P | P4 |
| TAB3 | pct | TAB2's `old` | `    if (!meetingActive \|\| !localSttHealthy(voiceHealth)) return;` | P | P3 |
| TAB4 | pct | TAB2's `old` | `    if (!meetingActive \|\| !callOwnsPlayback) return;` | P | P5 |
| TAB5 | pct | `  }, [meetingActive, callOwnsPlayback, voiceHealth]);` | `  }, [meetingActive, callOwnsPlayback]);` | P | P1 |
| TAB6 | pct | `    health?.healthy === true && health?.backend_available === true;` | `    health?.backend_available === true;` | P | P6 |
| TAB7 | pct | TAB6's `old` | `    health?.healthy === true;` | P | P7 |
| TAB8 | pct | `  return (primary === 'transformers' \|\| primary === 'whisper') &&` | `  return true &&` | P | P5 |
| TAB9 | pct | TAB5's `old` | `  }, [callOwnsPlayback, voiceHealth]);` | P | P2 |
| TAB10 | pct | TAB5's `old` | `  }, [meetingActive, voiceHealth]);` | P | P8 |
| TAB11 | pct | `  const callOwnsPlayback = callSpeakerRole === 'speaker' \|\| callSpeakerRole === 'unsupported';` | `  const callOwnsPlayback = callSpeakerRole !== 'elsewhere' && callSpeakerRole !== 'claiming';` | P | P8 |
| TAB12 | pct | TAB11's `old` | `  const callOwnsPlayback = callSpeakerRole === 'speaker';` | P | P2 |
| TAB13 | pct | TAB11's `old` | `  const callOwnsPlayback = callSpeakerRole !== 'none' && callSpeakerRole !== 'elsewhere';` | P | P9 |

- `sp` = `ui/src/audio/speechModelPreload.ts`; `ts` = `ui/src/audio/transformersStt.ts`; `pct` = `ui/src/components/profile/ProfileChatTab.tsx`.
- `\|` is a table escape: the files hold a plain `|`.
- A mutant may fail more cases than its named one; record the named one. SP2 also fails L1's premise, TS4 also fails S4, TAB2 also fails P2's premise, and TAB3, TAB10 and TAB11 also fail P3.
- After A1, Parts L and S keep their campaign of record (their files and tests are unchanged). Part P is run again on the repaired tree (M6), with the base tree and each file's sha256, and its record replaces the first.
- No row covers `|| primary === 'whisper'` (the deprecated alias). No case uses it; the press's existing AD-826 tests own it.

## 7. No browser spec

- File 4 runs the real view, registry and speech module, with doubles only at the worker, the tap, the network and the other audio modules; File 3 runs the real view and registry with a loader written in the test (it mocks the speech module and the call-speaker hook).
- A browser spec would need a real model download, or the same fake worker the jsdom cases already use.
- The Captain's live check (§13) is the real-model proof.

## 8. Milestones (each Builder delegation at about 150 tool calls or fewer; tests first)

Run from `ui/`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | File 2, then `speechModelPreload.ts` (§3.1) | On the base, Part L: L1 to L4 red for §4's reason. Then add the module; Part L green; `npx tsc -b` | each case's red or green and its reason |
| M2 | File 1, then T-a and T-b | On the M1 tree, Part S: S1, S2, S3, S4 and S6 red, S5 green. Then the blocks; Part S green; `npx tsc -b`; `npx vitest run src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts src/audio/__tests__/speechModelPreload.bf1029s2.test.ts src/audio/__tests__/transformersStt.test.ts src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf1029.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/__tests__/voiceE2E.smoke.test.tsx src/audio/__tests__/voiceActivity.inflight.test.tsx src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx` | the same, plus the count |
| M3 | Files 3 and 4, then P-a to P-d | On the M2 tree, Part P and File 4: P1, P2, P3, C1 and C2 red, P4 to P7 green. Then the blocks; both green; `npx tsc -b`; `npx vitest run src/components/profile/__tests__ src/__tests__ src/audio/__tests__`; then the whole UI suite, `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M4 | Build notes, `PROGRESS.md`, `DECISIONS.md`, the ledger pair | the §6 campaign; §12; `gen_ad_ledger.py --check` | the campaign of record and the tracking |
| M5 (A1) | Files 3 and 4 as amended (§4), then P-c as amended (§3.3) | On a scratch export of the candidate `8816fdab` with the amended Files 3 and 4 copied in: `npx vitest run src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx src/__tests__/voiceE2E.preload.bf1029s2.test.tsx`: P3, P8 and C3 red, every other case green. Then, on the work tree, the same files and P-c; both green; `npx tsc -b`; `npx vitest run src/components/profile/__tests__ src/__tests__ src/audio/__tests__` | each case's red or green and its reason, and the focused count |
| M6 | Build notes, `DECISIONS.md` (§12 item 3's amended block, in place), `PROGRESS.md` only where its text restates §2 item 3 | Part P of §6 on the repaired tree (the orchestrator); `gen_ad_ledger.py --check`; the DECISIONS equality check | the Part P record with the base tree and each file's sha256 |

- **Leftovers (AD-1359).** Nothing becomes unused. `grep -c "whisperHealthy" ui/src/components/profile/ProfileChatTab.tsx` prints 2.
- **Silence in this prompt.** List every judgement you made where this prompt is silent.
- **Readings already fixed for you:**
  - If a P-case's `healthApplied` times out because the title never leaves "Voice input", check the voice-health fetch stub's URL against `ProfileChatTab.tsx:546` before changing the case.
  - If `threadMessages.has(THREAD_ID)` never becomes true, copy `mount()`'s hydration wait from `ProfileChatTab.bf1027.test.tsx:222-235` exactly.
  - A departure that changes a §4 case or a §6 row amends it in the same edit, and the Build notes record it.

## 9. What does not change

- **The arm.** `armTransformersStt` still starts a worker when none is resident and still reads the configured model on every arm (BF-1011). After a preload, an arm loads only in the two cases of §2.5.
- **The worker's lifetime.** A worker is retired only by terminate or unload, a failure, or a model change (BF-320).
- **Conversation mode.** It arms as before. In a call it arms only with call audio on and in the tab that plays the call; the preload now covers the other cases.
- **The wake-word main chat** (`IntentSurface.tsx:303`), the fallback retry schedule, and S1's status texts and notice region.
- **No server change.** `/api/voice/health` already answers before a call; the preload uses the existing read.

## 10. Follow-ups and inheritance

**Considered and left:**
- **Preload at HXI start when the model is cached.** It costs memory on every HXI open with no call, and checking the cache couples us to the library's cache name. Revisit after the Captain's live check; it would be a second caller of `requestSpeechModelPreload`.
- **Conversation mode arms the in-browser model whatever `primary_stt` says** (`conversationController.ts:365`). That is AD-747's design and not this slice.
- **The view's voice-health fetch runs once per `agentId`** (`:542-556`). A vessel that was down when the view opened is not re-read, so neither the press nor the preload uses the local model until the agent changes. This is existing behaviour and the same for both.

**Inherited by:** #1964 S3 (the inference error class and the stuck conversation mic) and S4 (device and dtype per model). A preload never retries a failed model, so S3's error class is shown until a press.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1029 slice 2 (#1964), UI only. When a call is open in the profile chat, and this tab plays it, and the vessel's voice health sends a press to the in-browser model, the view asks for the speech model to load, with no mic press. It asks through a new leaf registry, `ui/src/audio/speechModelPreload.ts`. `transformersStt.ts` registers `_preloadModel` at import. That function starts a worker when none is resident and the status is not `error`, and reads the configured model as an arm does. It subscribes no tap. The press's local branch and the preload share `localSttHealthy`. Contract: `prompts/bf-1029-s2-speech-model-preload.md`.
>
> **Properties.**
> 1. Production lines change only in §3: the new file, T-a and T-b, and P-a to P-d.
> 2. `_preloadModel` never registers a capture or subscribes a PCM tap. A failure status makes it do nothing. With a worker resident it starts none. Each call starts at most one health read or joins the one in flight.
> 3. `requestSpeechModelPreload` never throws, and it does nothing with no loader registered.
> 4. The P-c effect requests only when `meetingActive`, `!callPlaysElsewhere` and `localSttHealthy(voiceHealth)` all hold. Its dependencies are exactly those three values.
> 5. The press's local branch behaves exactly as before (`localSttHealthy` equals `isLocalEngine && whisperHealthy`).
> 6. No production module imports a new name from `transformersStt`, so the 27 factory mocks are untouched.
> 7. Each §6 `old` occurs exactly once.
>
> **Ask the reviewer to:**
> - check that the worker bundle never evaluates the registration (`transformersWorker.ts:30` is a type import);
> - check every state `_preloadModel` can meet (no worker; worker resolving; loading; ready; fallback with a retry pending; error after `_failWorker`; a retiring worker) against `_createSession`, `_applyModelOutcome` and `_failWorker`;
> - check two views in one document showing the same call (the `CompactApp` and `MobileShell` mounts) against the one-session invariant;
> - check §2.4's statement of what a request costs against the code, for every value of the three dependencies;
> - check that a preload during an armed capture changes nothing for that capture.
>
> **Tags.** Severity, reach, regression and size, as before.
>
> **Consumers.** Those named in §5: the registry's producer and requester, the four production importers of `transformersStt` and the worker's type import, the seven real-module test files, the 27 factory-mock files, the seven `?raw` scanners and the e2e specs checked.
>
> **Live probes.** None.

## 12. Tracking (M4, in this order)

**Verify-first on the base of the day.**
- `PROGRESS.md:3` starts with `**BF-1032 (` once #1979 has merged.
- `DECISIONS.md` has `## Era V — Civilization (Phases 31-36)` (`:11` on the work tree of 2026-12-17).
- If either check fails, put the entries at the top and report it.

1. **This prompt:** append `## Build notes` with the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry, using the host's local date: `**BF-1029 slice 2 (<date>), #1964 -- the speech model loads when a call opens; the first mic press only listens.**` Bullets:
   - Cause: §1 items 1 and 2.
   - Change: §2. Rebuild `ui/dist`; no restart.
   - Tests: "§4's counts; the mutation campaign of record".
   - The Captain sees: opening a call shows the S1 loading line with no press, and the first press listens at once.
   - #1964 stays open for S3 and S4.
   - The contract path.
3. **`DECISIONS.md`:** directly under the Era V heading, above the current top entry. ASCII:

   ### BF-1029 slice 2 -- a call open loads the speech model through a preload registry; arming only listens once the model is resident (<date>, #1964)
   - **The rule.** When a call is open in the profile chat, this tab plays it (BF-1027), and the vessel's voice health sends a press to the in-browser model, the view asks for the speech model through `speechModelPreload`, a leaf registry. The speech module registers its loader there at import. The loader starts a worker when none is resident and reads the configured model, as an arm does, with no capture. It does nothing after a failed load: only an explicit arm retries. The press and the preload share one local-engine test.
   - **Why.** The Captain: "If I'm doing a call with Ezri it should just load, I shouldn't have to load the model every time by clicking the mic icon." A press-to-talk call loaded the model at the first press, and his first words waited on it. Conversation mode loaded it at call open only with call audio on, in the tab playing the call. A leaf registry keeps the 27 test files that mock the speech module unchanged.
   - **Not covered.** Preloading at HXI start (deferred). An arm still loads when nothing is resident, or when the vessel names another model at the arm's read (BF-1011). Conversation mode still arms the in-browser model whatever primary_stt says (AD-747).
   - **Rejected.** A new export from the speech module (27 mocks to edit); skipping the arm's read (loses the hot reload); retrying a failed model from the preload (reloads a failing model unasked); preloading in every tab showing the call (a second copy in a tab with no open mic).
4. **`docs/development/roadmap.md`:** no row. The Bug Tracker table stops at BF-927, and the issue is the record.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

**Subject:**
- No `AD-` or `BF-`, and none of close, fix or resolve.
- Example: `HXI speech: the speech model loads when a call opens`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect:
  - a preload on call open through a leaf registry, gated like the press and on the tab that plays the call;
  - the arm is unchanged;
  - a failure is retried only by a press;
  - preloading at HXI start is deferred.
- Review rounds and `Size findings: <n>`.
- The broad gate's label `bf-1029-s2`, its kind and its worker count.
- The Captain's live check (below).
- **This slice does not close #1964.** The body ends with exactly `Refs #1964.` No closing keyword appears anywhere in the title, body or commits.

**Commit messages** end with `Refs #1964`.

**Pre-push scan (the orchestrator).** Each must print nothing:
- `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`
- the same `grep` over the PR title, and over the whole PR body file.

**The Captain** (actions, not decisions):
1. After the merge, rebuild `ui/dist` in `D:\ProbOS` (no restart). Before the merge, run `scripts/nightly_status.py --check-merge`.
2. Reload the HXI. On Ezri's profile, in press-to-talk mode, start a call and do not touch the mic. The mic corner says `Loading speech model Xenova/whisper-small.en…`, then `Speech model Xenova/whisper-small.en is ready.` for about 4 s. In a fresh browser profile it says `Downloading speech model …: N% of M MB` first.
3. Press the mic: it listens at once (amber), with no loading line.
4. Stop and press again, then end the call and start another: no loading line either time, because the model stays loaded.
5. Optional: with the call open in a second tab that does not play it, that tab shows no loading line until "Play here instead".
- If the vessel's voice health names the browser engine, or offline speech-to-text is off, nothing loads and the press uses browser recognition as before.

## 14. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file. Each SEARCH block of §3 occurs once in its file, and applying §3 to the base gives the files byte for byte.
2. `git diff --name-only origin/main...HEAD` lists only these files:
   - `ui/src/audio/speechModelPreload.ts`
   - `ui/src/audio/transformersStt.ts`
   - `ui/src/components/profile/ProfileChatTab.tsx`
   - the four §4 test files
   - `prompts/bf-1029-s2-speech-model-preload.md`
   - `PROGRESS.md` and `DECISIONS.md`
   - the ledger pair (whichever files the generator changes)
3. All M1 to M3 and M5 commands exit 0, and §4's cases pass. Report the whole-suite count measured at M3; M5 runs the focused folders, and the broad gate covers the rest.
4. The campaign of record shows every §6 row killed by its named case: Parts L and S from M4, Part P from M6.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1029 slice 2 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1029-s2 --receipt logs/gates/bf-1029-s2.receipt.json`.
7. The §13 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Prior art:**
- **Internal.**
  - AD-972 prewarms the TTS probe and the voice profiles when a meeting opens (`useMeetingVoice.ts:93-104`). Adopted: the same trigger, a meeting or call open, applied to speech-to-text.
  - BF-320 keeps the worker warm across arms, and BF-1011 reads the configured model at arm time; both are kept.
  - BF-1029 S1's store-driven notice shows the preload with no new UI.
- **External** (one search; this is plumbing).
  - Xenova's whisper-speaker-diarization Space posts a `load` message to a module worker from a React component on a button ([discussion](https://huggingface.co/spaces/Xenova/whisper-speaker-diarization/discussions/1/files)). Adapted: our load starts from an effect on call open.
  - candle-whisper's worker loads a model once, only if no instance exists ([worker](https://huggingface.co/spaces/lmz/candle-whisper/blob/refs%2Fpr%2F1/whisperWorker.js)). Adopted: `_session === null` is that guard.
- **`docs/research/reference-projects.md`:** judged on 2026-12-17, no speech row is overdue (all reviewed 2026-11-29 or 2026-12-04, 180-day interval). transformers.js is not listed; no row is updated.

**Blind spots found and settled:**
1. A second tab showing the call: gated by BF-1027's role (P3).
2. A failure loop: the preload never retries a failure (S5).
3. A browser engine or unhealthy health: nothing loads (P5 to P7).
4. The registry evaluated inside the worker: a type-only import, so it is not.
5. Two views in one document: one session per page, so a second request costs only a read (S4).
6. The model changed between preload and press: the preload replaces an idle worker at call open (S6). The arm's own read still hot-reloads.
7. Memory: a model is loaded on every call open, even if the mic is never used. That is the Captain's request, and the worker lives until the page unloads (BF-320).

## 16. Verified Against Codebase (2026-12-17, `52c848b4c`, tree `4a29614e`; `ProfileChatTab.tsx` blob `ee7506cd` equals `3cb726247`'s, `transformersStt.ts` blob `cb40bd47` is BF-1032's)

```
transformersStt.ts
  :56-59 voiceActivity import; :60-67 status import (:62 getTransformersSttStatus)
  :192 let _session; :203 _knownModel; :236-238 _primeTransformersModel (read only, no worker)
  :241-260 _resetTransformersStt (no registry touched); :263-265 _isArmed
  :343-351 _defaultWorkerFactory (:347 the only `new Worker` in ui/src)
  :464-506 _applyModelOutcome (:501 _createSession(outcome.model, session): idle replace)
  :508-523 _resolveConfiguredModel (joins _resolving); :555-565 _createSession (:556 factory, :563 resolving)
  :567-578 _retireSession (shutdown + 250 ms terminate); :672-677 onLoopStopped (BF-1032)
  :699-709 _failWorker (:701 _session = null, :704 error status); :715-722 ready by worker name
  :809-853 armTransformersStt (:839 create, :841 subscribePcm, :851 read); :861-864 disarm; :871-876 terminate; :933-937 beforeunload
ProfileChatTab.tsx
  :14-15 callSpeaker/useCallSpeaker imports; :24-30 VoiceHealth; :38-43 transformersStt import; :44-46 status import
  :158-170 failure texts ("Press the mic to retry."); :177-197 sttNotice (:191 "Loading speech model ${model}…")
  :201-214 transformersTitle (:212 idle title); :385-387 activeThreadId; :541-556 voiceHealth fetch per agentId
  :560-584 status + ready window; :1024-1026 meetingActive; :1029-1033 callTakeOverRef..callPlaysElsewhere
  :1366-1394 handleStartCall (:1382 setMeetingActive(tid, true)); :2273-2336 arm effect (:2287 callAudioEnabled, :2293 callPlaysElsewhere, :2298 arm)
  :2523 1:1 arm; :2532 deps; :2720 MeetingView iff activeThreadId && meetingActive
  :3164-3213 startLocalCapture (:3204 armWhisperStt(scope)); :3218-3223 local branch; :3240 unhealthy branch; :3281 title; :3424-3428 notice region
conversationController.ts :51-55 aliases; :308-326 lease → _wireSubscriptionsAndListen; :362-386 (:365 armWhisperStt())
IntentSurface.tsx :12 alias; :303-305 wake-word arm.  useMeetingMic.ts :21-22, :69-70 (no production caller)
whisperStt.ts :160 armWhisperStt (no production caller).  transformersWorker.ts :30 `import type`
callSpeaker.ts :45-47 mayPlayCallAudio; :139 'unsupported' without navigator.locks.  useCallSpeaker.ts :8-24
useMeetingVoice.ts :93-104 AD-972 prewarm
tests: transformersStt.bf1029.test.tsx :50-87 FakeWorker, :161-177 hooks; voiceE2E.smoke.test.tsx :45-59, :103-136;
       ProfileChatTab.bf1027.test.tsx :31-70 mocks, :106-114 response(), :201-235 seed/mount;
       ProfileChatTab.voicewave.test.tsx :40, :45, :72-74; transformersStt.test.ts :51-52 (BF-320)
vi.mock(...transformersStt) 27 files; vi.mock(...voiceActivity) 20; useCallSpeaker/transformersSttStatus 0
DECISIONS.md:11 Era V heading, :13 BF-1032 (work tree); scripts/ad_ceiling.py → CEILING AD-1433 (no allocation)
```

### Absence Verified (2026-12-17)

```
CLAIM: only _createSession makes a worker; it is called at :501 and :839 only
RUN:   Grep "_createSession\(|_defaultWorkerFactory" transformersStt.ts ; Grep "new Worker\(" ui/src (non-test)
FOUND: :343 def, :501, :555 def, :556, :839; new Worker only :347
HOLDS: yes

CLAIM: nothing in production arms whisperStt or calls useMeetingMic
RUN:   Grep "armWhisperStt|armTransformersStt|..." ui/src (non-test); Grep "useMeetingMic" (non-test); Grep "whisperStt'" ui/src
FOUND: every armWhisperStt is an alias of armTransformersStt (conversationController :52, IntentSurface :12, ProfileChatTab :39);
       useMeetingMic only its definition and comments (ProfileChatTab :2538, MeetingMicButton :2); whisperStt imported by CameraLiveIndicator :19 only
HOLDS: yes

CLAIM: speechModelPreload, registerSpeechModelPreloader, requestSpeechModelPreload, _preloadModel, localSttHealthy are new
RUN:   Grep "speechModelPreload|SpeechModelPreload|_preloadModel|localSttHealthy|requestSpeechModelPreload|registerSpeechModelPreloader" ui
FOUND: 0
HOLDS: yes (this prompt introduces them)

CLAIM: no existing test or spec triggers a real preload
RUN:   test importers of ProfileChatTab minus the 27 mocks, crossed with Grep "primary_stt" and "meeting_active: true" in tests; Grep "primary_stt|voice/health" ui/e2e
FOUND: voiceE2E.smoke (local health, no call); the rest browser or no primary_stt; e2e local health only meeting-avatars :244 (no call)
HOLDS: yes
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. Run `git rev-parse HEAD^{tree}`, or report the base. If `origin/main` has moved past BF-1032's merge, re-run every grep above first.
2. Each SEARCH block of §3 occurs once in its file. Applying the blocks to the base gives the files byte for byte.
3. `grep -n "onLoopStopped" ui/src/audio/transformersStt.ts` shows BF-1032's handler, which T-b does not touch.
4. `grep -c -F "if (isLocalEngine && whisperHealthy) {" ui/src/components/profile/ProfileChatTab.tsx` prints 1.

## Build notes

Written at M4 on 2026-12-18 from the tree at `4f6fc747f` (M3's commit, branch `fix/bf-1029-s2-speech-model-preload-20261217`), the Builders' reports and the orchestrator's own runs. The counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its run.

### What was built

| Commit | Milestone | Content |
|---|---|---|
| `fe1ea7ee3` | this prompt | the Architect's 2026-12-17 draft (`Design: revised`), written against `52c848b4c` (`origin/main` `3cb726247` plus BF-1032's M1 and M2) |
| `128117904` | M1 (Builder `bf1029s2-m1`) | `ui/src/audio/speechModelPreload.ts` (section 3.1) and File 2 `ui/src/audio/__tests__/speechModelPreload.bf1029s2.test.ts` |
| `22f3b78f6` | M2 (Builder `bf1029s2-m2`) | `transformersStt.ts` (T-a and T-b) and File 1 `ui/src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts` |
| `4f6fc747f` | M3 (Builder `bf1029s2-m3`) | `ProfileChatTab.tsx` (P-a to P-d), File 3 `ui/src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx` and File 4 `ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx` |

At `4f6fc747f`, `git log --oneline origin/main..HEAD` lists these four; `origin/main` is `25c1238cc`, the merge of PR #2190 (BF-1032, the previous change of this lane), and is this change's base. The campaign (section 6) and the whole-suite run are the orchestrator's, after M3 and before the documents; their records are below. M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. `docs/development/roadmap.md` gets no row (section 12 item 4; finding 3).

`git diff --name-only origin/main...HEAD` at `4f6fc747f` lists this prompt, `speechModelPreload.ts`, `transformersStt.ts`, `ProfileChatTab.tsx` and the four test files of section 4 (section 14 item 2; the documents commit adds `PROGRESS.md`, `DECISIONS.md` and the ledger pair). `git diff --stat origin/main HEAD -- src tests` prints nothing: `src/` and `tests/` (Python) are byte-identical to `origin/main`. `git diff --numstat origin/main HEAD` over the production files prints `36 0` (the new module), `16 0` (`transformersStt.ts`) and `17 1` (`ProfileChatTab.tsx`; the removed line is the press's old local-branch test, which P-d replaces).

The code and the tests are the blocks of sections 3 and 4 byte for byte: the orchestrator's script `verify_blocks_bf1029s2.py --stage m3` applied T-a and T-b to the base `transformersStt.ts` and P-a to P-d to the base `ProfileChatTab.tsx`, took the module and the four test files from their code blocks, and the results equal the tree's files exactly. Git blobs at `4f6fc747f`, first 12 hex digits: `speechModelPreload.ts` `6644796a83ae`, `transformersStt.ts` `9473c59e3417` (base `cb40bd47ce80`), `ProfileChatTab.tsx` `6b662977fb72` (base `ee7506cdd909`), File 2 `ea19d3609cdd`, File 1 `e1878ea97f91`, File 3 `09252f23b16d`, File 4 `ac2923b5dfc3`.

### Red first

Each file ran first on the tree before its production change, through the capped runner: the orchestrator's runs on a scratch export of the preceding commit with the new test files copied in, which the Builders' runs agreed with (their commit messages hold theirs). File 2's red run is the Builder's, on the base tree. Parts L, S and P are the commands of section 6. The M1 tree is `128117904` and the M2 tree `22f3b78f6`.

| File | Tree it ran on | On that tree | Red, and why | Green there |
|---|---|---|---|---|
| File 2 (Part L) | the base | the file failed when it was loaded; no case ran | L1 to L4, for that one reason: the import `../speechModelPreload` cannot be resolved | none |
| File 1 (Part S) | the M1 tree (the new module present, `transformersStt.ts` unchanged; File 1 copied in) | 5 failed, 1 passed | S1, S2, S3, S4 and S6, each at its first assertion on the worker count after the request (`expected [] to have a length of 1 but got +0`): no loader is registered, so a request starts nothing | S5, a guard: a preload after a failed load does nothing |
| Files 3 and 4 | the M2 tree (`ProfileChatTab.tsx` unchanged; both files copied in) | 5 failed, 4 passed | P1, P2 and P3 (`expected "vi.fn()" to be called 1 times, but got 0 times`): the view never asks; each had held its premise first. C1 and C2 (`expected [] to have a length of 1 but got +0`): no worker exists after the call opens; C2 fails its own premise of one worker before the press | P4, P5, P6 and P7, guards: a chat with no call, a browser engine, an unhealthy in-browser engine and one without its backend ask for nothing |

Section 4's Counts table holds against these records: File 2 is red on the base, File 1 on the M1 tree, and Files 3 and 4 on the M2 tree, each for the reason that table gives, and the guards it names (S5 and P4 to P7) are green there. After the change each part passes whole: Part L with the module (M1's commit message: 4 of 4), Part S after T-a and T-b (M2's: 6 of 6), Part P with File 4 after P-a to P-d (M3's: 9 of 9), and with Files 1 and 2 the four files together on the M3 tree (M3's: 19 of 19, section 4's Counts).

### Counts on the built tree

Each is the Builder's run at the milestone named (M2's commit message carries its count; M3's records that the folder runs passed, and the timeout below), except `npx tsc -b`, which the orchestrator also ran, with the same result.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `128117904` (M1), `22f3b78f6` (M2) and `4f6fc747f` (M3) | exit 0 each time |
| M2's command | the `npx vitest run` of section 8's M2 row (Parts S and L and the seven existing test files that run the real speech module), at `22f3b78f6` | 9 files and 168 tests passed |
| M3's command, profile folder | `npx vitest run src/components/profile/__tests__` at `4f6fc747f` | 75 files and 950 tests passed |
| M3's command, audio folder | `npx vitest run src/audio/__tests__` at `4f6fc747f` | 55 files and 752 tests passed |
| M3's command, `src/__tests__` | `npx vitest run src/__tests__` at `4f6fc747f`, run as four disjoint parts by ordinal file-name order (183 test files) | 46 + 46 + 46 + 45 files and 451 + 380 + 334 + 561 tests passed |
| `?raw` scanners | the seven scanner files of section 5 and `voiceE2E.smoke` (the eight files together) at `4f6fc747f` | 202 tests passed |
| other users of the view | the seven test files outside those folders that mention `ProfileChatTab` or `CompactApp`, at `4f6fc747f` | 51 tests passed |

One unrelated case timed out at 5 s under host load in the first run of the second `src/__tests__` part (`IntentSurface.bf812.test.tsx`, "preserves a linked executable selected from the Git common root", a fixture that spawns git): alone the file passed 14 of 14 (that case 3.2 s), and the identical rerun of the part passed, with the 46 files and 380 tests above (finding 4).

### The whole UI suite

The orchestrator's run in this work tree on the M3 code commit `4f6fc747f`, `npx vitest run --maxWorkers=2 --cache=false`, 719.3 s wall (`peakTreeMB` 1,760; 07:54Z to 08:06Z UTC on 2026-12-18, while another lane's broad gate held the host at about 85% commit charge): 553 files and 6,536 tests: 6,534 passed, 1 skipped, 1 failed (exit 1). The one failure is `src/__tests__/IntentSurface.bf812.test.tsx`, the case `preserves a linked executable selected from the Git common root` (a fixture that spawns git): it timed out at 5,011 ms against its 5,000 ms limit, the same case that timed out once in the M3 Builder's folder run (5,678 ms); the file passes alone (14 of 14, 25.7 s; that case 3.2 s in the Builder's run) and the identical rerun of that folder part passed. Nothing in this change touches that file or its fixture. The previous change measured 549 files and 6,517 tests (6,516 passed, 1 skipped, 0 failed) on this change's base `ui` tree; the difference (4 files and 19 tests) equals section 4's Counts. `src/` and `tests/` (Python) are byte-identical to `origin/main` (`git diff --stat origin/main HEAD -- src tests` prints nothing), so no failure of this suite can come from a Python file. Section 14 item 3 says all M1 to M3 commands exit 0: that holds for every command but this run, whose exit 1 is the one load timeout above (the file passes alone, and the identical rerun of its folder part passed). This is a measurement of this work tree, not the broad gate.

### Departures

Two amendments, each of a sentence; neither changes a case, a row or a block.

1. **A statement of section 6's note that the campaign disproved.** The note under the row table said "SP2 also fails L1's premise, and TS4 also fails S4 and S6." The campaign (below) shows TS4 failing two cases, S1 (its named case) and S4, and S6 passing under TS4: S6 calls `_primeTransformersModel()` after the request, and that function reads the vessel itself, so S6 does not discriminate the preload's own read (S1's and S4's read counts do). The sentence now reads "SP2 also fails L1's premise, and TS4 also fails S4." It is the only amendment of section 6; the table's rows are unchanged. The first half is true but incomplete (SP2 fails all four cases of Part L: the table's last column shows 3 others) and stands as drafted.
2. **A statement of section 7 that File 3 disproves.** Section 7's first bullet said Files 3 and 4 run the real view, registry and speech module, with doubles only at the worker, the tap and the network. File 4 does (with a mocked `voiceActivity` for the tap, the fake worker, a fetch stub and the other audio modules mocked as in `ProfileChatTab.bf1027.test.tsx`); File 3 runs the real view and the real registry with a loader written in the test and mocks `transformersStt` and `useCallSpeaker` (its header says so). The bullet now says that. No case, row or block depends on it.

Nothing else departs: no case of section 4 and no row of section 6 changed (section 4's Counts stays true), no block of section 3 differs from the tree (see "What was built"), and the Architect's text of every other section stands as drafted; the closing remarks the orchestrator removed from the end of the file are listed under "Readings where this prompt was silent".

### Readings where this prompt was silent

M1 (File 2 and `speechModelPreload.ts`):

- Each new file ends with a single CRLF, which the code blocks do not show.
- The Builder counted blocks with a Python 3 script (the runner allows only Node).
- "Non-test" (section 16, "Absence Verified") was read as excluding `__tests__` and `*.test.*` by pathspec.
- The module's `warn` logs a fixed string and drops the thrown error (L3 pins that single argument).

M2 (File 1 and `transformersStt.ts`):

- The red run's M1 tree was HEAD plus the uncommitted File 1, with `transformersStt.ts` unchanged.
- File 1 is UTF-8 without a BOM, with CRLF line ends, the section sign and one arrow as in the prompt.
- `_preloadModel` tests `_session === null` where the arm tests `!_session` (equivalent for `WorkerSession | null`).
- The registration survives `_resetTransformersStt` (it clears `_knownModel`, `_resolving`, the stored model memory and the status store, not the registry).

M3 (`ProfileChatTab.tsx`, Files 3 and 4):

- The M3 command was run as disjoint folder parts, `src/__tests__` split by ordinal file-name order.
- The Builder ran the seven test files outside those folders that mention `ProfileChatTab` or `CompactApp` as an extra.

The orchestrator:

- The red-first runs used a scratch export of the preceding commit with the new test files copied in (File 2's red run is the Builder's, on the base tree).
- The whole-suite run and the campaign are the orchestrator's, after M3 and before the documents (section 8's M3 row lists the whole-suite run among M3's commands).
- Before this phase the orchestrator removed the Architect's closing remarks from the end of this prompt (the `----` line, one sentence about the Architect's own memory note and a `Sources:` list that repeats section 15's two links; the previous change's contract has no such tail). The documents commit carries that removal with these notes.

### Campaign of record

The orchestrator's campaign of record (section 6's rules), run in full on the built tree: **17 of 17 rows killed by the case each row names; 0 restore failures.**

- **Candidate.** `4f6fc747ff72088fdb409d7996b600e16d4637cd` (tree `c175ff23cd02b373cae92dcd86c139f7da80d6bb`; `ui` tree `76e354b4e5b1375b7da4df95e7f36dce7d025e9c`), M3's commit, exported by `git archive` of `ui/` to a scratch directory (1,055 files; `node_modules` a junction into the build work tree's install), run through the capped runner one command at a time. The change's base is `origin/main` `25c1238cce61fa7f73e07513876a3024defa2b54` (tree `6405b8a1bc1c6ecb042b1a546477a25f989dd6e7`; `ui` tree `9b22752c43f95fbacfda632f19de8439311cad8e`). The commit that carries these notes changes no `ui` file.
- **Commands (section 6).** Each part is a one-file Vitest command (`--maxWorkers=2 --cache=false`) naming the file section 6 gives: Part L is `speechModelPreload.bf1029s2.test.ts`, Part S is `transformersStt.preload.bf1029s2.test.ts` and Part P is `ProfileChatTab.preload.bf1029s2.test.tsx`. Baselines (no edit): Part L 4 passed (7.4 s), Part S 6 passed (9.6 s) and Part P 7 passed (5.1 s).
- **Rows.** Each `old` occurs exactly once in its file's blob at the candidate (the spec generator `make_mut_spec_bf1029s2.py` checked that, and that each named case has its name in its test source at the candidate, before it wrote the spec; rows that share an `old`: TAB2 to TAB4, TAB5 and TAB9, TAB6 and TAB7). Each row applied its edit to the export, ran the command and restored the file (0 restore failures). Rows per mutated file: `speechModelPreload.ts` 4, `transformersStt.ts` 4 and `ProfileChatTab.tsx` 9.
- **sha256 of the three mutated production files in the export** (working-tree line endings; each restored after every row): `speechModelPreload.ts` `bfd66ffcac22211ffbec6df0bf811b29161223ad01c6c9180232a07cef940f26` (blob `6644796a83ae`), `transformersStt.ts` `fa03668e7d60dddfc522b123595ffe234956a9b646281b93d67f4f7e380ba734` (blob `9473c59e3417`) and `ProfileChatTab.tsx` `e1c561b290dbd4a77cf39c442ed7a0e28bf589d5ee20338433a6a60d65eda67c` (blob `6b662977fb72`). The files of this work tree at `4f6fc747f` hash the same (`Get-FileHash`, checked at M4).
- **How a row is read.** The harness lists at most 12 failing titles per row in its JSON; the table is built from each row's full log, and a row counts as killed only when its named case is among the failing titles; a mutant may fail more cases than its named one (the last column).

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| SP1 | speechModelPreload.ts | L1 | 2 failed, 2 passed | 1 |
| SP2 | speechModelPreload.ts | L2 | 4 failed, 0 passed | 3 |
| SP3 | speechModelPreload.ts | L3 | 1 failed, 3 passed | 0 |
| SP4 | speechModelPreload.ts | L4 | 1 failed, 3 passed | 0 |
| TS1 | transformersStt.ts | S1 | 5 failed, 1 passed | 4 |
| TS2 | transformersStt.ts | S5 | 1 failed, 5 passed | 0 |
| TS3 | transformersStt.ts | S4 | 2 failed, 4 passed | 1 |
| TS4 | transformersStt.ts | S1 | 2 failed, 4 passed | 1 |
| TAB1 | ProfileChatTab.tsx | P1 | 3 failed, 4 passed | 2 |
| TAB2 | ProfileChatTab.tsx | P4 | 2 failed, 5 passed | 1 |
| TAB3 | ProfileChatTab.tsx | P3 | 1 failed, 6 passed | 0 |
| TAB4 | ProfileChatTab.tsx | P5 | 4 failed, 3 passed | 3 |
| TAB5 | ProfileChatTab.tsx | P1 | 1 failed, 6 passed | 0 |
| TAB6 | ProfileChatTab.tsx | P6 | 1 failed, 6 passed | 0 |
| TAB7 | ProfileChatTab.tsx | P7 | 1 failed, 6 passed | 0 |
| TAB8 | ProfileChatTab.tsx | P5 | 1 failed, 6 passed | 0 |
| TAB9 | ProfileChatTab.tsx | P2 | 1 failed, 6 passed | 0 |

The harness's closing lines for the run:

```
baselines: L: Tests  4 passed (4) (7.4 s); P: Tests  7 passed (7) (5.1 s); S: Tests  6 passed (6) (9.6 s); rows: 17; restore failures: 0
rows per mutated file: ProfileChatTab.tsx: 9; speechModelPreload.ts: 4; transformersStt.ts: 4
```

TS4's one other failure is S4 (S6 passes under it: Departures, item 1), and SP2 fails all four cases of Part L.

### Findings recorded

1. **Anchors and mock counts at the base.** Sections 5 and 16 are dated 2026-12-17 and cite lines of `52c848b4c`. This change's base `origin/main` has the same `ui` tree as that commit (`git rev-parse 52c848b4c:ui` and `git rev-parse origin/main:ui` both print `9b22752c43f95fbacfda632f19de8439311cad8e`), so every anchor holds as written. The factory-mock counts of section 5 (27 test files mock `transformersStt`, 20 mock `voiceActivity`, none mocks `speechModelPreload`) were re-counted at the base with `git grep -l` and hold, as does its "0 hits" for the new names; they are the base's figures. At `4f6fc747f` the same counts are 28 (`transformersStt`), 22 (`voiceActivity`) and, for `useCallSpeaker`, 1 where section 5 says 0: the difference is this change's own test files (File 3 mocks `transformersStt` and `useCallSpeaker`; Files 1 and 4 mock `voiceActivity`); `transformersSttStatus` and `speechModelPreload` stay at 0, and no existing test file changed (`git diff --name-only origin/main...HEAD` lists none). The line numbers that sections 1 to 5 and 16 cite are the base's, and this change's own edits move them (finding 2 gives the built tree's for `ProfileChatTab.tsx`).
2. **The merged form of the press.** After P-d the press's local branch reads `localSttHealthy(voiceHealth)`; `isLocalEngine` and `whisperHealthy` are still read in the unhealthy branch, so nothing became unused (`git grep -c "whisperHealthy" -- ui/src/components/profile/ProfileChatTab.tsx` prints 2: section 8's leftovers check). `localSttHealthy` is `isLocalEngine && whisperHealthy` term for term. Line numbers of `4f6fc747f`: the helper is at `ProfileChatTab.tsx:219`, the P-c effect at `:1046-1049`, the press's local branch at `:3239` and the unhealthy branch at `:3256`. Section 11 asks the reviewer to check property 5 (the press's local branch behaves exactly as before) against this merged form: recorded here as a point for the review, not a finding.
3. **Section 12 item 4's Bug Tracker sentence.** Section 12 item 4 says the Bug Tracker table of `docs/development/roadmap.md` stops at BF-927. It does not: under `## Bug Tracker` (line 1131) the table holds only BF-682 and BF-683 (lines 1143 and 1144), and BF-927 occurs in the roadmap only at line 730, in an AD-753 row; the previous change found the same (finding 3 of its Build notes, `prompts/bf-1032-vad-tap-loop-stop.md`). The conclusion stands (no row is added; the issue is the record) and nothing in the roadmap was changed.
4. **A load timeout, recorded as an observation.** The unrelated timeout of `IntentSurface.bf812.test.tsx` (a fixture that spawns git) in the M3 Builder's folder run, and the same case in the whole-suite run (both described above), is an observation, not a finding about this change: the file passes alone, the identical rerun of the folder part passed, and this change touches neither the file nor its fixture.
5. **A statement of section 6's note that the campaign disproved.** "TS4 also fails S4 and S6" was wrong: S6 passes under TS4 (Departures, item 1, and the table above). The sentence is amended; no row changed.
6. **Section 7 and File 3.** Section 7 says Files 3 and 4 run the real view, registry and speech module, with doubles only at the worker, the tap and the network. File 4 runs the real view, registry and speech module with the fake worker and a mocked `voiceActivity`; File 3 (its header says so) runs the real view and the real registry with a loader written in the test, and mocks `transformersStt` and `useCallSpeaker`. Both also mock the other audio and view modules, as `ProfileChatTab.bf1027.test.tsx` does. Recorded and amended (Departures, item 2): the bullet now says what each file runs; no case or row depends on it.
