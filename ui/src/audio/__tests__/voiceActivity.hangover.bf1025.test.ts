/**
 * BF-1025 S1 (#1959): the PCM tap ends speech after the longest hangover any subscriber asks.
 *
 * Silero is scripted (one score per pumped frame) and frames go through ``_processFrame`` at the
 * worklet's 30 ms cadence with an explicit clock, so every boundary below is exact. A subscriber
 * that asks nothing keeps BF-316's 700 ms; one that asks more moves the end for every subscriber,
 * up to 5 s. The end of speech is one event: it reaches all subscribers at the same frame.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import * as silero from '../silero-vad';
import {
  _peekPcmSubscriberCount,
  _processFrame,
  _resetPcmSubscribers,
  startVoiceActivity,
  stopVoiceActivity,
  subscribePcm,
  type PcmTapHandler,
} from '../voiceActivity';

const FRAME_MS = 30;
const SPEECH = 0.9;
const SILENCE = 0;

interface Recorder extends PcmTapHandler {
  frames: number;
  starts: number;
  ends: number;
  unsubscribe: () => void;
}

class FakeTrack extends EventTarget {
  label = 'Test microphone';
  readyState: 'live' | 'ended' = 'live';
  stop = vi.fn();
  getSettings = (): Record<string, unknown> => ({});
}

class FakeMediaDevices extends EventTarget {
  devices: Array<{ kind: string; deviceId: string; label: string }> = [];
  getUserMedia = vi.fn(async (_constraints?: unknown): Promise<MediaStream> => {
    const track = new FakeTrack();
    return { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
  });
  enumerateDevices = vi.fn(async () => this.devices);
}

let level = SILENCE;
let clock = 0;
let pumped = 0;

/** One frame per 30 ms of ``ms``, each scored ``score``; the clock moves on with every frame. */
async function pump(score: number, ms: number): Promise<void> {
  level = score;
  for (let elapsed = 0; elapsed < ms; elapsed += FRAME_MS) {
    await _processFrame(new Float32Array(480), clock);
    clock += FRAME_MS;
    pumped += 1;
  }
}

/** A tap subscriber that counts what it is told; ``asks`` is its ``speechEndHangoverMs`` when given. */
function subscribeRecorder(asks?: number): Recorder {
  const recorder: Recorder = {
    frames: 0,
    starts: 0,
    ends: 0,
    unsubscribe: () => undefined,
    onFrame() { recorder.frames += 1; },
    onSpeechStart() { recorder.starts += 1; },
    onSpeechEnd() { recorder.ends += 1; },
  };
  if (asks !== undefined) recorder.speechEndHangoverMs = asks;
  recorder.unsubscribe = subscribePcm(recorder);
  return recorder;
}

beforeEach(async () => {
  stopVoiceActivity();
  _resetPcmSubscribers();
  level = SILENCE;
  clock = 1_000;
  pumped = 0;
  vi.stubGlobal('fetch', vi.fn(async () => ({ status: 200 })));
  vi.stubGlobal('navigator', { mediaDevices: new FakeMediaDevices() });
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
    score: async () => level,
    destroy: vi.fn(),
  }));
  await expect(startVoiceActivity()).resolves.toBe(true);
});

