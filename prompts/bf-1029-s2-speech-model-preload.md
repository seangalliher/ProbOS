# BF-1029 slice 2 -- the speech model loads when a call opens; the first mic press only listens (#1964)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 1: A1 F1 the preload waits for the settled call role, A2 F2 the cost and capture statements, A3 F3 the census and record statements; §1, §2, §3.3 P-c, §4 Files 3 and 4, §5, §6, §7, §8, §10, §11, §12, §13, §14, §15, §16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 3: A4, the lifecycle stated once in §2 item 4; §2, §9, §11, §12 item 3, §15, Build notes; `DECISIONS.md`, `PROGRESS.md`)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (review round 4: A5, the lifecycle specifics the round found false deleted or reduced to references; §2, §9, §11, §15, Build notes)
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
   - The meeting branch arms only when `callAudioEnabled` is on (`:2287`) and `callPlaysElsewhere` is false (`:2293`): the role is not `'elsewhere'` or `'claiming'`, which also admits an election not yet answered (§10).
   - It arms only after the arbiter grants the lease (`conversationController.ts:308-326` → `:365`).
3. **Already true, kept as is:**
   - The worker survives disarm, re-arm and later calls (BF-320, `transformersStt.ts:814-818`, `:861-864`).
   - The S1 notice is driven by the status store (`ProfileChatTab.tsx:560-584`, `:3424-3428`), so a load started by anyone is shown.
4. **Why a new module.**
   - Test files replace `transformersStt` with a factory mock (counted in §5).
   - A vitest factory mock throws when a name it does not list is accessed. If `ProfileChatTab` called a new `transformersStt` export, every rendered call with local health in those files would throw inside an effect.

## 2. Solution

1. **Registry.** `speechModelPreload.ts` holds at most one loader:
   - `registerSpeechModelPreloader(fn)`: the last registration wins. It returns a remover that clears the loader only while it is still the registered one.
   - `requestSpeechModelPreload()`: runs the loader, or does nothing when none is registered. It never throws: a failure is logged at Tier-2 and the next press tries again.
   - It imports nothing.
2. **Loader.** `transformersStt.ts` registers `_preloadModel` when the module is imported:
   - when the status is `error`, it does nothing (an explicit arm retries a failure, as the failure text says);
   - otherwise, when no worker is resident, it starts one (`_createSession(_knownModel)`, exactly as an arm does);
   - then it starts the configured-model read or joins the one in flight; the outcome is applied as an arm's read is (item 4).
   - It subscribes no PCM tap and registers no capture.
   - The worker module imports only types from `transformersStt` (`transformersWorker.ts:30`), so the registration never runs inside the worker.
3. **Trigger.** A `ProfileChatTab` effect with dependencies `[meetingActive, callOwnsPlayback, voiceHealth]` requests the preload when all three hold:
   - a call is live on this view's thread;
   - `callOwnsPlayback`: this tab has won the call's player election (role `'speaker'`), or Web Locks are absent (role `'unsupported'`, where every tab plays the call: BF-1027's fallback). An election not yet answered (`'none'`, from the join until the lock answers, `callSpeaker.ts:124`, `:76-81`), a takeover in flight (`'claiming'`) and `'elsewhere'` request nothing. The gate reads the role, not `callPlaysElsewhere`, because `mayPlayCallAudio` admits `'none'` (`:45-47`), and nothing cancels a preload: a load started in that window would run on in a tab that then loses the call.
   - `localSttHealthy(voiceHealth)` is true, the same test the press's local branch now uses.
   - A tab that wins the call and later loses it keeps what it loaded. The worker is page-scoped and kept warm (BF-320), the call can come back to it (Play here instead, or the playing tab closes and this tab is next in line), and a cancel would need a new retire path exported from the speech module.
