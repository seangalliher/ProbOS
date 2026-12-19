/**
 * BF-1025 slice 2a (#1959): each arm of the conversation controller hands out an ``OpenMicCapture``
 * (``ArmOptions.onCapture``). ``live()`` reads true while that arm owns the controller, its capture is tapped and no
 * speech-worker failure has cancelled it since. ``restart()`` cancels the speech-to-text module's legacy capture and
 * taps it again, so what the capture heard before the restart reaches no transcript; the arm's transcript listener,
 * voice-activity handler, state and held speech stay as they were. After a speech-worker failure it is the explicit
 * arm that starts a new worker (BF-1011); after a restart that fails the arm captures nothing until it ends.
 *
 * Mocks the cross-module collaborators at the import boundary exactly as
 * conversationController.heldTurn.bf1088.test.ts does. The ``transformersStt`` mock also counts arms and
 * disarms, can be made to throw on arm, keeps its transcript listener across a disarm and, as the module does, hands
 * back the existing disarm while the legacy capture is armed. ``failWorker()`` fails its worker through the real
 * status module (``transformersSttStatus``, not mocked); the next arm that taps then starts a worker and publishes
 * ``loading``.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// --- Mocks at the module boundary (copied from conversationController.heldTurn.bf1088.test.ts) ---

const MODEL = 'Xenova/whisper-small.en';

const _stt: {
  armed: boolean;
  arms: number;
  disarms: number;
  throwOnNextArm: boolean;
  resident: boolean;
  publish: typeof setTransformersSttStatus;
  listener: ((text: string) => void) | null;
} = {
  armed: false,
  arms: 0,
  disarms: 0,
  throwOnNextArm: false,
  resident: true,
  publish: setTransformersSttStatus,
  listener: null,
};

vi.mock('../transformersStt', () => {
  // The legacy capture's arm hands back the module's one disarm function, as transformersStt.ts does.
  const disarm = (): void => {
    _stt.disarms += 1;
    _stt.armed = false;
  };
  return {
    armTransformersStt: () => {
      // An armed legacy capture is not tapped again: the module returns its disarm (transformersStt.ts).
      if (_stt.armed) return disarm;
      _stt.arms += 1;
      if (_stt.throwOnNextArm) {
        _stt.throwOnNextArm = false;
        throw new Error('arm failed');
      }
      _stt.armed = true;
      // A capture that taps with no worker resident starts one, and the new worker publishes ``loading``.
      if (!_stt.resident) {
        _stt.resident = true;
        _stt.publish({ state: 'loading', model: MODEL, fraction: null });
      }
      return disarm;
    },
    disarmTransformersStt: disarm,
    onTransformersTranscript: (l: (text: string) => void) => {
      _stt.listener = l;
      return () => { _stt.listener = null; };
    },
  };
});

type TapHandler = {
  onSpeechStart?: () => void;
  onSpeechEnd?: () => void;
  onFrame?: (...args: unknown[]) => void;
  speechEndHangoverMs?: number;
};

const _vadState: {
  handler: TapHandler | null;
  handlers: Set<TapHandler>;
} = { handler: null, handlers: new Set() };

vi.mock('../voiceActivity', () => ({
  subscribePcm: (h: TapHandler) => {
    _vadState.handler = h;
    _vadState.handlers.add(h);
    return () => {
      _vadState.handlers.delete(h);
      if (_vadState.handler === h) _vadState.handler = null;
    };
  },
}));

vi.mock('../voice', () => ({
  stopSpeaking: () => undefined,
}));

// Imports must come AFTER vi.mock declarations.
import {
  armConversationMode,
  disarmConversationMode,
  getConversationState,
  HELD_TURN_QUIET_MS,
  _resetConversationControllerForTests,
  type OpenMicCapture,
} from '../conversationController';
import {
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';
import {
  _resetTransformersSttStatus,
  getTransformersSttStatus,
  setTransformersSttStatus,
} from '../transformersSttStatus';

function _resetAll(): void {
  _resetConversationControllerForTests();
  _resetArbiter();
  _stt.armed = false;
  _stt.arms = 0;
  _stt.disarms = 0;
  _stt.throwOnNextArm = false;
  _stt.resident = true;
  _stt.publish = setTransformersSttStatus;
  _stt.listener = null;
  _resetTransformersSttStatus();
  _vadState.handler = null;
  _vadState.handlers.clear();
}

const AGENT = 'a1';

/** Date.now() when the Captain's first turn was submitted. */
let t0 = 0;

/** The agent's turn is pending for the first 45 s after ``t0``. */
const pending45 = (): boolean => Date.now() - t0 < 45_000;