afterEach(() => {
  stopVoiceActivity();
  _resetPcmSubscribers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('BF-1025 S1: the PCM tap waits for the longest hangover a subscriber asks', () => {
  // H1 (section 4): Without the change the tap ends speech at 700 ms.
  it('a_one_second_pause_does_not_end_speech_when_a_subscriber_asks_1500', async () => {
    const asker = subscribeRecorder(1500);
    await pump(SPEECH, 300);
    await pump(SILENCE, 1000);
    expect(asker.frames).toBe(pumped);
    expect(pumped).toBe(44);
    expect(asker.starts).toBe(1);
    expect(asker.ends).toBe(0);

    await pump(SPEECH, 300);
    expect(asker.starts).toBe(1);
    expect(asker.ends).toBe(0);

    await pump(SILENCE, 1600);
    expect(asker.frames).toBe(pumped);
    expect(asker.starts).toBe(1);
    expect(asker.ends).toBe(1);
  });

  // H2 (section 4).
  it('speech_ends_once_after_the_longest_asked_hangover', async () => {
    const short = subscribeRecorder(1000);
    const longest = subscribeRecorder(1500);
    const silent = subscribeRecorder();
    const all = [short, longest, silent];
    await pump(SPEECH, 300);
    await pump(SILENCE, 1500); // frames at 0..1470 ms of silence: one short of the longest ask
    for (const subscriber of all) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.starts).toBe(1);
      expect(subscriber.ends).toBe(0);
    }

    await pump(SILENCE, 30); // the frame at 1500 ms
    for (const subscriber of all) expect(subscriber.ends).toBe(1);

    await pump(SILENCE, 600);
    for (const subscriber of all) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.ends).toBe(1);
    }
  });

  // H3 (section 4): a guard (green before and after the change).
  it('without_an_asking_subscriber_the_700_ms_hangover_is_unchanged', async () => {
    const plain = subscribeRecorder();
    const belowTheFloor = subscribeRecorder(300);
    const notANumber = subscribeRecorder(Number.NaN);
    const all = [plain, belowTheFloor, notANumber];
    await pump(SPEECH, 300);
    await pump(SILENCE, 720); // frames at 0..690 ms of silence: one short of 700
    for (const subscriber of all) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.starts).toBe(1);
      expect(subscriber.ends).toBe(0);
    }

    await pump(SILENCE, 30); // the frame at 720 ms
    for (const subscriber of all) expect(subscriber.ends).toBe(1);
  });

  // H4 (section 4): Without the cap a 60 s ask holds the end for 60 s.
  it('an_asked_hangover_is_capped_at_5000_ms', async () => {
    const greedy = subscribeRecorder(60_000);
    await pump(SPEECH, 300);
    await pump(SILENCE, 5010); // frames at 0..4980 ms of silence: one short of the cap
    expect(greedy.frames).toBe(pumped);
    expect(greedy.starts).toBe(1);
    expect(greedy.ends).toBe(0);

    await pump(SILENCE, 30); // the frame at 5010 ms
    expect(greedy.ends).toBe(1);
  });

  // H5 (section 4).
  it('unsubscribing_the_asking_subscriber_restores_700_ms', async () => {
    const asker = subscribeRecorder(1500);
    const plain = subscribeRecorder();
    await pump(SPEECH, 300);
    await pump(SILENCE, 1000);
    expect(plain.frames).toBe(pumped);
    expect(plain.starts).toBe(1);
    expect(plain.ends).toBe(0); // the ask is in force while its subscriber is

    asker.unsubscribe();
    expect(_peekPcmSubscriberCount()).toBe(1);
    await pump(SILENCE, 30); // 1020 ms of silence: already past 700 ms
    expect(plain.ends).toBe(1);
    expect(asker.ends).toBe(0);

    await pump(SPEECH, 300);
    await pump(SILENCE, 720); // frames at 0..690 ms of the new pause
    expect(plain.starts).toBe(2);
    expect(plain.ends).toBe(1);

    await pump(SILENCE, 30); // the frame at 720 ms
    expect(plain.ends).toBe(2);
    expect(asker.ends).toBe(0);
  });
});