4. **What one request costs** (anchors at `52c848b4c`, as §1). The effect runs on mount and again whenever one of its three values changes. `voiceHealth` is set only by the view's fetch effect (`ProfileChatTab.tsx:542-556`), which runs once per mounted view and `agentId`, and never sets it if the fetch fails. A run requests only when item 3's three conditions hold. A request:
   - does nothing when the speech status is `error`;
   - otherwise creates a session only when there is no current session (`_createSession(_knownModel)`, as an arm does: `_knownModel` is the model this page's last read named, `transformersStt.ts:203`; while it is `null` the new session posts no `init` until the read answers, `:471-477`), and starts one health read in the speech module or joins the read in flight (`_resolveConfiguredModel`, `:508-523`);
   - applies that read's outcome exactly as an arm's read is applied (`_applyModelOutcome`, `transformersStt.ts:464-506`). A read that names the current session's model loads nothing (a fallback mark clears, `:490-493`). A read that names another model replaces the current session when no job is pending on it (`:496-501`; `_sessionBusy`, `:457-462`, counts pending jobs only, so an armed capture with no pending job does not prevent it). The comparison is with the current session's model, not with the model the previous read named. An unreachable vessel or an invalid id follows the existing fallback and failure rules (`:471-489`);
   - registers no capture and subscribes no tap. A capture armed at the time keeps its registration, tap and buffered audio across a replacement, and its next dispatch uses the new session (`_dispatch`, `:580-581`). A session failure (`_failWorker`, `:699-709`), including an invalid id while the fallback model stands in (`:482-485`), cancels every capture owner, as the same outcome of an arm's read does.
   So a repeated request that finds a current session, and whose read names that session's model, costs one health read, or none when it joins one in flight.
5. **The arm after a preload.** An arm after a call-open preload has posted its model's `init` creates no worker and posts no `init`. Two exceptions, both unchanged:
   - nothing is resident (no preload ran, or the model failed since);
   - the read the arm starts or joins names a model other than the current session's and no job is pending on it (BF-1011 hot reload; item 4).
   A newly armed capture still starts the configured-model read or joins the one in flight, as before; a repeated arm of an active capture returns before it (anchors at `52c848b4c`: `transformersStt.ts:851`, `:509`, `:822-823`).

**Rejected (one line each):**
- Export a preload from `transformersStt` and edit its factory mocks (§5): churn across each of those files, and every future mock would have to list it.
- Make arming skip its health read: it would drop BF-1011's hot reload of the configured model.
- Preload at HXI start when the model is cached: it costs memory on every HXI open with no call, and checking the cache couples us to the library's cache name. Deferred (§10).
- Retry a failed model from the preload: it would reload a failing model with no action by the Captain and contradict "Press the mic to retry".
- Preload in every tab that shows the call: it loads a second copy of the model in a tab that keeps no open mic (BF-1027).
- Gate on `!callPlaysElsewhere` (the first build): `mayPlayCallAudio` admits `'none'`, so a tab that then loses the call has already started a load (review round 1, F1).
- Cancel a preload when the tab loses the call: it needs a new retire path exported from the speech module, and with the settled-role gate the preload has loaded only in a tab that played the call (the conversation-mode arm's own start is F243, §10).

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
- Test files that call the real module directly, chosen for M2's command: `transformersStt.test.ts`, `transformersStt.bf1011`, `transformersStt.bf1029`, `transformersStt.bf301`, `voiceActivity.inflight`, `voiceActivity.loopStop.bf1032` and `voiceE2E.smoke`. Three more reach it through `vi.importActual` (`conversationController.test.ts:139`, `useMeetingMic.test.tsx:57`, `IntentSurface.audioRender.test.tsx:33`); none of the three renders a view that requests a preload (§16, Absence). Any other test file that evaluates the module through a component only gains a registered loader: registering touches no timer, fetch or status, and a preload runs only from the P-c effect (§3.3, P-c).

**Factory mocks.**
- `vi.mock(...transformersStt)` appears in 27 files at `52c848b4c` (Grep `vi\.mock\(['"][./]*(audio/)?transformersStt['"]`).
- In those files no loader is registered, so the view's request does nothing, which is their behaviour today. No mock changes.
- At `52c848b4c`: `vi.mock(...voiceActivity)` in 20 files; `useCallSpeaker`, `transformersSttStatus` and `speechModelPreload`: 0 each.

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
- Grep `primary_stt|voice/health` in `ui/e2e`: two specs answer with local health. `meeting-avatars.spec.ts:244-246` (issue1367) is a 1:1 with no call (`activeProfileThreadId: null`, `:294`). `bf1029-speech-model-status.spec.ts:163-165` answers local health in its `'answer'` mode; its thread has no call (`metadata: {}`, `:153-157`) and it sends no write (`:223`), so no call goes live.
- No spec changes behaviour: a preload needs a live call in the view.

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
- A mutant may fail more cases than its named one; record the named one. The campaign of record (Build notes; candidate `523b3c819`) measured these other failing cases: SP1 also fails L4; SP2 also fails L1, L3 and L4; TS1 also fails S2, S3, S4 and S6; TS3 also fails S6; TS4 also fails S4; TAB1 also fails P2, P3, P8 and P9; TAB2 also fails P2; TAB3 also fails P8 and P9; TAB4 also fails P1, P6 and P7; TAB10 also fails P3 and P9; TAB11 also fails P3; every other row fails only its named case.
- After A1, Part P is run again on the repaired tree (M6), with the base tree and each file's sha256, and its record replaces the first. Parts L and S, whose files and tests are unchanged, were run again with it, so the campaign of record is one run of all three parts (Build notes, Departures, item 6).
- No row covers `|| primary === 'whisper'` (the deprecated alias). No case uses it; the press's existing AD-826 tests own it.

## 7. No browser spec

- File 4 runs the real view, registry, speech module and call-speaker hook, with doubles at the worker, the tap, the network, the other audio modules, the camera hook and two child views (`MeetingView`, `WorkspaceFilesRail`). C1 and C2 run the election without Web Locks (role `'unsupported'`); C3 runs it with BF-1027's Web Locks fake (`fakeLockManager.ts`) and a second coordinator standing for another tab. File 3 runs the real view and registry with a loader written in the test; it mocks the speech module, the call-speaker hook and the same child views.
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

- **The arm.** `armTransformersStt` still starts a worker when none is resident, and each newly armed capture still starts the configured-model read or joins the one in flight (BF-1011); a repeated arm of an active capture returns before both (`transformersStt.ts:822-823`, anchors at `52c848b4c`). §2 item 5 states what an arm does after a preload.
- **The worker's lifetime.** In production a worker ends only by terminate or unload, a failure (`_failWorker`), or a replacement when a read names a model other than the current session's (§2 item 4) (BF-320).
- **Conversation mode.** It arms as before. In a call it arms only with call audio on and while the role is not `'elsewhere'` or `'claiming'` (so also while the election is unanswered: §1 item 2 and §10); the preload now covers the other cases.
- **The wake-word main chat** (`IntentSurface.tsx:303`), the fallback retry schedule, and S1's status texts and notice region.
- **No server change.** `/api/voice/health` already answers before a call; the preload uses the existing read.

## 10. Follow-ups and inheritance

**Considered and left:**
- **Preload at HXI start when the model is cached.** It costs memory on every HXI open with no call, and checking the cache couples us to the library's cache name. Revisit after the Captain's live check; it would be a second caller of `requestSpeechModelPreload`.
- **Conversation mode arms the in-browser model whatever `primary_stt` says** (`conversationController.ts:365`). That is AD-747's design and not this slice.
- **The view's voice-health fetch runs once per `agentId`** (`:542-556`). A vessel that was down when the view opened is not re-read, so neither the press nor the preload uses the local model until the agent changes. This is existing behaviour and the same for both.
- **The conversation-mode arm also runs while the election is unanswered.** The arm effect's meeting branch (`ProfileChatTab.tsx:2302-2312` on the candidate) reads `callPlaysElsewhere`, which admits `'none'`. The mic arbiter it acquires holds per-document module state (`speechRecognitionArbiter.ts:69-71`) and grants synchronously (`:85-86`, `:142-153`), so it does not see other tabs. In conversation mode with call audio on, a tab that then loses the call arms for that window (`conversationController.ts:365` starts a worker) and disarms when `'elsewhere'` arrives; its worker stays (BF-320). This is BF-1027's code, unchanged here, and is recorded as F243 on #2034.

**Inherited by:** #1964 S3 (the inference error class and the stuck conversation mic) and S4 (device and dtype per model). A preload never retries a failed model, so S3's error class is shown until a press.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1029 slice 2 (#1964), UI only. When a call is open in the profile chat, and this tab has won the call's election (role `'speaker'`) or Web Locks are absent (role `'unsupported'`), and the vessel's voice health sends a press to the in-browser model, the view asks for the speech model to load, with no mic press. It asks through a new leaf registry, `ui/src/audio/speechModelPreload.ts`. `transformersStt.ts` registers `_preloadModel` at import. That function creates a session when there is none and the status is not `error`, and starts or joins the configured-model read as an arm does (a read that names a model other than the current session's replaces it when no job is pending on it, §2 item 4). It subscribes no tap. The press's local branch and the preload share `localSttHealthy`. Contract: `prompts/bf-1029-s2-speech-model-preload.md`.
>
> **Properties.**
> 1. Production lines change only in §3: the new file, T-a and T-b, and P-a to P-d.
> 2. `_preloadModel` never registers a capture or subscribes a PCM tap. A failure status makes it do nothing. With a current session it creates none itself. The read it starts or joins is applied as an arm's read is: a read that names a model other than the current session's replaces it when no job is pending on it (an armed capture without one does not prevent it; §2 item 4). Each call starts at most one health read or joins the one in flight.
> 3. `requestSpeechModelPreload` never throws, and it does nothing with no loader registered.
> 4. The P-c effect requests only when `meetingActive`, `callOwnsPlayback` (role `'speaker'` or `'unsupported'`) and `localSttHealthy(voiceHealth)` all hold; roles `'none'`, `'claiming'` and `'elsewhere'` request nothing. Its dependencies are exactly those three values.
> 5. The press's local branch behaves exactly as before (`localSttHealthy` equals `isLocalEngine && whisperHealthy`).
> 6. No production module imports a new name from `transformersStt`, so the factory mocks (§5) are untouched.
> 7. Each §6 `old` occurs exactly once.
>
> **Ask the reviewer to:**
> - check that the worker bundle never evaluates the registration (`transformersWorker.ts:30` is a type import);
> - check every state `_preloadModel` can meet (no worker; worker resolving; loading; ready; fallback with a retry pending; error after `_failWorker`; a retiring worker) against `_createSession`, `_applyModelOutcome` and `_failWorker`;
> - check that production mounts at most one `ProfileChatTab` per document (`main.tsx:34-53` renders one root; `<ProfileChatTab` occurs at `CompactApp.tsx:253`, `MobileShell.tsx:261` and `AgentProfilePanel.tsx:875`, and `<AgentProfilePanel` only at `App.tsx:135`), and that a repeated request from that view, or from a hypothetical second instance, creates no worker while a session is current and the read names that session's model (S4), and that a read naming another model replaces the current session when no job is pending on it, as an arm's read does (S6); the comparison is with the current session's model (§2 item 4);
> - check §2.4's statement of what a request costs against the code, for every value of the three dependencies;
> - check that a preload during an armed capture adds no capture or tap, and that a replacement or failure its read causes follows the arm's own resolver semantics (`_applyModelOutcome`, `_failWorker`), as an arm's read during the same capture would.
>
> **Tags.** Severity, reach, regression and size, as before.
>
> **Consumers.** Those named in §5: the registry's producer and requester, the four production importers of `transformersStt` and the worker's type import, the real-module test files, factory-mock files, `?raw` scanners and e2e specs of §5, and every reader of `callSpeakerRole` in `ProfileChatTab.tsx`.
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
   - **The rule.** When a call is open in the profile chat, this tab has won the call's player election (BF-1027) or Web Locks are absent (so every tab plays the call), and the vessel's voice health sends a press to the in-browser model, the view asks for the speech model through `speechModelPreload`, a leaf registry. A tab whose election is unanswered, or whose takeover is in flight, asks for nothing, so the preload starts no load in a tab that does not yet play the call. The speech module registers its loader there at import. The loader creates a session when there is none and starts or joins the configured-model read, as an arm does, with no capture; a read that names a model other than the current session's replaces it when no job is pending on it, as an arm's read does. It does nothing after a failed load: only an explicit arm retries. The press and the preload share one local-engine test.
   - **Why.** The Captain: "If I'm doing a call with Ezri it should just load, I shouldn't have to load the model every time by clicking the mic icon." A press-to-talk call loaded the model at the first press, and his first words waited on it. Conversation mode loaded it at call open only with call audio on. A leaf registry keeps every test file that mocks the speech module unchanged.
   - **Not covered.** Preloading at HXI start (deferred). An arm still loads when nothing is resident, or when the read it starts or joins names a model other than the current session's and no job is pending on it (BF-1011). Conversation mode still arms the in-browser model whatever primary_stt says (AD-747). A tab that wins the call and later loses it keeps its model (BF-320).
   - **Rejected.** A new export from the speech module (every factory mock of it to edit); skipping the arm's read (loses the hot reload); retrying a failed model from the preload (reloads a failing model unasked); preloading in every tab showing the call (a second copy in a tab with no open mic); a role check that admits an unanswered election (a tab that then loses has already started a load).
4. **`docs/development/roadmap.md`:** no row. Its Bug Tracker sends bugs to GitHub issues, and its table, headed "Open, filed but deliberately not fixed", holds two rows: BF-682, marked CLOSED (AD-1154), and BF-683 (`:1139-1144` on the work tree of 2026-12-18); this slice is a fix, and its issue is the record.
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
  - a preload on call open through a leaf registry, gated like the press and on the settled call role (`'speaker'`, or `'unsupported'` without Web Locks);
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
5. Optional, in press-to-talk mode at an address with Web Locks (`localhost` or `https`): with the call open in a second tab that does not play it, that tab shows no loading line until "Play here instead". At a plain-http LAN address there are no Web Locks: every tab plays the call, and every tab loads.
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
4. The campaign of record shows every §6 row killed by its named case, all three parts run on the repaired tree (M6); Parts L and S, unchanged since the first campaign (M4), were killed again.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1029 slice 2 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1029-s2 --receipt logs/gates/bf-1029-s2.receipt.json`.
7. The §13 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Prior art:**
- **Internal.**
  - AD-972 prewarms the TTS probe and the voice profiles when a meeting opens (`useMeetingVoice.ts:93-104`). Adopted: the same trigger, a meeting or call open, applied to speech-to-text.
  - BF-320 keeps the worker warm across arms, and BF-1011 has each newly armed capture start or join a configured-model read; both are kept.
  - BF-1029 S1's store-driven notice shows the preload with no new UI.
- **External** (one search; this is plumbing).
  - Xenova's whisper-speaker-diarization Space posts a `load` message to a module worker from a React component on a button ([discussion](https://huggingface.co/spaces/Xenova/whisper-speaker-diarization/discussions/1/files)). Adapted: our load starts from an effect on call open.
  - candle-whisper's worker loads a model once, only if no instance exists ([worker](https://huggingface.co/spaces/lmz/candle-whisper/blob/refs%2Fpr%2F1/whisperWorker.js)). Adopted: `_session === null` is that guard.
- **`docs/research/reference-projects.md`:** judged on 2026-12-17, no speech row is overdue (all reviewed 2026-11-29 or 2026-12-04, 180-day interval). transformers.js is not listed; no row is updated.

**Blind spots found and settled:**
1. A second tab showing the call: the preload waits for the settled role (`'speaker'`, or `'unsupported'` without Web Locks), so a tab whose election is unanswered or lost asks for nothing (P3, P8, P9, C3). A tab that wins and later loses keeps its model (§2 item 3).
2. A failure loop: the preload never retries a failure (S5).
3. A browser engine or unhealthy health: nothing loads (P5 to P7).
4. The registry evaluated inside the worker: a type-only import, so it is not.
5. Repeated requests in one document (the effect re-running in the one mounted view, or a hypothetical second instance; production mounts one `ProfileChatTab` per document, §16): one current session per page, so a repeat creates no worker and starts or joins one read (S4). That read can still replace the session when it names a model other than the session's and no job is pending on it (S6; §2 item 4).
6. The configured model differs from the resident one: §2 item 4 states how a read's outcome is applied, whichever of a preload or an arm starts or joins the read (S6; BF-1011).
7. Memory: a call open that meets §2 item 3's three conditions creates a session when none is current and starts or joins the configured-model read (§2 item 4), even if the mic is never used; that is the Captain's request. After a failed load it loads nothing until a press (S5). The worker then stays warm across arms and calls (BF-320) until one of the ends §9 lists (terminate or unload, a failure, a replacement).
8. An unanswered election (review round 1, F1): the first gate read `callPlaysElsewhere`, which admits `'none'`; the gate now reads the settled role. The same admission in the conversation-mode arm effect is BF-1027's and is recorded as F243 on #2034 (§10).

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
FOUND: voiceE2E.smoke (local health, no call); the rest browser or no primary_stt; e2e local health in meeting-avatars :244 and bf1029-speech-model-status :164, neither with a call (corrected 2026-12-18, A3)
HOLDS: yes
```

### Verified for A1 to A3 (2026-12-18, candidate `8816fdab`)

callSpeaker.ts :14 roles; :45-47 mayPlayCallAudio; :76-88 lock callback ('elsewhere' :78, 'speaker' :80, stolen :86); :107-115 takeOver (:112 'claiming'); :118-128 join (:124 'none', :126 try); :139-141 role
useCallSpeaker.ts :14-19 join in an effect; :20-23 role snapshot (role(null) when not live: 'none' with Web Locks, 'unsupported' without)
ProfileChatTab.tsx :550-565 voiceHealth fetch (set only at :558); :1041-1049 first P-c; :1062-1065 stop on 'elsewhere'; :2302-2312 arm meeting branch; :2548 arm deps; :2674-2695 call region (:2684 pending at 'claiming', :2687 takeOver)
speechRecognitionArbiter.ts :69-71 module state; :83-87 acquire; :142-153 _grantSync calls onAcquired inline.  conversationController.ts :308-326, :365
transformersStt.ts :458-463 _sessionBusy; :465-507 _applyModelOutcome (:497 busy, :502 replace); :568-579 _retireSession; :581-583 _dispatch reads _session; :700-710 _failWorker (:707); :817-823 _preloadModel
fakeLockManager.ts :17-93 (:90 pauseGrants, :91 resumeGrants); setup.ts :32-39; Button.tsx :50 aria-busy; main.tsx :34-53; roadmap.md :1139-1144
e2e bf1029-speech-model-status.spec.ts :153-157 no call, :163-165 local health, :223 writes refused

### Absence Verified (2026-12-18, candidate `8816fdab`)

CLAIM: production mounts at most one ProfileChatTab per document
RUN:   Grep "import .*(ProfileChatTab|AgentProfilePanel)|<ProfileChatTab|<AgentProfilePanel" ui/src (non-test); Grep "<CompactApp|<MobileShell|<App\b" ui/src (non-test)
FOUND: <ProfileChatTab at CompactApp.tsx:253, MobileShell.tsx:261, AgentProfilePanel.tsx:875; <AgentProfilePanel at App.tsx:135; roots at main.tsx:37, :40, :49 (one ternary)
HOLDS: yes

CLAIM: callOwnsPlayback is new; requestSpeechModelPreload has one production caller
RUN:   Grep "callOwnsPlayback|requestSpeechModelPreload\(\)" ui
FOUND: callOwnsPlayback 0; requestSpeechModelPreload() at ProfileChatTab.tsx:1048, else only in Files 1 and 2
HOLDS: yes

CLAIM: the vi.importActual users of transformersStt render no requester
RUN:   Grep "importActual[^\n]*transformersStt" ui; Grep "ProfileChatTab|AgentProfilePanel|CompactApp|MobileShell|from '\.\./App'" over the three files found
FOUND: conversationController.test.ts:139, useMeetingMic.test.tsx:57, IntentSurface.audioRender.test.tsx:33; second grep 0
HOLDS: yes

CLAIM: the mic arbiter does not see other tabs
RUN:   Grep "BroadcastChannel|navigator|localStorage|storage|import " speechRecognitionArbiter.ts
FOUND: 0
HOLDS: yes

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. Run `git rev-parse HEAD^{tree}`, or report the base. If `origin/main` has moved past BF-1032's merge, re-run every grep above first.
2. Each SEARCH block of §3 occurs once in its file. Applying the blocks to the base gives the files byte for byte.
3. `grep -n "onLoopStopped" ui/src/audio/transformersStt.ts` shows BF-1032's handler, which T-b does not touch.
4. `grep -c -F "if (isLocalEngine && whisperHealthy) {" ui/src/components/profile/ProfileChatTab.tsx` prints 1.

## Build notes

Written at M4 on 2026-12-18 from the tree at `4f6fc747f` (M3's commit, branch `fix/bf-1029-s2-speech-model-preload-20261217`), the Builders' reports and the orchestrator's own runs, and updated at M6 on 2026-12-18, after review round 1, from `523b3c819` (M5, the repair of the review's first finding) and the merge `3192335d2` of `origin/main` that follows it, and again at M7 on 2026-12-18, after review round 2, at M8 on 2026-12-18, after review round 3, and at M9 on 2026-12-18, after review round 4 (all below). The counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its run and its tree: a figure about an earlier tree stays and says so, and a figure about the final tree is the final tree's.

### What was built

| Commit | Milestone | Content |
|---|---|---|
| `fe1ea7ee3` | this prompt | the Architect's 2026-12-17 draft (`Design: revised`), written against `52c848b4c` (`origin/main` `3cb726247` plus BF-1032's M1 and M2) |
| `128117904` | M1 (Builder `bf1029s2-m1`) | `ui/src/audio/speechModelPreload.ts` (section 3.1) and File 2 `ui/src/audio/__tests__/speechModelPreload.bf1029s2.test.ts` |
| `22f3b78f6` | M2 (Builder `bf1029s2-m2`) | `transformersStt.ts` (T-a and T-b) and File 1 `ui/src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts` |
| `4f6fc747f` | M3 (Builder `bf1029s2-m3`) | `ProfileChatTab.tsx` (P-a to P-d), File 3 `ui/src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx` and File 4 `ui/src/__tests__/voiceE2E.preload.bf1029s2.test.tsx` |
| `8816fdabc` | M4 (Builder `bf1029s2-m4`) | the documents: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair; the commit that went to review round 1 |
| `523b3c819` | M5 (the repair of F1; the orchestrator committed it) | `ProfileChatTab.tsx` (P-c as amended), Files 3 and 4 as amended, and the code blocks and tables of this prompt that the amendment changed (section 3.3's P-c, section 4's Counts and Files 3 and 4, section 6's row table, sections 8 and 14 and the `Revised by` line); the orchestrator's scripts copied the Architect's blocks and tables into this prompt and the tree, and its block verifier showed this prompt's blocks equal the tree's files; the red-first run is below |
| `3192335d2` | the merge of `origin/main` | `origin/main` `59093b6a7` (the merge of PR #2191, AD-1393 S3c of the other lane) merged into the branch after M5; no file under `ui/` changed |
| `130cea862` | M6 (Builder `bf1029s2-m6`) | the documents of the repair: the statements of this prompt that the amendment changed (sections 1, 2, 5, 6, 7, 9 to 13, 15 and 16), these notes, `DECISIONS.md`, `PROGRESS.md` and the ledger pair |
| `92da6cae7` | M7 (the repair of review round 2; the orchestrator) | three statements of this prompt that review round 2 found false (section 11's review item, section 12 item 4 and section 16's verified-anchors block) and these notes (the Review round 2 subsection and finding 10; finding 3 and the Departures updated) |
| `5d9defe28` | M8 (the amendment A4 after review round 3; the orchestrator applied the Architect's text) | the statements of this prompt about what a request, a preload or an arm creates, reads, loads, replaces and keeps (sections 2, 9, 11, 12 item 3 and 15, and the second `Revised by` line), `DECISIONS.md` and `PROGRESS.md` where they restate them, the ledger pair if its generator changes it, and these notes (the Review round 3 subsection, Departures item 11, findings 11 and 12) |
| the commit that carries these notes | M9 (the amendment A5 after review round 4; the orchestrator applied the Architect's text) | the statements of this prompt that review round 4 found false (section 2 item 4, section 9, section 11 property 2 and its review item, section 15 blind spot 6), the RUN 3 and RUN 4 lines of the Review round 3 subsection, the third `Revised by` line, and these notes (the Review round 4 subsection, Departures item 12, finding 13) |

At `4f6fc747f`, `git log --oneline origin/main..HEAD` listed the first four rows of this table; `origin/main` was `25c1238cc`, the merge of PR #2190 (BF-1032, the previous change of this lane), and was this change's first base. The first campaign (section 6) and the first whole-suite run are the orchestrator's, after M3 and before M4; their records are below. M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. `docs/development/roadmap.md` gets no row (section 12 item 4; finding 3).

After review round 1 (below) the repair added M5 and the merge. The second campaign and the second whole-suite run are the orchestrator's, on M5 and before M6; their records are below, and the second campaign's rows replace the first's. `origin/main` then moved to `59093b6a7` (the merge of PR #2191, AD-1393 S3c of the other lane; tree `b791e1713`) and was merged into the branch as `3192335d2`. The merge changed no file under `ui/`: its `ui` tree equals M5's (`3f30380a1`), and `origin/main`'s `ui` tree equals the first base's (`9b22752c4`), so every anchor of sections 1 to 5 and 16 still holds. It brought the other lane's `src/` and `tests/` files, trackers and prompt, and kept both sides of the tracker files (this change's entries above AD-1393 S3c's, the ledger pair regenerated). At the merge `git log --oneline origin/main..HEAD` lists seven commits: the six rows above it and the merge. M6 is the documents phase of the repair; `docs/development/roadmap.md` still gets no row. Review round 2 then returned three documentation findings, repaired in M7 (below); M7 changes no `ui` file either. Review round 3 returned four documentation findings, repaired by the amendment A4 in M8 (below); M8 changes no `ui` file either. Review round 4 returned five documentation findings, repaired by the amendment A5 in M9 (below); M9 changes no `ui` file either.

`git diff --name-only origin/main...HEAD` at `4f6fc747f` listed this prompt, `speechModelPreload.ts`, `transformersStt.ts`, `ProfileChatTab.tsx` and the four test files of section 4 (section 14 item 2; the documents commit added `PROGRESS.md`, `DECISIONS.md` and the ledger pair). At `4f6fc747f`, `git diff --stat origin/main HEAD -- src tests` printed nothing: `src/` and `tests/` (Python) were byte-identical to `origin/main`; at the merge `3192335d2` the same command prints nothing again (checked at M6, against the new `origin/main`). `git diff --numstat origin/main HEAD` over the production files printed `36 0` (the new module), `16 0` (`transformersStt.ts`) and `17 1` (`ProfileChatTab.tsx`; the removed line is the press's old local-branch test, which P-d replaces) at `4f6fc747f` (M3's figures). On the repaired tree `git diff --numstat 25c1238cce61 523b3c819 -- <the three production files>` prints `36 0`, `16 0` and `20 1`: `ProfileChatTab.tsx` gained three lines in P-c (the amended effect). The same numstat against the new `origin/main` prints `36 0`, `16 0` and `20 1` at the merge (checked at M6), and `git diff --name-status origin/main HEAD -- ui` there lists five added files (the module and the four test files) and two modified (`transformersStt.ts`, `ProfileChatTab.tsx`): no existing test file changed.

At `4f6fc747f` the code and the tests were the blocks of sections 3 and 4 byte for byte: the orchestrator's script `verify_blocks_bf1029s2.py --stage m3` applied T-a and T-b to the base `transformersStt.ts` and P-a to P-d to the base `ProfileChatTab.tsx`, took the module and the four test files from their code blocks, and the results equalled the tree's files exactly. Git blobs at `4f6fc747f`, first 12 hex digits (M3's figures): `speechModelPreload.ts` `6644796a83ae`, `transformersStt.ts` `9473c59e3417` (base `cb40bd47ce80`), `ProfileChatTab.tsx` `6b662977fb72` (base `ee7506cdd909`), File 2 `ea19d3609cdd`, File 1 `e1878ea97f91`, File 3 `09252f23b16d`, File 4 `ac2923b5dfc3`.

At M5 (`523b3c819`) the same script with `--stage m3` printed ALL BLOCKS VERIFIED: the amended P-c applied to the base `ProfileChatTab.tsx` and the amended Files 3 and 4 equal the tree's files, and the other blocks still do. Git blobs at `523b3c819`, first 12 hex digits (the same at the merge, which changed no `ui` file; read at M6 with `git rev-parse HEAD:<path>`): `speechModelPreload.ts` `6644796a83ae` and `transformersStt.ts` `9473c59e3417` (both unchanged since M3), `ProfileChatTab.tsx` `1424ac3578aa` (`6b662977fb72` at M3), File 2 `ea19d3609cdd` and File 1 `e1878ea97f91` (unchanged), File 3 `40d93e95760e` (`09252f23b16d` at M3) and File 4 `97413974d257` (`ac2923b5dfc3` at M3).

### Red first

Each file ran first on the tree before its production change, through the capped runner: the orchestrator's runs on a scratch export of the preceding commit with the new test files copied in, which the Builders' runs agreed with (their commit messages hold theirs). File 2's red run is the Builder's, on the base tree. Parts L, S and P are the commands of section 6. The M1 tree is `128117904` and the M2 tree `22f3b78f6`. The first table is of the first forms (M3); the amended cases (M5) have their own table after it.

| File | Tree it ran on | On that tree | Red, and why | Green there |
|---|---|---|---|---|
| File 2 (Part L) | the base | the file failed when it was loaded; no case ran | L1 to L4, for that one reason: the import `../speechModelPreload` cannot be resolved | none |
| File 1 (Part S) | the M1 tree (the new module present, `transformersStt.ts` unchanged; File 1 copied in) | 5 failed, 1 passed | S1, S2, S3, S4 and S6, each at its first assertion on the worker count after the request (`expected [] to have a length of 1 but got +0`): no loader is registered, so a request starts nothing | S5, a guard: a preload after a failed load does nothing |
| Files 3 and 4 | the M2 tree (`ProfileChatTab.tsx` unchanged; both files copied in) | 5 failed, 4 passed | P1, P2 and P3 (`expected "vi.fn()" to be called 1 times, but got 0 times`): the view never asks; each had held its premise first. C1 and C2 (`expected [] to have a length of 1 but got +0`): no worker exists after the call opens; C2 fails its own premise of one worker before the press | P4, P5, P6 and P7, guards: a chat with no call, a browser engine, an unhealthy in-browser engine and one without its backend ask for nothing |

At M3 section 4's Counts table held against these records: File 2 red on the base and File 1 on the M1 tree, each for the reason that table gave, with its guard S5 green there; Files 3 and 4 red on the M2 tree in their first forms (P1 to P7 and C1, C2), with P4 to P7 green. After the change each part passed whole at M3: Part L with the module (M1's commit message: 4 of 4), Part S after T-a and T-b (M2's: 6 of 6), Part P with File 4 after P-a to P-d (M3's: 9 of 9), and with Files 1 and 2 the four files together on the M3 tree (M3's: 19 of 19, then section 4's Counts). Section 4's Counts table is now the reference for which cases are guards and on which tree each file is red first: after the repair it names the candidate `8816fdabc` (M5) for Files 3 and 4.

The amended cases (M5, the repair of F1). The orchestrator's run on a scratch export of M4's commit `8816fdabc` (the code before the repair) with the amended Files 3 and 4 copied in, through the capped runner: the first command of section 8's M5 row (the two files), 3 failed and 9 passed.

| File | Tree it ran on | On that tree | Red, and why | Green there |
|---|---|---|---|---|
| Files 3 and 4 as amended | a scratch export of `8816fdabc` (M4's commit, the code before the repair) with the amended files copied in | 3 failed, 9 passed | P3 and P8 (`expected "vi.fn()" to not be called at all, but actually been called 1 times`): the view asks while the election is unanswered. C3 (`expected [ FakeWorker ] to have a length of +0 but got 1`): a worker starts while the lock answer is held | P1, P2, P4, P5, P6, P7, P9, C1 and C2, the guards of section 4's Counts. P9 (a takeover in flight) is green there too: the role `'claiming'` made `callPlaysElsewhere` true, so it pins the property rather than the repair |

On the repaired tree (M5) every case of the four new files passes (Counts, below).

### Counts on the built tree

**M1 to M3.** Each is the Builder's run at the milestone named (M2's commit message carries its count; M3's records that the folder runs passed, and the timeout below), except `npx tsc -b`, which the orchestrator also ran, with the same result. The tree of each run is in the table; the rows at `4f6fc747f` are M3's figures.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `128117904` (M1), `22f3b78f6` (M2) and `4f6fc747f` (M3) | exit 0 each time |
| M2's command | the `npx vitest run` of section 8's M2 row (Parts S and L and the seven existing test files that run the real speech module), at `22f3b78f6` | 9 files and 168 tests passed |
| M3's command, profile folder | `npx vitest run src/components/profile/__tests__` at `4f6fc747f` | 75 files and 950 tests passed |
| M3's command, audio folder | `npx vitest run src/audio/__tests__` at `4f6fc747f` | 55 files and 752 tests passed |
| M3's command, `src/__tests__` | `npx vitest run src/__tests__` at `4f6fc747f`, run as four disjoint parts by ordinal file-name order (183 test files) | 46 + 46 + 46 + 45 files and 451 + 380 + 334 + 561 tests passed |
| `?raw` scanners | the seven scanner files of section 5 and `voiceE2E.smoke` (the eight files together) at `4f6fc747f` | 202 tests passed |
| other users of the view | the seven test files outside those folders that mention `ProfileChatTab` or `CompactApp`, at `4f6fc747f` | 51 tests passed |

At M3 one unrelated case timed out at 5 s under host load in the first run of the second `src/__tests__` part (`IntentSurface.bf812.test.tsx`, "preserves a linked executable selected from the Git common root", a fixture that spawns git): alone the file passed 14 of 14 (that case 3.2 s), and the identical rerun of the part passed, with the 46 files and 380 tests above (finding 4).

**M5 (tree `523b3c819`).** The orchestrator's runs on the repaired tree:

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `523b3c819` | exit 0 |
| the four new files | the four test files of section 4 at `523b3c819` | 22 of 22 passed |
| the twelve files | the twelve test files that match the names of the seven `?raw` scanners and `voiceE2E.smoke` (and the other users of the view, chosen by name), at `523b3c819` | 255 tests passed |

Section 8's M5 row also lists a folder command (`npx vitest run src/components/profile/__tests__ src/__tests__ src/audio/__tests__`); it was not run as such at M5, and the whole UI suite on M5 (below) covers those folders (Departures, item 8).

### The whole UI suite

**On M5 (the repaired tree).** The orchestrator's run in this work tree on M5 (`523b3c819`), `npx vitest run --maxWorkers=2 --cache=false` through the capped runner, 10:00Z to 10:09Z on 2026-12-18 with no other gate running (commit charge 72.7% at the start): exit 0; 553 test files passed; 6,538 tests passed and 1 skipped (6,539 in all); 522.6 s in Vitest (524.4 s wall, `peakTreeMB` 1,694). It has 3 tests more than the first measurement below: the 3 cases the repair added (section 4's Counts), and the case that timed out in the first measurement (`IntentSurface.bf812`) passed. Against the previous change's measurement below, the difference is 4 files and 22 tests, which equals section 4's Counts. `src/` and `tests/` (Python) are not part of this suite. This is a measurement of this work tree, not the broad gate.

**The first measurement (M3's code commit).** The orchestrator's run in this work tree on the M3 code commit `4f6fc747f`, `npx vitest run --maxWorkers=2 --cache=false`, 719.3 s wall (`peakTreeMB` 1,760; 07:54Z to 08:06Z UTC on 2026-12-18, while another lane's broad gate held the host at about 85% commit charge): 553 files and 6,536 tests: 6,534 passed, 1 skipped, 1 failed (exit 1). The one failure is `src/__tests__/IntentSurface.bf812.test.tsx`, the case `preserves a linked executable selected from the Git common root` (a fixture that spawns git): it timed out at 5,011 ms against its 5,000 ms limit, the same case that timed out once in the M3 Builder's folder run (5,678 ms); the file passes alone (14 of 14, 25.7 s; that case 3.2 s in the Builder's run) and the identical rerun of that folder part passed. Nothing in this change touches that file or its fixture. The previous change measured 549 files and 6,517 tests (6,516 passed, 1 skipped, 0 failed) on this change's base `ui` tree; the difference (4 files and 19 tests) was section 4's Counts at M3 (19 cases in the first forms). At `4f6fc747f`, `src/` and `tests/` (Python) were byte-identical to `origin/main` (`git diff --stat origin/main HEAD -- src tests` printed nothing), so no failure of that run could come from a Python file. Section 14 item 3 now says: all M1 to M3 and M5 commands exit 0 and section 4's cases pass; report the whole-suite count measured at M3; M5 runs the focused folders, and the broad gate covers the rest. At M3 that run's exit 1 was the one load timeout above (the file passes alone, and the identical rerun of its folder part passed); the run on M5 exited 0. This was a measurement of this work tree, not the broad gate.

### Departures

At M4 there were two amendments, each of a sentence (items 1 and 2); neither changed a case, a row or a block. After review round 1 the contract was amended as a whole, and the later items (3 to 12) record that and the places where the orchestrator or this documents phase departs from the Architect's text.

1. **A statement of section 6's note that the campaign disproved (M4).** The note under the row table said "SP2 also fails L1's premise, and TS4 also fails S4 and S6." The first campaign (below) showed TS4 failing two cases, S1 (its named case) and S4, and S6 passing under TS4: S6 calls `_primeTransformersModel()` after the request, and that function reads the vessel itself, so S6 does not discriminate the preload's own read (S1's and S4's read counts do). The sentence was amended at M4 to "SP2 also fails L1's premise, and TS4 also fails S4." The first half was true but incomplete (SP2 fails all four cases of Part L: the table's last column shows 3 others) and stood as drafted. The amendment A1 then extended the sentence (TAB2, TAB3, TAB10 and TAB11), and at M6 it was rewritten from the second campaign's measurements: it has the form that item 7 gives.
2. **A statement of section 7 that File 3 disproves (M4).** Section 7's first bullet said Files 3 and 4 run the real view, registry and speech module, with doubles only at the worker, the tap and the network. File 4 does (with a mocked `voiceActivity` for the tap, the fake worker, a fetch stub and the other audio modules mocked as in `ProfileChatTab.bf1027.test.tsx`); File 3 runs the real view and the real registry with a loader written in the test and mocks `transformersStt` and `useCallSpeaker` (its header says so). The bullet said that from M4. No case, row or block depended on it. The sentence was superseded by the amendment A3 (its item 11 rewrote the bullet again): the bullet now names the real call-speaker hook in File 4, the child views both files mock and C3's Web Locks fake.
3. **The amendment A1 to A3 as a whole (the Architect's; listed because the contract changed after the build began).** After review round 1 (below) the Architect amended sections 1, 2, 3.3 (P-c), 4 (Counts and Files 3 and 4), 5, 6, 7, 8, 10, 11, 12, 13, 14, 15 and 16, as the `Revised by` line at the top of this prompt lists. A1 (F1) changed P-c, Files 3 and 4, section 4's Counts, section 6's rows, sections 8 and 14, and section 15 items 1 and 8; A2 (F2) changed section 2 items 2 and 4 and section 11 properties 2 and 4; A3 (F3) changed the rest. Cases and rows changed: P3 was rewritten, P8, P9 and C3 are new, TAB2 to TAB5 and TAB9 name `callOwnsPlayback`, and TAB10 to TAB13 are new (section 4's Counts and section 6 hold the counts). Since M5 the code and the tests are the amended blocks byte for byte (see "What was built").
4. **The F243 recording (the orchestrator's).** The Architect found that the conversation-mode arm effect also runs while the election is unanswered (it reads `callPlaysElsewhere`, which admits `'none'`; the mic arbiter's lease is per-document module state and grants synchronously, so it does not see other tabs; `conversationController.ts:365` starts a worker). That is BF-1027's code, unchanged here, and the Architect said to file it as a separate bug. The orchestrator recorded it as finding F243 on the aggregator issue #2034 (the next free number there; the highest was F242), because the filing policy's discovery budget allows no new issue (no issue closed since the last report). So where the Architect's new text said "filed as a separate bug" (section 10's new bullet) or "filed separately" (section 15 item 8), this prompt says "recorded as F243 on #2034".
5. **The DECISIONS wording (the orchestrator's; reason: F243).** The Architect's block for section 12 item 3 said "so a tab that loses the call starts no load". With F243 that is false for conversation mode (the arm effect's own start), so the block, in section 12 item 3 and in `DECISIONS.md` alike, said at M6 "so the preload starts no load in a tab that loses the call". The amendment A4 (item 11) changed that clause to "so the preload starts no load in a tab that does not yet play the call", because a tab that plays and later loses the call has loaded (section 2 item 3). The block is otherwise the Architect's, and the two copies are equal (the equality check prints OK).
6. **Parts L and S run again (the orchestrator's; a superset of what the Architect asked).** The Architect asked for Part P to be run again on the repaired tree and for Parts L and S to keep their campaign of record (section 6's second notes bullet and section 14 item 4 said so). The orchestrator ran all three parts on M5's export, so the campaign of record below is one run on one candidate; Parts L and S are unchanged and were killed again. Both statements now say that all three parts were run again (item 9).
7. **Section 6's note, rewritten from the measurements (M6).** After the amendment the note under the row table read "SP2 also fails L1's premise, TS4 also fails S4, TAB2 also fails P2's premise, and TAB3, TAB10 and TAB11 also fail P3." Checked against the second campaign's full log, the clause on TAB3 was wrong (P3 is TAB3's own named case; the run shows TAB3 failing P8 and P9 as well), and those on SP2 and TAB10 were incomplete (SP2 also fails L3 and L4, not only L1; TAB10 also fails P9, not only P3); those on TS4 (S4), TAB2 (P2) and TAB11 (P3) are as measured. The sentence now lists every row that fails other cases, each as measured: SP1 L4; SP2 L1, L3 and L4; TS1 S2, S3, S4 and S6; TS3 S6; TS4 S4; TAB1 P2, P3, P8 and P9; TAB2 P2; TAB3 P8 and P9; TAB4 P1, P6 and P7; TAB10 P3 and P9; TAB11 P3; every other row fails only its named case. Nothing else in section 6 changed.
8. **Section 8's M5 row, third command (the orchestrator's).** The M5 row lists a folder command for the work tree (`npx vitest run src/components/profile/__tests__ src/__tests__ src/audio/__tests__`). It was not run as such: the orchestrator ran the type check, the four new files and twelve other test files (Counts, above) and the whole UI suite, which covers those folders and every other. Section 14 item 3 says "M5 runs the focused folders, and the broad gate covers the rest".
9. **Edits of the orchestrator after the Builder's report (M6).** Three, none of which changes a case, a row, a block or a measurement: (a) section 2 item 3: the `localSttHealthy(voiceHealth)` bullet moved up to be the third condition, ahead of the note on a lost call, so that the list after "when all three hold" opens with the three conditions (the Architect's item 4 said the line stays where it was, which put the note between the second and the third condition); (b) section 5: the closing reference of the first block, "(next block)", is now a reference to section 3.3, P-c, because the next block is the factory mocks; (c) section 6's second notes bullet and section 14 item 4 say that all three parts were run again on the repaired tree (item 6).
10. **The repairs of review round 2 (the orchestrator's; M7).** Three statements of the Architect's A3 text are changed, each as the reviewer's smallest fix: section 11's review item on a repeated request (the Architect's item 17), section 16's "Verified for A1 to A3" block (item 28) and section 12 item 4's Bug Tracker sentence (item 21). The Review round 2 subsection has the reasons. No case, row, block or measurement changed.
11. **The amendment A4 after review round 3 (the Architect's; M8).** The Architect's brake decision after review round 3 (continue, with a fourth review round of this delta only) came with the amendment A4. It rewrites the statements of sections 2, 9, 11, 12 item 3 and 15 that say what a request, a preload or an arm creates, reads, loads, replaces or keeps, in the code's words or as references to section 2 item 4. Section 2 item 4 now states, once, that a new session takes `_knownModel` and that a read's model is compared with the current session's. A4 also changes `DECISIONS.md` and `PROGRESS.md` where they restate these statements, and adds a second `Revised by` line. The Review round 3 subsection has the enumeration and each statement's disposition. No case, row, block of section 3 or 4, count or measurement changed, and no `ui` file.
12. **The amendment A5 after review round 4 (the Architect's; M9).** The Architect's brake decision after review round 4 (rescope, with no fifth review round) came with the amendment A5. It deletes the statements review round 4 found false, or reduces each to a reference to section 2 item 4 or item 5, corrects the RUN 3 and RUN 4 lines of the Review round 3 subsection, and adds a third `Revised by` line. The Review round 4 subsection has the findings. Sections 3 to 6, `DECISIONS.md`, `PROGRESS.md` and the `ui` tree are unchanged.

At M4 nothing else departed: no case of section 4 and no row of section 6 had changed (section 4's Counts stayed true), no block of section 3 differed from the tree (see "What was built"), and the Architect's text of every other section stood as drafted; the closing remarks the orchestrator removed from the end of the file are listed under "Readings where this prompt was silent". Items 3 to 12 are the departures since review round 1. At M6 the Architect's 28 statement edits were applied as he wrote them, with the wordings that items 4 and 5 give and one label (Readings, M6); item 9 lists the orchestrator's three edits after the Builder's report, item 10 the three repairs of review round 2, item 11 the amendment A4 after review round 3, and item 12 the amendment A5 after review round 4.

### Review round 1 and its repair

Review round 1 (2026-12-18) read the first candidate, M4's commit `8816fdabc`, against the base `25c1238cc`. A fresh `Diff Reviewer` (model `gpt-6.1-sol`, 20.8 minutes) returned **REQUEST CHANGES, Size findings: 0**. Its report is not in the repository; the findings, with the reviewer's tags (severity, reach, regression, size):

- **F1 (P2, ordinary reach, regression: yes, size: no).** The preload started before the tab won the call's election. The call-speaker hook answers `'none'` until its lock callback runs (it joins in an effect, and a new seat starts as `'none'`), `mayPlayCallAudio` admits `'none'`, and `callLiveSync` delivers a call-open update to a second tab of the same browser, so that tab started a worker and then became `'elsewhere'`, with nothing to cancel the load. File 3's double hid the transition (P3 started at `'elsewhere'`). The orchestrator verified F1 by reading the code before it asked the Architect.
- **F2 (P3, ordinary reach, regression: yes, documentation, size: no).** The cost and capture statements were false: `_sessionBusy` counts pending jobs only, so a request whose read names another model replaces an idle session (S6 shows it), an armed capture with no pending job does not prevent it, a repeated request can replace, and the effect also runs on mount (the view's fetch runs once per mounted view and `agentId`).
- **F3 (P3, ordinary reach, regression: yes, documentation, size: no).** Five statements: the census of test files that run the real module missed `IntentSurface.audioRender.test.tsx:33` (`vi.importActual`); the e2e census missed `bf1029-speech-model-status.spec.ts:163-165` (local health; its thread has no call); File 4 also mocks `MeetingView` and `WorkspaceFilesRail`, which section 7 left out; undated counts remained (sections 2, 11 and 12 and `DECISIONS.md`); and the Bug Tracker sentence of section 12 item 4 was false (finding 3). The review brief's premise that `CompactApp` and `MobileShell` can be mounted together was also false (finding 9).

The Architect (a read-only consult, 14 minutes, Opus 5.5, 2026-12-18) confirmed all three, ruled that no Captain decision is needed and that no shared contract changed (no public signature, schema, event or config), so review round 2 re-reviews the delta, and wrote one amendment in three parts: A1 for F1 (section 3.3's P-c gate keys on the settled role, `callOwnsPlayback`: `'speaker'`, or `'unsupported'` without Web Locks; Files 3 and 4 gain P8, P9 and C3, and P3 runs the unanswered election first; sections 4, 6, 8, 14 and 15), A2 for F2 (section 2 items 2 and 4, section 11 properties 2 and 4) and A3 for F3 (the rest; the `Revised by` line at the top lists the sections). The orchestrator applied the code blocks and tables of the amendment with the repair's code and tests (M5), and the Builder `bf1029s2-m6` applied its statements (M6). The Architect also found one defect that is BF-1027's code and not this change's: the conversation-mode arm effect also runs while the election is unanswered. The orchestrator recorded it as F243 on #2034 and not as a new bug, and for that reason changed one clause of the Architect's DECISIONS block (Departures, items 4 and 5; finding 8).

The properties of the review brief that the reviewer found not holding unqualified, and how each was repaired:

| Property (the review brief's number) | The reviewer's result | Repair |
|---|---|---|
| 2 (what a preload does to a resident worker and to an armed capture) | no capture or tap and the error no-op held; the resident-worker and capture-independence claims failed (F2) | A2: section 2 item 4 and section 11 property 2 describe one current session, a replacement as an arm's read does it, the retiring worker's overlap and an unchanged capture registration |
| 4 (the effect's gate, dependencies and cost) | the gate and the dependencies held; the ownership and cost claims did not (F1, F2) | A1: the gate reads the settled role; A2: the cost statement |
| 7 (one session per document; cross-tab exclusivity) | same-document sharing held, subject to the replacement; cross-tab exclusivity failed during an unanswered election and is unavailable under `'unsupported'` (F1) | A1 (the settled role; the `'unsupported'` fallback is stated in sections 2, 13 and 15); A3 (the co-mount premise replaced) |
| 9 (test integrity) | the stated checks held; election coverage was insufficient (File 3's speaker double omitted the unanswered election) | A1: Files 3 and 4 as amended (P3 runs `'none'`, `'elsewhere'` and `'speaker'`; P8; P9; C3 with the real hook and BF-1027's Web Locks fake) |
| 10 (the documents) | did not fully hold: F2 and F3 named false prose (both document checks passed) | A2 and A3 |
| 11 (the enumeration) | did not hold as an enumeration: omissions (F3) | A3: sections 5, 7 and 16 |

The repair is two commits and a merge: M5 `523b3c819` (the code and the tests), the merge `3192335d2` of `origin/main`, and M6 `130cea862` (the documents). Review round 2 re-reviewed the delta (the candidate `130cea862`); its result and the repair it asked for are below.

### Review round 2 and its repair

Review round 2 (2026-12-18) read the delta of the repair against round 1's candidate `8816fdabc`: M5, the merge and M6, as the candidate `130cea862` (a read-only export of round 1's code with the amended Files 3 and 4 copied in was supplied for the red-first run). A fresh `Diff Reviewer` (model `gpt-6.1-sol`, 20.1 minutes, `BRIEF READ: 18245`) returned **REQUEST CHANGES, Size findings: 0**: three P3 findings, each ordinary reach, regression: yes (a documentation regression of the repair), size: no, verified by reading. Its report is not in the repository. It found F1 resolved in the code and the tests, and every property of the code and tests to hold: the amended P-c block applied to the base reproduces the file; the election transitions (join, an unanswered election, a granted or queued lock, an unavailable lock, a takeover and a rejected one, no Web Locks, call end and restart, a tab that wins and later loses) request exactly when section 2 item 3 says; in the red-first export P3 and P8 failed because the preload had been called once while the election was unanswered, C3 failed at `voiceE2E.preload.bf1029s2.test.tsx:274` with one real-chain worker while the coordinator still read `'none'` (3 failed, 9 passed, as recorded above), and P9 is green there as expected; the 21 `old` anchors each occur once; the UI delta is only the component and Files 3 and 4, so no shared contract changed; the merge's remerge diff names only the four tracker files, with this change's entry first; the DECISIONS check and the ledger check pass; the closing-keyword scan prints nothing. It found three statements still false, all in the Architect's A3 text:

- **R2-1.** Section 11's review item said a repeated request creates no worker while a session is current; `transformersStt.ts:497-502` replaces an idle current session when the read names another model, and S6 (File 1) expects it. M7 changed the item to name S4 and S6 with a condition on the configured model; review round 3 found that condition wrong (R3-1, below), and the amendment A4 replaced it.
- **R2-2.** Section 16's "Verified for A1 to A3" block said the hook's role snapshot is `'none'` when no call is live. The hook returns `speaker.role(null)` there (`useCallSpeaker.ts:20-23`), which is `'none'` with Web Locks and `'unsupported'` without them (`callSpeaker.ts:139-141`), and that is the premise of P2. The block now says so.
- **R2-3.** Section 12 item 4 and finding 3 said the Bug Tracker keeps a table only for bugs deliberately not fixed; its heading says so, but the BF-682 row is marked CLOSED (AD-1154) and BF-683 is Medium (`roadmap.md:1143-1144`). Both now describe the table as it is.

The orchestrator verified each by reading (`useCallSpeaker.ts:20-23`, `callSpeaker.ts:138-142`, `transformersStt.ts:497-502`, `roadmap.md:1139-1144`) and repaired them in M7, the commit that carries these notes, each as the reviewer's smallest fix, with a search of the contract's body for statements of the same kinds (a worker or session created or replaced by a request; the role when no call is live; the Bug Tracker). That search's patterns did not cover the arm's read, the memory statement or the universal quantifiers, and its conclusion, that no other occurrence existed, did not hold: review round 3 found further statements of the same family (below). No code, test, row, count or measurement changed, and no `ui` file.

### Review round 3 and its repair

Review round 3 (2026-12-18) read the delta of M7 against round 2's candidate `130cea862`, as the candidate `92da6cae7`. A fresh `Diff Reviewer` (model `gpt-6.1-sol`, 21.1 minutes, `BRIEF READ: 7864`) returned **REQUEST CHANGES, Size findings: 0**: four P3 findings, each of ordinary reach, all documentation. It found R2-2 and R2-3 resolved, sections 3, 4 and 6 byte-identical, the document checks passing, and no defect in the code or the tests (it executed probes of the frozen speech module and effect). Its report is not in the repository. Line numbers below are of the candidate `92da6cae7`.

- **R3-1 (regression: no; R2-1 incompletely repaired).** "The configured model is unchanged" is not the condition under which no worker is created. `_applyModelOutcome` compares the read's model with the current session's (`transformersStt.ts:491`), and a busy session keeps its model (`:497-499`). So after a switch that a pending job deferred, a later read that names the same configured model still replaces the idle session (the reviewer's probe: one additional worker).
- **R3-2 (regression: no).** Section 15 blind spot 7 said a model is loaded on every call open and the worker lives until the page unloads. The effect requests only under its three conditions (`ProfileChatTab.tsx:1048-1052`), a failed model is not reloaded (`transformersStt.ts:818`), and a replacement retires the previous worker (`:568-579`).
- **R3-3 (regression: no).** Section 2 item 5 said the arm "still makes its one read", and section 9 said it reads "on every arm". A newly armed capture starts or joins the read (`:867`, `:510`), and a repeated arm of an active capture returns before it (`:839`).
- **R3-4 (regression: yes).** M7's account of its search said that the three repaired sentences were the only occurrences and that no other false statement existed. The reviewer's enumeration found more (R3-2, R3-3).

The Architect (a read-only brake consult, Opus 5.5, 2026-12-18) confirmed all four and found no Captain condition and no change to a shared contract. He judged that the design holds (rounds 2 and 3 found no defect in the code or the tests) and that the findings repeat because the contract restates the speech module's lifecycle in many places. He decided to continue, with a fourth review round of the amendment's delta only. The amendment A4 states the lifecycle once, in section 2 item 4, and rewrites the statements of the family that his enumeration judged false (listed below). His enumeration also found two errors in section 2 item 4 itself, which the reviewer had accepted: a new session takes `_knownModel` (`:204`, `:819`), the model this page's last read named, not the remembered model, so on a fresh page it posts no `init` until the read answers; and the comparison rule was not stated.

The enumeration (run on `92da6cae7`; the line filter keeps sections 0 to 2 and 9 to 15, outside the code blocks of sections 3 and 4):

    RUN 1: grep -n -i -E "creat|start|\bread|load|replac|keep|kept|free|retir|resident|reload|join|lives|warm" <contract> | grep -E "^([1-9]|[1-7][0-9]):|^(13[7-9][0-9]|14[0-9][0-9]|150[0-9]|151[0-3]):"   (86 lines)
    RUN 2: grep -n -i -E "\bevery\b|\bonly\b|\bnever\b|\balways\b|\bnone\b|no new|exactly|at most|on each|\bonce\b" <contract> | <the same filter>   (72 lines)
    RUN 3: grep -n -i -E "creat|starts? (a|one|no|nothing)|reads? (the|one|again)|replac(es|ed) (an|a|the) (idle|current|session|worker)|resident|reload|joins?|on every|only occurrence|no other false|lives until" <contract> | grep -E "^(16[1-9][0-9]|17[0-9][0-9]|18[0-4][0-9]):"   (39 lines, these notes)
    RUN 4: RUN 1's first grep, then grep -c -E "^(126[7-9]|12[7-9][0-9]|13[0-3][0-9]|134[0-4]|151[4-9]|15[2-9][0-9]|160[0-9]|1610):" (sections 5, 6 and 16): 44 (9, 13 and 22); RUN 1's first grep, then grep -c -E "^(1[2-5][0-9][0-9]|160[0-9]|161[01]):" (lines 1200 to 1611): 107; and PROGRESS.md's top entry (counts corrected by A5, review round 4)
    How a worker ends: _retireSession( at transformersStt.ts:558 (replacement) and :889 (terminate); .terminate() at :576 (the retire timer), :708 (_failWorker) and :246 (_resetTransformersStt, a test seam)

Changed by A4 (each checked against the code): 62, 63, 65, 66, 68, 69 (section 2 items 4 and 5); 78 (the rejected cancel; F243); 1373, 1374 (section 9); 1391, 1395, 1405 (section 11); 1433, 1435 (section 12 item 3 and DECISIONS.md); 1497, 1509, 1510, 1511 (section 15); 1735, 1739, 1788 (these notes); PROGRESS.md:5. Every other hit holds: the problem statements of section 1 at the base, the registry, the gate and role statements, the rejected alternatives, the Captain's live check (its scenario changes no model), section 16's dated anchors, and the history in these notes, each labelled with its tree.

### Review round 4 and its repair

Review round 4 (2026-12-18) read the delta of M8 against round 3's candidate `92da6cae7`, as the candidate `5d9defe28`. A fresh `Diff Reviewer` (model `gpt-6.1-sol`, 19.4 minutes, `BRIEF READ: 10504`) returned **REQUEST CHANGES, Size findings: 0**: five P3 findings, all documentation; R4-5 is injected-only, the other four of ordinary reach. The reviewer reported that A4's other corrections held under its probes, that sections 3, 4 and 6 were byte-identical and the `ui` tree unchanged, and that the DECISIONS equality, the ledger, the line endings and the ASCII checks passed; it did not re-review the code or the tests. Its report is not in the repository. Line numbers below are of the candidate `5d9defe28`.

- **R4-1 (regression: no).** Section 9 (line 1374) said that after a preload an arm creates a worker or posts an `init` only in the two cases of section 2 item 5, without item 5's condition that the preload has posted its model's `init`. The reviewer's probe: on a fresh page, an arm joined the preload's read and queued an utterance, and the read's outcome then posted the `init` (`transformersStt.ts:472-477`).
- **R4-2 (regression: no).** Section 15 blind spot 6 (line 1511) said a change made after the preload is picked up by the read a later arm starts or joins. A join returns the read in flight (`:510`). The reviewer's probe: a join started no read and the earlier model stayed resident; a fresh read loaded the changed model.
- **R4-3 (regression: no).** Section 2 item 4 (line 64) and section 11 property 2 (line 1396) said the retiring worker overlaps the new one until its delayed terminate. The worker handles `shutdown` by disposing its model and closing itself (`transformersWorker.ts:162-169`); `_retireSession` sets a 250 ms timer that calls `terminate()` (`transformersStt.ts:574-577`).
- **R4-4 (regression: yes).** The RUN 3 and RUN 4 lines of the Review round 3 subsection gave false counts. A5 corrects them in place.
- **R4-5 (injected-only; regression: no).** Section 2 item 4's two-worker sentence (line 64). The reviewer's probe, after a test-controlled teardown: with a job pending when the read's outcome was applied, one worker was added (`_sessionBusy`, `:497-499`).

R4-1, R4-2, R4-3 and R4-5 are in lines the Review round 3 subsection lists as changed by A4.

The Architect (a read-only brake consult, Opus 5.5, 2026-12-18) confirmed all five and found no Captain condition. He judged that the design holds (round 4 found no defect in the code or the tests) and decided rescope with no fifth review round: the amendment A5 deletes the statements the findings name, or reduces each to a reference to section 2 item 4 or item 5, rather than qualifying them, and replaces the false counts with the commands' output. R4-5's sentence is deleted with R4-3's, so nothing is recorded for it on #2034.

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

The orchestrator (M3 and M4):

- The red-first runs used a scratch export of the preceding commit with the new test files copied in (File 2's red run is the Builder's, on the base tree).
- The first whole-suite run and the first campaign are the orchestrator's, after M3 and before the documents (M4); section 8's M3 row lists the whole-suite run among M3's commands.
- Before this phase the orchestrator removed the Architect's closing remarks from the end of this prompt (the `----` line, one sentence about the Architect's own memory note and a `Sources:` list that repeats section 15's two links; the previous change's contract has no such tail). M4's documents commit carries that removal with the first form of these notes.

M5 (the repair of F1; the orchestrator's):

- The red-first run for the amended cases used a scratch export of `8816fdabc` with the amended Files 3 and 4 copied in (section 8's M5 row).
- The second whole-suite run and the second campaign are the orchestrator's, after M5 and before these documents.
- The merge of `origin/main` was made after M5 and before these documents; it changed no `ui` file.

M6 (these documents; Builder `bf1029s2-m6`):

- The line numbers in the Architect's statement edits (`:33`, `:1158`, ...) are of the contract before M5; each `old` was found by its quoted text.
- An `old` with an ellipsis (items 8 and 9) names a line by its start and its end: the line was found by its start, its end was checked, and the whole line was replaced. In the Architect's file a backtick inside a code span is written with a backslash; it is a plain backtick here.
- Item 4 replaced from the line `3. **Trigger.**` through `this tab plays it (BF-1027);` and kept the line after it, as the item says; the orchestrator then moved that `localSttHealthy(voiceHealth)` bullet up to be the third condition, ahead of the note on a lost call (Departures, item 9).
- Item 7's two bullets follow the last bullet of section 2's rejected list; item 12's bullet follows the third bullet of section 10's "Considered and left"; item 26's blind spot follows blind spot 7. Item 28's two blocks sit before the heading of the Builder verify-first steps, written as lines without code fences, as the Architect gave them. The second block's heading carries the candidate label of the first (`8816fdab`), because two of its findings (`callOwnsPlayback` with 0 hits, `requestSpeechModelPreload()` at `:1048`) are that tree's, before the repair.
- Item 8's closing reference "(next block)" was the Architect's wording; the next block is the factory mocks, so the orchestrator changed it to a reference to section 3.3, P-c (Departures, item 9).
- Section 9's "Conversation mode" bullet said the arm runs "in the tab that plays the call", the role that the amendment corrects in section 1 item 2. The enumeration of the statements that restate an amended fact found it, and it now says what section 1 item 2 says. It is the one statement outside the 28 items that was changed to follow the amendment.
- Section 6's note was rewritten as a complete list of the rows that fail other cases (Departures, item 7), not as a minimal correction of its wrong and incomplete clauses.
- `PROGRESS.md`: only the Cause, Change and Tests bullets of the top entry changed (the settled-role gate, a session instead of a worker, the whole suite passing, one clause for the review); the heading, "The Captain sees", "Remaining on #1964" and "Contract" are as they were.

M7 (the repair of review round 2; the orchestrator):

- Each of the three findings was read against the code or the document before it was repaired (`useCallSpeaker.ts:20-23`, `callSpeaker.ts:138-142`, `transformersStt.ts:497-502`, `roadmap.md:1139-1144`), as findings of a subagent are hypotheses.
- The search for statements of the same kinds ran over the whole contract with `grep`: a request that creates, starts or replaces a worker or a session; the role when no call is live; the Bug Tracker table. Its patterns did not cover the arm's read, the memory statement or the universal quantifiers, and its conclusion that it found no other false statement did not hold (review round 3, R3-4); the Architect's enumeration under "Review round 3 and its repair" replaces it.
- The repairs are made with the `edit` tool in this prompt only; `DECISIONS.md`, `PROGRESS.md` and the ledger pair are as at M6 (the equality check and the ledger check were run again).

### Campaign of record

The orchestrator's campaign of record (section 6's rules), run in full on the repaired tree: **21 of 21 rows killed by the case each row names; 0 restore failures.**

- **Candidate.** `523b3c81916736da4950a4e6c22b86c8ac9a8e00` (tree `2d84a258d6702dbf270c24dabacb29522d422208`; `ui` tree `3f30380a16af66b9ddfd5cee03d01634d4aa5fcb`, the same as the merge commit's), M5's commit, exported by `git archive` of `ui/` to a scratch directory (1,055 files; `node_modules` a junction into the build work tree's install), run through the capped runner one command at a time, on 2026-12-18 from 10:09:39Z to 10:12:22Z. The change's base at the run was `origin/main` `25c1238cce61fa7f73e07513876a3024defa2b54` (tree `6405b8a1bc1c6ecb042b1a546477a25f989dd6e7`; `ui` tree `9b22752c43f95fbacfda632f19de8439311cad8e`); `origin/main` is now `59093b6a7c6f1b1650fbcc3e12258cf6bde9d8a9` (tree `b791e17138e6b9cd36671756e8042d56c0ce5343`) with the same `ui` tree. The commit that carries these notes changes no `ui` file.
- **Commands (section 6).** Each part is a one-file Vitest command (`--maxWorkers=2 --cache=false`) naming the file section 6 gives: Part L is `speechModelPreload.bf1029s2.test.ts`, Part S is `transformersStt.preload.bf1029s2.test.ts` and Part P is `ProfileChatTab.preload.bf1029s2.test.tsx`. Baselines (no edit): Part L 4 passed (4.4 s), Part S 6 passed (2.4 s) and Part P 9 passed (6.1 s).
- **Rows.** Each `old` occurs exactly once in its file's blob at the candidate (the spec generator `make_mut_spec_bf1029s2.py` checked that, and that each named case has its name in its test source at the candidate, before it wrote the spec; rows that share an `old`: TAB2 to TAB4, TAB5 with TAB9 and TAB10, TAB6 and TAB7, TAB11 to TAB13). Each row applied its edit to the export, ran the command and restored the file (0 restore failures). Rows per mutated file: `speechModelPreload.ts` 4, `transformersStt.ts` 4 and `ProfileChatTab.tsx` 13.
- **sha256 of the three mutated production files in the export** (working-tree line endings; each restored after every row): `speechModelPreload.ts` `bfd66ffcac22211ffbec6df0bf811b29161223ad01c6c9180232a07cef940f26` (blob `6644796a83ae`), `transformersStt.ts` `fa03668e7d60dddfc522b123595ffe234956a9b646281b93d67f4f7e380ba734` (blob `9473c59e3417`) and `ProfileChatTab.tsx` `8ff7daf790f6c212efd38351c853906c6ec49395a01beadef4a1792956c277b6` (blob `1424ac3578aa`). The files of this work tree at `523b3c819` hash the same (`Get-FileHash`, checked at M6 on the merge, which changed no `ui` file).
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
| TAB1 | ProfileChatTab.tsx | P1 | 5 failed, 4 passed | 4 |
| TAB2 | ProfileChatTab.tsx | P4 | 2 failed, 7 passed | 1 |
| TAB3 | ProfileChatTab.tsx | P3 | 3 failed, 6 passed | 2 |
| TAB4 | ProfileChatTab.tsx | P5 | 4 failed, 5 passed | 3 |
| TAB5 | ProfileChatTab.tsx | P1 | 1 failed, 8 passed | 0 |
| TAB6 | ProfileChatTab.tsx | P6 | 1 failed, 8 passed | 0 |
| TAB7 | ProfileChatTab.tsx | P7 | 1 failed, 8 passed | 0 |
| TAB8 | ProfileChatTab.tsx | P5 | 1 failed, 8 passed | 0 |
| TAB9 | ProfileChatTab.tsx | P2 | 1 failed, 8 passed | 0 |
| TAB10 | ProfileChatTab.tsx | P8 | 3 failed, 6 passed | 2 |
| TAB11 | ProfileChatTab.tsx | P8 | 2 failed, 7 passed | 1 |
| TAB12 | ProfileChatTab.tsx | P2 | 1 failed, 8 passed | 0 |
| TAB13 | ProfileChatTab.tsx | P9 | 1 failed, 8 passed | 0 |

The harness's closing lines for the run:

```
baselines: L: Tests  4 passed (4) (4.4 s); P: Tests  9 passed (9) (6.1 s); S: Tests  6 passed (6) (2.4 s); rows: 21; restore failures: 0
rows per mutated file: ProfileChatTab.tsx: 13; speechModelPreload.ts: 4; transformersStt.ts: 4
```

As in the first campaign, TS4's one other failure is S4 (S6 passes under it: Departures, item 1), and SP2 fails all four cases of Part L; section 6's note lists every row's other failing cases (Departures, item 7).

**The first campaign (M4's record, superseded).** On the first candidate, M3's commit `4f6fc747ff72088fdb409d7996b600e16d4637cd` (tree `c175ff23cd02b373cae92dcd86c139f7da80d6bb`; `ui` tree `76e354b4e5b1375b7da4df95e7f36dce7d025e9c`), the same harness killed 17 of 17 rows with 0 restore failures; baselines: Part L 4 passed, Part S 6 passed and Part P 7 passed. Its Part L and Part S rows (SP1 to SP4 and TS1 to TS4) have the same `old` and the same result as in the second campaign; its Part P rows TAB1 to TAB9 are superseded, because P-c's text changed (TAB2 to TAB5 and TAB9 name `callOwnsPlayback` now).

### Findings recorded

1. **Anchors and mock counts at the base.** Sections 5 and 16 are dated 2026-12-17 and cite lines of `52c848b4c`. This change's base `origin/main` has the same `ui` tree as that commit (`git rev-parse 52c848b4c:ui` and `git rev-parse origin/main:ui` both print `9b22752c43f95fbacfda632f19de8439311cad8e`; at M6 `origin/main` is `59093b6a7` and its `ui` tree is still that one), so every anchor holds as written. The factory-mock counts of section 5 (27 test files mock `transformersStt`, 20 mock `voiceActivity`, none mocks `speechModelPreload`) were re-counted at the base with `git grep -l` and hold, as does its "0 hits" for the new names; they are the base's figures. At `4f6fc747f` the same counts were 28 (`transformersStt`), 22 (`voiceActivity`) and, for `useCallSpeaker`, 1 where section 5 says 0: the difference is this change's own test files (File 3 mocks `transformersStt` and `useCallSpeaker`; Files 1 and 4 mock `voiceActivity`); `transformersSttStatus` and `speechModelPreload` stay at 0, and no existing test file changed (`git diff --name-only origin/main...HEAD` listed none). Re-counted at M6, on M5 (`523b3c819`) and on the merge, with `git grep -l -E` of section 5's pattern `vi\.mock\(['"][./]*(audio/)?<name>['"]` over `ui/src`, once per name: M5 changes none of the counts (28, 22 and 1 for `transformersStt`, `voiceActivity` and `useCallSpeaker`; 0 for `transformersSttStatus` and `speechModelPreload`), and the merge changes none. The line numbers that sections 1 to 5 and 16 cite are the base's, and this change's own edits move them (finding 2 gives the built tree's for `ProfileChatTab.tsx`).
2. **The merged form of the press.** After P-d the press's local branch reads `localSttHealthy(voiceHealth)`; `isLocalEngine` and `whisperHealthy` are still read in the unhealthy branch, so nothing became unused (`git grep -c "whisperHealthy" -- ui/src/components/profile/ProfileChatTab.tsx` prints 2: section 8's leftovers check). `localSttHealthy` is `isLocalEngine && whisperHealthy` term for term. Line numbers of `4f6fc747f` (M3's figures): the helper is at `ProfileChatTab.tsx:219`, the P-c effect at `:1046-1049`, the press's local branch at `:3239` and the unhealthy branch at `:3256`. At M5 (`523b3c819`; the same at the merge): the helper is at `:219`, the P-c effect at `:1048-1052` (`callOwnsPlayback` at `:1048`), the press's local branch at `:3242` and the unhealthy branch at `:3259`, and the `whisperHealthy` count is still 2. Section 11 asks the reviewer to check property 5 (the press's local branch behaves exactly as before) against this merged form: recorded here as a point for the review, not a finding.
3. **Section 12 item 4's Bug Tracker sentence.** Section 12 item 4 as drafted said the Bug Tracker table of `docs/development/roadmap.md` stops at BF-927. It does not: under `## Bug Tracker` (line 1131) the table holds only BF-682 and BF-683 (lines 1143 and 1144), and BF-927 occurs in the roadmap only at line 730, in an AD-753 row; the previous change found the same (finding 3 of its Build notes, `prompts/bf-1032-vad-tap-loop-stop.md`). The review reported the same (F3), and the amendment A3 (its item 21) corrected the sentence to say that the Bug Tracker keeps a table only for bugs filed but deliberately not fixed (BF-682 and BF-683). Review round 2 found that false too (R2-3): the table is headed "Open, filed but deliberately not fixed", but its BF-682 row is marked CLOSED (AD-1154) and BF-683 is Medium. The sentence now says that the Bug Tracker sends bugs to GitHub issues, that its table holds those two rows (BF-682 marked CLOSED by AD-1154, and BF-683), and that this slice is a fix whose issue is the record. The conclusion stands (no row is added) and nothing in the roadmap was changed; the merge does not touch `docs/development/roadmap.md`, and `## Bug Tracker`, BF-682 and BF-683 are still at lines 1131, 1143 and 1144 there.
4. **A load timeout, recorded as an observation.** The unrelated timeout of `IntentSurface.bf812.test.tsx` (a fixture that spawns git) in the M3 Builder's folder run, and the same case in the first whole-suite run (both described above), is an observation, not a finding about this change: the file passes alone, the identical rerun of the folder part passed, and this change touches neither the file nor its fixture. It did not recur in the whole-suite run on M5: the case passed.
5. **A statement of section 6's note that the campaign disproved.** "TS4 also fails S4 and S6" was wrong: S6 passes under TS4 (Departures, item 1, and the table above; the second campaign shows the same). The sentence was amended at M4; no row changed, and the note was rewritten again at M6 (Departures, item 7).
6. **Section 7 and File 3 (superseded by the amendment A3).** At M4 section 7 said Files 3 and 4 run the real view, registry and speech module, with doubles only at the worker, the tap and the network. File 4 runs the real view, registry and speech module with the fake worker and a mocked `voiceActivity`; File 3 (its header says so) runs the real view and the real registry with a loader written in the test, and mocks `transformersStt` and `useCallSpeaker`. Both also mock the other audio and view modules, as `ProfileChatTab.bf1027.test.tsx` does. Recorded and amended at M4 (Departures, item 2); the amendment A3 (its item 11) then rewrote the bullet again: it now says what each file runs, including the real call-speaker hook in File 4, the child views both files mock and C3's Web Locks fake. No case or row depends on it.
7. **The review's three findings.** Review round 1 returned F1, F2 and F3 on M4's commit; they and their repair are under "Review round 1 and its repair".
8. **F243: the conversation-mode arm effect also runs while the election is unanswered.** The arm effect's meeting branch reads `callPlaysElsewhere`, which admits `'none'`, and the mic arbiter's lease is per-document module state, so a tab that then loses the call arms for that window and starts a worker (`conversationController.ts:365`) that stays (BF-320). It is BF-1027's code, unchanged here: recorded as F243 on #2034 by the orchestrator; the Architect had said to file a separate bug (Departures, item 4; section 10; section 15, item 8).
9. **The review brief's co-mount premise was false.** The brief of review round 1 and section 11 asked the reviewer to check "two views in one document showing the same call (the `CompactApp` and `MobileShell` mounts)". Production mounts exactly one root per document: `main.tsx:34-53` renders `CompactApp`, `MobileShell` or `App` by one ternary, and `<ProfileChatTab` occurs at `CompactApp.tsx:253`, `MobileShell.tsx:261` and `AgentProfilePanel.tsx:875` (`<AgentProfilePanel` only at `App.tsx:135`). Section 11's item is replaced by the amendment A3 (its item 17), and section 15's fifth blind spot now speaks of the one mounted view or a hypothetical second instance (its item 25).
10. **Review round 2's three findings (R2-1 to R2-3).** Review round 2 returned three false statements in the Architect's A3 text (a repeated request creates no worker; the role when no call is live; the Bug Tracker table); they and their repair are under "Review round 2 and its repair". Nothing in the code or the tests was found wanting.
11. **Review round 3's four findings (R3-1 to R3-4).** They, the Architect's enumeration and the amendment A4 are under "Review round 3 and its repair".
12. **Two code comments of the same family, not repaired.** `transformersStt.ts:812-813`, this change's comment on `_preloadModel` (also in section 3.2's block), says "a model the vessel names since the last read replaces an idle worker now". `:833-834`, BF-1011's comment on the arm, says an idle worker "is retired and replaced when it changed". The code compares the read's model with the current session's (`:491`). These are comments only, with no behaviour; changing the frozen code would reopen the code review and the campaign for a comment. Recorded on the aggregator #2034 by the orchestrator as F244 (`issuecomment-7839774063`).
13. **Review round 4's five findings (R4-1 to R4-5).** They and the amendment A5 are under "Review round 4 and its repair".
