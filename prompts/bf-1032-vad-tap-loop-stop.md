# BF-1032 -- a stop of the speech loop keeps the stopped microphone's audio out of the next utterance (#1979)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Status:** ready to build on `origin/main` `efbc202d3` (tree `0d80c17a`). Re-verify on the day it is claimed (§16, Builder steps). **Dependencies (merged):** BF-1022 (device follow, `_flushSpeechForReopen`), AD-1378 UH1 (`_loopStale`, `hearingLink.ts`), BF-1025 slice 1, BF-1029 slice 1. **Tests:** §4, Counts. **Numbers:** BF-1032 is the issue's own number; no new AD or BF. **#1979 closes** with this change. **Refs #1935, #1955.**

**License posture.** No new dependency and no copied code.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- `voiceActivity.ts`: the tap's speech-boundary state moves onto the loop object. An explicit stop tells every tap subscriber `onLoopStopped`.
- `transformersStt.ts`: when told, it drops the utterance it is collecting and its pre-roll.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`.
- `conversationController.ts`, `ProfileChatTab.tsx`, `useMeetingVoice.ts`, `voice.ts`, `bargeInDetector.ts`, `whisperStt.ts`, and the tests `conversationController.replyHold.bf1025.test.ts` and `ProfileChatTab.audioControl.test.tsx`.
- The reopen and reopen-limit paths' close-as-captured (`_flushSpeechForReopen` keeps its behaviour), the hangover values, `PREROLL_SAMPLES`, and the `_loopStale` checks.
- The live vessel's `D:\ProbOS\ui\dist`: never built into.

## 1. Problem (anchors at `efbc202d3`)

1. **The tap state outlives the loop.**
   - `_speechActiveForTap` (`voiceActivity.ts:97`) and `_silenceStartAt` (`:108`) are module variables.
   - `stopVoiceActivity()` (`:764-769`) and `_releaseLoop()` (`:771-824`) reset neither.
   - After a stop mid-utterance, the next loop's first speech frame fires no `onSpeechStart` (`:197`).
2. **transformersStt sends the stopped microphone's audio.**
   - `onSpeechStart` returns while `owner.speaking` is true (`transformersStt.ts:654`), so the ring from before the stop is kept.
   - The next `onSpeechEnd` dispatches it together with the new loop's audio (`:661-671`).
   - The pre-roll (600 ms, `:80`, filled at `:632-646` whenever no utterance is open) also survives a stop. `onSpeechStart` moves it into the next utterance (`:656`), even when no utterance was open at the stop.
3. **A stop raised inside the fan-out strands a later consumer.**
   - A subscriber's `onSpeechEnd` can call `stopVoiceActivity()`. The frame then ends (`:222-223`, `_loopStale` `:150-152`).
   - A later consumer that received `onSpeechStart` never receives `onSpeechEnd`, and keeps its buffer and its `speaking` flag.
4. **A due reopen waits on the stale flag.** `_reopenWhenQuiet` reads `_speechActiveForTap` (`:481`), so after a stop mid-utterance and a new start, a device change waits up to 8 s for an end of speech that never comes (#1979, comment of 2026-12-17).
5. **Reach.** The explicit stops are `App.tsx:119/123`, `CompactApp.tsx:139/143` and `hearingLink.ts:39`. The last one is the hearing refusal, where the refused microphone's audio would be mixed into speech-to-text.

## 2. Solution

1. **The state belongs to the loop.**
   - `LoopState` gains `tapSpeaking` and `tapSilenceStartAt`, both starting empty for each new loop.
   - `_processFrame` reads and writes them on `loop`, the loop that issued the frame.
   - `_reopenWhenQuiet`, `_flushSpeechForReopen`, the last-subscriber reset and the test seam read `_state`.
   - A new loop starts quiet by construction, whatever released the old one.
2. **An explicit stop tells the subscribers.**
   - `stopVoiceActivity()` notes whether it releases anything (a running loop or a pending startup), releases, and then calls `onLoopStopped?.()` on a snapshot of the subscribers, once per call.
   - Telling after the release means a subscriber that stops again finds nothing released, so nobody is told twice (S8). A subscriber that starts a new loop keeps it (S9).
   - A throwing subscriber does not keep the others from being told (Tier-2).
3. **The contract.** `onLoopStopped?(): void` is optional. When told, a subscriber drops every sample it holds, an utterance in progress included, and sends nothing. No `onSpeechEnd` follows for that utterance.
4. **transformersStt** implements it: `speaking` false, ring and pre-roll emptied. Jobs already sent are not touched.
5. **whisperStt needs nothing.**
   - Its buffer is replaced at the next `onSpeechStart` (`whisperStt.ts:142`), which the per-loop state now guarantees (S5).
   - Nothing in production arms it: every production `armWhisperStt` is an alias of `armTransformersStt` (§16, Absence Verified).

**Rejected (one line each):**
- Close the utterance as captured on a stop: it would transcribe a refused microphone, and speech the Captain switched off.
- Reset the two module variables in `stopVoiceActivity` only: the consumers keep their buffers.
- A hook fired only for stops mid-utterance: it misses the pre-roll (S2) and the subscriber stranded by another's stop.
- A hook in whisperStt: no production arm, and the next start replaces its buffer, so the hook could not be observed (no test could kill its mutant).
- Telling on reopens too: BF-1022 chose close-as-captured for the same speaker on a new device.

## 3. The change (M1, M2)

### 3.1 `ui/src/audio/voiceActivity.ts` (M1)

**V-a.** SEARCH:
```ts
  /** BF-1025 S1 (#1959): the sustained silence (ms) this subscriber needs before ``onSpeechEnd``.
   *  The end of speech is one event for every subscriber, so the tap waits for the longest any
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. */
  speechEndHangoverMs?: number;
}
```
REPLACE:
```ts
  /** BF-1025 S1 (#1959): the sustained silence (ms) this subscriber needs before ``onSpeechEnd``.
   *  The end of speech is one event for every subscriber, so the tap waits for the longest any
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. */
  speechEndHangoverMs?: number;
  /** BF-1032 (#1979): the loop was stopped by ``stopVoiceActivity``. Every sample this subscriber holds came
   *  from the stopped loop's microphone: drop it, an utterance in progress included, and dispatch nothing.
   *  No ``onSpeechEnd`` follows for that utterance; the next loop's first speech frame fires ``onSpeechStart``.
   *  Told once per stop that releases a running loop or a pending startup, after the release. A device
   *  reopen is not a stop: it closes the utterance with ``onSpeechEnd`` instead. */
  onLoopStopped?(): void;
}
```

**V-b.** SEARCH:
```ts
const _pcmSubscribers: Set<PcmTapHandler> = new Set();
let _speechActiveForTap = false;
// BF-316: silence hangover for onSpeechEnd. Normal speech has natural
```
REPLACE:
```ts
const _pcmSubscribers: Set<PcmTapHandler> = new Set();
// BF-316: silence hangover for onSpeechEnd. Normal speech has natural
```

**V-c.** SEARCH:
```ts
const SILENCE_HANGOVER_MS = 700;
let _silenceStartAt: number | null = null;
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
```
REPLACE:
```ts
const SILENCE_HANGOVER_MS = 700;
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
```

**V-d.** SEARCH:
```ts
  // BF-1022: removes the open track's 'ended' listener.
  untrack: (() => void) | null;
}
```
REPLACE:
```ts
  // BF-1022: removes the open track's 'ended' listener.
  untrack: (() => void) | null;
  // BF-1032 (#1979): the PCM tap's speech-boundary state belongs to the loop that heard it, so a new loop
  // starts with no utterance open and no silence clock running.
  tapSpeaking: boolean;
  tapSilenceStartAt: number | null;
}
```

**V-e.** SEARCH:
```ts
    const aboveThreshold = score >= loop.options.scoreThreshold;
    if (aboveThreshold && !_speechActiveForTap) {
      _speechActiveForTap = true;
      _silenceStartAt = null;
```
REPLACE:
```ts
    const aboveThreshold = score >= loop.options.scoreThreshold;
    if (aboveThreshold && !loop.tapSpeaking) {
      loop.tapSpeaking = true;
      loop.tapSilenceStartAt = null;
```

**V-f.** SEARCH:
```ts
    } else if (aboveThreshold && _speechActiveForTap) {
      // BF-316: ANY new above-threshold frame during speech resets the
      // silence-hangover timer. This lets micro-pauses between syllables
      // pass without ending the utterance.
      _silenceStartAt = null;
    } else if (!aboveThreshold && _speechActiveForTap) {
      // BF-316: don't fire onSpeechEnd until the silence has been
      // sustained for SILENCE_HANGOVER_MS. The first sub-threshold
      // frame just starts the clock.
      if (_silenceStartAt === null) {
        _silenceStartAt = now;
      } else if (now - _silenceStartAt >= _speechEndHangoverMs()) {
        _speechActiveForTap = false;
        _silenceStartAt = null;
```
REPLACE:
```ts
    } else if (aboveThreshold && loop.tapSpeaking) {
      // BF-316: ANY new above-threshold frame during speech resets the
      // silence-hangover timer. This lets micro-pauses between syllables
      // pass without ending the utterance.
      loop.tapSilenceStartAt = null;
    } else if (!aboveThreshold && loop.tapSpeaking) {
      // BF-316: don't fire onSpeechEnd until the silence has been
      // sustained for SILENCE_HANGOVER_MS. The first sub-threshold
      // frame just starts the clock.
      if (loop.tapSilenceStartAt === null) {
        loop.tapSilenceStartAt = now;
      } else if (now - loop.tapSilenceStartAt >= _speechEndHangoverMs()) {
        loop.tapSpeaking = false;
        loop.tapSilenceStartAt = null;
```

**V-g.** SEARCH:
```ts
  if (_follow !== follow) return;
  if (!ended && _speechActiveForTap) {
```
REPLACE:
```ts
  if (_follow !== follow) return;
  if (!ended && _state?.tapSpeaking === true) {
```

**V-h.** SEARCH:
```ts
function _flushSpeechForReopen(): void {
  if (!_speechActiveForTap) return;
  _speechActiveForTap = false;
  _silenceStartAt = null;
```
REPLACE:
```ts
function _flushSpeechForReopen(): void {
  const loop = _state;
  if (!loop || !loop.tapSpeaking) return;
  loop.tapSpeaking = false;
  loop.tapSilenceStartAt = null;
```

**V-i.** SEARCH:
```ts
    guard: opts.guard ?? null,
    guardOwner: owner,
    untrack,
  };
```
REPLACE:
```ts
    guard: opts.guard ?? null,
    guardOwner: owner,
    untrack,
    tapSpeaking: false,
    tapSilenceStartAt: null,
  };
```

**V-j.** SEARCH:
```ts
export function stopVoiceActivity(): void {
  // BF-1022: an explicit stop ends device following and says the microphone is off.
  _endFollow();
  _releaseLoop();
  publishSpeechMicStatus({ state: 'off' });
}
```
REPLACE:
```ts
export function stopVoiceActivity(): void {
  // BF-1022: an explicit stop ends device following and says the microphone is off.
  _endFollow();
  // BF-1032 (#1979): a stop that releases a loop or a startup tells every subscriber to drop what it holds.
  const released = _state !== null || _pending !== null;
  _releaseLoop(); // BF-1032 (#1979): released first, so a subscriber told of the stop finds no loop
  if (released) _tellLoopStopped();
  publishSpeechMicStatus({ state: 'off' });
}

/** BF-1032 (#1979): the stopped loop's samples reach no transcript. A subscriber that stops again from here
 *  finds nothing released, so no stop tells twice; one that starts a new loop keeps it. */
function _tellLoopStopped(): void {
  for (const handler of [..._pcmSubscribers]) {
    try {
      handler.onLoopStopped?.();
    } catch {
      // Tier-2: a subscriber error must not keep the others from dropping their audio.
    }
  }
}
```

**V-k.** SEARCH:
```ts
    _pcmSubscribers.delete(handler);
    if (_pcmSubscribers.size === 0) {
      _speechActiveForTap = false;
    }
```
REPLACE:
```ts
    _pcmSubscribers.delete(handler);
    if (_pcmSubscribers.size === 0 && _state) {
      _state.tapSpeaking = false; // nobody listens: no reopen waits on this utterance
    }
```

**V-l.** SEARCH:
```ts
  _pcmSubscribers.clear();
  _speechActiveForTap = false;
}
```
REPLACE:
```ts
  _pcmSubscribers.clear();
  if (_state) _state.tapSpeaking = false;
}
```

After V-a to V-l, `grep -c -E "_speechActiveForTap|_silenceStartAt" ui/src/audio/voiceActivity.ts` prints 0.

### 3.2 `ui/src/audio/transformersStt.ts` (M2)

**T-a.** SEARCH:
```ts
      const buffers = owner.ringBuffers;
      owner.ringBuffers = [];
      owner.ringSampleCount = 0;
      _dispatch(owner, buffers);
    },
  };
}
```
REPLACE:
```ts
      const buffers = owner.ringBuffers;
      owner.ringBuffers = [];
      owner.ringSampleCount = 0;
      _dispatch(owner, buffers);
    },
    onLoopStopped() {
      // BF-1032 (#1979): every sample held came from the stopped loop's microphone, so none reaches a job.
      owner.speaking = false; // the next loop's first speech opens a new utterance
      owner.ringBuffers = []; owner.ringSampleCount = 0; // an utterance in progress is dropped, not sent
      owner.preroll = []; owner.prerollCount = 0; // the pre-roll is the stopped microphone's audio too
    },
  };
}
```

## 4. Tests

**Counts (stated here only):**
- 12 new cases: 10 in File 1 (S0–S9) and 2 in File 2 (F1, F2).
- On the base, 10 are red (S1–S9, F1) and 2 are green guards (S0, F2).
- After M1 alone (§3.1), S1–S4 are still red and the other 8 are green. After M2, all 12 are green.
- No existing case is amended.

**How the premises are proven.**
- **Frame markers.** Each frame carries a marker in sample 0. Markers are exact binary fractions (0.125, 0.25, 0.375, 0.5, 0.625), so a Float32 copy keeps them equal. Silence frames carry 0.
- **The negative assertion is never alone.** Every "no pre-stop sample" assertion comes with an assertion that the same job exists and holds the new loop's sample. A run that sends nothing fails.
- **S0 shows the setup can see a leak.** It shows that a sample heard before the speech start reaches the job through the pre-roll.
- **Each case checks its own state first** (an utterance open or not, the loop released) before the assertion that matters.

**Timing used (checked against the code).**
- The hangover is 700 ms (no subscriber here asks more). The first silent frame of a pause starts the clock (`:217-218`). The end fires on the first later silent frame at least 700 ms after it (`:219`).
- The pre-roll is 9600 samples, which is 20 frames of 480. Pushing a 21st frame drops the oldest (`transformersStt.ts:635-645`).

**File 1, new: `ui/src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx`.** Full code:

```ts
/**
 * BF-1032 (#1979): a stop of the speech loop leaves no audio of the stopped microphone in the next utterance.
 * Frames go through ``_processFrame`` with explicit times. Each frame carries a marker in sample 0, an exact
 * binary fraction so a Float32 copy keeps it equal; silence frames carry 0. The worker double records each job.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import * as silero from '../silero-vad';
import { requestSpeechMicReopen } from '../speechMicDevice';
import {
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
  armTransformersStt,
} from '../transformersStt';
import {
  _peekState,
  _processFrame,
  _resetPcmSubscribers,
  startVoiceActivity,
  stopVoiceActivity,
  subscribePcm,
} from '../voiceActivity';
import { _resetWhisperStt, _setWhisperLoaderOverride, armWhisperStt } from '../whisperStt';

const SPEECH = 0.9;
const SILENCE = 0;

interface Recorder { starts: number; ends: number }

let level: number;
let jobs: number[][];
let unsubscribe: Array<() => void>;

function frameOf(marker: number): Float32Array {
  const frame = new Float32Array(480);
  frame[0] = marker;
  return frame;
}

async function frame(score: number, marker: number, at: number): Promise<void> {
  level = score;
  await _processFrame(frameOf(marker), at);
}

async function settle(): Promise<void> {
  await new Promise<void>((done) => setImmediate(done));
}

async function startLoop(): Promise<NonNullable<ReturnType<typeof _peekState>>> {
  await expect(startVoiceActivity()).resolves.toBe(true);
  return _peekState()!;
}

function subscribeRecorder(): Recorder {
  const recorder: Recorder = { starts: 0, ends: 0 };
  unsubscribe.push(subscribePcm({
    onFrame: () => undefined,
    onSpeechStart: () => { recorder.starts += 1; },
    onSpeechEnd: () => { recorder.ends += 1; },
  }));
  return recorder;
}

function armLocalStt(): void {
  unsubscribe.push(armTransformersStt(Symbol('bf1032')));
}

beforeEach(async () => {
  stopVoiceActivity();
  _resetPcmSubscribers();
  _resetTransformersStt();
  _resetWhisperStt();
  level = SILENCE;
  jobs = [];
  unsubscribe = [];
  const track = { stop: vi.fn() };
  const stream = { getTracks: () => [track], getAudioTracks: () => [track] };
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn(async () => stream) } });
  vi.stubGlobal('fetch', vi.fn(async () => ({ status: 200 })));
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({ score: async () => level, destroy: vi.fn() }));
  class Worker0 extends EventTarget {
    postMessage(message: any, transfer?: Transferable[]): void {
      const copy = structuredClone(message, { transfer: transfer ?? [] });
      if (copy.type === 'transcribe') jobs.push([...copy.samples]);
    }
    terminate(): void {}
  }
  _setTransformersWorkerOverride(() => new Worker0() as unknown as Worker);
  _setTransformersHealthSource(async () => ({ engine: 'transformers', model: 'Xenova/whisper-tiny.en' }));
  await _primeTransformersModel();
});

afterEach(async () => {
  await settle();
  for (const off of unsubscribe) off();
  stopVoiceActivity();
  _resetPcmSubscribers();
  _resetTransformersStt();
  _setWhisperLoaderOverride(null);
  _resetWhisperStt();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('BF-1032: a stop of the speech loop keeps its audio out of the next utterance', () => {
  // S0: premise: with no stop, a sample heard before the speech start reaches the job through the pre-roll.
  it('without_a_stop_the_pre_roll_and_the_utterance_reach_one_job', async () => {
    armLocalStt();
    await startLoop();
    await frame(SILENCE, 0.125, 0);
    await frame(SPEECH, 0.5, 30);
    await frame(SILENCE, 0, 100);
    await frame(SILENCE, 0, 800);

    expect(jobs).toHaveLength(1);
    expect(jobs[0]).toContain(0.125);
    expect(jobs[0]).toContain(0.5);
  });

  // S1: premise: the stop comes inside an utterance the consumer is collecting.
  it('a_stop_mid_utterance_keeps_every_pre_stop_sample_out_of_the_next_job', async () => {
    armLocalStt();
    const recorder = subscribeRecorder();
    await startLoop();
    await frame(SPEECH, 0.25, 0);
    await frame(SPEECH, 0.375, 30);
    expect(recorder, 'an utterance is open at the stop').toEqual({ starts: 1, ends: 0 });
    expect(jobs).toHaveLength(0);

    stopVoiceActivity();
    await startLoop();
    await frame(SILENCE, 0.125, 1000);
    for (let k = 0; k < 20; k += 1) await frame(SILENCE, 0, 1030 + k * 30);
    await frame(SPEECH, 0.5, 1630);
    await frame(SILENCE, 0, 1700);
    await frame(SILENCE, 0, 2400);

    expect(jobs, 'the next utterance was sent').toHaveLength(1);
    expect(jobs[0]).toContain(0.5);
    expect(jobs[0], 'a sample of the stopped loop').not.toContain(0.25);
    expect(jobs[0], 'a sample of the stopped loop').not.toContain(0.375);
    expect(jobs[0], 'older than the next utterance\'s 600 ms pre-roll').not.toContain(0.125);
  });

  // S2: premise: no utterance is open at the stop; the consumer holds only its pre-roll.
  it('a_stop_with_no_utterance_open_keeps_the_pre_stop_pre_roll_out_of_the_next_job', async () => {
    armLocalStt();
    const recorder = subscribeRecorder();
    await startLoop();
    await frame(SILENCE, 0.25, 0);
    expect(recorder, 'no utterance is open at the stop').toEqual({ starts: 0, ends: 0 });

    stopVoiceActivity();
    expect(jobs, 'the stop sent nothing').toHaveLength(0);
    await startLoop();
    await frame(SPEECH, 0.5, 1000);
    await frame(SILENCE, 0, 1100);
    await frame(SILENCE, 0, 1800);

    expect(jobs).toHaveLength(1);
    expect(jobs[0]).toContain(0.5);
    expect(jobs[0], 'the stopped loop\'s pre-roll').not.toContain(0.25);
  });

  // S3: premise: an earlier subscriber's stop ends the frame before the consumer's onSpeechEnd.
  it('a_stop_raised_in_an_earlier_subscribers_speech_end_drops_the_later_consumers_utterance', async () => {
    let armed = true;
    unsubscribe.push(subscribePcm({
      onFrame: () => undefined,
      onSpeechEnd: () => { if (armed) { armed = false; stopVoiceActivity(); } },
    }));
    armLocalStt();
    await startLoop();
    await frame(SPEECH, 0.25, 0);
    await frame(SILENCE, 0, 100);
    await frame(SILENCE, 0, 800);
    expect(armed, 'the earlier subscriber stopped the loop').toBe(false);
    expect(_peekState()).toBeNull();
    expect(jobs, 'the consumer was given no end').toHaveLength(0);

    await startLoop();
    await frame(SPEECH, 0.5, 1000);
    await frame(SILENCE, 0, 1100);
    await frame(SILENCE, 0, 1800);

    expect(jobs).toHaveLength(1);
    expect(jobs[0]).toContain(0.5);
    expect(jobs[0], 'the stranded utterance of the stopped loop').not.toContain(0.25);
  });

  // S4: premise: the reopen released the old loop and its new startup is still opening when the stop comes.
  it('a_stop_while_a_reopen_is_opening_drops_the_old_microphones_pre_roll', async () => {
    armLocalStt();
    await startLoop();
    await frame(SILENCE, 0.25, 0);
    expect(requestSpeechMicReopen(), 'a loop is wanted, so the reopen runs').toBe(true);
    expect(_peekState(), 'the old loop was released').toBeNull();

    stopVoiceActivity();
    await settle();
    expect(_peekState(), 'the stop cancelled the reopen').toBeNull();
    await startLoop();
    await frame(SPEECH, 0.5, 1000);
    await frame(SILENCE, 0, 1100);
    await frame(SILENCE, 0, 1800);

    expect(jobs).toHaveLength(1);
    expect(jobs[0]).toContain(0.5);
    expect(jobs[0], 'the old microphone\'s pre-roll').not.toContain(0.25);
  });

  // S5: premise: the whisper consumer implements no onLoopStopped and is collecting an utterance at the stop.
  it('the_whisper_consumer_without_the_hook_transcribes_no_pre_stop_sample', async () => {
    const transcribed: number[][] = [];
    _setWhisperLoaderOverride(async () => ({
      transcribeBuffer: async (buffer: Float32Array) => { transcribed.push([...buffer]); return 'heard'; },
    }));
    unsubscribe.push(armWhisperStt());
    const recorder = subscribeRecorder();
    await startLoop();
    await frame(SPEECH, 0.25, 0);
    await frame(SPEECH, 0.375, 30);
    expect(recorder, 'an utterance is open at the stop').toEqual({ starts: 1, ends: 0 });

    stopVoiceActivity();
    await startLoop();
    await frame(SPEECH, 0.5, 1000);
    await frame(SPEECH, 0.625, 1030);
    await frame(SILENCE, 0, 1100);
    await frame(SILENCE, 0, 1800);
    await settle();

    expect(transcribed, 'the next utterance was transcribed').toHaveLength(1);
    expect(transcribed[0]).toContain(0.625);
    expect(transcribed[0], 'a sample of the stopped loop').not.toContain(0.375);
  });

  // S6: premise: the stop comes inside an utterance; no consumer is armed.
  it('after_a_stop_mid_utterance_the_next_loop_starts_its_own_utterance', async () => {
    const recorder = subscribeRecorder();
    await startLoop();
    await frame(SPEECH, 0.25, 0);
    expect(recorder, 'an utterance is open at the stop').toEqual({ starts: 1, ends: 0 });

    stopVoiceActivity();
    await startLoop();
    await frame(SPEECH, 0.5, 1000);
    expect(recorder, 'the next loop\'s first speech frame starts an utterance').toEqual({ starts: 2, ends: 0 });
    await frame(SILENCE, 0, 1100);
    await frame(SILENCE, 0, 1800);
    expect(recorder).toEqual({ starts: 2, ends: 1 });
  });

  // S7: premise: one subscriber implements onLoopStopped and one does not.
  it('a_stop_tells_each_subscriber_once_after_the_release_and_a_second_stop_tells_nobody', async () => {
    const told: Array<ReturnType<typeof _peekState>> = [];
    unsubscribe.push(subscribePcm({ onFrame: () => undefined, onLoopStopped: () => { told.push(_peekState()); } }));
    const recorder = subscribeRecorder();
    await startLoop();

    stopVoiceActivity();
    expect(told, 'told once, with the loop already released').toEqual([null]);
    stopVoiceActivity();
    expect(told, 'nothing was released, so nobody is told').toEqual([null]);

    await startLoop();
    await frame(SPEECH, 0.25, 0);
    expect(recorder, 'a subscriber without the hook still works').toEqual({ starts: 1, ends: 0 });
  });

  // S8: premise: the subscriber stops the loop again from inside onLoopStopped.
  it('a_subscriber_that_stops_again_when_told_is_told_once', async () => {
    let told = 0;
    unsubscribe.push(subscribePcm({ onFrame: () => undefined, onLoopStopped: () => { told += 1; stopVoiceActivity(); } }));
    await startLoop();

    expect(() => stopVoiceActivity()).not.toThrow();

    expect(told).toBe(1);
    expect(_peekState()).toBeNull();
  });

  // S9: premise: the subscriber starts a new loop from inside onLoopStopped.
  it('a_subscriber_that_starts_a_loop_when_told_keeps_it', async () => {
    let restart: Promise<boolean> | null = null;
    unsubscribe.push(subscribePcm({ onFrame: () => undefined, onLoopStopped: () => { if (!restart) restart = startVoiceActivity(); } }));
    const old = await startLoop();

    stopVoiceActivity();

    expect(restart, 'the subscriber was told').not.toBeNull();
    await expect(restart).resolves.toBe(true);
    const next = _peekState();
    expect(next).not.toBeNull();
    expect(next).not.toBe(old);
    expect(next!.active).toBe(true);
  });
});
```

| Case | Red on the base because | After M1 |
|---|---|---|
| S0 | green guard: the pre-roll and the speech reach one job (no stop involved) | green |
| S1 | the stale tap flag fires no start in the next loop, and transformersStt keeps its ring, so the job holds 0.25 and 0.375 | red (transformersStt still `speaking`) |
| S2 | the pre-roll holding 0.25 survives the stop and leads the next utterance | red (no hook yet) |
| S3 | transformersStt never gets its end; its `speaking` flag stays true, so the next start is ignored and the job holds 0.25 | red |
| S4 | nobody is told, so the old microphone's pre-roll leads the next utterance | red |
| S5 | the stale tap flag fires no start, so whisperStt keeps appending to its pre-stop ring (0.375) | green |
| S6 | no `onSpeechStart` for the next loop's first speech frame (starts stays 1) | green |
| S7 | `onLoopStopped` is never called (`told` stays `[]`) | green |
| S8 | never called (`told` is 0) | green |
| S9 | never called (`restart` stays null) | green |

**File 2, amended: `ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts`.** Append a new describe at the end of the file (reuses its harness: `subscribeProbe`, `begin`, `pump`, `plugIn`, `deviceChange`, `advance`, `settle`). SEARCH:
```ts
    expect(md.getUserMedia, 'a device plugged in after that is a change from the list of that open').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 4', missingChoice: null });
  });
});
```
REPLACE:
```ts
    expect(md.getUserMedia, 'a device plugged in after that is a change from the list of that open').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 4', missingChoice: null });
  });
});

describe('BF-1032: a stop leaves no utterance for a reopen to wait on', () => {
  // F1: premise: the stop came inside an utterance, and the next loop has heard no speech.
  it('a_stop_mid_utterance_then_a_start_leaves_no_reopen_waiting', async () => {
    const probe = subscribeProbe();
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);
    expect(probe.ends).toBe(0);

    stopVoiceActivity();
    await expect(startVoiceActivity()).resolves.toBe(true);
    await settle();
    expect(md.getUserMedia, 'the new start opened once').toHaveBeenCalledTimes(2);

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the reopen did not wait on the utterance the stop ended').toHaveBeenCalledTimes(3);
  });

  // F2: premise: the last subscriber leaves inside an utterance, on the same loop.
  it('with_the_last_subscriber_gone_mid_utterance_a_reopen_does_not_wait', async () => {
    const probe = subscribeProbe();
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);
    probe.unsubscribe();

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'nobody listens, so the reopen does not wait').toHaveBeenCalledTimes(2);
  });
});
```

| Case | Red on the base because | After M1 |
|---|---|---|
| F1 | `_reopenWhenQuiet` reads the stale flag and polls (`:481-485`), so there are still 2 opens after the debounce | green |
| F2 | green guard: the last-subscriber reset (`:844-846`) already clears the flag on the base | green |

**Existing cases that must stay green unchanged (they exercise the moved lines):**
- `voiceActivity.fanout.test.tsx`: every case, including `:205-244` (a stop in `onSpeechEnd`) and `:262-277`. Its recorders implement no hook.
- `voiceActivity.inflight.test.tsx`, `voiceActivity.hangover.bf1025.test.ts`, `voiceActivity.deviceFollow.bf1022.test.ts` D5/D6 (`:426-480`, close-as-captured on reopen), `whisperStt.test.ts`, `transformersStt.test.ts`, `conversationController.hangover.bf1025.test.ts`.

## 5. Enumeration (for the reviewer)

**Production consumers of the tap contract.**
- Command: Grep `subscribePcm|PcmTapHandler` over `ui/src`, excluding `__tests__`. Five subscribers:

| Consumer | Subscribes | Callbacks | Effect of this change |
|---|---|---|---|
| `transformersStt.ts` | `:835` | frame, start, end, **`onLoopStopped` (new)** | drops ring and pre-roll on a stop |
| `whisperStt.ts` | `:164` | frame, start, end | none in production: nothing arms it (Absence Verified). Correct through the per-loop state (S5) |
| `conversationController.ts` (base) | `:364`, handler `:354-363` | `onSpeechStart`, hangover | after a stop mid-utterance, the next loop's first speech now fires `onSpeechStart` (`_onVadSpeechStart`); before, it fired none |
| `bargeInDetector.ts` | `:134`, handler `:78` | `onFrame` only | none |
| `ProfileChatTab.tsx` (base) | `:459` | `onFrame` only (meter) | none |

**Tests that run the real `voiceActivity` tap.**
- Command: Grep `_processFrame|_resetPcmSubscribers` in `__tests__`. 12 files: `conversationController.hangover.bf1025`, `transformersStt`, `speechMicDevice.bf1022`, `whisperStt`, `BridgeEnvironment.mic.bf1022`, `voiceActivity`, `voiceActivity.inflight`, `voiceActivity.hangover.bf1025`, `voiceActivity.fanout`, `voiceActivity.deviceFollow.bf1022`, `src/__tests__/ProfileChatTab.bf1022`, `src/__tests__/voiceActivity`.
- They are all in M1's focused command.

**Factory mocks.**
- `vi.mock(...voiceActivity)` appears in 18 files and `vi.mock(...transformersStt)` in 25.
- No production module imports a new name: `onLoopStopped` is a type member, and `_tellLoopStopped` is private. No mock needs a change.

**`?raw` scanners.**
- None of `voiceActivity.ts` or `transformersStt.ts`.
- `whisperStt.test.ts:31` scans `whisperStt.ts`, which does not change.

**Stop paths.**
- `stopVoiceActivity(` in production: `App.tsx:119`, `:123`; `CompactApp.tsx:139`, `:143`; `hearingLink.ts:39`.
- The two internal releases (`:500`, `:529`) are reopen paths and do not tell.

**Rows with no mutation.**
- The ring clear in T-a has no row. `onSpeechStart` overwrites the ring (`:656`), and `onSpeechEnd` sends nothing while `speaking` is false (`:665`), so the clear only bounds how long the stopped microphone's audio stays in memory.
- `_resetPcmSubscribers`' reset (V-l) is a test seam and has no row.

## 6. Mutation table (M3)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; it must print 1 in its file. Two rows may share an `old`.
- The baseline passes first. Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record.

**Part B1032** = `npx vitest run src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts`

10 rows:

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| V1 | va | `  if (released) _tellLoopStopped();` | (empty) | S1 |
| V2 | va | `  const released = _state !== null \|\| _pending !== null;` | `  const released = true;` | S7 |
| V3 | va | V2's `old` | `  const released = _state !== null;` | S4 |
| V4 | va | `    tapSpeaking: false,` | `    tapSpeaking: true,` | S6 |
| V5 | va | `  if (!ended && _state?.tapSpeaking === true) {` | `  if (!ended && false) {` | `a_devicechange_mid_utterance_waits_for_the_end_of_speech_then_reopens` (existing D6) |
| V6 | va | `  if (!loop \|\| !loop.tapSpeaking) return;` | `  if (!loop) return;` | D6 (as V5) |
| V7 | va | `      _state.tapSpeaking = false; // nobody listens: no reopen waits on this utterance` | (empty) | F2 |
| V8 | va | `  _releaseLoop(); // BF-1032 (#1979): released first, so a subscriber told of the stop finds no loop` | `  _tellLoopStopped(); _releaseLoop();` | S7 |
| T1 | ts | `      owner.speaking = false; // the next loop's first speech opens a new utterance` | (empty) | S1 |
| T2 | ts | `      owner.preroll = []; owner.prerollCount = 0; // the pre-roll is the stopped microphone's audio too` | (empty) | S2 |

- `va` = `ui/src/audio/voiceActivity.ts`; `ts` = `ui/src/audio/transformersStt.ts`.
- The `\|` in V2, V3 and V6 is a table escape: the file holds a plain `||`.
- V2 under S8 recurses until the stack overflows inside a Tier-2 catch. S7 is the named kill.
- A mutant may fail more cases than its named one; record the named one.

## 7. No browser spec

The cases run the real tap, the real speech-to-text consumers and their real handlers, with doubles only at the microphone, the detector score and the worker. A browser run needs a real microphone and a stop timed inside speech, and would show nothing these cases cannot.

## 8. Milestones (each Builder delegation at about 150 tool calls or fewer; tests first)

Run from `ui/`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | File 1, File 2, `voiceActivity.ts` (V-a to V-l) | On the base first: Part B1032. Each case must be red or green as in §4 for its stated reason. vitest does not type-check, so the base run fails at runtime, not at compile. Then V-a to V-l; Part B1032 again (§4's "After M1" column); `npx tsc -b`; `npx vitest run src/audio/__tests__ src/__tests__/voiceActivity.test.ts src/__tests__/ProfileChatTab.bf1022.test.tsx src/components/bridge/__tests__/BridgeEnvironment.mic.bf1022.test.tsx` | each case's red or green with its reason; the count before and after |
| M2 | `transformersStt.ts` (T-a) | Part B1032 all green; `npx tsc -b`; M1's folder command plus `src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf1029.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/__tests__/voiceE2E.smoke.test.tsx`; then the whole UI suite `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M3 | none | the §6 campaign | the campaign of record |
| M4 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | §12; `gen_ad_ledger.py --check` | the tracking |

- **Leftovers (AD-1359).** Nothing is expected to become unused. `grep -c -E "_speechActiveForTap|_silenceStartAt"` over `ui/src` must print 0 for every file.
- **Silence in this prompt.** List every judgement you made where this prompt is silent.
- **Departures.** A departure that amends a §4 case or a §6 row amends that row in the same edit. If S4's `settle()` does not let the cancelled startup finish, add a second `settle()` and record it.

## 9. What does not change

- **Reopens.** The reopen and reopen-limit paths still close the utterance as captured (`_flushSpeechForReopen`), so D5 and D6 run unchanged.
- **The frame path.** `_loopStale` and every stale-frame check, the hangover values, `PREROLL_SAMPLES` and `MAX_UTTERANCE_SAMPLES` are unchanged.
- **Other consumers.** whisperStt, conversationController, bargeInDetector and the ProfileChatTab meter are unchanged.
- **Jobs already sent** to the worker before a stop are not cancelled: they are speech that ended before the stop.

## 10. Follow-ups and inheritance

**Considered and left:**
- A stream given up at the reopen limit, or replaced by a reopen, leaves at most 600 ms of pre-roll that leads the next utterance. It is the same speaker, and BF-1022's close-as-captured rule covers it.
- `bargeInDetector`'s onset count and cooldown carry across a stop. That is not audio and not speech-to-text, and the file belongs to #1959 slice 2.

**Inherited by:**
- **#1959 slice 2**: any new tap subscriber that buffers audio implements `onLoopStopped`.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1032 (#1979), UI only. The PCM tap's speech-boundary state moves from two module variables onto the loop object, so a new loop starts quiet. An explicit `stopVoiceActivity()` that releases a running loop or a pending startup now calls the new optional `PcmTapHandler.onLoopStopped()` on every subscriber, once, after the release. transformersStt implements it by dropping its utterance in progress and its 600 ms pre-roll. This changes a tap contract. Contract: `prompts/bf-1032-vad-tap-loop-stop.md`.
>
> **Properties.**
> 1. Production lines change only in `voiceActivity.ts` (V-a to V-l) and `transformersStt.ts` (T-a).
> 2. No reference to `_speechActiveForTap` or `_silenceStartAt` remains. Every former read or write is on `loop`, the frame's issuing loop, inside `_processFrame`, or on `_state` in `_reopenWhenQuiet`, `_flushSpeechForReopen`, the last-subscriber reset and the test seam.
> 3. `onLoopStopped` is called once per stop that released something, after `_releaseLoop`, on a snapshot of the subscribers. A throwing subscriber does not block the others. A re-entrant stop is not told again; a re-entrant start keeps its loop.
> 4. The reopen and limit paths still close as captured and never call `onLoopStopped`.
> 5. transformersStt's hook clears `speaking`, ring and pre-roll only. It sends nothing and does not touch `active`, jobs or listeners.
> 6. The contract change is additive and optional. Consumers without the hook (§5) behave as before, except that the next loop's first speech now fires `onSpeechStart` after a stop mid-utterance.
> 7. Each §6 `old` occurs exactly once.
>
> **Ask the reviewer to:**
> - check every place that sets or replaces `_state` (`_releaseLoop`, `_startup`'s assignment) against the move;
> - check a stop raised inside each fan-out (frame, start, end) against S3 and `voiceActivity.fanout.test.tsx`;
> - check the consequence for `conversationController`'s `_onVadSpeechStart` (a start after a stop mid-utterance) in its merged form;
> - check whether anything else keeps speech-to-text audio across a stop;
> - check §4's timing statements against `_processFrame` and the pre-roll trim.
>
> **Tags.** Severity, reach, regression and size, as before.
>
> **Consumers.** The five in §5, the 12 real-tap test files and the factory mocks (§5).
>
> **Live probes.** None.

## 12. Tracking (M4, in this order)

**Verify-first on the base of the day.**
- `PROGRESS.md:3` starts with `**BF-1088 (` if #2183 merged first, else `**BF-1029 slice 1 (`.
- `DECISIONS.md` has `## Era V — Civilization (Phases 31-36)` (`:11` at `efbc202d3`).
- If either check fails, put the entries at the top and report it.

1. **This prompt:** append `## Build notes` with the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry, using the host's local date: `**BF-1032 (<date>), #1979 -- a stop of the speech loop no longer lets the stopped microphone's audio into the next utterance.**` Bullets:
   - Cause: §1 items 1–4.
   - Change: §2; rebuild `ui/dist`, no restart.
   - Tests: "§4's counts; the mutation campaign of record".
   - The Captain sees: nothing new. After a hearing refusal or a speech toggle mid-sentence, his next utterance holds only his own words.
   - The contract path.
3. **`DECISIONS.md`:** directly under the Era V heading, above the current top entry. ASCII:

   ### BF-1032 -- a stop of the speech loop drops the stopped microphone's audio: the tap's speech state is per loop, and subscribers are told to discard (<date>, #1979)
   - **The rule.** The PCM tap's speech-boundary state (speaking, silence clock) belongs to the loop that heard it, so a new loop starts with no utterance open. An explicit stop (`stopVoiceActivity`) that releases a running loop or a pending startup then calls the optional `onLoopStopped` on every tap subscriber, once, after the release: the subscriber drops every sample it holds (the utterance in progress and its pre-roll) and sends nothing. The local speech-to-text consumer does so. A device reopen is not a stop: it still closes the utterance as captured (BF-1022).
   - **Why.** The tap state outlived a stop, so the next loop's speech fired no start, and the local speech-to-text sent the stopped microphone's audio as the start of the next utterance. Its 600 ms pre-roll did the same even with no utterance open, and a stop raised by one subscriber could strand a later one mid-utterance. On a hearing refusal (AD-1378) that mixes a refused microphone into speech-to-text. The stale flag also made a due device reopen wait up to 8 s.
   - **Not covered.** The pre-roll of a stream replaced by a reopen or given up at the reopen limit still leads the next utterance (same speaker, BF-1022's rule). The barge-in detector's onset state across a stop. Jobs sent before the stop are not cancelled.
   - **Rejected.** Closing the utterance as captured on a stop (would transcribe a refused microphone, and speech the Captain turned off); resetting the two module variables only (the consumers keep their buffers); a hook only for stops mid-utterance (misses the pre-roll and the subscriber stranded by another's stop); a hook in the whisper consumer (no production arm, and its next start replaces its buffer).
4. **`docs/development/roadmap.md`:** no row. The Bug Tracker table stops at BF-927, and the issue is the record.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

**Subject:**
- No `AD-` or `BF-`, and none of close, fix or resolve.
- Example: `HXI speech: a stopped loop's audio stays out of the next utterance`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect:
  - discard on an explicit stop, close-as-captured on a reopen;
  - the hook fires on every stop that releases, because of the pre-roll;
  - whisperStt is unchanged, and why;
  - the tap-contract change is additive and optional.
- Review rounds and `Size findings: <n>`.
- The broad gate's label `bf-1032`, its kind and its worker count.
- "No live check needed" and why (§ Captain, below).
- `Refs #1935` and `Refs #1955` appear with no closing word before them.
- The body ends with exactly `Closes #1979.`

**Commit messages** end with `Refs #1979`.

**Pre-push scan (the orchestrator).** Each must print nothing:
- `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`
- the same `grep` over the PR title, and over the PR body file with its final `Closes #1979.` line removed.

**The Captain.**
- No decision and no live check are needed. The defect needs a stop inside an utterance, which he cannot trigger on purpose, and S1–S4 reproduce it at the seam.
- He rebuilds `ui/dist` when convenient.
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file. Each SEARCH block of §3 and §4 occurs once in its file.
2. `git diff --name-only origin/main...HEAD` lists only these files:
   - `ui/src/audio/voiceActivity.ts`
   - `ui/src/audio/transformersStt.ts`
   - `ui/src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx`
   - `ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts`
   - `prompts/bf-1032-vad-tap-loop-stop.md`
   - `PROGRESS.md`
   - `DECISIONS.md`
   - the ledger pair (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`, whichever the generator changes)
3. All M1 and M2 commands exit 0, and the §4 cases pass. Report the whole-suite count measured at M2.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1032 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1032 --receipt logs/gates/bf-1032.receipt.json`.
7. The §13 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Prior art:**
- **External.** Silero-based `@ricky0123/vad-web` `MicVAD` has `submitUserSpeechOnPause`, default `false`. With `true`, a pause ends the segment through `onSpeechEnd`, or `onVADMisfire` if too short ([API](https://docs.vad.ricky0123.com/user-guide/api/); [fork reference](https://therealtimex.github.io/vad/user-guide/api)). Adopted as the same split: an explicit stop discards (their default), while a device reopen flushes, the way BF-1022 already does. The external review is limited to one search because this is a bug fix; `docs/research/reference-projects.md` was not reviewed.
- **Internal:**
  - BF-1022's `_flushSpeechForReopen` is the reopen counterpart, kept as is.
  - UH1's `_loopStale` causes the stranded-subscriber case (S3).
  - BF-310's pre-roll is the leak S2 closes.
  - BF-316's hangover sets §4's timing.

**Blind spots found and settled:**
1. The pre-roll leaks with no utterance open: the hook fires on every releasing stop (S2).
2. A stop during a reopen's pending startup: `_pending` counts as released (S4).
3. Re-entrant stop or start from the hook: tell after release (S8, S9).
4. A subscriber stranded by another's stop: the hook reaches every subscriber (S3).
5. The reopen deferral and `reopenDue` reach through the stale flag: removed by the move (F1).
6. Float32 markers: exact binary fractions only, or a negative assertion passes vacuously.

## 16. Verified Against Codebase (2026-12-17, `efbc202d3`, tree `0d80c17a`)

The work tree's `voiceActivity.ts`, `transformersStt.ts`, `whisperStt.ts`, `ui/src/audio/__tests__/` and `ui/src/__tests__/` equal the base (`git diff --stat efbc202d3 -- …` is empty; HEAD adds only `prompts/bf-1088-held-call-speech.md`). Base-only files were read with `git show efbc202d3:<path>`.

```
voiceActivity.ts
  :77-89   export interface PcmTapHandler { … speechEndHangoverMs?: number; }
  :96      const _pcmSubscribers: Set<PcmTapHandler> = new Set();
  :97      let _speechActiveForTap = false;
  :107-108 const SILENCE_HANGOVER_MS = 700; let _silenceStartAt: number | null = null;
  :120-145 interface LoopState { … untrack: (() => void) | null; }
  :150-152 function _loopStale(loop) { return loop !== _state || !loop.active || loop.endpointOff; }
  :195-232 boundary block (:197 start, :208 reset, :213-221 end after _speechEndHangoverMs())
  :320     let _pending: Promise<boolean> | null = null;
  :479-489 _reopenWhenQuiet (:481 `if (!ended && _speechActiveForTap) {`)
  :499-500 limit path: _flushSpeechForReopen(); _releaseLoop();
  :528-529 _reopenNow: _flushSpeechForReopen(); _releaseLoop();
  :535-547 _flushSpeechForReopen (closes as captured)
  :736-750 _state = { … guard, guardOwner: owner, untrack, };
  :764-769 stopVoiceActivity: _endFollow(); _releaseLoop(); publishSpeechMicStatus({ state: 'off' });
  :771-824 _releaseLoop (generation bump, _pending = null, _state = null)
  :840-848 subscribePcm (:844-846 last-subscriber reset)
  :856-859 _resetPcmSubscribers
transformersStt.ts
  :73 MAX_UTTERANCE_SAMPLES; :80 PREROLL_SAMPLES = Math.floor(SAMPLE_RATE * 0.6)
  :300-310 _cancelCapture clears ring, preroll, speaking
  :580-626 _dispatch (posts 'transcribe' with merged samples)
  :628-673 _buildTapHandler (:632-646 preroll; :653-660 onSpeechStart; :661-671 onSpeechEnd)
  :835 subscribePcm(_buildTapHandler(owner))
whisperStt.ts  :121-154 handler (:127-129 gate; :142 ring replaced on start; :145-152 end); :160 armWhisperStt; :164 subscribePcm
whisperLoader.ts :37-40 interface WhisperHandle { transcribeBuffer(buffer, sampleRate): Promise<string>; }
speechMicDevice.ts :105-109 requestSpeechMicReopen()
conversationController.ts @efbc202d3: :51-53 aliases of transformersStt; :56-57 subscribePcm/PcmTapHandler; :354-364 vadHandler (onSpeechStart, speechEndHangoverMs)
ProfileChatTab.tsx @efbc202d3: :39 armTransformersStt as armWhisperStt; :48 import subscribePcm; :459 subscribePcm({ onFrame … })
bargeInDetector.ts :17 import; :78 handler (onFrame only); :134 subscribePcm(handler)
IntentSurface.tsx :12 armTransformersStt as armWhisperStt
CameraLiveIndicator.tsx :19 import { onTranscribing } from '../../audio/whisperStt'
App.tsx :117-124 (stop :119, :123; deps [vadEnabled]); CompactApp.tsx :139, :143; hearingLink.ts :31-41 (stop :39)
git merge-base --is-ancestor 092f87de1 efbc202d3 → ancestor (AD-1378 UH1)
tests: voiceActivity.fanout.test.tsx :205-244, :262-277; voiceActivity.inflight.test.tsx :407-442 (Worker0 harness);
       voiceActivity.deviceFollow.bf1022.test.ts :222-308 helpers, :426-480 D5/D6, :1506-1512 file end; whisperStt.test.ts :31, :139-141
vi.mock(...voiceActivity) 18 files; vi.mock(...transformersStt) 25 files
PROGRESS.md:3 "**BF-1029 slice 1 (2026-12-17), #1964"; DECISIONS.md:11 Era V heading, :13 BF-1029 slice 1
scripts/ad_ceiling.py → CEILING AD-1433 (no allocation needed)
```

### Absence Verified (2026-12-17)

```
CLAIM: nothing in production arms whisperStt's tap
RUN:   Grep "whisperStt['\"]" ui/src ; Grep "armWhisperStt" ui/src (non-test)
FOUND: whisperStt imported only by CameraLiveIndicator.tsx:19 (onTranscribing) and its own test;
       every production armWhisperStt is `armTransformersStt as armWhisperStt` (conversationController.ts:51, IntentSurface.tsx:12, ProfileChatTab.tsx:39)
HOLDS: yes

CLAIM: no test reads _speechActiveForTap or _silenceStartAt
RUN:   Grep "_speechActiveForTap|_silenceStartAt" ui
FOUND: voiceActivity.ts only (:97 :108 :197-221 :481 :536-538 :845 :858)
HOLDS: yes

CLAIM: onLoopStopped, _tellLoopStopped, tapSpeaking, tapSilenceStartAt are new
RUN:   Grep "onLoopStopped|_tellLoopStopped|tapSpeaking|tapSilenceStartAt" ui
FOUND: 0
HOLDS: yes (this prompt introduces them)

CLAIM: no ?raw scanner reads voiceActivity.ts or transformersStt.ts
RUN:   Grep "\?raw" ui/src
FOUND: whisperStt?raw (whisperStt.test.ts:31) and unrelated files; neither changed file
HOLDS: yes

CLAIM: no test compares a whole LoopState
RUN:   Grep "LoopState" ui/src ; Grep "_peekState\(\)\)\.toEqual|toStrictEqual\(.*_peekState" ui/src/**/__tests__
FOUND: LoopState only in voiceActivity.ts (:120 :147 :150 :250 :827); no whole-state comparison
HOLDS: yes
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git rev-parse HEAD^{tree}`, or report the base. If `origin/main` moved past `efbc202d3`, re-run every grep above first.
2. Each SEARCH block of §3 and §4 occurs once in its file. Applying them to the base gives the files byte for byte.
3. `grep -n "subscribePcm\|onLoopStopped" ui/src/audio/conversationController.ts` shows the subscription and no `onLoopStopped`. This holds after #2183 merges too.
4. `grep -c -F "a device plugged in after that is a change from the list of that open" ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts` prints 1.

## Build notes

Written at M4 on 2026-12-17 from the tree at `52c848b4c` (M2's commit, branch `fix/bf-1032-vad-tap-loop-stop-20261217`), the Builders' reports and the orchestrator's own runs. The counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its run.

### What was built

| Commit | Milestone | Content |
|---|---|---|
| `7297f9d33` | this prompt | the Architect's 2026-12-17 draft, written against `origin/main` `efbc202d3` |
| `1f0de1498` | M1 (Builder `bf1032-m1`) | `voiceActivity.ts` (V-a to V-l), File 1 `ui/src/audio/__tests__/voiceActivity.loopStop.bf1032.test.tsx`, and File 2's describe appended to `voiceActivity.deviceFollow.bf1022.test.ts` |
| `52c848b4c` | M2 (Builder `bf1032-m2`) | `transformersStt.ts` (T-a) |

At `52c848b4c`, `git log --oneline origin/main..HEAD` lists these three; `origin/main` is `3cb726247`, the merge of PR #2188 (the previous change of this lane), and is this change's base. M3 is the orchestrator's mutation campaign and changes no file (section 8); its record is below. M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. `docs/development/roadmap.md` gets no row (section 12 item 4).

The code and the tests are the blocks of sections 3 and 4 byte for byte: the orchestrator's script `verify_blocks_bf1032.py` applied V-a to V-l to the base `voiceActivity.ts`, T-a to the base `transformersStt.ts` and File 2's block to the device-follow test, and took File 1 from its code block; the four results equal the tree's files exactly. Git blobs at `52c848b4c`, first 12 hex digits: `voiceActivity.ts` `30cf15d8c570`, `transformersStt.ts` `cb40bd47ce80`, File 1 `31f5e274d532`, `voiceActivity.deviceFollow.bf1022.test.ts` `19b9a09fa662`. `voiceActivity.ts`, `transformersStt.ts` and `whisperStt.ts` are identical at `efbc202d3` and at the base.

### Red first

Each new case was run against the unchanged code before the change: the orchestrator's runs on a scratch export of PROMPT's commit `7297f9d33` with the two test files copied in, which the Builders' runs agreed with. Part B1032 (section 6) is `npx vitest run --maxWorkers=2 --cache=false` on `voiceActivity.loopStop.bf1032.test.tsx` and `voiceActivity.deviceFollow.bf1022.test.ts`: 55 tests (File 1's 10 and the device-follow file's 45: its 43 existing cases, F1 and F2). **On the unchanged base code: 10 failed, 45 passed.** Every red case fails at its own assertion, after its premise held.

| Case | On the unchanged base code |
|---|---|
| S0 | green: a guard (with no stop the pre-roll and the speech reach one job) |
| S1 | red: `a sample of the stopped loop: expected [0.25, ...] to not include 0.25` |
| S2 | red: `the stopped loop's pre-roll: ... not include 0.25` |
| S3 | red: `the stranded utterance of the stopped loop: ... not include 0.25` |
| S4 | red: `the old microphone's pre-roll: ... not include 0.25` |
| S5 | red: `a sample of the stopped loop: expected [0.375, ...] to not include 0.375` |
| S6 | red: `the next loop's first speech frame starts an utterance: expected { starts: 1, ends: 0 } to deeply equal { starts: 2, ends: 0 }` |
| S7 | red: `told once, with the loop already released: expected [] to deeply equal [ null ]` |
| S8 | red: `expected 0 to be 1 // Object.is equality` |
| S9 | red: `the subscriber was told: expected null not to be null` |
| F1 | red: `the reopen did not wait on the utterance the stop ended: expected "vi.fn()" to be called 3 times, but got 2 times` |
| F2 | green: a guard (the last-subscriber reset already clears the flag) |
| the 43 existing cases | green |

