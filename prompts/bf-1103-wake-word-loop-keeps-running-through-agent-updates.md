# BF-1103 -- the wake-word loop no longer restarts when the store replaces its agents map, and a start overtaken by a stop arms nothing (#2034 F260)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Status:** ready to build after BF-1102's merge. The blocks are written against the blobs in §15, at tree `44cb8bbf0388a6221c3781414af6c34840f69333` (`origin/main` `0ed2fc4a4` plus BF-1102's candidate, which changes none of this change's files). If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code.
**Estimated tests:** §4 (8 new cases in 2 new files; one added line in the engage mock).
**Save as:** `prompts/bf-1103-wake-word-loop-keeps-running-through-agent-updates.md`

## 0. Scope

**In scope (UI only):**
- the loop's trigger list becomes a value set on the running loop (`setWakeWordAgentTriggers`);
- IntentSurface starts and stops the loop on `wakeWordEnabled` only, and hands it the agents' wake phrases from a second effect;
- a start that a teardown overtook during its device probe or its model probe returns without arming.

Files: `ui/src/audio/wakeWord.ts`, `ui/src/components/IntentSurface.tsx`, `ui/src/__tests__/IntentSurface.engage.test.tsx` (one line), two new test files.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `speechInput.ts`, `speechRecognitionArbiter.ts`, `WakeWordIndicator.tsx`, `useStore.ts`;
- #2034 F261 and F262 (the next wave), F254, F257, and §9's W5.

## 1. Problem (anchors in tree `44cb8bbf0`)

1. **The restart.** The effect that runs the loop (`IntentSurface.tsx:260-317`) depends on `[wakeWordEnabled, agentsMap]` (`:317`). Its cleanup calls `stopWakeWordLoop()` (`:315`).
   - The store replaces its agents Map on `state_snapshot` (`useStore.ts:3443`), `agent_state` (`:3647`, `:3676`), `trust_update` (`:3685`, `:3690`) and `node_start` (`:3744`, `:3748`). The last three keep each agent's other fields (`:3650-3655`, `:3688`, `:3747`).
   - Each replacement stops the loop and starts it again.
   - The teardown clears a command being captured without `onWake` (`wakeWord.ts:622-648`).
   - `_setState('off')` hides the indicator (`WakeWordIndicator.tsx:57-59`).
   - The new start probes again with `HEAD` requests (`wakeWord.ts:322`) and announces `fallback-armed` with `onnx_load_failed` (`:259`).
2. **The race.** Before its first await, `startWakeWordLoop` sets `_onWake`, `_options` and the subscriptions, and leaves the state `off` (`:177-208`). It then awaits the device probe (`:231`) and the model probe (`:247`).
   - A stop during those awaits tears the loop down (`:273-275`).
   - The start then resumes at `:256-268` with no check: it announces `fallback-armed` and starts a recognition with `_onWake` null (`:561`) and no holder subscription.
   - If a new start ran in between, both starts open a recognition, and the second replaces the first (`speechInput.ts:97-101`).

## 2. Solution (where another section restates a rule, this section governs)

1. **The trigger list is a value of the running loop.** `setWakeWordAgentTriggers(triggers)` replaces `_options.agentTriggers` and changes nothing else.
   - A command captured after a static wake phrase is routed at its commit with the list current then (`_buildAgentsMap`, `wakeWord.ts:594-605`).
   - An empty list leaves the static phrases only.
   - `startWakeWordLoop` sets the list from its options; the teardown clears it (`:648`).
2. **IntentSurface.**
   - The loop's effect depends on `[wakeWordEnabled]` and calls `startWakeWordLoop(onWake)`.
   - A second effect, declared after it, depends on `[wakeWordEnabled, agentsMap]`. It returns while the toggle is off; otherwise it calls the setter with the list derived as before (AD-718c E6).
   - It runs on each replacement of the Map; the setter is idempotent and restarts nothing.
   - Declaration order: in the commit that turns the toggle on, the start's synchronous part runs first, then the setter.
3. **A start overtaken by a teardown.** The start keeps its own `AbortController`, which the teardown aborts (`:639-641`). After the device probe's await and after the model probe, the start returns if that controller is aborted.

**Rejected:**
- A serialized trigger key from a store selector: the setter is still needed, and the key saves only an idempotent call.
- Reading the list at start only: the list would go stale for the loop's life.
- `useEffectEvent`: it replaces only the read at start.
- Restarting on a change of content: a change would still drop a capture.
- A generation counter: the controller exists already.
- Making a second start a no-op while one is pending: it changes the path that ends off with a reason (`:213-220`); considered, deferred.

*Decided by the Architect within the delegated envelope:* no control is weakened; a stale start no longer opens the microphone.

## 3. The change

### 3.1 `ui/src/audio/wakeWord.ts`

**WW-E1** (`:161-168`)

SEARCH:
```ts
export function onWakeWordState(
  fn: (state: WakeWordState, detail?: WakeWordStateDetail) => void,
): () => void {
  _stateListeners.add(fn);
  return () => {
    _stateListeners.delete(fn);
  };
}
```
REPLACE:
```ts
export function onWakeWordState(
  fn: (state: WakeWordState, detail?: WakeWordStateDetail) => void,
): () => void {
  _stateListeners.add(fn);
  return () => {
    _stateListeners.delete(fn);
  };
}

/** BF-1103 (#2034 F260): replace the per-agent wake triggers (AD-718c) the loop matches, without restarting its
 *  recognition. A command captured after a static wake phrase is routed at its commit with the list current then. An
 *  empty list leaves the static wake phrases only. `startWakeWordLoop` sets the list from its options, and the loop's
 *  teardown clears it. */
export function setWakeWordAgentTriggers(triggers: ReadonlyArray<AgentTrigger>): void {
  _options = { ..._options, agentTriggers: triggers };
}
```

**WW-E2** (`:180-182`)

SEARCH:
```ts
  _onWake = onWake;
  _options = opts;
  _abortController = new AbortController();
```
REPLACE:
```ts
  _onWake = onWake;
  _options = opts;
  // BF-1103 (#2034 F260): this start's own controller. The teardown aborts it, so a start that resumes from an await
  // after a teardown returns without arming.
  const controller = new AbortController();
  _abortController = controller;
```

**WW-E3** (`:231-232`)

SEARCH:
```ts
      const devices = await mediaDevices.enumerateDevices();
      const hasAudioInput = devices.some((d) => d.kind === 'audioinput');
```
REPLACE:
```ts
      const devices = await mediaDevices.enumerateDevices();
      if (controller.signal.aborted) return; // BF-1103 (#2034 F260): a teardown ran during the device probe
      const hasAudioInput = devices.some((d) => d.kind === 'audioinput');
```

**WW-E4** (`:253-256`)

SEARCH:
```ts
    onnxLoaded = false;
  }

  if (onnxLoaded) {
```
REPLACE:
```ts
    onnxLoaded = false;
  }
  if (controller.signal.aborted) return; // BF-1103 (#2034 F260): a teardown ran during the model probe

  if (onnxLoaded) {
```

### 3.2 `ui/src/components/IntentSurface.tsx`

**IS-E1** (`:22-27`)

SEARCH:
```ts
import {
  startWakeWordLoop,
  stopWakeWordLoop,
  getWakeWordState,
  _cancelCurrentCapture,
} from '../audio/wakeWord';
```
REPLACE:
```ts
import {
  startWakeWordLoop,
  stopWakeWordLoop,
  setWakeWordAgentTriggers,
  getWakeWordState,
  _cancelCurrentCapture,
} from '../audio/wakeWord';
```

**IS-E2** (`:257-275`)

SEARCH:
```ts
  /* ── AD-705: wake-word loop single-owner mount.
     Off by default; Captain explicitly opts in via DecisionSurface toggle.
     The loop posts routed transcripts back through the standard chat path. */
  useEffect(() => {
    if (!wakeWordEnabled) return;
    let cancelled = false;
    // AD-718c E6: collect per-agent wake phrases from the live store map.
    // Empty / missing wake_phrase fields are skipped, so no trigger is
    // registered when an agent has not authored one.
    const agentTriggers = Array.from(agentsMap.values())
      .filter((a) => {
        const wp = a.voice_profile?.wake_phrase;
        return typeof wp === 'string' && wp.length > 0;
      })
      .map((a) => ({
        callsign: a.callsign,
        phrase: a.voice_profile!.wake_phrase!,
      }));
    const onWake = (routed: { surface: 'system' | 'agent'; agentCallsign?: string; cleanedText: string }): void => {
```
REPLACE:
```ts
  /* ── AD-705: wake-word loop single-owner mount.
     Off by default; Captain explicitly opts in via DecisionSurface toggle.
     The loop posts routed transcripts back through the standard chat path.
     BF-1103 (#2034 F260): the loop starts and stops on the toggle only; the agents' wake phrases reach it from the next effect. */
  useEffect(() => {
    if (!wakeWordEnabled) return;
    let cancelled = false;
    const onWake = (routed: { surface: 'system' | 'agent'; agentCallsign?: string; cleanedText: string }): void => {
```

