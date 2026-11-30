/**
 * AD-1378 (#1935) S1-H, UH1 review round 4, finding R4-1: a stop raised synchronously while a frame
 * is being fanned out (by a PCM subscriber, or by a store subscriber of that frame's speech note)
 * ends the frame. Nothing more happens for it: no later PCM handler, no tap-state write, no speech
 * note, no POST, and nothing reaches a replacement loop started by the same handler.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import * as silero from '../silero-vad';
import { usePerceptionModeStore } from '../../store/usePerceptionModeStore';
import {
  _peekState,
  _processFrame,
  _resetPcmSubscribers,
  startVoiceActivity,
  stopVoiceActivity,
  subscribePcm,
} from '../voiceActivity';
import type { PcmTapHandler } from '../voiceActivity';

type Mode = 'stop' | 'replace';
const MODES: Mode[] = ['stop', 'replace'];

interface Recorder { frames: number[]; starts: number; ends: number }

const realNote = usePerceptionModeStore.getState().noteSpeechEvent;

let level: { score: number };
let notes: number;
let fetchMock: ReturnType<typeof vi.fn>;
let armed: boolean;
let mode: Mode;
let replacement: Promise<boolean> | null;
let unsubscribe: Array<() => void>;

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

function installSessions(): void {
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
    score: async () => level.score,
    destroy: vi.fn(),
  }));
}

async function startLoop(): Promise<NonNullable<ReturnType<typeof _peekState>>> {
  await expect(startVoiceActivity()).resolves.toBe(true);
  return _peekState()!;
}

/** The consumer's stop; in ``replace`` mode it starts a new loop from inside the same call. */
function leave(): void {
  if (!armed) return;
  armed = false;
  stopVoiceActivity();
  if (mode === 'replace') replacement = startVoiceActivity();
}

function subscribeStopper(on: 'frame' | 'start' | 'end'): void {
  unsubscribe.push(subscribePcm({
    onFrame: () => { if (on === 'frame') leave(); },
    onSpeechStart: () => { if (on === 'start') leave(); },
    onSpeechEnd: () => { if (on === 'end') leave(); },
  }));
}

function subscribeRecorder(): Recorder {
  const recorder: Recorder = { frames: [], starts: 0, ends: 0 };
  const handler: PcmTapHandler = {
    onFrame: (frame) => recorder.frames.push(frame[0]),
    onSpeechStart: () => { recorder.starts += 1; },
    onSpeechEnd: () => { recorder.ends += 1; },
  };
  unsubscribe.push(subscribePcm(handler));
  return recorder;
}

/** A loop whose speech window opened at ``0`` (no subscriber yet), one frame short of the note. */
async function loopWithOpenWindow(): Promise<NonNullable<ReturnType<typeof _peekState>>> {
  const loop = await startLoop();
  await _processFrame(frameOf(1), 0);
  expect(loop.speechStartedAt).toBe(0);
  return loop;
}

async function expectNothingHappenedAfter(frame: Promise<void>): Promise<void> {
  await expect(frame).resolves.toBeUndefined();
  expect(notes).toBe(0);
  expect(fetchMock).not.toHaveBeenCalled();
}

/** After a ``replace``: the replacement loop is untouched by the old frame and works as a new loop. */
async function expectReplacementUntouchedAndWorking(recorder: Recorder): Promise<void> {
  expect(replacement).not.toBeNull();
  await expect(replacement).resolves.toBe(true);
  const next = _peekState()!;
  expect(next.speechStartedAt).toBeNull();
  expect(next.endpointOff).toBe(false);
  expect(recorder).toEqual({ frames: [], starts: 0, ends: 0 });
  expect(notes).toBe(0);
  expect(fetchMock).not.toHaveBeenCalled();

  level.score = 0.9;
  await _processFrame(frameOf(5), 0);
  expect(next.speechStartedAt).toBe(0);
  expect(recorder).toEqual({ frames: [5], starts: 1, ends: 0 });
  await _processFrame(frameOf(6), 500);
  expect(notes).toBe(1);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ source: 'vad' });
}