**After M1 alone** (`1f0de1498`: `voiceActivity.ts` changed, `transformersStt.ts` not): 4 failed, 51 passed. S1 to S4 are red with the same texts as on the base (S6 is green, so the next loop's start fires, but `transformersStt.ts` ignores it while `speaking` and has no hook for the pre-roll cases and the stranded consumer); S0, S5 to S9, F1, F2 and the existing cases are green. **After M2** (`52c848b4c`): 55 of 55 green.

### Counts on the built tree

Each is the orchestrator's run at the milestone named, except the baseline, which is the M1 Builder's, and `npx tsc -b`, which is each Builder's run (the orchestrator's runs agree). The Builders' commit messages give the same counts. The baseline is the same command before the new files were added.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `1f0de1498` (M1) and at `52c848b4c` (M2) | exit 0 both times |
| M1's focused command, baseline | `npx vitest run --maxWorkers=2 --cache=false src/audio/__tests__ src/__tests__/voiceActivity.test.ts src/__tests__/ProfileChatTab.bf1022.test.tsx src/components/bridge/__tests__/BridgeEnvironment.mic.bf1022.test.tsx` on the base | 55 files and 743 tests passed |
| M1's focused command | the same, at `1f0de1498` | 56 files and 755 tests: 751 passed and the four expected failures (S1 to S4); the difference to the baseline is File 1 and the new cases of section 4 |
| M2's focused command | M1's command plus `src/__tests__/transformersStt.bf1011.test.tsx`, `src/__tests__/transformersStt.bf1029.test.tsx`, `src/__tests__/transformersStt.bf301.test.tsx` and `src/__tests__/voiceE2E.smoke.test.tsx`, at `52c848b4c` | 60 files and 875 tests, all passed (the four added files hold 120 tests) |

