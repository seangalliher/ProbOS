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
    expect(_getStateDetail()).toEqual({ trigger: 'hello nova', fallbackReason: 'onnx_load_failed' }); // BF-1104 (#2034 F261)
    _cancelCurrentCapture();
    wakeWordModule.setWakeWordAgentTriggers([]);
    hear(recognizers[0], 'hello nova report');
    expect(getWakeWordState()).toBe('fallback-armed'); // an empty list leaves the static phrase only
    hear(recognizers[0], 'computer status');
    expect(getWakeWordState()).toBe('fallback-capturing');
  });
});
