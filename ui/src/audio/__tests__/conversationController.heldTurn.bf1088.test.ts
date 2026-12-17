/**
 * BF-1088 (#2183): in a call, what the Captain says while the agent's turn is pending is held and sent
 * as his next turn at the first look that finds the turn over, once min(HELD_TURN_QUIET_MS, release time)
 * has passed since the quiet clock last restarted (a look that found the turn pending, a hold, or the
 * release timer's start or refresh); it is never dropped.
 *
 * ``replyActive`` is the turn-pending signal. The release timer looks at it every second, on whole
 * seconds after it was entered. Times below are seconds after the Captain's first turn was submitted
 * (``t0``).
 *
 * Mocks the cross-module collaborators at the import boundary exactly as
 * conversationController.replyHold.bf1025.test.ts does.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// --- Mocks at the module boundary (copied from conversationController.replyHold.bf1025.test.ts) ---

const _whisperState: {
  armed: boolean;
  listener: ((text: string) => void) | null;
} = { armed: false, listener: null };

vi.mock('../transformersStt', () => ({
  armTransformersStt: () => {
    _whisperState.armed = true;
    return () => { _whisperState.armed = false; };
  },
  disarmTransformersStt: () => { _whisperState.armed = false; },
  onTransformersTranscript: (l: (text: string) => void) => {
    _whisperState.listener = l;
    return () => { _whisperState.listener = null; };
  },
}));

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
  REPLY_HOLD_MAX_MS,
  _resetConversationControllerForTests,
  type ArmOptions,
} from '../conversationController';
import {
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';

function _resetAll(): void {
  _resetConversationControllerForTests();
  _resetArbiter();
  _whisperState.armed = false;
  _whisperState.listener = null;
  _vadState.handler = null;
  _vadState.handlers.clear();
}

const submitTranscript = vi.fn(
  async (_text: string, _history: Array<{ role: string; content: string }>): Promise<void> => undefined,
);

const onHeld = vi.fn((_text: string | null): void => undefined);

/** BF-1088: a submit whose first call stays in flight until the case rejects it; later calls resolve at once. */
function submitRejectingFirst() {
  let rejectFirst: (error: Error) => void = () => undefined;
  let calls = 0;
  const submit = vi.fn(
    (_text: string, _history: Array<{ role: string; content: string }>): Promise<void> => {
      calls += 1;
      if (calls > 1) return Promise.resolve();
      return new Promise<void>((_resolve, reject) => { rejectFirst = reject; });
    },
  );
  return { submit, rejectFirst: (error: Error): void => rejectFirst(error) };
}

/** Date.now() when the Captain's first turn was submitted: the release timer starts there. */
let t0 = 0;

/** The agent's turn is pending for the first 45 s after ``t0``. */
const pending45 = (): boolean => Date.now() - t0 < 45_000;

/** BF-1088 (#2183): whether ``armCall``'s ``replyActive`` reads the case's predicate yet. In ProfileChatTab,
 *  past the echo gate, the reply signal is the send-pending flag, so a call that is idle when it is armed
 *  reads false until the Captain's first turn has been sent. Each ``armCall`` clears it and
 *  ``submitFirstTurn`` sets it; a case whose premise is a send pending before the first turn sets it itself. */
let replySignalLive = false;

/** Arm the call path (``submitTranscript``), the way ProfileChatTab's meeting branch does. */
function armCall(options: Partial<ArmOptions> = {}): void {
  replySignalLive = false;
  const replyActive = options.replyActive;
  armConversationMode({
    agentId: 'thread-host',
    submitTranscript,
    canListen: () => true,
    ...options,
    ...(replyActive === undefined ? {} : { replyActive: () => replySignalLive && replyActive() }),
  });
}

async function captainSpeaks(text: string): Promise<void> {
  expect(_whisperState.listener).not.toBeNull(); // the controller is armed and listening
  _whisperState.listener!(text);
  await vi.advanceTimersByTimeAsync(0); // lets the awaited submit settle without moving the clock
}