Two more checks at `52c848b4c`: `grep -c -E "_speechActiveForTap|_silenceStartAt"` over `ui/src` prints 0 for every file (section 3.1, and the leftovers rule of section 8; M4's own check), and no `?raw` scanner reads `voiceActivity.ts` or `transformersStt.ts` (section 16, "Absence Verified": the orchestrator's re-run at the base and M4's grep agree).

### The whole UI suite

The orchestrator's run on the M2 code commit `52c848b4c` in this work tree, `npx vitest run --maxWorkers=2 --cache=false`, 736.5 s wall (`peakTreeMB` 1,700): 549 files and 6,517 tests: 6,516 passed, 1 skipped, 0 failed (exit 0). The previous change of this lane measured 548 files and 6,505 tests (6,504 passed, 1 skipped) on its tree; the last code commit of that change (`33404b4b6`) has this change's base `ui` (`git diff --stat 33404b4b6 3cb7262470dfd37b742ddaaa0b284160eb1b2c8b -- ui` prints nothing) and differs from the measured `01b7243bc` by two comment lines. The difference is File 1 (one file, ten tests) and File 2's two cases. `src/` and `tests/` (Python) are byte-identical to `origin/main` (`git diff --stat origin/main HEAD -- src tests` prints nothing), so no failure of this suite can come from a Python file. This is a measurement of this work tree, not the broad gate.

### Departures

One departure, of process; it amends nothing.

1. **The whole-suite run is the orchestrator's, after M2.** Section 8's M2 row and section 14 item 3 put the whole UI suite and its count at M2 and ask the Builder to report it. The lane's rule is that a Builder does not run it (a 900 s run on a shared host), so the orchestrator ran it on the M2 code commit `52c848b4c` after M2's commit; the measurement is under "The whole UI suite" above. Amends: nothing.

Nothing else departs: no case of section 4 and no row of section 6 changed, no block of section 3 differs from the tree (see "What was built"), and the Architect's text of every other section stands as drafted: section 4's "Counts (stated here only)" and section 6's rows are unchanged.

### Readings where this prompt was silent

M1 (File 1, File 2 and `voiceActivity.ts`):

- File 1 ends with a single trailing newline, which section 4's code block does not show.
- The Builder counted blocks and ran the per-case and folder runs with a Python 3.14 stdin script and the verbose reporter (the baseline used the default reporter).
- `git grep --untracked` was used where File 1 had to be visible before it was tracked.
- V-l resets only `tapSpeaking` in the test seam, as its REPLACE gives (the old seam also reset only its one flag).

M2 (`transformersStt.ts`):

- T-a's SEARCH was counted without its trailing newline.
- The `transformersStt.ts` "sha256" that the M2 brief (not in the repository) asked for was read as the sha256 of the on-disk bytes.
- M2 took M1's count of 755 from M1's commit message, and ran the folder command whole and in two disjoint parts.
- The new member mirrors the five-field clear in `_cancelCapture` (`transformersStt.ts:306-310`) without its `active`, unsubscribe and listener teardown, and shares no code (T-a's REPLACE text is binding).

The orchestrator:

- The red-first run on the base used a scratch export of PROMPT's commit with the two test files copied in, instead of swapping the tree's production files.
- The mutation campaign (M3) is the orchestrator's and ran after M2, before the documents.

### Campaign of record

The orchestrator's campaign of record (section 6's rules), run in full on the built tree: **10 of 10 rows killed by the case each row names; 0 restore failures.**

- **Candidate.** `52c848b4c0467e7abe3c49ea61db080aac2e9342` (tree `4a29614e035d6dbef59a162a316ab99fab0d94d6`; `ui` tree `9b22752c43f95fbacfda632f19de8439311cad8e`), M2's commit, exported by `git archive` of `ui/` to a scratch directory (1,050 files; `node_modules` a junction into the build work tree's install), run through the capped runner one command at a time. The commit that carries these notes changes no `ui` file.
- **Command (section 6, Part B1032).** `npx vitest run --maxWorkers=2 --cache=false` on `voiceActivity.loopStop.bf1032.test.tsx` and `voiceActivity.deviceFollow.bf1022.test.ts`. Baseline (no edit): 55 passed, 12.5 s.
- **Rows.** Each `old` occurs exactly once in its file's blob at the candidate (the spec generator `make_mut_spec_bf1032.py` checked that, and that each named case has its name in its test source at the candidate, before it wrote the spec; V3 reuses V2's `old`). Each row applied its edit to the export, ran the command and restored the file; the restored bytes hash equal to the candidate's blob (0 restore failures).
- **sha256 of the two mutated production files in the export** (working-tree line endings): `voiceActivity.ts` `8cbee66ddec6da6f70c6bd1f7e717ea4bbd1c4f250a9d32d6e16b6b2ee2f63d4` (blob `30cf15d8c570`) and `transformersStt.ts` `31ae6299eada427608ff05acca6f654b05a4a01e98672d5161ae016a41f97dd8` (blob `cb40bd47ce80`).
- **How a row is read.** The harness lists at most 12 failing titles per row in its JSON; the table is built from each row's full log, and a row counts as killed only when its named case is among the failing titles; a mutant may fail more cases than its named one (the last column).

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| V1 | voiceActivity.ts | S1 | 7 failed, 48 passed | 6 |
| V2 | voiceActivity.ts | S7 | 2 failed, 53 passed | 1 |
| V3 | voiceActivity.ts | S4 | 1 failed, 54 passed | 0 |
| V4 | voiceActivity.ts | S6 | 34 failed, 21 passed | 33 |
| V5 | voiceActivity.ts | D6 | 3 failed, 52 passed | 2 |
| V6 | voiceActivity.ts | D6 | 2 failed, 53 passed | 1 |
| V7 | voiceActivity.ts | F2 | 1 failed, 54 passed | 0 |
| V8 | voiceActivity.ts | S7 | 3 failed, 52 passed | 2 |
| T1 | transformersStt.ts | S1 | 1 failed, 54 passed | 0 |
| T2 | transformersStt.ts | S2 | 2 failed, 53 passed | 1 |

