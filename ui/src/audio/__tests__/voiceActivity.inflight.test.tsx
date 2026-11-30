/**
 * AD-1378 (#1935) S1-H, UH1 review round 3, findings R3-1 and R3-2: a frame whose score is pending
 * when its loop stops (or is replaced) is discarded, and a late voice-activity answer changes only
 * the loop that issued the request. The score and the POST are held with deferred promises, so every
 * case puts the loop change exactly between the request and its answer.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import * as silero from '../silero-vad';
import { usePerceptionModeStore } from '../../store/usePerceptionModeStore';
import {
  _processFrame,
  _peekState,
  _resetPcmSubscribers,
  startVoiceActivity,
  stopVoiceActivity,
  subscribePcm,
} from '../voiceActivity';
import {
  _primeTransformersModel,
  _resetTransformersStt,
  _setTransformersHealthSource,
  _setTransformersWorkerOverride,
  armTransformersStt,
} from '../transformersStt';

interface Deferred<T> { promise: Promise<T>; resolve(value: T): void; reject(reason: unknown): void }

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

type Score = (frame: Float32Array) => Promise<number>;

let scorers: Score[];
let postAnswers: Array<number | Deferred<{ status: number }>>;
let rejections: unknown[];
let unsubscribe: Array<() => void>;
let deliveries: { frames: number[]; starts: number; ends: number };

const onRejection = (reason: unknown): void => { rejections.push(reason); };

function frameOf(marker: number): Float32Array {
  const frame = new Float32Array(480);
  frame[0] = marker;
  return frame;
}

function installMicrophone(): void {
  const track = { stop: vi.fn() };
  const stream = { getTracks: () => [track], getAudioTracks: () => [track] };
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn(async () => stream) } });
}

/** One entry per loop started: the score function the loop's session answers with. */
function installSessions(): void {
  let created = 0;
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
    score: scorers[created++],
    destroy: vi.fn(),
  }));
}

function installFetch(): void {
  let asked = 0;
  vi.stubGlobal('fetch', vi.fn(async () => {
    const answer = postAnswers[asked++];
    return typeof answer === 'number' ? { status: answer } : answer.promise;
  }));
}

function subscribeAll(): void {
  deliveries = { frames: [], starts: 0, ends: 0 };
  unsubscribe.push(subscribePcm({
    onFrame: (frame) => deliveries.frames.push(frame[0]),
    onSpeechStart: () => { deliveries.starts += 1; },
    onSpeechEnd: () => { deliveries.ends += 1; },
  }));
}

async function startLoop(): Promise<NonNullable<ReturnType<typeof _peekState>>> {
  await expect(startVoiceActivity()).resolves.toBe(true);
  return _peekState()!;
}

async function settleMicrotasks(): Promise<void> {
  await new Promise<void>((done) => setImmediate(done));
}

beforeEach(() => {
  stopVoiceActivity();
  _resetPcmSubscribers();
  rejections = [];
  unsubscribe = [];
  scorers = [];
  postAnswers = [];
  deliveries = { frames: [], starts: 0, ends: 0 };
  process.on('unhandledRejection', onRejection);
  installMicrophone();
  installSessions();
  installFetch();
});