function expectStoppedWithoutReplacement(): void {
  expect(_peekState()).toBeNull();
}

beforeEach(() => {
  stopVoiceActivity();
  _resetPcmSubscribers();
  level = { score: 0.9 };
  notes = 0;
  armed = false;
  mode = 'stop';
  replacement = null;
  unsubscribe = [];
  usePerceptionModeStore.setState({ noteSpeechEvent: () => { notes += 1; realNote(); } });
  fetchMock = vi.fn(async () => ({ status: 200 }));
  vi.stubGlobal('fetch', fetchMock);
  installMicrophone();
  installSessions();
});

afterEach(async () => {
  await Promise.allSettled([replacement]);
  for (const off of unsubscribe) off();
  stopVoiceActivity();
  _resetPcmSubscribers();
  usePerceptionModeStore.setState({ noteSpeechEvent: realNote });
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe.each(MODES)('a PCM subscriber that stops the loop in its onFrame (%s)', (kind) => {
  beforeEach(() => { mode = kind; });

  it('gives_the_later_subscribers_nothing_and_leaves_no_note_and_no_post', async () => {
    await loopWithOpenWindow();
    subscribeStopper('frame');
    const later = subscribeRecorder();
    armed = true;

    await expectNothingHappenedAfter(_processFrame(frameOf(2), 500));

    if (kind === 'stop') {
      expectStoppedWithoutReplacement();
      expect(later).toEqual({ frames: [], starts: 0, ends: 0 });
    } else {
      await expectReplacementUntouchedAndWorking(later);
    }
  });
});

describe.each(MODES)('a PCM subscriber that stops the loop in its onSpeechStart (%s)', (kind) => {
  beforeEach(() => { mode = kind; });

  it('gives_the_later_subscribers_no_start_and_leaves_no_note_and_no_post', async () => {
    await loopWithOpenWindow();
    subscribeStopper('start');
    const later = subscribeRecorder();
    armed = true;

    await expectNothingHappenedAfter(_processFrame(frameOf(2), 500));

    if (kind === 'stop') {
      expectStoppedWithoutReplacement();
      expect(later).toEqual({ frames: [2], starts: 0, ends: 0 });
    } else {
      expect(later).toEqual({ frames: [2], starts: 0, ends: 0 });
      await expect(replacement).resolves.toBe(true);
      expect(_peekState()!.speechStartedAt).toBeNull();
    }
  });

  it('ends_the_frame_before_the_threshold_block_when_it_is_the_last_subscriber', async () => {
    await loopWithOpenWindow();
    subscribeStopper('start');
    armed = true;

    await expectNothingHappenedAfter(_processFrame(frameOf(2), 500));

    if (kind === 'stop') expectStoppedWithoutReplacement();
    else await expect(replacement).resolves.toBe(true);
  });
});

describe.each(MODES)('a PCM subscriber that stops the loop in its onSpeechEnd (%s)', (kind) => {
  beforeEach(() => { mode = kind; });

  async function driveToTheSilenceThatEndsTheSpeech(): Promise<NonNullable<ReturnType<typeof _peekState>>> {
    const loop = await startLoop();
    await _processFrame(frameOf(1), 0);
    level.score = 0.1;
    await _processFrame(frameOf(2), 100);
    return loop;
  }

  it('gives_the_later_subscribers_no_end', async () => {
    subscribeStopper('end');
    const later = subscribeRecorder();
    await driveToTheSilenceThatEndsTheSpeech();
    expect(later).toEqual({ frames: [1, 2], starts: 1, ends: 0 });
    armed = true;

    await expect(_processFrame(frameOf(3), 800)).resolves.toBeUndefined();

    expect(later).toEqual({ frames: [1, 2, 3], starts: 1, ends: 0 });
    if (kind === 'stop') expectStoppedWithoutReplacement();
    else await expect(replacement).resolves.toBe(true);
  });

  it('leaves_the_speech_window_of_its_stopped_loop_as_it_was_when_it_is_the_last_subscriber', async () => {
    subscribeStopper('end');
    const loop = await driveToTheSilenceThatEndsTheSpeech();
    loop.speechStartedAt = 0;
    armed = true;

    await expect(_processFrame(frameOf(3), 800)).resolves.toBeUndefined();

    expect(loop.speechStartedAt).toBe(0);
    if (kind === 'stop') expectStoppedWithoutReplacement();
    else {
      await expect(replacement).resolves.toBe(true);
      expect(_peekState()!.speechStartedAt).toBeNull();
    }
  });
});

describe('a frame stopped inside its onFrame fan-out', () => {
  it('does_not_mark_the_speech_as_active_for_the_next_loop', async () => {
    await loopWithOpenWindow();
    const recorder = subscribeRecorder();
    subscribeStopper('frame');
    armed = true;
    await _processFrame(frameOf(2), 500);
    expect(recorder).toEqual({ frames: [2], starts: 0, ends: 0 });

    await startLoop();
    await _processFrame(frameOf(3), 600);

    expect(recorder).toEqual({ frames: [2, 3], starts: 1, ends: 0 });
  });

  it('does_not_start_the_silence_clock_for_the_next_loop', async () => {
    const recorder = subscribeRecorder();
    subscribeStopper('frame');
    await startLoop();
    await _processFrame(frameOf(1), 0);
    expect(recorder).toEqual({ frames: [1], starts: 1, ends: 0 });
    level.score = 0.1;
    armed = true;
    await _processFrame(frameOf(2), 100);
    expect(_peekState()).toBeNull();

    await startLoop();
    await _processFrame(frameOf(3), 800);

    expect(recorder).toEqual({ frames: [1, 2, 3], starts: 1, ends: 0 });
  });
});

describe.each(MODES)('a store subscriber of the speech note that stops the loop (%s)', (kind) => {
  beforeEach(() => { mode = kind; });

  it('has_seen_the_note_and_leaves_no_post', async () => {
    await loopWithOpenWindow();
    unsubscribe.push(usePerceptionModeStore.subscribe(() => leave()));
    armed = true;

    await expect(_processFrame(frameOf(2), 500)).resolves.toBeUndefined();

    expect(notes).toBe(1);
    expect(fetchMock).not.toHaveBeenCalled();
    if (kind === 'stop') {
      expectStoppedWithoutReplacement();
    } else {
      await expect(replacement).resolves.toBe(true);
      const next = _peekState()!;
      expect(next.speechStartedAt).toBeNull();
      expect(next.endpointOff).toBe(false);
      await _processFrame(frameOf(5), 0);
      await _processFrame(frameOf(6), 500);
      expect(notes).toBe(2);
      expect(fetchMock).toHaveBeenCalledTimes(1);
    }
  });
});

describe('a guard that calls back into the module while the loop is being stopped', () => {
  it('a_release_that_stops_the_loop_again_leaves_it_stopped_and_throws_nothing', async () => {
    let again = false;
    const guard = { check: async () => true, released: vi.fn(() => { if (again) { again = false; stopVoiceActivity(); } }) };
    await expect(startVoiceActivity({ guard })).resolves.toBe(true);
    const loop = _peekState()!;
    again = true;

    expect(() => stopVoiceActivity()).not.toThrow();

    expect(_peekState()).toBeNull();
    expect(loop.active).toBe(false);
  });

  it('a_release_that_starts_a_new_loop_does_not_lose_it_when_the_stop_ends', async () => {
    let restart: Promise<boolean> | null = null;
    const guard = { check: async () => true, released: vi.fn(() => { if (!restart) restart = startVoiceActivity({ guard }); }) };
    await expect(startVoiceActivity({ guard })).resolves.toBe(true);
    const old = _peekState()!;

    stopVoiceActivity();
    expect(_peekState()).toBeNull();
    await expect(restart).resolves.toBe(true);

    const replacement = _peekState();
    expect(replacement).not.toBeNull();
    expect(replacement).not.toBe(old);
    expect(replacement!.active).toBe(true);
  });
});