/** The Captain's second utterance comes this long after ``t0``, while the turn is pending. */
const HELD_AT_MS = 10_000;

/** Held speech has gone by this long after ``t0``: the turn is over at 45 s, and the first release-timer look (one a
 *  second) that is at least HELD_TURN_QUIET_MS after the last look that found the turn pending sends it. */
const HELD_SENT_BY_MS = 45_000 + HELD_TURN_QUIET_MS + 1_000;

/** One utterance, as the transcript the speech-to-text module delivers to its listener. */
function say(text: string): void {
  if (_stt.listener === null) throw new Error('no transcript listener is subscribed');
  _stt.listener(text);
}

/** The speech worker fails as ``_failWorker`` in transformersStt.ts does: no worker is resident, ``error`` is
 *  published, and then the capture is cancelled, with no disarm counted. */
function failWorker(): void {
  _stt.resident = false;
  _stt.publish({ state: 'error', model: MODEL, failure: 'inference-failed' });
  _stt.armed = false;
}

beforeEach(() => {
  _resetAll();
  t0 = 0;
  vi.useFakeTimers();
});

afterEach(() => {
  _resetAll();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe('BF-1025 S2a (#1959): OpenMicCapture', () => {
  it('hands each arm a capture whose live() follows that arm', () => {
    // C1: an arm that reaches listening hands out one capture, and it reads live only while the arm owns the mic.
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);

    armConversationMode({ agentId: AGENT, onCapture });

    expect(getConversationState()).toBe('listening');
    expect(_stt.arms).toBe(1);
    expect(onCapture).toHaveBeenCalledTimes(1);
    const capture = onCapture.mock.calls[0][0];
    expect(capture.live()).toBe(true);

    disarmConversationMode();

    expect(getConversationState()).toBe('inactive');
    expect(capture.live()).toBe(false);
  });

  it('restarts the capture of a call with speech held, and the held speech is still sent', async () => {
    // C2: in a call whose turn is pending, the restart swaps the capture under the arm and loses neither the
    // arm's subscriptions nor the speech held while the turn is pending.
    const submit = vi.fn(
      async (_text: string, _history: Array<{ role: string; content: string }>): Promise<void> => undefined,
    );
    const onHeld = vi.fn((_text: string | null): void => undefined);
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);

    armConversationMode({
      agentId: AGENT,
      submitTranscript: submit,
      replyActive: pending45,
      onHeldTranscript: onHeld,
      silenceTimeoutMs: 30_000,
      onCapture,
    });

    expect(getConversationState()).toBe('listening');
    expect(onCapture).toHaveBeenCalledTimes(1);
    const capture = onCapture.mock.calls[0][0];
    say('First question.');
    t0 = Date.now();
    await vi.advanceTimersByTimeAsync(0);
    expect(submit).toHaveBeenCalledTimes(1);
    expect(getConversationState()).toBe('silence_pending');

    await vi.advanceTimersByTimeAsync(HELD_AT_MS);
    say('And one more thing.');
    expect(onHeld).toHaveBeenLastCalledWith('And one more thing.');
    expect(submit).toHaveBeenCalledTimes(1);
    expect(_stt.arms).toBe(1);
    expect(_stt.disarms).toBe(0);
    const listener = _stt.listener;
    const handler = _vadState.handler;
    expect(listener).not.toBeNull();
    expect(handler).not.toBeNull();
    expect(_vadState.handlers.size).toBe(1);

    expect(capture.restart()).toBe(true);

    expect(_stt.arms).toBe(2);
    expect(_stt.disarms).toBe(1);
    expect(_stt.armed).toBe(true);
    expect(_stt.listener).toBe(listener);
    expect(_vadState.handlers.size).toBe(1);
    expect(_vadState.handler).toBe(handler);
    expect(getConversationState()).toBe('silence_pending');

    await vi.advanceTimersByTimeAsync(HELD_SENT_BY_MS - HELD_AT_MS);
    expect(submit).toHaveBeenCalledTimes(2);
    expect(submit).toHaveBeenLastCalledWith('And one more thing.', []);
    expect(onHeld).toHaveBeenLastCalledWith(null);
  });

  it('a replaced arm reads not live and its restart touches nothing', () => {
    // C3: once a later arm has taken over, the earlier arm's handle owns neither the controller nor the capture.
    const onCaptureA = vi.fn((_capture: OpenMicCapture): void => undefined);
    const onCaptureB = vi.fn((_capture: OpenMicCapture): void => undefined);

    armConversationMode({ agentId: AGENT, onCapture: onCaptureA });
    expect(onCaptureA).toHaveBeenCalledTimes(1);
    const captureA = onCaptureA.mock.calls[0][0];
    expect(captureA.live()).toBe(true);

    armConversationMode({ agentId: AGENT, onCapture: onCaptureB });

    expect(getConversationState()).toBe('listening');
    expect(onCaptureB).toHaveBeenCalledTimes(1);
    expect(onCaptureB.mock.calls[0][0].live()).toBe(true);
    expect(_stt.arms).toBe(2);
    expect(_stt.disarms).toBe(1);
    expect(captureA.live()).toBe(false);
    expect(captureA.restart()).toBe(false);
    expect(_stt.arms).toBe(2);
    expect(_stt.disarms).toBe(1);
  });

  it('a restart whose arm throws returns false, warns once and leaves the capture not live', () => {
    // C4: a capture that cannot be tapped again leaves the arm without a capture, and the handle says so.
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => undefined);
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);

    armConversationMode({ agentId: AGENT, onCapture });

    expect(getConversationState()).toBe('listening');
    expect(onCapture).toHaveBeenCalledTimes(1);
    const capture = onCapture.mock.calls[0][0];
    expect(capture.live()).toBe(true);
    expect(_stt.arms).toBe(1);
    expect(warn).toHaveBeenCalledTimes(0);

    _stt.throwOnNextArm = true;

    expect(capture.restart()).toBe(false);
    expect(capture.live()).toBe(false);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(warn).toHaveBeenCalledWith(expect.stringContaining('Open mic capture could not restart'));
  });

  it('an onCapture that throws does not stop the arm', () => {
    // C5: the observer of the capture handle runs and throws, and the arm is wired and listening all the same.
    const onCapture = vi.fn((_capture: OpenMicCapture): void => {
      throw new Error('observer failed');
    });
    expect(getConversationState()).toBe('inactive');
    expect(_stt.arms).toBe(0);

    expect(() => armConversationMode({ agentId: AGENT, onCapture })).not.toThrow();

    expect(onCapture).toHaveBeenCalledTimes(1);
    expect(_stt.arms).toBe(1);
    expect(_vadState.handlers.size).toBe(1);
    expect(getConversationState()).toBe('listening');
  });

  it('after a speech-worker failure the capture reads not live; its restart taps the new worker once', async () => {
    // C6: a speech-worker failure cancels the capture under the arm; the restart starts a new worker and taps it.
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);

    armConversationMode({ agentId: AGENT, onCapture });

    expect(getConversationState()).toBe('listening');
    expect(_stt.arms).toBe(1);
    expect(onCapture).toHaveBeenCalledTimes(1);
    const capture = onCapture.mock.calls[0][0];
    expect(capture.live()).toBe(true);
    const listener = _stt.listener;
    expect(listener).not.toBeNull();

    failWorker();

    expect(getTransformersSttStatus().state).toBe('error');
    expect(_stt.armed).toBe(false);
    expect(getConversationState()).toBe('listening');
    expect(capture.live()).toBe(false);

    expect(capture.restart()).toBe(true);

    expect(getTransformersSttStatus().state).toBe('loading');
    expect(_stt.armed).toBe(true);
    expect(_stt.arms).toBe(2);

    await vi.advanceTimersByTimeAsync(0);

    expect(_stt.arms).toBe(2);
    expect(capture.live()).toBe(true);
    expect(_stt.listener).toBe(listener);
    expect(getConversationState()).toBe('listening');
  });

  it('a restart that throws after a speech-worker failure leaves the arm without a capture', async () => {
    // C7: the restart that follows a speech-worker failure cannot tap the capture, and the arm does not tap it
    // when a new worker loads afterwards.
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => undefined);
    const onCapture = vi.fn((_capture: OpenMicCapture): void => undefined);

    armConversationMode({ agentId: AGENT, onCapture });

    expect(getConversationState()).toBe('listening');
    expect(_stt.arms).toBe(1);
    expect(onCapture).toHaveBeenCalledTimes(1);
    const capture = onCapture.mock.calls[0][0];
    expect(capture.live()).toBe(true);

    failWorker();

    expect(getTransformersSttStatus().state).toBe('error');
    expect(_stt.armed).toBe(false);
    expect(getConversationState()).toBe('listening');
    expect(warn).toHaveBeenCalledTimes(0);

    _stt.throwOnNextArm = true;

    expect(capture.restart()).toBe(false);
    expect(capture.live()).toBe(false);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(_stt.arms).toBe(2);
    expect(getTransformersSttStatus().state).toBe('error');

    setTransformersSttStatus({ state: 'loading', model: MODEL, fraction: null });
    await vi.advanceTimersByTimeAsync(0);

    expect(_stt.arms).toBe(2);
    expect(_stt.armed).toBe(false);
    expect(capture.live()).toBe(false);
  });
});