describe('BF-1025 S2b-1: the PCM tap tells its subscribers when a pause begins and ends', () => {
  // V1: speech, a 600 ms pause, speech, then silence past the 700 ms hangover.
  it('V1 the tap tells a pause true at its first silent frame and false at the first frame of resumed speech', async () => {
    const heard: Array<[boolean, number]> = [];
    const listener = subscribeRecorder();
    listener.onPauseChange = (pausing, now) => { heard.push([pausing, now]); };
    await pump(SPEECH, 300);
    expect(listener.starts).toBe(1);
    expect(heard).toEqual([]);

    const pauseAt = clock;
    await pump(SILENCE, 600);
    expect(heard).toEqual([[true, pauseAt]]);

    const resumeAt = clock;
    await pump(SPEECH, 300);
    expect(heard).toEqual([[true, pauseAt], [false, resumeAt]]);

    await pump(SILENCE, 750); // frames at 0..720 ms of the pause: the speech ends at 720
    expect(listener.ends).toBe(1);
    expect(heard).toEqual([[true, pauseAt], [false, resumeAt], [true, resumeAt + 300]]);
    expect(listener.frames).toBe(pumped);
  });

  // V2: the first subscriber's onPauseChange throws; a second subscriber listens.
  it('V2 an onPauseChange that throws does not keep the others from hearing the pause or the end of speech', async () => {
    const thrower = subscribeRecorder();
    thrower.onPauseChange = () => { throw new Error('a pause observer failed'); };
    const heard: boolean[] = [];
    const listener = subscribeRecorder();
    listener.onPauseChange = (pausing) => { heard.push(pausing); };
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    await pump(SPEECH, 300);
    await pump(SILENCE, 750);
    expect(heard).toEqual([true, false, true]);
    for (const subscriber of [thrower, listener]) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.starts).toBe(1);
      expect(subscriber.ends).toBe(1);
    }
  });

  // V3: a subscriber whose asked hangover is a getter that changes during a pause.
  it('V3 the tap reads a subscriber hangover at each silent frame of a pause after the first', async () => {
    let asked = 3000;
    const asker = subscribeRecorder();
    Object.defineProperty(asker, 'speechEndHangoverMs', { get: () => asked });
    await pump(SPEECH, 300);
    await pump(SILENCE, 1530); // frames at 0..1500 ms of the pause
    expect(asker.starts).toBe(1);
    expect(asker.ends).toBe(0);

    asked = 1000;
    await pump(SILENCE, 30); // the frame at 1530 ms, past the new 1000 ms
    expect(asker.ends).toBe(1);
  });

  // V4: a subscriber whose onPauseChange throws at each of three pause events.
  it('V4 an onPauseChange that throws is reported once, not at each pause', async () => {
    const OBSERVER_FAILED = '[voice] BF-1025: a pause observer of the voice-activity tap failed; the speech boundaries go on.';
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let thrown = 0;
    const thrower = subscribeRecorder();
    thrower.onPauseChange = () => { thrown += 1; throw new Error('a pause observer failed'); };
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    expect(thrown).toBe(3);
    expect(warn.mock.calls.filter(([message]) => message === OBSERVER_FAILED)).toHaveLength(1);
  });
});

describe('BF-1091 (#2034 F250): a subscriber whose asked pause cannot be read is skipped', () => {
  const READ_FAILED = '[voice] BF-1091: the asked pause of a voice-activity tap subscriber could not be read; the tap skips that ask and still ends speech.';

  // V5: a subscriber whose speechEndHangoverMs getter throws at every read, and one that asks nothing; two utterances.
  it('V5 a getter that throws costs no subscriber the end of speech at 700 ms, and is warned once', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let reads = 0;
    const thrower = subscribeRecorder();
    Object.defineProperty(thrower, 'speechEndHangoverMs', { get: () => { reads += 1; throw new Error('the pause store failed'); } });
    const plain = subscribeRecorder();
    await pump(SPEECH, 300);
    await pump(SILENCE, 720); // frames at 0..690 ms of silence: one short of 700
    expect(reads).toBeGreaterThan(0); // the premise: the tap read the getter during this pause
    for (const subscriber of [thrower, plain]) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.starts).toBe(1);
      expect(subscriber.ends).toBe(0);
    }
    await pump(SILENCE, 30); // the frame at 720 ms
    for (const subscriber of [thrower, plain]) expect(subscriber.ends).toBe(1);

    await pump(SPEECH, 300);
    await pump(SILENCE, 750);
    for (const subscriber of [thrower, plain]) {
      expect(subscriber.starts).toBe(2);
      expect(subscriber.ends).toBe(2);
    }
    expect(warn.mock.calls.filter(([message]) => message === READ_FAILED)).toHaveLength(1);
  });

  // V6: the same throwing subscriber, subscribed first, and one that asks 1500 ms.
  it('V6 skipping a getter that throws keeps the other subscribers\' asks', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const thrower = subscribeRecorder();
    Object.defineProperty(thrower, 'speechEndHangoverMs', { get: () => { throw new Error('the pause store failed'); } });
    const asker = subscribeRecorder(1500);
    await pump(SPEECH, 300);
    await pump(SILENCE, 1500); // frames at 0..1470 ms of silence: one short of the ask
    for (const subscriber of [thrower, asker]) {
      expect(subscriber.frames).toBe(pumped);
      expect(subscriber.ends).toBe(0);
    }
    await pump(SILENCE, 30); // the frame at 1500 ms
    for (const subscriber of [thrower, asker]) expect(subscriber.ends).toBe(1);
    expect(warn.mock.calls.filter(([message]) => message === READ_FAILED)).toHaveLength(1);
  });
});
