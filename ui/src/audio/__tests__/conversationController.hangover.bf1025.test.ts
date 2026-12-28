/**
 * BF-1025 S1 (#1959), the seam: the REAL conversation controller and the REAL PCM tap.
 *
 * The controller asks the tap for a 1.5 s end-of-speech hangover while it is armed, and the value
 * ends with its subscription. A probe that asks nothing (press-to-talk's 700 ms) sees one
 * utterance across a one-second pause while the controller is armed, and an end at 700 ms once it
 * is not. Only the STT and the speech output are mocked.
 *
 * BF-1025 S2b-1 (#1959): the pause picked in this browser (conversationTuning.ts) reaches the tap through
 * the arm, and the arm hears each pause begin and end.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../transformersStt', () => ({
  armTransformersStt: () => () => undefined,
  disarmTransformersStt: () => undefined,
  onTransformersTranscript: () => () => undefined,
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
import {
  CONVERSATION_PAUSE_CHOICES_MS,
  CONVERSATION_PAUSE_DEFAULT_MS,
  CONVERSATION_PAUSE_STORAGE_KEY,
  getConversationPauseMs,
  setConversationPauseMs,
  _resetConversationTuningForTests,
} from '../conversationTuning';

const FRAME_MS = 30;
const SPEECH = 0.9;
const SILENCE = 0;

interface Probe extends PcmTapHandler {
  frames: number;
  starts: number;
  ends: number;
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

/** A press-to-talk-like subscriber: it counts what the tap tells it and asks no hangover. */
function subscribeProbe(): Probe {
  const probe: Probe = {
    frames: 0,
    starts: 0,
    ends: 0,
    onFrame() { probe.frames += 1; },
    onSpeechStart() { probe.starts += 1; },
    onSpeechEnd() { probe.ends += 1; },
  };
  subscribePcm(probe);
  return probe;
}

beforeEach(() => {
  stopVoiceActivity();
  _resetPcmSubscribers();
  _resetConversationControllerForTests();
  _resetArbiter();
  localStorage.clear();
  _resetConversationTuningForTests();
  level = SILENCE;
  clock = 1_000;
  pumped = 0;
  vi.stubGlobal('fetch', vi.fn(async () => ({ status: 200 })));
  vi.stubGlobal('navigator', { mediaDevices: new FakeMediaDevices() });
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
    score: async () => level,
    destroy: vi.fn(),
  }));
});

afterEach(() => {
  disarmConversationMode();
  stopVoiceActivity();
  _resetPcmSubscribers();
  _resetConversationControllerForTests();
  _resetArbiter();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('BF-1025 S1: the conversation controller and the PCM tap, together', () => {
  // X1 (section 4).
  it('conversation_mode_keeps_one_utterance_across_a_one_second_pause_and_press_to_talk_does_not', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    armConversationMode({ agentId: 'seam-agent', submitTranscript: async () => undefined });
    expect(getConversationState()).toBe('listening');
    const probe = subscribeProbe();
    expect(_peekPcmSubscriberCount()).toBe(2); // the controller's tap handler and the probe

    // Conversation mode: speech, a 1000 ms pause, speech, a 1600 ms pause: one utterance.
    await pump(SPEECH, 300);
    await pump(SILENCE, 1000);
    await pump(SPEECH, 300);
    await pump(SILENCE, 1600);
    expect(probe.frames).toBe(pumped);
    expect(pumped).toBe(10 + 34 + 10 + 54);
    expect(probe.starts).toBe(1);
    expect(probe.ends).toBe(1);

    // Disarmed, the controller's ask is gone: speech and an 800 ms pause end at 700 ms.
    disarmConversationMode();
    expect(getConversationState()).toBe('inactive');
    expect(_peekPcmSubscriberCount()).toBe(1);
    await pump(SPEECH, 300);
    await pump(SILENCE, 800);
    expect(probe.frames).toBe(pumped);
    expect(probe.starts).toBe(2);
    expect(probe.ends).toBe(2);
  });
});

describe('BF-1148: the arm is asked about the crew\'s speech, through the real tap', () => {
  it('X2 when a boundary arrives, which is one score after its frame', async () => {
    let scored!: (score: number) => void;
    let plays = false;
    const asked: Array<[string, boolean]> = [];
    vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
      score: () => new Promise<number>((resolve) => { scored = resolve; }),
      destroy: vi.fn(),
    }));
    await expect(startVoiceActivity()).resolves.toBe(true);
    armConversationMode({
      agentId: 'seam-agent',
      submitTranscript: async () => undefined,
      crewSpeaking: (at) => { asked.push([at, plays]); return plays; },
    });
    expect(getConversationState()).toBe('listening');
    /** One frame; the speech changes while its score is pending. */
    const frame = async (score: number, playsThen: boolean): Promise<void> => {
      const done = _processFrame(new Float32Array(480), clock);
      clock += FRAME_MS;
      plays = playsThen;
      scored(score);
      await done;
    };
    await frame(SPEECH, true);
    expect(asked).toEqual([['start', true]]);
    await frame(SILENCE, false);
    expect(asked).toEqual([['start', true], ['end', false]]);
  });
});