Rows per mutated file: `voiceActivity.ts` 8 (V1 to V8) and `transformersStt.ts` 2 (T1 and T2). (D6 is the existing case `a_devicechange_mid_utterance_waits_for_the_end_of_speech_then_reopens` of the device-follow file.)

### Findings recorded

1. **Anchor, mock-count and file-count drift after the previous change merged.** Sections 5 and 16 cite lines of `efbc202d3` (`conversationController.ts:354-364`, the `vadHandler` and its subscription; `ProfileChatTab.tsx:459`); on the built tree the subscription is at `conversationController.ts:383` (the handler at `:373-382`) and `ProfileChatTab.tsx:460`. Section 16 says the work tree's `voiceActivity.ts`, `transformersStt.ts`, `whisperStt.ts`, `ui/src/audio/__tests__/` and `ui/src/__tests__/` equal `efbc202d3`: at this change's base (`3cb726247`) the three source files and `ui/src/__tests__/` still do (`git diff --stat efbc202d3 3cb7262470dfd37b742ddaaa0b284160eb1b2c8b -- <the three files>` prints nothing), but `ui/src/audio/__tests__/` differs by the previous change's `conversationController.heldTurn.bf1088.test.ts` (new) and the amended `conversationController.replyHold.bf1025.test.ts`. Section 16's "vi.mock(...voiceActivity) 18 files; vi.mock(...transformersStt) 25 files" (and section 5's) are dated figures of `efbc202d3`; at the base they are 20 and 27, because the previous change's two new test files (`conversationController.heldTurn.bf1088.test.ts` and `ProfileChatTab.bf1088.test.tsx`) mock both modules; a mock replaces the module, so neither file runs the real tap or the real consumers, and no case of this change depends on them. The 12 real-tap test files of sections 5 and 11 are the base's count; with File 1 the built tree has 13. The line numbers of `voiceActivity.ts` and `transformersStt.ts` that sections 1, 4, 5 and 16 cite are `efbc202d3`'s too, and this change's own edits move them (`stopVoiceActivity`, `voiceActivity.ts:764-769`, starts at `:775`; the subscription `transformersStt.ts:835` is `:841`). No `SEARCH` block of PROMPT drifted.
2. **The consumer of the new start.** After a stop mid-utterance the next loop's first speech frame now fires `onSpeechStart` (S6); `conversationController.ts` subscribes to the tap (`:383`) and implements no `onLoopStopped`. Section 11 asks the reviewer to check its start handler (`_onVadSpeechStart`) in its merged form: recorded here as a point for the review, not a finding.
3. **Section 12 item 4's Bug Tracker sentence.** Section 12 item 4 says the Bug Tracker table of `docs/development/roadmap.md` stops at BF-927. It does not: under `## Bug Tracker` (line 1131) the table holds only BF-682 and BF-683 (lines 1143 and 1144), and BF-927 occurs in the roadmap only at line 730, in an AD-753 row. The conclusion stands (no row is added; the issue is the record) and nothing in the roadmap was changed.