afterEach(async () => {
  await settleMicrotasks();
  process.off('unhandledRejection', onRejection);
  for (const off of unsubscribe) off();
  stopVoiceActivity();
  _resetPcmSubscribers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('a frame whose score is pending when its loop stops', () => {
  it('delivers_nothing_when_the_score_resolves_low_and_nothing_is_thrown', async () => {
    const pending = deferred<number>();
    let scored = 0;
    const answers = [Promise.resolve(0.9), Promise.resolve(0), pending.promise];
    scorers = [() => answers[scored++]];
    await startLoop();
    subscribeAll();
    await _processFrame(frameOf(1), 0);
    await _processFrame(frameOf(2), 100);
    expect(deliveries).toEqual({ frames: [1, 2], starts: 1, ends: 0 });
    const late = _processFrame(frameOf(3), 900);
    stopVoiceActivity();
    pending.resolve(0);

    await expect(late).resolves.toBeUndefined();
    await settleMicrotasks();
    expect(deliveries).toEqual({ frames: [1, 2], starts: 1, ends: 0 });
    expect(rejections).toEqual([]);
  });

  it('delivers_nothing_and_writes_no_speech_window_when_the_score_resolves_high', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise];
    const loop = await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    stopVoiceActivity();
    pending.resolve(0.9);

    await expect(late).resolves.toBeUndefined();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
    expect(loop.speechStartedAt).toBeNull();
    expect(rejections).toEqual([]);
  });

  it('leaves_a_replacement_loop_untouched_when_the_older_score_resolves_high', async () => {
    const pending = deferred<number>();
    let replacementFrames = 0;
    scorers = [() => pending.promise, async () => { replacementFrames += 1; return 0; }];
    await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    stopVoiceActivity();
    const replacement = await startLoop();
    pending.resolve(0.9);

    await expect(late).resolves.toBeUndefined();
    expect(replacement.speechStartedAt).toBeNull();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
    await _processFrame(frameOf(2), 10);
    expect(replacementFrames).toBe(1);
    expect(deliveries.frames).toEqual([2]);
    expect(rejections).toEqual([]);
  });

  it('is_not_delivered_when_its_loop_was_latched_off_while_the_score_was_pending', async () => {
    const pending = deferred<number>();
    let scored = 0;
    scorers = [(): Promise<number> => (scored++ === 0 ? pending.promise : Promise.resolve(0.9))];
    postAnswers = [503];
    await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    await _processFrame(frameOf(2), 0);
    await _processFrame(frameOf(3), 500);
    expect(_peekState()?.endpointOff).toBe(true);
    pending.resolve(0.9);

    await expect(late).resolves.toBeUndefined();
    expect(deliveries.frames).toEqual([2, 3]);
    expect(rejections).toEqual([]);
  });

  it('is_not_delivered_when_a_different_loop_is_current_even_if_its_own_flag_still_says_active', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise, async () => 0];
    const retired = await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    stopVoiceActivity();
    const replacement = await startLoop();
    retired.active = true;
    pending.resolve(0.9);

    await expect(late).resolves.toBeUndefined();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
    expect(replacement.speechStartedAt).toBeNull();
    expect(retired.speechStartedAt).toBeNull();
  });

  it('is_not_delivered_when_its_loop_is_no_longer_active', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise];
    const loop = await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    loop.active = false;
    pending.resolve(0.9);

    await expect(late).resolves.toBeUndefined();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
    expect(loop.speechStartedAt).toBeNull();
  });

  it('causes_no_speech_event_store_write_and_no_post_when_its_score_resolves_after_the_stop', async () => {
    const pending = deferred<number>();
    let scored = 0;
    scorers = [() => (scored++ === 0 ? Promise.resolve(0.9) : pending.promise)];
    const noted = vi.spyOn(usePerceptionModeStore.getState(), 'noteSpeechEvent');
    await startLoop();
    await _processFrame(frameOf(1), 0);
    const late = _processFrame(frameOf(2), 500);
    stopVoiceActivity();
    pending.resolve(0.9);

    await expect(late).resolves.toBeUndefined();
    expect(noted).not.toHaveBeenCalled();
    expect(vi.mocked(fetch)).not.toHaveBeenCalled();
  });

  it('returns_silently_when_its_score_rejects_after_the_stop', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise];
    await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    stopVoiceActivity();
    pending.reject(new Error('inference destroyed'));

    await expect(late).resolves.toBeUndefined();
    await settleMicrotasks();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
    expect(rejections).toEqual([]);
  });

  it('leaves_a_replacement_loop_untouched_when_the_older_score_rejects', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise, async () => 0];
    await startLoop();
    subscribeAll();
    const late = _processFrame(frameOf(1), 0);
    stopVoiceActivity();
    const replacement = await startLoop();
    pending.reject(new Error('inference destroyed'));

    await expect(late).resolves.toBeUndefined();
    expect(replacement.speechStartedAt).toBeNull();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
    await _processFrame(frameOf(2), 10);
    expect(deliveries.frames).toEqual([2]);
    expect(rejections).toEqual([]);
  });

  it('still_rejects_when_the_score_of_the_current_loop_rejects', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise];
    await startLoop();
    subscribeAll();
    const frame = _processFrame(frameOf(1), 0);
    const outcome = expect(frame).rejects.toThrow('inference failed');
    pending.reject(new Error('inference failed'));

    await outcome;
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
  });

  it('still_delivers_and_fires_the_speech_events_when_its_loop_is_current', async () => {
    const pending = deferred<number>();
    scorers = [() => pending.promise];
    const loop = await startLoop();
    subscribeAll();
    const frame = _processFrame(frameOf(1), 50);
    pending.resolve(0.9);
    await frame;

    expect(deliveries).toEqual({ frames: [1], starts: 1, ends: 0 });
    expect(loop.speechStartedAt).toBe(50);
  });
});