**IS-E3** (`:312-317`)

SEARCH:
```ts
    void startWakeWordLoop(onWake, { agentTriggers });
    return () => {
      cancelled = true;
      stopWakeWordLoop();
    };
  }, [wakeWordEnabled, agentsMap]);
```
REPLACE:
```ts
    void startWakeWordLoop(onWake);
    return () => {
      cancelled = true;
      stopWakeWordLoop();
    };
  }, [wakeWordEnabled]);

  /* BF-1103 (#2034 F260): the agents' wake phrases reach the running loop without restarting it. The store replaces its
     agents Map on state_snapshot, agent_state, trust_update and node_start, so this effect runs on each and hands the
     loop the list again; the setter only replaces the list. Declared after the loop's effect: in the commit that turns
     the toggle on, the start runs first and this effect sets the list after it. */
  useEffect(() => {
    if (!wakeWordEnabled) return; // BF-1103 (#2034 F260): no loop to hand the list to
    // AD-718c E6: collect per-agent wake phrases from the live store map.
    // Empty / missing wake_phrase fields are skipped, so no trigger is
    // registered when an agent has not authored one.
    setWakeWordAgentTriggers(Array.from(agentsMap.values())
      .filter((a) => {
        const wp = a.voice_profile?.wake_phrase;
        return typeof wp === 'string' && wp.length > 0;
      })
      .map((a) => ({
        callsign: a.callsign,
        phrase: a.voice_profile!.wake_phrase!,
      })));
  }, [wakeWordEnabled, agentsMap]);
```

### 3.3 `ui/src/__tests__/IntentSurface.engage.test.tsx`

**E-T1** (`:21-22`). The factory returns every export IntentSurface reads; after IS-E1 that includes the setter.

SEARCH:
```ts
  stopWakeWordLoop: () => {},
  getWakeWordState: () => 'idle',
```
REPLACE:
```ts
  stopWakeWordLoop: () => {},
  setWakeWordAgentTriggers: () => {}, // BF-1103 (#2034 F260): IntentSurface hands the loop the agents' wake phrases
  getWakeWordState: () => 'idle',
```

## 4. Tests

There are two new files, each written whole:
- **TW** = `ui/src/__tests__/wakeWord.triggers.bf1103.test.ts`: the real `speechInput` and arbiter, with the fake recognizer of `wakeWord.park.bf1099.test.ts:30-68`; `fetch` and `navigator.mediaDevices` are stubbed per case.
- **TS** = `ui/src/__tests__/IntentSurface.wakeWordLoop.bf1103.test.tsx`: the real store and its `handleEvent`; the wake-word module is mocked and records the calls.

**Eight cases:** seven are red on the base, one is a green guard.

- **Release when an assertion fails:**
  - a case that holds a start on a deferred probe (T-R1, T-R2, T-R3) resolves the probe and awaits that start in its `finally`;
  - `afterEach` resets the loop, the live recognition, the leases and the stubs.
- **TW reads the setter from the module namespace at call time,** so the file loads on the base, where the export does not exist.

| Case | File | Base | The first assertion that fails on the base |
|---|---|---|---|
| T-R1 | TW | red | the state is `fallback-armed`, not `off` |
| T-R2 | TW | red | the detail is `{ fallbackReason: 'speech_recognition_unavailable' }`, not `{}` |
| T-R3 | TW | red | `recognizers` has length 2, not 1 |
| T-K1 | TW | red | the call throws `TypeError` (`setWakeWordAgentTriggers` is not a function) |
| IS-R1 | TS | red | `count('start')` is 4, not 1 |
| IS-K1 | TS | red | `loop.calls.slice(0, 2)` is `['start']` |
| IS-K2 | TS | red | the last trigger list is `undefined` |
| IS-G1 | TS | green | (guard: a toggled-off surface hands the loop nothing) |