async function submitFirstTurn(): Promise<void> {
  t0 = Date.now();
  await captainSpeaks('status report');
  replySignalLive = true; // the first turn has been sent: from here the reply can be pending
  expect(submitTranscript).toHaveBeenCalledTimes(1);
  expect(getConversationState()).toBe('silence_pending');
}

/** Advance the fake clock to ``ms`` after ``t0`` and prove it got there. */
async function runToMs(ms: number): Promise<void> {
  const target = t0 + ms;
  const wait = target - Date.now();
  expect(wait).toBeGreaterThanOrEqual(0);
  await vi.advanceTimersByTimeAsync(wait);
  expect(Date.now()).toBe(target);
}

function runTo(seconds: number): Promise<void> {
  return runToMs(seconds * 1000);
}

function expectArmed(): void {
  expect(getConversationState()).toBe('silence_pending');
  expect(_whisperState.armed).toBe(true);
}

beforeEach(() => {
  _resetAll();
  submitTranscript.mockClear();
  onHeld.mockClear();
  vi.useFakeTimers();
});

afterEach(() => {
  _resetAll();
  vi.useRealTimers();
});

describe('BF-1088: call speech while the agent turn is pending is held and sent as the next turn', () => {
  // H1 (section 4): speech while the agent's turn is pending is held, not submitted at once.
  it('speech_while_the_reply_is_pending_is_held_not_submitted', async () => {
    armCall({ replyActive: () => true, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(10);
    await captainSpeaks('and the shields');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld).toHaveBeenLastCalledWith('and the shields');
    expectArmed();

    await runTo(100);
    expect(onHeld.mock.calls).toEqual([['and the shields']]);
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expectArmed();
  });

  // H2 (section 4): held text is sent at the first look that finds the turn over, 4 s after the last look that found it pending (44 s).
  it('the_held_text_is_sent_4_s_after_the_turn_was_last_seen_pending', async () => {
    expect(HELD_TURN_QUIET_MS).toBe(4000);
    armCall({ replyActive: pending45, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(20);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(47);
    expect(pending45()).toBe(false);
    expect(onHeld.mock.calls).toEqual([['two']]);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(48);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
    expect(onHeld.mock.calls).toEqual([['two'], [null]]);
    expectArmed();

    await runTo(60);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
  });

  // H3 (section 4): held utterances join in order into one turn.
  it('held_utterances_join_in_order_as_one_turn', async () => {
    armCall({ replyActive: pending45, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(20);
    await captainSpeaks('two');
    await runTo(30);
    await captainSpeaks('three');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld.mock.calls).toEqual([['two'], ['two three']]);

    await runTo(48);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two three');

    await runTo(60);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
  });

  // H4 (section 4): past the 180 s bound the held text goes 4 s after the later of the last trusted look (179 s) and the last hold (181 s), and later speech joins it.
  it('past_the_bound_held_text_goes_and_later_speech_joins_it', async () => {
    expect(REPLY_HOLD_MAX_MS).toBe(180_000);
    armCall({ replyActive: () => true, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(100);
    await captainSpeaks('one more');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld).toHaveBeenLastCalledWith('one more');

    await runTo(181);
    await captainSpeaks('late');
    expect(onHeld.mock.calls).toEqual([['one more'], ['one more late']]);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(184);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(185);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('one more late');
  });

  // H5 (section 4): disarm drops held text without a notification, and a new arm starts clean.
  it('disarm_drops_held_text_and_a_new_arm_starts_clean', async () => {
    armCall({ replyActive: () => true, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(10);
    await captainSpeaks('old');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld.mock.calls).toEqual([['old']]);

    disarmConversationMode();
    expect(getConversationState()).toBe('inactive');
    expect(onHeld.mock.calls).toEqual([['old']]);

    armCall({ replyActive: () => false });
    await captainSpeaks('fresh');
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('fresh');
  });

  // H6 (section 4): speech with no turn yet, while a send is pending, is held.
  it('speech_with_no_turn_yet_and_a_pending_send_is_held', async () => {
    let pending = true;
    armCall({ replyActive: () => pending, onHeldTranscript: onHeld });
    replySignalLive = true; // H6 premise: a send is pending before the Captain's first turn
    t0 = Date.now();
    await captainSpeaks('while typing');
    expectArmed();
    expect(submitTranscript).toHaveBeenCalledTimes(0);
    expect(onHeld).toHaveBeenLastCalledWith('while typing');

    await runTo(10);
    pending = false;

    await runTo(13);
    expect(submitTranscript).toHaveBeenCalledTimes(0);

    await runTo(14);
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(submitTranscript.mock.calls[0][0]).toBe('while typing');
  });

  // H7 (section 4): without replyActive speech submits at once.
  it('without_replyActive_speech_submits_at_once', async () => {
    armCall();
    await submitFirstTurn();

    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
  });

  // H8 (section 4): an echo, dropped by canListen, is not held.
  it('an_echo_is_dropped_not_held', async () => {
    let echoing = false;
    const canListen = vi.fn(() => !echoing);
    armCall({ replyActive: pending45, canListen, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(10);
    echoing = true;
    await captainSpeaks('echo');
    expect(canListen).toHaveLastReturnedWith(false);
    expect(onHeld).not.toHaveBeenCalled();
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    echoing = false;

    await runTo(60);
    expect(onHeld).not.toHaveBeenCalled();
    expect(submitTranscript).toHaveBeenCalledTimes(1);
  });

  // H9 (section 4): a callback that throws does not lose the held turn.
  it('a_throwing_onHeldTranscript_does_not_lose_the_turn', async () => {
    const onHeldThrows = vi.fn((_text: string | null): void => {
      throw new Error('the held-text display failed');
    });
    armCall({ replyActive: pending45, onHeldTranscript: onHeldThrows });
    await submitFirstTurn();

    await runTo(20);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeldThrows).toHaveBeenLastCalledWith('two');

    await runTo(48);
    expect(onHeldThrows).toHaveBeenLastCalledWith(null);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
  });

  // H10 (section 4): held text is not gated by canListen again when it is sent.
  it('held_text_is_not_gated_again_when_sent', async () => {
    let pending = true;
    let echoing = false;
    const canListen = (): boolean => !echoing;
    armCall({ replyActive: () => pending, canListen, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(20);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld).toHaveBeenLastCalledWith('two');

    await runTo(30);
    pending = false;
    echoing = true;
    expect(canListen()).toBe(false);

    await runTo(33);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(34);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
  });

  // H11 (section 4): with a release time of 1 s, under 4 s, held text goes before the release.
  it('with_a_release_time_under_4_s_held_text_goes_before_the_release', async () => {
    armCall({ replyActive: pending45, silenceTimeoutMs: 1000, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(20);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld).toHaveBeenLastCalledWith('two');
    expectArmed();

    await runTo(45);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
    expectArmed();
  });

  // H12 (section 4): a hold marks the turn pending even when no look saw it pending.
  it('a_hold_marks_the_turn_pending_even_between_looks', async () => {
    let pending = false;
    armCall({ replyActive: () => pending, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runToMs(10_200);
    pending = true;
    await runToMs(10_400);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld).toHaveBeenLastCalledWith('two');
    await runToMs(10_600);
    pending = false;

    await runTo(14);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(15);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
  });

  // H13 (section 4): speech held while an earlier submit is in flight is still sent when that submit fails.
  it('speech_held_during_a_submit_that_fails_is_still_sent', async () => {
    const { submit, rejectFirst } = submitRejectingFirst();
    let pending = true;
    armCall({ replyActive: () => pending, submitTranscript: submit, onHeldTranscript: onHeld });
    t0 = Date.now();
    await captainSpeaks('one');
    replySignalLive = true; // the first turn's send is pending
    expect(submit).toHaveBeenCalledTimes(1);
    expect(getConversationState()).toBe('submitted'); // the first submit is still in flight

    await runTo(10);
    await captainSpeaks('two');
    expect(submit).toHaveBeenCalledTimes(1);
    expect(onHeld.mock.calls).toEqual([['two']]);
    expectArmed();

    await runTo(20);
    pending = false; // the failed send is no longer pending
    rejectFirst(new Error('the first send failed'));
    await vi.advanceTimersByTimeAsync(0); // lets the rejection settle without moving the clock
    expect(submit).toHaveBeenCalledTimes(1);
    expectArmed();

    await runTo(23);
    expect(submit).toHaveBeenCalledTimes(1);

    await runTo(24);
    expect(submit).toHaveBeenCalledTimes(2);
    expect(submit.mock.calls[1][0]).toBe('two');
    expect(onHeld.mock.calls).toEqual([['two'], [null]]);
    expectArmed();
  });

  // H14 (section 4): a submit that fails with nothing held returns the call to listening, as before.
  it('a_failed_submit_with_nothing_held_returns_to_listening', async () => {
    const { submit, rejectFirst } = submitRejectingFirst();
    armCall({ replyActive: () => false, submitTranscript: submit, onHeldTranscript: onHeld });
    t0 = Date.now();
    await captainSpeaks('one');
    expect(submit).toHaveBeenCalledTimes(1);
    expect(getConversationState()).toBe('submitted'); // the submit is still in flight

    await runTo(5);
    rejectFirst(new Error('the send failed'));
    await vi.advanceTimersByTimeAsync(0); // lets the rejection settle without moving the clock
    expect(getConversationState()).toBe('listening');
    expect(_whisperState.armed).toBe(true);
    expect(onHeld).not.toHaveBeenCalled();

    await captainSpeaks('again');
    expect(submit).toHaveBeenCalledTimes(2);
    expect(submit.mock.calls[1][0]).toBe('again');
    expect(getConversationState()).toBe('silence_pending');
  });

  // H15 (section 4): a state observer that throws when the first turn's submit completes does not leave the call without the looks that send held speech.
  it('a_throwing_state_observer_cannot_strand_held_speech', async () => {
    let observerThrew = false;
    const onStateChange = (state: string): void => {
      if (state !== 'silence_pending' || observerThrew) return;
      observerThrew = true;
      throw new Error('the state observer failed');
    };
    armCall({ replyActive: pending45, onHeldTranscript: onHeld, onStateChange });
    await submitFirstTurn();
    expect(observerThrew).toBe(true); // H15 premise: the observer threw on entering silence_pending

    await runTo(20);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expect(onHeld.mock.calls).toEqual([['two']]);
    expectArmed();

    await runTo(47);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(48);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
    expect(onHeld.mock.calls).toEqual([['two'], [null]]);
    expectArmed();
  });

  // H16 (section 4): a transcript observer that throws loses no utterance and does not leave the call without the looks that send speech held later.
  it('a_throwing_transcript_observer_cannot_strand_later_held_speech', async () => {
    let pending = false;
    const onTranscript = (text: string): void => {
      if (text === 'two') throw new Error('the transcript preview failed');
    };
    armCall({ replyActive: () => pending, onTranscript, onHeldTranscript: onHeld });
    await submitFirstTurn();

    await runTo(10);
    await captainSpeaks('two');
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('two');
    expectArmed();
    pending = true; // H16 premise: a send is pending again

    await runTo(20);
    await captainSpeaks('three');
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(onHeld.mock.calls).toEqual([['three']]);

    await runTo(30);
    pending = false;
    await runTo(33);
    expect(submitTranscript).toHaveBeenCalledTimes(2);

    await runTo(34);
    expect(submitTranscript).toHaveBeenCalledTimes(3);
    expect(submitTranscript.mock.calls[2][0]).toBe('three');
    expect(onHeld.mock.calls).toEqual([['three'], [null]]);
    expectArmed();
  });
});
