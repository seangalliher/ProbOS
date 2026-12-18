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
