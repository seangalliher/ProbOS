// BF-1104 (#2034 F261, F262): every fallback state carries the loop's fallback reason until teardown, and a
// recognition that fails to start ends the loop visibly.
// Real speechInput and arbiter; a faked browser recognizer; fetch stubbed (the model probe answers "no model").
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

const h = vi.hoisted(() => ({ bargeUnsubscribe: vi.fn() }));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => h.bargeUnsubscribe),
}));

import {
  startWakeWordLoop,
  stopWakeWordLoop,
  getWakeWordState,
  _getStateDetail,
  _cancelCurrentCapture,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
import { stopListening } from '../audio/speechInput';
import {
  acquire,
  release,
  currentHolder,
  PRIORITY_CONVERSATION,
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
// Recognizers created at this index or later throw from start(), as a browser's start() can (InvalidStateError).
let startThrowsFrom = Number.POSITIVE_INFINITY;

function fakeRecognizerClass() {
  // A regular function, so `new` works (speechInput.test.ts:24-27).
  return vi.fn(function () {
    const index = recognizers.length;
    const recognizer: FakeRecognizer = {
      continuous: false,
      interimResults: false,
      lang: '',
      onresult: null,
      onerror: null,
      onend: null,
      onspeechend: null,
      start: vi.fn(() => {
        if (index >= startThrowsFrom) throw new Error('InvalidStateError: recognition could not start');
      }),
      abort: vi.fn(),
      stop: vi.fn(),
    };
    recognizers.push(recognizer);
    return recognizer;
  });
}

/** A recognizer class whose constructor throws. */
function throwingRecognizerClass() {
  return vi.fn(function () {
    throw new Error('SpeechRecognition could not be constructed');
  });
}

/** A final result, as the browser's recognizer delivers it to `onresult`. */
function hear(recognizer: FakeRecognizer, transcript: string): void {
  recognizer.onresult!({ results: { length: 1, 0: { 0: { transcript }, isFinal: true } } });
}

const WAKE = { holder: 'wake_word', priority: PRIORITY_WAKE_WORD };
const CONVERSATION = { holder: 'conversation', priority: PRIORITY_CONVERSATION };
const ONNX = { fallbackReason: 'onnx_load_failed' };
const START_FAILED = { fallbackReason: 'recognition_start_failed' };

describe('BF-1104 the wake-word loop\'s fallback reason, and a recognition that fails to start', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    startThrowsFrom = Number.POSITIVE_INFINITY;
    h.bargeUnsubscribe.mockClear();
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false })));
    vi.useFakeTimers();
  });
  afterEach(() => {
    // Runs after a failed assertion too: the loop, the live recognition and every lease are released here.
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('F-R1: the fallback reason stays on the loop\'s state through a capture, its commit and an Escape (#2034 F261)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake);
    // Premise: the loop runs on the browser recognizer, and its announcement carries the reason.
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    hear(recognizers[0], 'computer status report');
    expect(getWakeWordState()).toBe('fallback-capturing');
    // On the base: the capture's detail is { trigger: 'computer' } alone.
    expect(_getStateDetail()).toEqual({ trigger: 'computer', ...ONNX });
    await vi.advanceTimersByTimeAsync(1500); // the silence timer commits the command
    expect(onWake).toHaveBeenCalledExactlyOnceWith({ surface: 'system', cleanedText: 'status report' });
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    hear(recognizers[0], 'computer belay that');
    expect(getWakeWordState()).toBe('fallback-capturing');
    _cancelCurrentCapture(); // Escape
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
  });

  it('F-G1: a refused microphone ends the loop with its own reason, and a stop leaves an empty detail (#2034 F261)', async () => {
    await startWakeWordLoop(() => undefined);
    expect(_getStateDetail()).toEqual(ONNX);
    recognizers[0].onerror!({ error: 'not-allowed' });
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'mic_permission_denied' });
    await startWakeWordLoop(() => undefined);
    expect(getWakeWordState()).toBe('fallback-armed');
    stopWakeWordLoop();
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual({});
  });

  it('F-S1: a recognizer whose constructor throws at the start leaves the loop off with the failed-start reason and its subscriptions released (#2034 F262)', async () => {
    const ctor = throwingRecognizerClass();
    vi.stubGlobal('SpeechRecognition', ctor);
    await startWakeWordLoop(() => undefined);
    // Premise: speechInput tried to build the loop's recognizer once, and it threw.
    expect(ctor).toHaveBeenCalledTimes(1);
    expect(recognizers).toHaveLength(0);
    expect(currentHolder()).toBeNull();
    // On the base: the state reads fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual(START_FAILED);
    expect(h.bargeUnsubscribe).toHaveBeenCalledTimes(1); // the teardown ran
    // The Captain switches wake-word listening off and on; with a working recognizer the loop arms again.
    stopWakeWordLoop();
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    await startWakeWordLoop(() => undefined);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    expect(recognizers).toHaveLength(1);
    expect(currentHolder()).toEqual(WAKE);
  });

  it('F-S2: a recognizer whose start() throws when the session restarts after it ended leaves the loop off the same way (#2034 F262)', async () => {
    await startWakeWordLoop(() => undefined);
    // Premise: the loop listens through its first recognizer.
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(currentHolder()).toEqual(WAKE);
    startThrowsFrom = 1;
    recognizers[0].onend!(); // the browser ended the session; speechInput starts a continuous one again
    // Premise: speechInput built a second recognizer and its start() threw.
    expect(recognizers).toHaveLength(2);
    expect(recognizers[1].start.mock.results[0]?.type).toBe('throw');
    expect(currentHolder()).toBeNull();
    // On the base: the state reads fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual(START_FAILED);
    expect(h.bargeUnsubscribe).toHaveBeenCalledTimes(1);
  });

  it('F-S3: a recognizer whose start() throws at the re-arm after a holder releases leaves the loop off the same way (#2034 F262)', async () => {
    await startWakeWordLoop(() => undefined);
    const conversation = acquire({ ...CONVERSATION });
    try {
      // Premise: the conversation parked the loop.
      expect(getWakeWordState()).toBe('fallback-parked');
      startThrowsFrom = 1;
    } finally {
      release(conversation!);
    }
    await vi.advanceTimersByTimeAsync(0); // the re-arm runs on a microtask
    // Premise: the re-arm built a second recognizer and its start() threw.
    expect(recognizers).toHaveLength(2);
    expect(recognizers[1].start.mock.results[0]?.type).toBe('throw');
    // On the base: the state reads fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('off');
    expect(_getStateDetail()).toEqual(START_FAILED);
    expect(currentHolder()).toBeNull();
  });

  it('F-G2: an error from a running recognizer leaves the loop armed and listening (#2034 F262)', async () => {
    await startWakeWordLoop(() => undefined);
    expect(getWakeWordState()).toBe('fallback-armed');
    recognizers[0].onerror!({ error: 'network' });
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual(ONNX);
    expect(recognizers[0].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(WAKE);
    expect(h.bargeUnsubscribe).not.toHaveBeenCalled();
  });
});