On the base every premise assertion holds (IS-K1's toggle-off mount starts nothing; IS-K2's and IS-G1's Map is replaced), so each red case fails at the assertion named here.

**TW (new file `ui/src/__tests__/wakeWord.triggers.bf1103.test.ts`):**
```ts
// BF-1103 (#2034 F260): the wake-word loop takes a new list of agents' wake phrases without restarting, and a start
// that a teardown overtakes during its device probe or its model probe arms nothing.
// Real speechInput and arbiter; a faked browser recognizer; fetch and navigator.mediaDevices stubbed per case.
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
  getMicPermissionState,
  _getStateDetail,
  _cancelCurrentCapture,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
// The setter is read from the namespace at call time, so this file loads on the base, where it does not exist.
import * as wakeWordModule from '../audio/wakeWord';
import { stopListening } from '../audio/speechInput';
import {
  currentHolder,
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

// The loop's model probe (`_loadOnnxRuntime`) fetches with HEAD; this stub answers "no model".
let fetchMock = vi.fn(async (): Promise<{ ok: boolean }> => ({ ok: false }));

describe('BF-1103 the wake-word loop\'s trigger list, and a start overtaken by a teardown', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    fetchMock = vi.fn(async (): Promise<{ ok: boolean }> => ({ ok: false }));
    vi.stubGlobal('fetch', fetchMock);
    vi.useFakeTimers();
  });
  afterEach(() => {
    // Runs after a failed assertion too: the loop, the live recognition and every lease are released here.
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    Reflect.deleteProperty(navigator, 'mediaDevices');
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('T-R1: a stop during the start\'s model probe leaves the loop off with nothing listening (#2034 F260)', async () => {
    let openProbe!: () => void;
    const gate = new Promise<void>((resolve) => { openProbe = resolve; });
    fetchMock.mockImplementation(async () => { await gate; return { ok: false }; });
    const starting = startWakeWordLoop(() => undefined);
    try {
      // Premise: the start has not armed: no state was announced and nothing listens.
      expect(getWakeWordState()).toBe('off');
      expect(recognizers).toHaveLength(0);
      stopWakeWordLoop(); // what IntentSurface's effect cleanup does when the toggle goes off or the surface unmounts
    } finally {
      openProbe();
      await starting;
    }
    // On the base: the start resumes, announces fallback-armed and opens a recognition under the wake-word lease.
    expect(getWakeWordState()).toBe('off');
    expect(recognizers).toHaveLength(0);
    expect(currentHolder()).toBeNull();
  });

  it('T-R2: a stop during the start\'s device probe leaves no trace of the probe\'s result (#2034 F260)', async () => {
    let finishProbe!: (devices: Array<{ kind: string }>) => void;
    const probe = new Promise<Array<{ kind: string }>>((resolve) => { finishProbe = resolve; });
    const enumerateDevices = vi.fn(() => probe);
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { enumerateDevices } });
    const starting = startWakeWordLoop(() => undefined);
    try {
      // Premise: the start called the device probe and waits for it.
      expect(enumerateDevices).toHaveBeenCalledTimes(1);
      expect(getWakeWordState()).toBe('off');
      stopWakeWordLoop();
    } finally {
      finishProbe([]); // no audio input device
      await starting;
    }
    // On the base: the resumed start announces off with a fallback reason and marks the microphone unavailable.
    expect(_getStateDetail()).toEqual({});
    expect(getWakeWordState()).toBe('off');
    expect(getMicPermissionState()).toBe('pending');
  });

  it('T-R3: a start superseded by a stop and a new start during its model probe opens no recognition, and the new start owns the loop (#2034 F260)', async () => {
    let openProbe!: () => void;
    const gate = new Promise<void>((resolve) => { openProbe = resolve; });
    fetchMock.mockImplementation(async () => { await gate; return { ok: false }; });
    const firstWake = vi.fn();
    const secondWake = vi.fn();
    const first = startWakeWordLoop(firstWake);
    let second: Promise<void> | undefined;
    try {
      // Premise: the first start has not armed.
      expect(getWakeWordState()).toBe('off');
      stopWakeWordLoop();
      second = startWakeWordLoop(secondWake); // the toggle off and on again, or the base's effect re-running
    } finally {
      openProbe();
      await first;
      await second;
    }
    // On the base: both starts open a recognition, and the second aborts the first.
    expect(recognizers).toHaveLength(1);
    expect(recognizers[0].abort).not.toHaveBeenCalled();
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(currentHolder()).toEqual(WAKE);
    hear(recognizers[0], 'computer status report');
    await vi.advanceTimersByTimeAsync(1500); // the silence timer
    expect(secondWake).toHaveBeenCalledExactlyOnceWith({ surface: 'system', cleanedText: 'status report' });
    expect(firstWake).not.toHaveBeenCalled();
  });

  it('T-K1: a trigger update while a command is captured keeps the capture and its recognition, and the command is routed with the new list (#2034 F260)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake, { agentTriggers: [{ callsign: 'ezri', phrase: 'hello ezri' }] });
    hear(recognizers[0], 'computer nova status');
    // Premise: the wake phrase reached the loop through speechInput; the command is being captured.
    expect(getWakeWordState()).toBe('fallback-capturing');
    expect(recognizers).toHaveLength(1);
    // On the base: TypeError, the base exports no setter.
    wakeWordModule.setWakeWordAgentTriggers([{ callsign: 'nova', phrase: 'hello nova' }]);
    expect(getWakeWordState()).toBe('fallback-capturing');
    expect(recognizers).toHaveLength(1);
    expect(recognizers[0].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(WAKE);
    await vi.advanceTimersByTimeAsync(1500); // the silence timer
    expect(onWake).toHaveBeenCalledExactlyOnceWith({ surface: 'agent', agentCallsign: 'nova', cleanedText: 'status' });
    expect(getWakeWordState()).toBe('fallback-armed');
    hear(recognizers[0], 'hello ezri report');
    expect(getWakeWordState()).toBe('fallback-armed'); // the replaced phrase no longer wakes the loop
    hear(recognizers[0], 'hello nova report');
    expect(getWakeWordState()).toBe('fallback-capturing');
    expect(_getStateDetail()).toEqual({ trigger: 'hello nova' });
    _cancelCurrentCapture();
    wakeWordModule.setWakeWordAgentTriggers([]);
    hear(recognizers[0], 'hello nova report');
    expect(getWakeWordState()).toBe('fallback-armed'); // an empty list leaves the static phrase only
    hear(recognizers[0], 'computer status');
    expect(getWakeWordState()).toBe('fallback-capturing');
  });
});
```

**TS (new file `ui/src/__tests__/IntentSurface.wakeWordLoop.bf1103.test.tsx`):**
```tsx
// BF-1103 (#2034 F260): the main chat's wake-word loop starts and stops on the toggle only. The store's replacements of
// its agents Map hand the running loop the agents' wake phrases and restart nothing.
// The real store and its event handler; the wake-word module mocked, recording the calls IntentSurface makes.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, cleanup, act } from '@testing-library/react';

import { useStore } from '../store/useStore';
import type { WSEvent } from '../store/types';

const loop = vi.hoisted(() => ({
  calls: [] as string[],
  triggers: [] as Array<ReadonlyArray<{ callsign: string; phrase: string }>>,
}));

vi.mock('../audio/wakeWord', () => ({
  startWakeWordLoop: () => {
    loop.calls.push('start');
    return Promise.resolve();
  },
  stopWakeWordLoop: () => {
    loop.calls.push('stop');
  },
  setWakeWordAgentTriggers: (triggers: ReadonlyArray<{ callsign: string; phrase: string }>) => {
    loop.calls.push('set');
    loop.triggers.push(triggers);
  },
  getWakeWordState: () => 'off',
  onWakeWordState: () => () => {},
  getMicPermissionState: () => 'pending',
  onMicPermissionState: () => () => {},
  _cancelCurrentCapture: () => {},
}));

import { IntentSurface } from '../components/IntentSurface';

const GENERATION = 'b'.repeat(32);
let nextSequence = 0;

/** A live frame in the shape the store's handler accepts (useStore.test.ts:12-19). */
function frame(type: string, data: Record<string, unknown>): WSEvent {
  return { type, data, timestamp: Date.now() / 1000, stream: { generation: GENERATION, sequence: nextSequence++ } };
}

function makeAgent(wakePhrase: string) {
  return {
    id: 'e1',
    agentType: 'ezri',
    callsign: 'ezri',
    displayName: 'ezri role',
    pool: 'ezri',
    state: 'active' as const,
    confidence: 0.8,
    trust: 0.7,
    tier: 'domain' as const,
    isCrew: true,
    position: [0, 0, 0] as [number, number, number],
    voice_profile: { wake_phrase: wakePhrase },
  };
}

function count(name: string): number {
  return loop.calls.filter((call) => call === name).length;
}

describe('BF-1103 the main chat\'s wake-word loop and the store\'s agents Map', () => {
  beforeEach(() => {
    loop.calls.length = 0;
    loop.triggers.length = 0;
    nextSequence = 0;
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, json: async () => ({}) })));
    // The live authority every later frame is checked against (useStore.ts:3335-3367).
    useStore.getState().handleEvent(frame('state_snapshot', {
      agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
    }));
    useStore.setState({
      chatHistory: [],
      activeDag: [],
      pendingRequests: 0,
      wakeWordEnabled: true,
      agents: new Map([['e1', makeAgent('Hello Ezri') as any]]),
    });
  });
  afterEach(() => {
    cleanup();
    useStore.setState({ wakeWordEnabled: false, agents: new Map() });
    vi.unstubAllGlobals();
  });

  it('IS-R1: agent_state, trust_update and node_start replace the agents Map and leave the running loop alone (#2034 F260)', async () => {
    render(<IntentSurface />);
    await act(async () => {});
    expect(count('start')).toBe(1);
    const events = [
      frame('agent_state', { agent_id: 'e1', pool: 'ezri', state: 'active', confidence: 0.9, trust: 0.75 }),
      frame('trust_update', { agent_id: 'e1', new_score: 0.8, success: true }),
      frame('node_start', { agent_id: 'e1', intent: 'status_report', node_id: 'n1' }),
    ];
    for (const event of events) {
      const before = useStore.getState().agents;
      act(() => { useStore.getState().handleEvent(event); });
      // Premise: the store replaced its agents Map (useStore.ts:3647, :3685, :3744).
      expect(useStore.getState().agents).not.toBe(before);
    }
    // On the base: each replacement stopped and started the loop.
    expect(count('start')).toBe(1);
    expect(count('stop')).toBe(0);
  });

  it('IS-K1: turning the toggle on starts the loop once and then hands it the agents\' wake phrases (#2034 F260)', async () => {
    useStore.setState({ wakeWordEnabled: false });
    render(<IntentSurface />);
    await act(async () => {});
    // Premise: with the toggle off, the surface starts and stops nothing.
    expect(count('start')).toBe(0);
    expect(count('stop')).toBe(0);
    act(() => { useStore.setState({ wakeWordEnabled: true }); });
    await act(async () => {});
    // On the base: the list rides on the start's options and the setter is never called.
    expect(loop.calls.slice(0, 2)).toEqual(['start', 'set']);
    expect(count('start')).toBe(1);
    expect(loop.triggers[loop.triggers.length - 1]).toEqual([{ callsign: 'ezri', phrase: 'Hello Ezri' }]);
  });

  it('IS-K2: a changed wake phrase reaches the running loop without a restart (#2034 F260)', async () => {
    render(<IntentSurface />);
    await act(async () => {});
    // Premise: the loop runs.
    expect(count('start')).toBe(1);
    const before = useStore.getState().agents;
    act(() => {
      useStore.setState((s) => {
        const agents = new Map(s.agents);
        agents.set('e1', { ...agents.get('e1')!, voice_profile: { wake_phrase: 'Ezri listen' } });
        return { agents };
      });
    });
    // Premise: the store replaced its agents Map, and the new Map carries the new phrase.
    expect(useStore.getState().agents).not.toBe(before);
    expect(useStore.getState().agents.get('e1')?.voice_profile?.wake_phrase).toBe('Ezri listen');
    // On the base: the loop restarts with the new options and no setter call is recorded.
    expect(loop.triggers[loop.triggers.length - 1]).toEqual([{ callsign: 'ezri', phrase: 'Ezri listen' }]);
    expect(count('start')).toBe(1);
    expect(count('stop')).toBe(0);
  });

  it('IS-G1: turning the toggle off stops the loop once, and a later replacement of the Map hands it nothing', async () => {
    render(<IntentSurface />);
    await act(async () => {});
    // Premise: the loop runs.
    expect(count('start')).toBe(1);
    const sets = count('set');
    act(() => { useStore.setState({ wakeWordEnabled: false }); });
    expect(count('stop')).toBe(1);
    expect(count('set')).toBe(sets); // turning the toggle off hands the loop nothing
    const before = useStore.getState().agents;
    act(() => { useStore.getState().handleEvent(frame('trust_update', { agent_id: 'e1', new_score: 0.6, success: false })); });
    // Premise: the frame replaced the agents Map (useStore.ts:3685).
    expect(useStore.getState().agents).not.toBe(before);
    expect(count('set')).toBe(sets);
    expect(count('start')).toBe(1);
  });
});
```

## 5. Enumeration (for the reviewer; at the repaired head, whose `ui` files equal c1 `7dde26a81`'s except TS; each list's command follows it in brackets; §15 is the record at the drafting tree)

- **Production callers of `startWakeWordLoop` and `stopWakeWordLoop`:** `IntentSurface.tsx:302`, `:305`; inside the module, `wakeWord.ts:200` and `:368`. The other hits are the definitions (`wakeWord.ts:181`, `:285`), the import (`IntentSurface.tsx:23-24`) and comments (`wakeWord.ts:116`, `:172`, `:179`). [`Grep "startWakeWordLoop|stopWakeWordLoop" ui/src --glob "!**/__tests__/**"`]
- **Production callers of `setWakeWordAgentTriggers`:** `IntentSurface.tsx:318` only; the other hits are its import (`IntentSurface.tsx:25`) and its definition (`wakeWord.ts:174`). [`Grep "setWakeWordAgentTriggers" ui/src --glob "!**/__tests__/**"`]
- **Test files that mock `wakeWord`:** four: `IntentSurface.engage.test.tsx:16`, TS `:15`, `useMeetingMic.test.tsx:35`, `MicPermissionHint.test.tsx:10`. The two that render IntentSurface (engage, TS) supply the setter; the other two are unchanged since §15 Absence 3, which shows that they import no IntentSurface. [`Grep "(doMock|vi\.mock)\(.*wakeWord" ui`]
- **Test lines with `startWakeWordLoop(`:** 33 in 10 files: `wakeWord.park.bf1099.test.ts` 8, `wakeWord.stateMachine.test.ts` 5, TW 5, `wakeWord.micPermission.test.ts` 4, `wakeWord.escape.test.ts` 2, `wakeWord.fallback.test.ts` 2, `wakeWord.perAgent.test.ts` 2, `WakeWordIndicator.park.bf1099.test.tsx` 2, `WakeWordIndicator.test.tsx` 2, `wakeWord.bargeIn.test.ts` 1. The 28 outside TW are in files this change leaves alone, each `await startWakeWordLoop(` (§15 Absence 4). Of TW's five, T-R1, T-R2 and T-R3 (two) hold their starts on a deferred probe and await them in `finally`; T-K1 awaits its start. The two checks of §2.3 act only on a teardown during an await. [`Grep "startWakeWordLoop\(" ui/src --glob "**/__tests__/**"`, count mode]
- **Readers as text:** `wakeWord.lazyLoad.test.ts:5` (`?raw` of `wakeWord.ts`) matches at `:26-31` only the `onnxruntime-web` import lines, which §3 leaves alone. `singleEntry.guard.ad1308.test.ts:9-11` (`import.meta.glob` of the production sources, `?raw`) matches at `:17-18` `openAgentProfile|openGroupChatThread|openWardRoom`, which §3 does not write. [`Grep "(wakeWord|IntentSurface)[^'\"]*\?raw|readFileSync\([^)]*(wakeWord|IntentSurface)" ui/src`: `wakeWord.lazyLoad.test.ts:5` only; `Grep "import\.meta\.glob" ui/src`: `singleEntry.guard.ad1308.test.ts:9` only]
- **IntentSurface renderers that set `wakeWordEnabled: true`:** `IntentSurface.audioRender.test.tsx:93`, `:198` (spies start and stop; no call counts, §15 Absence 2), `IntentSurface.engage.test.tsx:58`, TS `:79` and `:116`. The other hits are engage's `:50` and `:67` (the `probos.wakeWord.enabled` key) and `BridgeEnvironmentFeed.ad1202.test.tsx:196`, which imports no IntentSurface. [`Grep "wakeWordEnabled: true|probos\.wakeWord\.enabled" ui/src`]

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and the sha256 of each mutated file; this is the campaign of record.

**Files:** `wake` = `wakeWord.ts`; `is` = `IntentSurface.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| W1 | wake | `  _options = { ..._options, agentTriggers: triggers };` | `  void triggers;` | T-K1 (TW) |
| W2 | wake | `      if (controller.signal.aborted) return; // BF-1103 (#2034 F260): a teardown ran during the device probe` | (empty) | T-R2 (TW) |
| W3 | wake | `  if (controller.signal.aborted) return; // BF-1103 (#2034 F260): a teardown ran during the model probe` | (empty) | T-R1, T-R3 (TW) |
| S1 | is | `  }, [wakeWordEnabled]);` | `  }, [wakeWordEnabled, agentsMap]);` | IS-R1 (TS) |
| S2 | is | `    if (!wakeWordEnabled) return; // BF-1103 (#2034 F260): no loop to hand the list to` | (empty) | IS-G1 (TS) |
| S3 | is | `    setWakeWordAgentTriggers(Array.from(agentsMap.values())` | `    void (Array.from(agentsMap.values())` | IS-K1 (TS) |
| S4 | is | `  }, [wakeWordEnabled, agentsMap]);` | `  }, [wakeWordEnabled]);` | IS-K2 (TS) |

- Totals: 7 rows (3 wake, 4 is).
- S1's `new` text equals S4's `old` line. Each row mutates one line from stage `final`, so the two rows do not interact.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (3 files):** TW, TS, `src/__tests__/IntentSurface.engage.test.tsx`.

**Run A (12 files):**
- `src/__tests__/wakeWord.triggers.bf1103.test.ts`
- `src/__tests__/IntentSurface.wakeWordLoop.bf1103.test.tsx`
- `src/__tests__/wakeWord.park.bf1099.test.ts`
- `src/__tests__/wakeWord.perAgent.test.ts`
- `src/__tests__/wakeWord.stateMachine.test.ts`
- `src/__tests__/wakeWord.escape.test.ts`
- `src/__tests__/wakeWord.fallback.test.ts`
- `src/__tests__/wakeWord.bargeIn.test.ts`
- `src/audio/__tests__/wakeWord.micPermission.test.ts`
- `src/__tests__/wakeWord.lazyLoad.test.ts`
- `src/__tests__/IntentSurface.engage.test.tsx`
- `src/__tests__/IntentSurface.audioRender.test.tsx`

**Run B (4 files):**
- `src/__tests__/WakeWordIndicator.test.tsx`
- `src/__tests__/WakeWordIndicator.park.bf1099.test.tsx`
- `src/__tests__/speechInput.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §3.3 and §4's, then §3.1 and §3.2's | From the saved prompt, on the base: write TW and TS (the new files), then apply E-T1, WW-E1 to WW-E4 and IS-E1 to IS-E3 (all eight stage `final`: the checker stages a block as a test block only when its id's prefix is a key of a test file in §4, and E-T1's is not). Each SEARCH must match once on the working-tree (CRLF) form; check each §6 `old` once in stage `final`. | the base tree; the sha256 of the three edited files at `base` and at stage `final`, and of the two new files |
| M1 | Builder | TW, TS, E-T1 | Write and apply on the base; run Run M1. §4's table must hold, and engage passes 3 of 3; a departure is a hard stop. | each case's result and its first failing assertion; TW's and TS's sha256 against the emitted new files, and the engage file's against stage `final` (E-T1 is that file's only block) |
| M2 | Builder | WW-E1 to WW-E4, IS-E1 to IS-E3 | Run A, then Run B: all green | each run's counts and warning lines; the two production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
- **Re-runs:** if a mutated file's sha256 changes after the campaign, rerun that file's rows; if a killing test file changes, rerun the rows it kills (round 1 changed TS: S1 to S4). If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- **`speechInput.ts`, `speechRecognitionArbiter.ts`, `WakeWordIndicator.tsx`, `useStore.ts`:** unchanged.
- **The loop's states and their details, parking and re-arming (BF-1099), wake detection, routing, Escape, barge-in suppression and the microphone-permission states:** unchanged.
- **The start's handling of its options:** `startWakeWordLoop(onWake, { agentTriggers })` still sets the list (`wakeWord.perAgent.test.ts`).
- **The fallback label's text and when it shows:** F261, next wave.

## 9. Follow-ups

**Settled here:** #2034 F260.

**Considered, deferred (the orchestrator records W5 on #2034 as a new item after the merge, after a duplicate search; §11 step 8):**
- **W5: the per-agent wake phrases (AD-718c) never reach the loop.**
  - The store's agents never carry `voice_profile`: the snapshot mapping `useStore.ts:3401-3413` lists no such field, and no production `setState` writes `agents` outside `useStore.ts`.
  - Neither snapshot builder (`ws_event_stream.py`, `runtime.py`) is among the five `src/probos` files that name `wake_phrase`.
  - So the list IntentSurface hands the loop is empty in production, and the routing of a "computer …" command by callsign (`_buildAgentsMap`, `wakeWord.ts:594-605`) has no agents to match.
  - The repair needs a server field, so it is not UI-only.
- **A second start while one is pending, with no teardown between them,** still overwrites the first's subscriptions. The effect pairs every start with a stop, so it cannot produce this sequence.

**Stated limits (not deferred):**
- The Captain's live check (§12) does not arrange the race of §1.2 or a frame during a capture; the cases of §4 and the orchestrator's browser scenarios (§12) test both.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1103 (#2034 F260), UI only. The main chat's wake-word loop starts and stops on `wakeWordEnabled` only. A second effect hands the running loop the agents' wake phrases through a new setter, `setWakeWordAgentTriggers`. A start that a teardown overtook during its device or model probe returns without arming. Contract: `prompts/bf-1103-wake-word-loop-keeps-running-through-agent-updates.md`, section 2.
>
> **Verify these properties:**
> 1. A replacement of the store's agents Map calls neither `startWakeWordLoop` nor `stopWakeWordLoop` (IS-R1).
> 2. In the commit that turns the toggle on, the start runs before the setter. Each later replacement of the Map calls the setter. With the toggle off, nothing calls it (IS-K1, IS-K2, IS-G1).
> 3. The setter changes only the trigger list. A capture keeps its recognition, timers and state; a capture started by a static wake phrase routes at its commit with the list current then (§2.1, T-K1).
> 4. A start resumed after a teardown sets no state and no permission and opens no recognition. A later start owns the loop (T-R1, T-R2, T-R3). No awaited start in the existing tests is affected (contract §5).
> 5. Each new case asserts its premise first and its title starts with its case id. A case that holds a start on a deferred probe resolves the probe and awaits that start in a `finally` (T-R1, T-R2, T-R3).
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1103 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1103 (<date>), #2034 -- the wake-word loop no longer restarts when crew or node events replace the agents map, and a start overtaken by a stop arms nothing.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F260 of #2034 repaired; W5 recorded";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1103 -- the wake-word loop's lifecycle is the toggle; the agents' wake phrases are a value set on the running loop (`<date>`, #2034 F260)
   - **The rule.** IntentSurface starts and stops the wake-word loop on wakeWordEnabled only. The agents' wake phrases reach the running loop through setWakeWordAgentTriggers, which replaces the trigger list and touches neither the recognition nor the state. A start that a teardown overtook during its device or model probe returns without arming.
   - **Why.** #2034 F260: the loop restarted on every replacement of the store's agents map, which dropped a command being captured and probed the model again; a stop during a start's probes left a recognition open with nothing to deliver to.
   - **Not covered.** The fallback label (F261) and a recognition that fails to start (F262), the next wave; the per-agent wake phrases never reaching the store (W5).
   - **Rejected.** A serialized trigger key from a store selector; reading the list at start only; useEffectEvent; restarting on a change of content; a generation counter.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The Speech and voice rows (interval 180 days) were last reviewed between 2026-11-29 and 2026-12-19; none is overdue on 2026-12-21, and none was examined.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1103 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - In comment `7924417616`, change F260's `- [ ]` to `- [x]` in place. Add: `  - Done: repaired by BF-1103 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1103-wake-word-loop-keeps-running-through-agent-updates.md.`
   - File W5 (§9) as a new item, numbered after #2034's highest item id, after a duplicate search, under its filing policy. F261 and F262 stay open.

## 12. PR text rules and the live check

**Title:** `HXI voice: hands-free listening no longer restarts when crew activity arrives, and switching it off during its start leaves the microphone off` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: the trigger list is set on the running loop; a start overtaken by a stop returns (section 2).
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: W5, as recorded on #2034; F261 and F262 are the next change.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**The live check (the Captain's actions, after the merge).**

Line numbers in this section are the candidate's (c1 `7dde26a81`).

Prerequisites, all of them, in this order:
1. In `D:\ProbOS`, pull `main` and run `cd ui; npm run build`. No vessel restart.
2. Chrome or Edge, with the HXI's microphone permission granted, and nothing else holding the microphone during the steps: no press-to-talk and no voice conversation. Under a higher-priority holder the loop parks (`wakeWord.ts:353-360`), and the indicator is dim and labelled, not breathing amber.
3. Wake-word listening off at first: Bridge, Environment, the toggle titled 'Enable wake-word listening ("Computer…")' (`BridgeEnvironment.tsx:265`).
4. The vessel running, with crew (the frames of step 3 come from it).
5. DevTools open (F12) on the HXI tab, the Network panel recording, its filter text box empty and its type filter **All**. Then hard-refresh the HXI (Ctrl+Shift+R) with DevTools still open, so the panel records the page's socket from the page's start. Then type `wake-word` in the filter text box, and check that listening is still off (prerequisite 3).

Steps:
1. Turn wake-word listening on. Expected: requests whose path starts with `/models/wake-word/` appear (the loop's model probe), and the indicator at the bottom right breathes amber. Note how many such rows the panel shows.
2. Say "Computer, what time is it." Expected: it is sent. After this capture, the label "Voice unavailable: ONNX runtime failed to load" is gone, as today (F261, the next change).
3. Clear the filter text box, then choose the type filter **WS** (**Socket** in some versions), select the request whose path is `/ws/events` and open its Messages tab. Find a frame whose type is `agent_state` or `trust_update` that arrived after step 2; the store replaces its agents Map on every such frame it accepts (`useStore.ts:3644-3693`). If none arrives within two minutes, send another chat command and look again. Then choose the type filter **All** and type `wake-word` in the filter text box again. Expected: the same number of `/models/wake-word/` rows as at step 1, and the indicator still breathes with no label.
4. Say "Computer, what time is it." again. Expected: it is sent.
5. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 4 as expected | BF-1103 holds |
| Step 1: no request, or the indicator does not breathe amber | check prerequisites 1 to 3; until step 1 holds, the steps say nothing about this change |
| Step 3: no such frame within two minutes, even after a second command | step 3 says nothing; report it |
| Step 3: more `/models/wake-word/` rows than at step 1, or the label returns | defect |
| Step 4: the question is not sent | defect |

**What the steps above do not arrange:**
- the race of §1.2, a stop while a start awaits its probes; T-R1 to T-R3 and the race scenario below test it.
- a frame that arrives while a command is being captured; T-K1, IS-R1 and the capture scenario below test it. Step 3 observes the restart itself.

**Without the Captain (the orchestrator, before the merge; Playwright with Chromium).** Run each scenario against a vite dev server of the work tree and one of the build base (`npx vite --host 127.0.0.1 --port <p> --strictPort`; `window.__store` exists in a dev build, `useStore.ts:4347-4349`), and record both sets of figures; the base run shows that the scenario discriminates.
- **Stubs, installed on each new page before it navigates:**
  - `page.route('**/api/**')` records each `POST /api/chat` body and answers 404;
  - `page.routeWebSocket('**/ws/events**')` and `page.routeWebSocket('**/avatar-telemetry**')` answer the page's sockets, so the page reaches no vessel through them;
  - `page.route('**/models/wake-word/**')` records each request and answers 404, so the model probe makes both of its HEAD requests (a successful response ends it, `wakeWord.ts:333-348`);
  - `page.addInitScript`: `localStorage.setItem('hxi_wake_word_enabled', '0')` (the store reads the toggle at load, `useStore.ts:1972-1978`); a fake `window.SpeechRecognition` (also `webkitSpeechRecognition`) that keeps its instances, counts constructions, `start`, `abort` and `stop`, and fires no event of its own; a fake `navigator.mediaDevices` whose `enumerateDevices` resolves to one `audioinput` device.
- **Each scenario on a new page.** First assert its premise: `__store.getState().wakeWordEnabled` is false, 0 constructions, 0 model requests, and no element `[data-testid="wake-word-indicator"]`. "Armed" below means: after `__store.getState().setWakeWordEnabled(true)`, poll until the indicator's `data-state` reads `fallback-armed` (the start awaits a device probe, a dynamic import of `onnxruntime-web`, `wakeWord.ts:307`, and the model probe; no fixed wait), then assert 1 construction and 1 `start`.
- **Restart burst:** armed; assert 2 model requests. Twenty times, 100 ms apart: `__store.setState(s => ({ agents: new Map(s.agents) }))`, sampling the indicator after each; then wait 1 s. Assert: 1 construction, 0 aborts, 2 model requests, and `fallback-armed` at every sample. On the base: more than 1 construction, at least 1 abort, and more than 2 model requests.
- **Capture:** armed. Deliver to the last instance's `onresult` the final result `{ results: [Object.assign([{ transcript: 'computer what time is it' }], { isFinal: true })] }`; assert `data-state="fallback-capturing"`. Replace the Map twice, 350 ms apart, both within 1 s of the delivery (inside the 1.5 s silence window); then wait 2.6 s. Assert: 1 construction, 0 aborts, `data-state="fallback-armed"`, and exactly one recorded `POST /api/chat`, whose body carries `"message":"what time is it"`. On the base: at least 1 abort, and no `POST /api/chat`.
- **Race:** the model route holds each request 2.5 s before it answers. Turn the toggle on (no armed wait); wait until the first model request is recorded, then assert 0 constructions and run `__store.getState().setWakeWordEnabled(false)`; wait 7 s (longer than both held requests). Assert: 0 constructions, no indicator element, and 2 model requests (the overtaken start finishes its model probe, then returns at WW-E4's check). On the base: 1 construction with no abort (a live recognizer), and `data-state="fallback-armed"` while the toggle is off.
- The fake recognizer fires no `onend`, so `speechInput.ts:238-242`'s restart of a continuous recognition is exercised neither here nor by §4.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `wakeWord.ts`, `IntentSurface.tsx`, `IntentSurface.engage.test.tsx`, the two §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1103 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [React, "Removing Effect Dependencies"](https://react.dev/learn/removing-effect-dependencies): an object whose identity changes on each update re-runs an effect, and the remedy is to depend on what the effect needs. **Absorbed:** the long-lived resource (the loop) depends on the toggle, and the changing value reaches it through a setter.
- [React `useEffect` reference](https://react.dev/reference/react/useEffect): an asynchronous effect body ignores its result after its cleanup ran. **Absorbed** as the start's own controller, checked after each await.
- [React 19.2, `useEffectEvent`](https://react.dev/blog/2025/10/01/react-19-2) (19.2.4 is installed): **rejected**, §2.
- `docs/research/reference-projects.md`, judged on 2026-12-21: no Speech and voice row is overdue; none examined.
- Internal: AD-705 (the loop), AD-718c (per-agent wake phrases), BF-1099 (the loop's teardown and parking).
- Blind spots settled: a stop and a new start during a probe (T-R3); a stale probe result (T-R2); the empty list (T-K1). Found: W5 (§9).

## 15. Verified Against Codebase (2026-12-21 at tree `44cb8bbf0388a6221c3781414af6c34840f69333`)

```
git rev-parse HEAD^{tree}   44cb8bbf0388a6221c3781414af6c34840f69333 (HEAD 219e28f9f; origin/main 0ed2fc4a4)
git diff --stat origin/main HEAD   BF-1102's 9 files; none of this change's files
git rev-parse HEAD:<f> and origin/main:<f> (equal)
  6a8d77e14be5dd35d42efea5de56f8012dd20d4f ui/src/audio/wakeWord.ts
  a15c534fc66591ab6c587dce2072aa6566c01d0c ui/src/components/IntentSurface.tsx
  a0b507201b15ad80fa538c8ed0344fa6dc7b2644 ui/src/__tests__/IntentSurface.engage.test.tsx
  c37ff93e5a21bbba07aa4a656e11cdbc63e061d2 ui/src/store/useStore.ts
  609607f73eaacac2503765ebd7691d83f5dc7a75 ui/src/audio/speechInput.ts
  4cdd42eb76d7c1665bacbb5dfb3f60ed7f2958c3 ui/src/components/WakeWordIndicator.tsx
wakeWord.ts (Read, whole): 16-34 imports; 97-105 detail; 107-119 AgentTrigger, options; 129-145 state (132 _options, 136 _abortController);
  161-168 onWakeWordState; 173-269 start (177, 180-182, 188-208, 213-220, 228-242 with 231, 245-254, 256-268); 272-276 stop;
  293-336 _loadOnnxRuntime (294, 322, 329, 335); 340-388 _startContinuousRecognition (349, 358-376); 405-418; 422-428;
  430-468 ingest; 476-506 detect (490); 530-570 commit (554, 561, 569); 594-605 _buildAgentsMap; 622-668 teardown (639-641, 648, 655-658, 665-667)
Grep wakeWord.ts "_stateListeners\.add\(fn\);|^  _options = opts;|const devices = await mediaDevices\.enumerateDevices\(\);|if \(onnxLoaded\) \{|^    onnxLoaded = false;"
  164, 181, 231, 256, 253 (each once)
Grep ui/src "_abortController"   wakeWord.ts:136, 182, 639, 640, 641
IntentSurface.tsx (Read): 1-40 imports (22-27); 250-325 the loop's effect (257, 261, 266-274, 275-311, 312, 315, 317)
Grep IntentSurface.tsx "void startWakeWordLoop|AD-705: wake-word loop single-owner mount|^  stopWakeWordLoop,|if \(!wakeWordEnabled\) return|\}, \[wakeWordEnabled"
  24, 257, 261, 312, 317
Grep IntentSurface.tsx "agentsMap|WakeWordLoop|wakeWordEnabled"   23, 24, 98, 123, 175, 177, 261, 266, 312, 315, 317, 322, 333, 358, 653, 1039
useStore.ts (Read): 1972-1978 wakeWordEnabled default (localStorage 'hxi_wake_word_enabled'); 3118-3119 setWakeWordEnabled;
  3317-3380 handleEvent (3335-3367 authority); 3399-3414 snapshot agents (3401); 3443; 3644-3679 agent_state (3647, 3676);
  3681-3693 trust_update (3685, 3690); 3733-3752 node_start (3744, 3748); 4346-4349 window.__store in DEV
Grep useStore.ts "new Map\(s\.agents\)"   3647, 3685, 3744;   "\{ agents \}|\.agents = "   3690, 3748
useStore.ts 1509-1523 isStateSnapshotData; 1548-1565 parseLiveFrame (exact keys, generation regex)
types.ts (Read): 84-94 Agent.voice_profile; 348-353 WSEvent; 413-417 TrustUpdateEvent; 439-445 AgentStateEvent; 528-537 AgentProfileData.voiceProfile
soundEngine.ts (Grep): 98-99, 230-231 return without an audio context
wakeWord.router.ts (Read): 11 STATIC_WAKE_PHRASES = ['computer']; 40-55 _stripPrefix, _matchesLeading; 74-117 routeWakeTranscript
speechInput.ts (Read): 85-103 startListening; 128-148 acquire; 150-166 cancel; 190-255 spawn (238-242, 250-254)
WakeWordIndicator.tsx (Read, whole): 31-35, 46-59, 89-91
MicPermissionHint.tsx (Grep): 33
IntentSurface.engage.test.tsx (Read, whole): 16-25 the mock; 45-60 setup
IntentSurface.audioRender.test.tsx (Grep): 77-78 spies; 93 wakeWordEnabled true
wakeWord.park.bf1099.test.ts (Read, whole): 30-68 fake recognizer; 74-90 hooks
wakeWord.micPermission.test.ts (Read): 47-56 mediaDevices stub
wakeWord.perAgent.test.ts (Read, whole); wakeWord.lazyLoad.test.ts (Read, whole); singleEntry.guard.ad1308.test.ts (Read): 9-18
useStore.test.ts (Read): 9-30 frame and installSnapshot; 240-275
ui/tsconfig.json (Grep): 3 target ES2020; 5 lib ES2020, DOM; 15-16 noUnused* false; 21 include src
ui/package.json (Grep): 10 "test": "vitest run"; 27 react ^19.0.0; 46 vitest 4.1.12; ui/node_modules/react/package.json: 7 "version": "19.2.4"
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433; NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-11[0-9]{2}"   BF-1102 (3)
gh issue list --state all --search "BF-1100 OR BF-1101 OR BF-1102 OR BF-1103 OR BF-1104 OR BF-1105"   no BF-110x title
git branch --list -a *bf-1*   highest: feat/bf-1100-…, feat/bf-1101-…, fix/bf-1102-…
git ls-tree -r --name-only <ref> prompts/   origin/main to bf-1099; feat/bf-1101-… to bf-1101; this tree bf-1102
git log origin/main --since="3 days ago" -- wakeWord.ts IntentSurface.tsx WakeWordIndicator.tsx engage useStore.ts   BF-1099, BF-1095, BF-1090 commits only
```

### Absence Verified (2026-12-21, tree `44cb8bbf0`, before the build base; row 6 adds the build base's result; §5 holds the candidate's inventories)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No production code puts `voice_profile` on a store agent | `Grep "voice_profile" ui/src --glob "!**/__tests__/**"`; `Grep "setState\([^)]*agents" ui/src --glob "!**/__tests__/**"`; `useStore.ts:3401-3413` read | reads at `IntentSurface.tsx:268`, `:273`, `wakeWord.router.ts:28`, `:94`, `wakeWord.ts:601`; the type `types.ts:91`; `ProfileInfoTab.tsx:187-193` (the profile's own form); no `setState` writes `agents`; the mapping lists no such field | yes |
| 1b | No snapshot builder names `wake_phrase` | `Grep "wake_phrase" src/probos -l`; `Grep "state_snapshot" src/probos -l` (builder files) | `voice/proposal.py`, `routers/agents.py`, `crew_profile.py`, `cognitive/cognitive_agent.py`, `api_models.py`; builders `ws_event_stream.py`, `runtime.py` | yes |
| 2 | No test counts calls of start or stop | `Grep "expect\([^)]*(startWakeWordLoop\|stopWakeWordLoop)\|(startWakeWordLoop\|stopWakeWordLoop)[^\n]*toHaveBeenCalled" ui/src` | nothing | yes |
| 3 | Three test files mock `wakeWord`; only engage renders IntentSurface | `Grep "(doMock\|vi\.mock)\(.*wakeWord" ui`; `Grep "(wakeWord\|IntentSurface\|WakeWordIndicator)(\.tsx?)?['\"`]" ui/src --glob "**/__tests__/**"` | `MicPermissionHint.test.tsx:10`, `useMeetingMic.test.tsx:35`, `IntentSurface.engage.test.tsx:16`; the first two import no IntentSurface | yes |
| 4 | Every test call of `startWakeWordLoop` is awaited | `Grep "startWakeWordLoop\(" ui/src --glob "**/__tests__/**"` | 28 lines, each `await startWakeWordLoop(` | yes |
| 5 | Tests that set `wakeWordEnabled: true` | `Grep "wakeWordEnabled: true\|probos\.wakeWord\.enabled" ui/src` | `IntentSurface.audioRender.test.tsx:93`, `:198`; `IntentSurface.engage.test.tsx:49`, `:57`, `:66`; `BridgeEnvironmentFeed.ad1202.test.tsx:196` (no IntentSurface import) | yes |
| 6 | The new names are free | `Grep "setWakeWordAgentTriggers\|BF-1103" . --glob "!node_modules/**"`; `Grep "controller" ui/src/audio/wakeWord.ts` | `prompts/bf-1102-…:1095` (a search term); nothing. At the build base `71d1065c5` (review round 1): also `docs/development/open-ads-report.md:32` (the report's BF numbering row names BF-1103), and the BF-1102 term is at `:1419`; neither uses the names | yes |
| 7 | `useEffectEvent` is unused in the UI | `Grep "useEffectEvent" ui/src` | nothing | yes |
| 8 | No issue covers W5 | `gh search issues --repo seangalliher/ProbOS "wake_phrase agents store voice_profile"`; `"per-agent wake phrase never reaches"`; positive control `"startWakeWordLoop agentsMap"` | `[]`; `[]`; #2034 | yes |

## Build notes

Written at M3 on 2026-12-21 from the tree at `785860767` (branch `fix/bf-1103-wake-word-loop-keeps-running-through-agent-updates-20261221`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (8 new cases in 2 new files, 7 of them red on the base; 8 blocks; 7 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-21, written against BF-1102's candidate; the number BF-1103 was re-checked on 2026-12-22 at 01:57Z with the orchestrator's enumeration (`enum_bf.ps1`: no BF number above 1102 on its sources; BF-1103 appears only as this branch's name). Before the build the orchestrator corrected two cells of the draft's section 7 (see Departures). The build took two review rounds: round 1 returned `NOT READY` with nine P3 findings and none in the production code, round 2 returned `READY` with no findings.

### What was built

- `45a11a48f` BF-1103: the build prompt (the wake-word loop no longer restarts when the store replaces its agents map, and a start overtaken by a stop arms nothing)
- `9176765e4` BF-1103 M1: the tests first (seven of the eight new cases are red on the base)
- `7dde26a81` BF-1103 M2: the wake-word loop's lifecycle is the toggle; the agents' wake phrases are a value set on the running loop (candidate c1, reviewed in round 1)
- `628796f80` BF-1103: the contract after review round 1 (the Architect's 16 pairs on the findings R1 to R9)
- `c26fb7396` BF-1103, round 1 repair, tests: IS-K1 starts from a toggle that is off, IS-K2 and IS-G1 assert that the agents Map was replaced (candidate c2, reviewed in round 2)
- `7a7362b7d` #2029 S5: ui/ locks mammoth 1.12.3 for alert 559 (a different issue's slice, batched into this pull request by the Architect's ruling; its record is its own entry in `PROGRESS.md` and `DECISIONS.md` and its comment on #2029, not this contract)
- `785860767` Merge origin/main (46234b001) into the BF-1103 branch before its broad gate (main gained the other lane's pull request 2227: `src/`, `tests/`, trackers, the ledger pair and one prompt; nothing under `ui/`)

The base of this change is `71d1065c5` (the merge of #2226 into `origin/main`). `git diff --numstat 71d1065c5 c26fb7396 -- ui` (395 insertions, 15 deletions; the `ui` tree is `1f4a3a1115b79e2e687dffdcb0335d5d77318652` at c2):

```
1	0	ui/src/__tests__/IntentSurface.engage.test.tsx
162	0	ui/src/__tests__/IntentSurface.wakeWordLoop.bf1103.test.tsx
194	0	ui/src/__tests__/wakeWord.triggers.bf1103.test.ts
14	1	ui/src/audio/wakeWord.ts
24	14	ui/src/components/IntentSurface.tsx
```

The two production files are the contract's 7 production blocks (WW-E1 to WW-E4 in `wakeWord.ts`; IS-E1 to IS-E3 in `IntentSurface.tsx`), the engage test's one added line is E-T1, and the two new test files are its two whole-file blocks (TW and TS). The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied the blocks to the base's files in memory (each SEARCH once at its step; each `old` line of section 6 once) and emitted the expected files, for the draft, for the contract as saved, and after the round 1 repair (`oracle-bf1103-final`, `oracle-bf1103-r2`); its companion `emit_newfile_blocks.py` wrote the two whole-file blocks, and `tsc_oracle.ps1` type-checked the emitted files in a scratch work tree before the Builder started (exit 0, 24.1 s). The sha256 of each file (working-tree line endings), which the files in the tree equal after each commit:

| File | Base (`71d1065c5`) | At c2 |
|---|---|---|
| `wakeWord.ts` | `B865980CCC200CAF6A00F522C1CFC5F69F176D92B2CDA07CD33FCC3B17B65D0A` | `175DC9081A5F5AEFE725C369A7AE21E0474D81B47304F3805C5B5F126EF4080C` (27,685 bytes; unchanged since c1) |
| `IntentSurface.tsx` | `148678D3CD70B939E38891A396DA8D876C41EFEF29CF54F93F59A098F385A035` | `B033D2114388197E6A8A7039441F28EDBE26EFE5FB6B705B4C3B263C7757A048` (133,449 bytes; unchanged since c1) |
| `IntentSurface.engage.test.tsx` | `0187340378F371D8B7D4D4ED553C3DAD1706EB5059E463D9EED7665C44B35169` | `4EEC27443C675C95CACD17798427E95D09A04CD3789137C600870D4FA99BC834` (4,962 bytes) |
| `wakeWord.triggers.bf1103.test.ts` (new) | none | `4846DCDF07091F3F08957CD8AB8B3F8BD8C445449832698759F0841E7055A3DB` (8,637 bytes) |
| `IntentSurface.wakeWordLoop.bf1103.test.tsx` (new) | none | `A4FFDFC4135CA9EE7359E69A0C438D3D593D154C87E7660A68BD13DE23467E8F` (6,840 bytes; at c1 `A3B326E014838911A00F7F381F0D90A25B97C19604159A9639A1E7A795CE0557`, 5,841 bytes) |

### Red first (M1) and the focused set (M2)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`), and the orchestrator's own runs:

| Run | Tree | Files | Tests |
|---|---|---|---|
| Base A (the ten existing files of Run A) | base | 10 | 59 passed; 69 `not wrapped in act` lines |
| Base B (Run B, 4 files) | base | 4 | 43 passed; 0 act lines |
| Run M1 (TW, TS and the engage file) | the base's production files, M1's tests | 2 failed, 1 passed | 7 failed, 4 passed (11) |
| Run A (12 files) | c1 | 12 | 67 passed; 69 act lines |
| Run B (4 files) | c1 | 4 | 43 passed; 0 act lines |
| Run M1 on c2's three test files (the orchestrator, `bf1103-c2-tests-on-base-b`) | the base's production files, c2's tests | 2 failed, 1 passed | 7 failed, 4 passed (11) |
| Run M1 (the Builder, `r1-bf1103-m1`) | c2 | 3 | 11 passed |
| Run A (12 files; the Builder, `r1-bf1103-runA`) | c2 | 12 | 67 passed; 69 act lines and 26 "Approval capability queue read failed" console lines (the first build's Run A has the same 69 and 26) |

M1's 7 failures were each an assertion failure at the first assertion the contract's section 4 table names, on c2's tests: T-R1 (TW:111, state `fallback-armed` where `off` is expected: the stale start arms), T-R2 (TW:132, a detail `{ fallbackReason: 'speech_recognition_unavailable' }` where `{}` is expected), T-R3 (TW:156, 2 recognizers where 1 is expected), T-K1 (TW:174, `TypeError: setWakeWordAgentTriggers is not a function`), IS-R1 (TS:105, `start` was called 4 times where 1 is expected), IS-K1 (TS:119, calls `['start']` where `['start', 'set']` is expected) and IS-K2 (TS:141, the last trigger list `undefined` where `[{ callsign: 'ezri', phrase: 'Ezri listen' }]` is expected; its premise lines 137-139 pass on the base); IS-G1 and the three engage cases are green guards on the base. The round 1 repair (c2) changed three cases of TS to assert their premises (IS-K1 mounts with the toggle off and asserts that nothing was started or stopped before the toggle goes on; IS-K2 and IS-G1 assert that the store replaced its agents Map); the base's red table did not change (7 red, 4 green).

### Campaign of record

The orchestrator's runner `run_rows_generic2.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of the test file section 6 names per row, the file restored and hashed after each run, on the candidate's tree (the production files equal the oracle's emission). First on c1 (labels `b1103-`, 02:37:53 to 02:39:21Z on 2026-12-22), then, because round 1 changed TS, the baseline and rows S1 to S4 again on c2 (labels `b1103r2-`, 04:41:25 to 04:42:28Z; `wakeWord.ts` and TW are unchanged, so W1 to W3 stand):

| Row | File mutated | Test file run | On c1: failed of total, cases | On c2: failed of total, cases |
|---|---|---|---|---|
| BASE (the two new test files, unedited code) | none | TW and TS | 0 of 8 | 0 of 8 |
| W1 | `wakeWord.ts` | TW | 1 of 4: T-K1 | not rerun |
| W2 | `wakeWord.ts` | TW | 1 of 4: T-R2 | not rerun |
| W3 | `wakeWord.ts` | TW | 2 of 4: T-R1, T-R3 | not rerun |
| S1 | `IntentSurface.tsx` | TS | 2 of 4: IS-K2, IS-R1 | 2 of 4: IS-K2, IS-R1 |
| S2 | `IntentSurface.tsx` | TS | 1 of 4: IS-G1 | 2 of 4: IS-G1, IS-K1 |
| S3 | `IntentSurface.tsx` | TS | 2 of 4: IS-K1, IS-K2 | 2 of 4: IS-K1, IS-K2 |
| S4 | `IntentSurface.tsx` | TS | 1 of 4: IS-K2 | 1 of 4: IS-K2 |

0 restore failures in the 8 runs on c1 and in the 5 on c2; every run ended as expected (the runner's `expect_ok`). S2 now also fails IS-K1 (the Architect predicted it from the repaired case, which mounts with the toggle off; the campaign measured it); the contract's section 6 names the case each row must be killed by and each still is.

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1` (milestones `bf1103-c1` and `bf1103-c2`): **exit 0 on c1** in 23.0 s (peak 1,383 MB) and **exit 0 on c2** in 21.1 s (peak 1,336 MB). The guarded vitest runs strip types, so the new test files were also type-checked before the Builder started (`tsc_oracle.ps1` on the emitted files, the lesson of BF-1102).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate), on c1 in a scratch work tree (02:43 to 03:05Z): shard 1 284 files, 3511 passed (702.3 s, peak 1,375 MB), shard 2 283 files, 3275 passed and 1 skipped (608.2 s, peak 1,454 MB): **567 files, 6786 passed and 1 skipped** (BF-1102's run: 565 files, 6778 and 1; the difference is this change's 2 new files and 8 new cases); the operator's live archive was unchanged after each shard. Round 1's repair changed one test file (`git diff --stat 7dde26a81 c26fb7396 -- ui` lists only TS, 19 insertions and 1 deletion), which Run M1, Run A and the campaign cover, so the suite was not run again.
- Two real-browser checks by the orchestrator (record `live-bf1103-chromium.md`, outside the repository): Chromium through Playwright against vite dev servers of the candidate's and the base's work trees (the store is reachable as `window.__store` only in a dev build), every `/api/**` request answered inside the browser, both sockets stubbed and the model route answering 404, so nothing reached a vessel; a fake `SpeechRecognition` counts constructions, starts, aborts and stops. The first run (c1) had a flaw found by the Architect reading the probe: it set the stored toggle after each page had loaded, so two scenarios started with the toggle on; the record says so and **the rerun on c2's production code (identical to c1's) with the toggle set before the page loads and each page's premise asserted first** (toggle off, no recognizer, no model request, no indicator; true on all six pages) is the figure of record. Restart burst (twenty replacements of the agents Map, 100 ms apart): the candidate constructed 1 recognizer and aborted 0, made 2 model requests before and after, and the indicator read `fallback-armed` at every sample; the base constructed 21, aborted 20, made 42 model requests, and the indicator element was absent at 20 of 20 samples. Capture (a command delivered, the Map replaced twice inside the silence window): the candidate kept `fallback-capturing`, 1 construction, 0 aborts, and made one `POST /api/chat` with the message "what time is it"; the base constructed 3, aborted 2, dropped the capture and made no post. Race (the toggle turned off while the start waits for its held model request): the candidate ended with 0 constructions and no indicator; the base ended with one live recognizer and `fallback-armed` with the toggle off. The checks do not show the Captain's live check of section 12 (a real microphone and a vessel), the recognition's own `onend` restart (the fake never fires it), or Edge and Firefox.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), by reading.

- **Round 1** (the whole candidate c1, 37.5 minutes): `NOT READY`, `Size findings: 0`, nine P3 findings and none in the production code. R1: the browser recipe's race step followed the burst on the same page, so its toggle change was a no-op and it could pass without a pending start. R2: the Network-panel steps of the Captain's check hid the evidence they asked for (build order, filters, the socket recorded from the page's start). R3: the manual check did not establish a free microphone or a frame that replaces the Map. R4: three TS cases did not assert their premises (IS-K1 mounted with the toggle on, IS-K2 and IS-G1 did not assert that the Map was replaced). R5: the review brief promised current-list routing for every capture, but a capture started by a per-agent trigger commits to the callsign it had. R6: "a window of milliseconds" had no timing bound (0.5 to 2.6 s measured). R7: section 5 mixed the base's and the candidate's inventories. R8: "every start awaited in finally" was false for T-K1. R9: the orchestrator's own correction of section 7 miscounted the edits (seven stages for eight blocks). The Architect's repair: 16 pairs on the contract (A1 to A16) and the three repaired cases.
- **Round 2** (the delta c1 to c2: the contract's 16 pairs and TS's three cases; 19 minutes): `READY`, `Size findings: 0`, no findings. R1 to R9 resolved; the reviewer ran the section 5 searches against the frozen commit, traced IS-K1, IS-K2 and IS-G1 and the mutation killers by reading (S2 now fails IS-G1 at the setter count and IS-K1 too), and read the oracle's parser forms unchanged. It did not verify by running: c2's focused runs, the base's red table, the campaign reruns, the browser rerun and the gate; those are the measurements above.

### Departures

None in the production code: its files at c2 equal the oracle's final stage, unchanged since c1. The contract's text changed after the build: two cells of section 7 (the Oracle and M1 rows) before it was saved (the draft said the checker stages E-T1 as a test block; it stages a block as a test block only when its id's prefix is a test-file key of a section 4 table, and E-T1's is not, so E-T1 is stage `final`), and 16 pairs after round 1 (one of which, A1, repairs the orchestrator's own miscount, R9). TS changed after round 1 (c2). The first browser run's record was corrected after the Architect found its flaw, and the rerun above replaced its capture and race rows.

### Findings recorded

- **W5** (section 9), to be filed on #2034 as a new item after the merge, after a duplicate search: the per-agent wake phrases (AD-718c) never reach the loop in production. The store's agents never carry `voice_profile` (the snapshot mapping `useStore.ts:3401-3413` lists no such field, and no production `setState` writes `agents` outside `useStore.ts`), and neither snapshot builder names `wake_phrase`; so the list IntentSurface hands the loop is empty, and the routing of a "computer ..." command by callsign has nothing to match. The repair needs a server field, so it is not UI-only.
- **A second start while one is pending, with no teardown between them,** still overwrites the first's subscriptions; the effect pairs every start with a stop, so it cannot produce that sequence (section 9).
- **F261 and F262 stay open on #2034** (the fallback label's wrong reason and a recognition that fails to start): the next change, BF-1104, drafted by the Architect on 2026-12-21 against this candidate.
- **Stated limit** (section 9): the Captain's live check does not arrange the race of section 1.2 or a frame during a capture; the cases of section 4 and the orchestrator's browser scenarios above test both.