/** Arm the call path with this browser's pause, the way ProfileChatTab's arms pass it. */
function armWithPause(onPause?: (pausing: boolean) => void): void {
  armConversationMode({
    agentId: 'seam-agent',
    submitTranscript: async () => undefined,
    speechEndHangoverMs: getConversationPauseMs,
    ...(onPause === undefined ? {} : { onPause }),
  });
  expect(getConversationState()).toBe('listening');
}

describe('BF-1025 S2b-1: the picked pause and the pause events, through the real controller and tap', () => {
  // K1: a stored 3 s pause; speech, a 2.5 s pause, speech, then silence.
  it('K1 a stored 3 s pause keeps one utterance across a 2.5 s pause and ends it at 3 s', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(setConversationPauseMs(3000)).toBe(true);
    armWithPause();
    const probe = subscribeProbe();
    expect(_peekPcmSubscriberCount()).toBe(2);

    await pump(SPEECH, 300);
    await pump(SILENCE, 2500); // frames at 0..2490 ms of the pause
    await pump(SPEECH, 300);
    await pump(SILENCE, 3000); // frames at 0..2970 ms: one short of 3000
    expect(probe.frames).toBe(pumped);
    expect(probe.starts).toBe(1);
    expect(probe.ends).toBe(0);

    await pump(SILENCE, 30); // the frame at 3000 ms
    expect(probe.ends).toBe(1);
  });

  // K2: nothing stored, then stored values that are not one of the choices as written.
  it('K2 with no stored pause or a bad one the pause is 1.5 s', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    armWithPause();
    const probe = subscribeProbe();
    let ends = 0;
    for (const stored of [null, 'abc', '1200', '9000', '', '1500.5', ' 2000']) {
      if (stored === null) localStorage.removeItem(CONVERSATION_PAUSE_STORAGE_KEY);
      else localStorage.setItem(CONVERSATION_PAUSE_STORAGE_KEY, stored);
      await pump(SPEECH, 300);
      await pump(SILENCE, 1500); // frames at 0..1470 ms: one short of 1500
      expect(probe.ends, String(stored)).toBe(ends);
      await pump(SILENCE, 30); // the frame at 1500 ms
      ends += 1;
      expect(probe.ends, String(stored)).toBe(ends);
    }
    expect(probe.frames).toBe(pumped);
  });

  // K3: 3 s stored when the pause begins; 1 s is picked 1.5 s into it.
  it('K3 a pause picked while armed applies on the next frame without re-arming', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(setConversationPauseMs(3000)).toBe(true);
    armWithPause();
    const probe = subscribeProbe();
    await pump(SPEECH, 300);
    await pump(SILENCE, 1530); // frames at 0..1500 ms of the pause
    expect(probe.starts).toBe(1);
    expect(probe.ends).toBe(0);

    expect(setConversationPauseMs(1000)).toBe(true);
    await pump(SILENCE, 30); // the frame at 1530 ms, past the new 1000 ms
    expect(probe.ends).toBe(1);
    expect(getConversationState()).toBe('listening');
    expect(_peekPcmSubscriberCount()).toBe(2);
  });

  // K4: the arm's onPause through a pause that speech resumes, a pause that ends the speech, and a loop stop mid-pause.
  it('K4 onPause hears each pause begin and end, the end of speech and a loop stop', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    const heard: boolean[] = [];
    armWithPause((pausing) => { heard.push(pausing); });
    const probe = subscribeProbe();

    await pump(SPEECH, 300);
    expect(heard).toEqual([]);
    await pump(SILENCE, 600);
    expect(heard).toEqual([true]);
    await pump(SPEECH, 300);
    expect(heard).toEqual([true, false]);

    await pump(SILENCE, 1530); // frames at 0..1500 ms: the speech ends at 1500
    expect(probe.ends).toBe(1);
    expect(heard).toEqual([true, false, true, false]);

    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    expect(heard).toEqual([true, false, true, false, true]);
    stopVoiceActivity();
    expect(heard).toEqual([true, false, true, false, true, false]);
    expect(probe.ends).toBe(1);
  });

  // K5: the pause store on its own: the choices, a write of each, refused writes, and storage that throws.
  it('K5 the pause store keeps only the choices and survives storage that throws', () => {
    expect(CONVERSATION_PAUSE_CHOICES_MS).toEqual([1000, 1500, 2000, 2500, 3000]);
    expect(CONVERSATION_PAUSE_DEFAULT_MS).toBe(1500);
    expect(getConversationPauseMs()).toBe(1500);
    for (const ms of CONVERSATION_PAUSE_CHOICES_MS) {
      expect(setConversationPauseMs(ms)).toBe(true);
      expect(localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY)).toBe(String(ms));
      expect(getConversationPauseMs()).toBe(ms);
    }
    for (const refused of [1200, 0, -1000, 700, 5000, Number.NaN]) {
      expect(setConversationPauseMs(refused), String(refused)).toBe(false);
      expect(localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY)).toBe('3000');
    }
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    expect(setConversationPauseMs(2000)).toBe(false);
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied'); });
    expect(getConversationPauseMs()).toBe(1500);
  });

  // K6: 3 s stored and no arm: the one subscriber asks no hangover.
  it('K6 with a 3 s pause stored and no arm, press-to-talk ends at 700 ms', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(setConversationPauseMs(3000)).toBe(true);
    const probe = subscribeProbe();
    expect(_peekPcmSubscriberCount()).toBe(1);
    await pump(SPEECH, 300);
    await pump(SILENCE, 720); // frames at 0..690 ms
    expect(probe.ends).toBe(0);
    await pump(SILENCE, 30); // the frame at 720 ms
    expect(probe.ends).toBe(1);
  });

  // K7: an arm whose pause getter throws, then returns NaN.
  it('K7 a pause getter that throws or returns NaN keeps 1.5 s', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    let read: () => number = () => { throw new Error('the pause store failed'); };
    armConversationMode({
      agentId: 'seam-agent',
      submitTranscript: async () => undefined,
      speechEndHangoverMs: () => read(),
    });
    expect(getConversationState()).toBe('listening');
    const probe = subscribeProbe();
    let ends = 0;
    for (const label of ['throws', 'NaN']) {
      if (label === 'NaN') read = () => Number.NaN;
      await pump(SPEECH, 300);
      await pump(SILENCE, 1500); // frames at 0..1470 ms: one short of 1500
      expect(probe.ends, label).toBe(ends);
      await pump(SILENCE, 30); // the frame at 1500 ms
      ends += 1;
      expect(probe.ends, label).toBe(ends);
    }
  });

  // K8: a subscriber that subscribed before the arm disarms the controller when the loop stops, mid-pause.
  it('K8 an arm that ends while a loop stop is told hears no pause end from that stop', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    let disarms = 0;
    const disarmer: PcmTapHandler = {
      onFrame: () => undefined,
      onLoopStopped: () => { disarms += 1; disarmConversationMode(); },
    };
    subscribePcm(disarmer);
    const heard: boolean[] = [];
    armWithPause((pausing) => { heard.push(pausing); });
    expect(_peekPcmSubscriberCount()).toBe(2);
    await pump(SPEECH, 300);
    await pump(SILENCE, 300);
    expect(heard).toEqual([true]);

    stopVoiceActivity();
    expect(disarms).toBe(1);
    expect(getConversationState()).toBe('inactive');
    expect(_peekPcmSubscriberCount()).toBe(1);
    expect(heard).toEqual([true]);
  });

  // K9: a stored 2 s pause; storage that refuses writes, then storage that cannot be read, each tried three times.
  it('K9 the pause store warns at each refused write and once for unreadable storage', () => {
    const WRITE_REFUSED = '[voice] BF-1025: this browser refused to store the pause before sending; the stored pause stays in force.';
    const READ_FAILED = '[voice] BF-1025: the stored pause before sending could not be read; conversation mode uses the default pause.';
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const said = (text: string): number => warn.mock.calls.filter(([message]) => message === text).length;
    expect(setConversationPauseMs(2000)).toBe(true);
    expect(said(WRITE_REFUSED)).toBe(0);

    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    for (let i = 0; i < 3; i += 1) expect(setConversationPauseMs(3000)).toBe(false);
    expect(said(WRITE_REFUSED)).toBe(3);
    expect(getConversationPauseMs()).toBe(2000);
    expect(said(READ_FAILED)).toBe(0);

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied'); });
    for (let i = 0; i < 3; i += 1) expect(getConversationPauseMs()).toBe(1500);
    expect(said(READ_FAILED)).toBe(1);
  });

  // K10: an arm whose pause getter throws at each silent frame of a 1.5 s pause.
  it('K10 a pause getter that throws is reported once, not at each frame', async () => {
    const GETTER_FAILED = '[voice] BF-1025: the pause getter of a conversation arm failed; the arm keeps the default pause.';
    await expect(startVoiceActivity()).resolves.toBe(true);
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let reads = 0;
    armConversationMode({
      agentId: 'seam-agent',
      submitTranscript: async () => undefined,
      speechEndHangoverMs: () => { reads += 1; throw new Error('the pause store failed'); },
    });
    expect(getConversationState()).toBe('listening');
    const probe = subscribeProbe();
    await pump(SPEECH, 300);
    await pump(SILENCE, 1530); // frames at 0..1500 ms: the speech ends at 1500
    expect(probe.ends).toBe(1);
    expect(reads).toBeGreaterThan(1);
    expect(warn.mock.calls.filter(([message]) => message === GETTER_FAILED)).toHaveLength(1);
  });
});
