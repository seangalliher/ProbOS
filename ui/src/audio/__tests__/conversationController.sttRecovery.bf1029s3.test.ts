/**
 * BF-1029 slice 3 (#1964): a failed speech worker cancels the conversation arm's capture. The arm taps the
 * next worker that an explicit arm starts, once, and never starts a worker itself after a failure.
 *
 * The speech module is mocked at the import boundary, as conversationController.heldTurn.bf1088.test.ts does;
 * the status store is the real module, written here the way transformersStt writes it.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const _stt = vi.hoisted(() => ({
  arm: vi.fn((): (() => void) => () => undefined),
}));

vi.mock('../transformersStt', () => ({
  armTransformersStt: _stt.arm,
  disarmTransformersStt: () => undefined,
  onTransformersTranscript: () => () => undefined,
}));

vi.mock('../voiceActivity', () => ({
  subscribePcm: () => () => undefined,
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
import {
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttStatus,
} from '../transformersSttStatus';

const MODEL = 'Xenova/whisper-medium.en';
const FAILED: TransformersSttStatus = {
  state: 'error', model: MODEL, failure: 'inference-failed', errorClass: 'native-exception',
};
const LOADING: TransformersSttStatus = { state: 'loading', model: MODEL, fraction: null };
const READY: TransformersSttStatus = { state: 'ready', model: MODEL };

/** Arm conversation mode for one agent and prove it tapped the speech model once. */
function armConversation(): void {
  armConversationMode({ agentId: 'ezri' });
  expect(getConversationState()).toBe('listening');
  expect(_stt.arm).toHaveBeenCalledTimes(1);
}

/** Lets a microtask queued during the last status change run. */
async function flushMicrotasks(): Promise<void> {
  await Promise.resolve();
}

beforeEach(() => {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersSttStatus();
  _stt.arm.mockClear();
});

afterEach(() => {
  _resetConversationControllerForTests();
  _resetArbiter();
  _resetTransformersSttStatus();
});

describe('BF-1029 S3 conversation mode after a speech-worker failure', () => {
  it('C1 the arm stays armed through a failure and taps the worker a press starts', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    await flushMicrotasks();
    expect(getConversationState()).toBe('listening');
    expect(_stt.arm).toHaveBeenCalledTimes(1);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it.each<[string, TransformersSttStatus]>([
    ['resolving', { state: 'resolving' }],
    ['ready', READY],
  ])('C2 a new worker first seen as %s is tapped', async (_label, next) => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(next);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C3 a failure followed by a page teardown (idle) taps nothing', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C4 a model load with no failure before it taps nothing', async () => {
    armConversation();
    setTransformersSttStatus(LOADING);
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C5 a disarmed controller does not react to a failure and a new worker', async () => {
    armConversation();
    disarmConversationMode();
    expect(getConversationState()).toBe('inactive');
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C6 one failure gives one tap, however many states the new worker passes through', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C7 the tap waits until the status change that announced the new worker has returned', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    expect(_stt.arm).toHaveBeenCalledTimes(1);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C8 a disarm before the tap runs cancels it', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    disarmConversationMode();
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
  });

  it('C9 a second failure before the tap runs cancels it, and the next worker is still tapped', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    setTransformersSttStatus(FAILED);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1);
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C10 a new arm after a failure taps once, at its own arm, and not again when the worker loads', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    disarmConversationMode();
    armConversationMode({ agentId: 'ezri' });
    expect(_stt.arm).toHaveBeenCalledTimes(2);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  // C11 to C13 (BF-1112, #2034 F245): a teardown publishes idle and cancels every capture, as a failure does.
  it('C11 a failure and then a teardown (idle) leave the capture lost: the next worker is tapped once', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1); // premise: nothing is tapped while no worker is resident (C3)
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C12 a teardown (idle) after a new worker, before its retap runs, leaves the capture lost: the worker after it is tapped once', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1); // premise: the queued retap found no worker and tapped nothing
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C13 a teardown (idle) alone marks the capture lost: live() reads false while the mark is set, and the next worker is tapped once', async () => {
    const captures: Array<{ live(): boolean }> = [];
    armConversationMode({ agentId: 'ezri', onCapture: (capture) => { captures.push(capture); } });
    expect(getConversationState()).toBe('listening');
    expect(captures).toHaveLength(1);
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    // premise: a worker with no lost capture before it is not tapped again (C4), and the capture is live
    expect({ arms: _stt.arm.mock.calls.length, live: captures[0].live() }).toEqual({ arms: 1, live: true });
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect({ arms: _stt.arm.mock.calls.length, live: captures[0].live() }).toEqual({ arms: 1, live: false });
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect({ arms: _stt.arm.mock.calls.length, live: captures[0].live() }).toEqual({ arms: 2, live: true });
  });
});