describe('a frame that arrives when its loop cannot take it', () => {
  it('is_not_scored_and_delivers_nothing_when_it_arrives_after_the_stop', async () => {
    const score = vi.fn(async () => 0.9);
    scorers = [score];
    await startLoop();
    subscribeAll();
    stopVoiceActivity();

    await expect(_processFrame(frameOf(1), 0)).resolves.toBeUndefined();
    expect(score).not.toHaveBeenCalled();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
  });

  it('is_not_scored_and_delivers_nothing_when_its_installed_loop_is_no_longer_active', async () => {
    const score = vi.fn(async () => 0.9);
    scorers = [score];
    const loop = await startLoop();
    subscribeAll();
    loop.active = false;

    await expect(_processFrame(frameOf(1), 0)).resolves.toBeUndefined();
    expect(score).not.toHaveBeenCalled();
    expect(deliveries).toEqual({ frames: [], starts: 0, ends: 0 });
  });

  it('is_not_scored_and_delivers_nothing_when_it_arrives_after_the_503_latch', async () => {
    const score = vi.fn(async () => 0.9);
    scorers = [score];
    postAnswers = [503];
    await startLoop();
    subscribeAll();
    await _processFrame(frameOf(1), 0);
    await _processFrame(frameOf(2), 500);
    expect(_peekState()?.endpointOff).toBe(true);
    expect(score).toHaveBeenCalledTimes(2);

    await expect(_processFrame(frameOf(3), 1000)).resolves.toBeUndefined();
    expect(score).toHaveBeenCalledTimes(2);
    expect(deliveries.frames).toEqual([1, 2]);
  });

  it('is_scored_when_its_loop_is_current_active_and_not_latched', async () => {
    const score = vi.fn(async () => 0);
    scorers = [score];
    await startLoop();
    subscribeAll();

    await _processFrame(frameOf(1), 0);
    expect(score).toHaveBeenCalledTimes(1);
    expect(deliveries.frames).toEqual([1]);
  });
});

describe('a voice-activity answer that arrives after its loop changed', () => {
  it('a_stale_503_does_not_latch_the_replacement_loop', async () => {
    const olderAnswer = deferred<{ status: number }>();
    postAnswers = [olderAnswer, 200];
    scorers = [async () => 0.9, async () => 0.9];
    await startLoop();
    await _processFrame(frameOf(1), 0);
    const olderPost = _processFrame(frameOf(2), 500);
    await settleMicrotasks();
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(1);
    stopVoiceActivity();
    const replacement = await startLoop();
    await _processFrame(frameOf(3), 0);
    await _processFrame(frameOf(4), 500);
    expect(vi.mocked(fetch)).toHaveBeenCalledTimes(2);
    expect(replacement.endpointOff).toBe(false);
    subscribeAll();
    olderAnswer.resolve({ status: 503 });

    await olderPost;
    expect(replacement.endpointOff).toBe(false);
    await _processFrame(frameOf(5), 1000);
    expect(deliveries.frames).toEqual([5]);
    expect(rejections).toEqual([]);
  });

  it('a_503_for_the_current_loop_still_latches_it', async () => {
    postAnswers = [503];
    scorers = [async () => 0.9];
    const loop = await startLoop();
    await _processFrame(frameOf(1), 0);
    await _processFrame(frameOf(2), 500);

    expect(loop.endpointOff).toBe(true);
    subscribeAll();
    await _processFrame(frameOf(3), 1000);
    expect(deliveries.frames).toEqual([]);
  });

  it('a_503_after_the_loop_stopped_with_no_replacement_throws_nothing', async () => {
    const answer = deferred<{ status: number }>();
    postAnswers = [answer];
    scorers = [async () => 0.9];
    await startLoop();
    await _processFrame(frameOf(1), 0);
    const post = _processFrame(frameOf(2), 500);
    await settleMicrotasks();
    stopVoiceActivity();
    answer.resolve({ status: 503 });

    await expect(post).resolves.toBeUndefined();
    expect(_peekState()).toBeNull();
    expect(rejections).toEqual([]);
  });
});

describe('the scoped speech-to-text consumer', () => {
  it('is_not_given_a_retired_microphones_frame_in_its_next_worker_job', async () => {
    _resetTransformersStt();
    const jobs: Array<{ samples: Float32Array }> = [];
    class Worker0 extends EventTarget {
      postMessage(message: any, transfer?: Transferable[]): void {
        const copy = structuredClone(message, { transfer: transfer ?? [] });
        if (copy.type === 'transcribe') jobs.push(copy);
      }
      terminate(): void {}
    }
    _setTransformersWorkerOverride(() => new Worker0() as unknown as Worker);
    _setTransformersHealthSource(async () => ({ engine: 'transformers', model: 'Xenova/whisper-tiny.en' }));
    await _primeTransformersModel();
    unsubscribe.push(armTransformersStt(Symbol('inflight-scope')));
    try {
      const pending = deferred<number>();
      let replacementScored = 0;
      scorers = [() => pending.promise, async () => (replacementScored++ === 0 ? 0.9 : 0)];
      await startLoop();
      const retired = _processFrame(frameOf(0.25), 0);
      stopVoiceActivity();
      await startLoop();
      pending.resolve(0.9);
      await retired;
      await _processFrame(frameOf(0.5), 1000);
      await _processFrame(frameOf(0), 1100);
      await _processFrame(frameOf(0), 2200);

      expect(jobs).toHaveLength(1);
      expect([...jobs[0].samples]).toContain(0.5);
      expect([...jobs[0].samples]).not.toContain(0.25);
    } finally {
      _resetTransformersStt();
    }
  });
});
