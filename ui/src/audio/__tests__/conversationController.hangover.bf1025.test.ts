/**
 * BF-1025 S1 (#1959), the seam: the REAL conversation controller and the REAL PCM tap.
 *
 * The controller asks the tap for a 1.5 s end-of-speech hangover while it is armed, and the value
 * ends with its subscription. A probe that asks nothing (press-to-talk's 700 ms) sees one
 * utterance across a one-second pause while the controller is armed, and an end at 700 ms once it
 * is not. Only the STT and the speech output are mocked.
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
});

describe('BF-1025 S1: the conversation controller and the PCM tap, together', () => {
  // Kills no section 6 row by name (V-R2 and C-R6 also fail it).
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
