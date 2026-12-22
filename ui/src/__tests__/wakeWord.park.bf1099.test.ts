// BF-1099 (#2034 F255, F256, F258, F259): the wake-word loop parks under a holder above it, visibly, drops a command
// being captured, re-arms after the holder releases, and its teardown stops only its own recognition.
// Real speechInput and arbiter; a faked browser recognizer.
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
  _getStateDetail,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
import { startListening, stopListening } from '../audio/speechInput';
import {
  acquire,
  release,
  currentHolder,
  PRIORITY_CONVERSATION,
  PRIORITY_PRESS_TO_TALK,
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
const PTT = { holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK };
const CONVERSATION = { holder: 'conversation', priority: PRIORITY_CONVERSATION };

describe('BF-1099 the wake-word loop under a holder above it', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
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

  it('L-R1: a press-to-talk start that replaces the loop\'s recognition re-arms the loop when the press-to-talk ends (#2034 F258)', async () => {
    await startWakeWordLoop(() => undefined);
    // Premise: the loop listens through the first recognizer and holds the wake-word lease.
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(recognizers).toHaveLength(1);
    expect(currentHolder()).toEqual(WAKE);
    const onResult = vi.fn();
    startListening(onResult); // the main chat's microphone button (IntentSurface.tsx), press-to-talk priority
    // Premise: speechInput replaced the loop's recognition (aborted, detached), and press-to-talk holds the microphone.
    expect(recognizers).toHaveLength(2);
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(recognizers[0].onresult).toBeNull();
    expect(currentHolder()).toEqual(PTT);
    // The press-to-talk hears its sentence and its single-shot session ends.
    hear(recognizers[1], 'status report');
    recognizers[1].onend!();
    expect(onResult).toHaveBeenCalledExactlyOnceWith('status report');
    await vi.advanceTimersByTimeAsync(1000); // four times the base's 250 ms poll
    // On the base: no holder and no third recognizer, while the state reads armed.
    expect(currentHolder()).toEqual(WAKE);
    expect(recognizers).toHaveLength(3);
    expect(recognizers[2].start).toHaveBeenCalledTimes(1);
    expect(getWakeWordState()).toBe('fallback-armed');
    // The new recognition feeds the loop.
    hear(recognizers[2], 'computer what is the time');
    expect(getWakeWordState()).toBe('fallback-capturing');
  });

  it('L-R2: a loop started while a conversation holds the microphone arms after the release (#2034 F259)', async () => {
    const conversation = acquire({ ...CONVERSATION });
    expect(conversation).not.toBeNull();
    await startWakeWordLoop(() => undefined);
    // Premise: the loop did not take the microphone.
    expect(recognizers).toHaveLength(0);
    expect(currentHolder()).toEqual(CONVERSATION);
    release(conversation!);
    await vi.advanceTimersByTimeAsync(1000);
    // On the base: nothing ever arms.
    expect(currentHolder()).toEqual(WAKE);
    expect(recognizers).toHaveLength(1);
    hear(recognizers[0], 'computer what is the time');
    expect(getWakeWordState()).toBe('fallback-capturing');
  });

  it('L-P1: a conversation that preempts the loop parks it under the conversation\'s name, and the release re-arms it on a microtask (#2034 F255)', async () => {
    await startWakeWordLoop(() => undefined);
    expect(recognizers).toHaveLength(1);
    const conversation = acquire({ ...CONVERSATION });
    // Premise: the arbiter preempted the loop's lease and speechInput aborted its recognition.
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(currentHolder()).toEqual(CONVERSATION);
    // On the base: the state stays fallback-armed while nothing listens.
    expect(getWakeWordState()).toBe('fallback-parked');
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', fallbackReason: 'onnx_load_failed' });
    release(conversation!);
    expect(getWakeWordState()).toBe('fallback-parked'); // the re-arm waits for a microtask
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'onnx_load_failed' });
    expect(currentHolder()).toEqual(WAKE);
    expect(recognizers).toHaveLength(2);
  });

  it('L-D1: a command being captured when a conversation preempts the loop is not sent, and the parked state says so (#2034 F256)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake);
    hear(recognizers[0], 'computer open the pod bay');
    // Premise: the wake phrase reached the loop through speechInput; the command is being captured.
    expect(getWakeWordState()).toBe('fallback-capturing');
    const conversation = acquire({ ...CONVERSATION });
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(11000); // past the silence (1.5 s) and maximum (10 s) timers
    // On the base: the silence timer sends "open the pod bay" to the main chat.
    expect(onWake).not.toHaveBeenCalled();
    expect(getWakeWordState()).toBe('fallback-parked');
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true, fallbackReason: 'onnx_load_failed' });
    release(conversation!);
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'onnx_load_failed' });
    expect(onWake).not.toHaveBeenCalled();
  });

  it('L-T1: stopping the loop leaves another capture listening and unflushed', async () => {
    await startWakeWordLoop(() => undefined);
    const onResult = vi.fn();
    const onEnd = vi.fn();
    // A profile's browser capture (ProfileChatTab.tsx): continuous, with a 1.5 s end-of-speech gap.
    startListening(onResult, onEnd, undefined, { continuous: true, interimResults: true, endOfSpeechGapMs: 1500 });
    hear(recognizers[1], 'half a sentence');
    // Premise: the capture holds the microphone and keeps its words until its gap ends.
    expect(currentHolder()).toEqual(PTT);
    expect(onResult).not.toHaveBeenCalled();
    stopWakeWordLoop(); // what IntentSurface's effect cleanup does
    // On the base: the teardown stops whatever listens, so the half sentence is delivered now.
    expect(onResult).not.toHaveBeenCalled();
    expect(recognizers[1].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(PTT);
    expect(getWakeWordState()).toBe('off');
    hear(recognizers[1], 'and the rest');
    await vi.advanceTimersByTimeAsync(1500);
    expect(onResult).toHaveBeenCalledExactlyOnceWith('half a sentence and the rest');
    expect(onEnd).not.toHaveBeenCalled();
  });

  it('L-G1: a press-to-talk that replaces another press-to-talk while the loop is parked keeps the microphone', async () => {
    await startWakeWordLoop(() => undefined);
    startListening(vi.fn());
    expect(currentHolder()).toEqual(PTT);
    // Premise: the first press-to-talk replaced the loop's recognition, and the loop is parked under it.
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(getWakeWordState()).toBe('fallback-parked');
    const second = vi.fn();
    startListening(second); // e.g. a profile's browser capture started while the main chat's button listens
    await vi.advanceTimersByTimeAsync(1000);
    // Premise: the second press-to-talk's recognizer started and replaced the first.
    expect(recognizers).toHaveLength(3);
    expect(recognizers[1].abort).toHaveBeenCalledTimes(1);
    // The guard: the loop did not take the microphone back between the two, and it is still parked.
    expect(recognizers[2].abort).not.toHaveBeenCalled();
    expect(currentHolder()).toEqual(PTT);
    expect(getWakeWordState()).toBe('fallback-parked');
    hear(recognizers[2], 'second sentence');
    expect(second).toHaveBeenCalledExactlyOnceWith('second sentence');
  });

  it('L-G2: a press-to-talk that preempts the conversation the loop is parked under renames the holder and keeps the dropped-command notice (#2034 F255, F256)', async () => {
    const onWake = vi.fn();
    await startWakeWordLoop(onWake);
    hear(recognizers[0], 'computer open the pod bay');
    // Premise: the wake phrase reached the loop through speechInput; the command is being captured.
    expect(getWakeWordState()).toBe('fallback-capturing');
    const conversation = acquire({ ...CONVERSATION });
    expect(conversation).not.toBeNull();
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    // On the base: the detail is still the capture's, while nothing listens.
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'conversation', commandDropped: true, fallbackReason: 'onnx_load_failed' });
    const onResult = vi.fn();
    startListening(onResult);
    // Premise: press-to-talk preempted the conversation.
    expect(currentHolder()).toEqual(PTT);
    expect(getWakeWordState()).toBe('fallback-parked');
    // BF-1104 (#2034 F261): every fallback state carries the loop's fallback reason.
    expect(_getStateDetail()).toEqual({ heldBy: 'press_to_talk', commandDropped: true, fallbackReason: 'onnx_load_failed' });
    hear(recognizers[1], 'one sentence');
    recognizers[1].onend!();
    await vi.advanceTimersByTimeAsync(0);
    expect(getWakeWordState()).toBe('fallback-armed');
    expect(_getStateDetail()).toEqual({ fallbackReason: 'onnx_load_failed' });
    expect(currentHolder()).toEqual(WAKE);
    expect(onWake).not.toHaveBeenCalled();
  });

  it('L-G3: stopping the loop stops its own recognition, frees the microphone, and a later release re-arms nothing', async () => {
    await startWakeWordLoop(() => undefined);
    expect(currentHolder()).toEqual(WAKE);
    stopWakeWordLoop();
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);
    expect(currentHolder()).toBeNull();
    expect(getWakeWordState()).toBe('off');
    const conversation = acquire({ ...CONVERSATION });
    release(conversation!);
    await vi.advanceTimersByTimeAsync(1000);
    expect(recognizers).toHaveLength(1);
    expect(getWakeWordState()).toBe('off');
  });
});
