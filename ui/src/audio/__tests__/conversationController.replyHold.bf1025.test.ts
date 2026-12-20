/**
 * BF-1025 S1 (#1959): a call's release timer counts only the quiet after the agent's turn.
 *
 * When ``replyActive`` is given, the controller looks at it every second (on the fake clock),
 * releases the open mic after ``silenceTimeoutMs`` of time in which it was false, and trusts it for
 * at most REPLY_HOLD_MAX_MS after the Captain's last utterance. Without it the timer is the old
 * single 30 s timeout. Times below are seconds after the Captain's turn was submitted (``t0``).
 *
 * Mocks the cross-module collaborators at the import boundary exactly as
 * conversationController.group.test.ts does.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// --- Mocks at the module boundary (copied from conversationController.group.test.ts) ---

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
  REPLY_HOLD_MAX_MS,
  _resetConversationControllerForTests,
  type ArmOptions,
} from '../conversationController';
import {
  _resetForTests as _resetArbiter,
} from '../speechRecognitionArbiter';
import { CONVERSATION_PAUSE_DEFAULT_MS } from '../conversationTuning';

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

/** Date.now() when the Captain's first turn was submitted: the release timer starts there. */
let t0 = 0;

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

function expectReleased(): void {
  expect(getConversationState()).toBe('inactive');
  expect(_whisperState.armed).toBe(false);
}

beforeEach(() => {
  _resetAll();
  submitTranscript.mockClear();
  vi.useFakeTimers();
});

afterEach(() => {
  _resetAll();
  vi.useRealTimers();
});

describe('BF-1025 S1: the call release timer counts only quiet after the agent turn', () => {
  // T1 (section 4): Without the change the mic is released at 30 s.
  it('a_reply_that_starts_at_45_s_and_speaks_30_s_leaves_the_mic_armed_after', async () => {
    // pending until 45 s, then speaking until 75 s
    const replyActive = vi.fn(() => Date.now() - t0 <= 75_000);
    armCall({ replyActive });
    await submitFirstTurn();

    await runTo(45);
    expectArmed();
    expect(replyActive).toHaveBeenCalled();

    await runTo(104);
    expectArmed();

    await runTo(106);
    expectReleased();
  });

  // T2 (section 4).
  it('with_no_activity_the_mic_releases_30_s_after_the_turn_not_before', async () => {
    const replyActive = vi.fn(() => false);
    armCall({ replyActive });
    await submitFirstTurn();

    await runTo(29);
    expect(replyActive).toHaveBeenCalled();
    expectArmed();

    await runTo(31);
    expectReleased();
  });

  // T3 (section 4).
  it('a_reply_signal_stuck_true_is_trusted_for_180_s_then_the_release_time_runs', async () => {
    expect(REPLY_HOLD_MAX_MS).toBe(180_000);
    const replyActive = vi.fn(() => true);
    armCall({ replyActive });
    await submitFirstTurn();

    await runTo(207);
    expect(replyActive).toHaveBeenCalled();
    expectArmed();

    await runTo(211);
    expectReleased();
  });

  // T4 (section 4): a guard (green before and after the change).
  it('without_replyActive_the_30_s_timer_is_unchanged', async () => {
    armCall();
    await submitFirstTurn();

    await runToMs(29_999);
    expectArmed();

    await runToMs(30_000);
    expectReleased();
  });

  // T5 (section 4).
  it('an_echo_drop_resets_the_quiet_clock_but_not_the_180_s_bound', async () => {
    let echoing = false;

    // Part 1: nothing is active; an echo dropped at 20 s moves the release to 50 s.
    armCall({ replyActive: () => false, canListen: () => !echoing });
    await submitFirstTurn();
    await runTo(20);
    expectArmed();
    echoing = true;
    await captainSpeaks('the deflector is at full power');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expectArmed();
    await runTo(45);
    expectArmed();
    await runTo(51);
    expectReleased();

    // Part 2: the signal is stuck true; echoes at 100 s and 150 s do not move the 180 s bound.
    _resetAll();
    submitTranscript.mockClear();
    echoing = false;
    armCall({ replyActive: () => true, canListen: () => !echoing });
    await submitFirstTurn();
    await runTo(100);
    expectArmed();
    echoing = true;
    await captainSpeaks('the deflector is at full power');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expectArmed();
    await runTo(150);
    expectArmed();
    await captainSpeaks('the deflector is at full power');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expectArmed();
    await runTo(207);
    expectArmed();
    await runTo(211);
    expectReleased();
  });

  // T6 (section 4).
  it('a_replyActive_that_throws_counts_as_quiet', async () => {
    const replyActive = vi.fn((): boolean => {
      throw new Error('the reply signal failed');
    });
    armCall({ replyActive });
    await submitFirstTurn();

    await runTo(29);
    expect(replyActive).toHaveBeenCalled();
    expectArmed();

    await runTo(31);
    expectReleased();
  });

  // T7 (section 4), updated by BF-1025 S2b-1 (#1959): the default pause moved to conversationTuning.ts; an arm that passes no pause asks the tap for it.
  it('the_controller_asks_the_tap_for_the_conversation_hangover', () => {
    expect(CONVERSATION_PAUSE_DEFAULT_MS).toBe(1500);

    armCall(); // the call path
    expect(_vadState.handler).not.toBeNull();
    expect(_vadState.handler?.speechEndHangoverMs).toBe(CONVERSATION_PAUSE_DEFAULT_MS);

    disarmConversationMode();
    expect(_vadState.handler).toBeNull();

    armConversationMode({ agentId: 'thread-host' }); // the 1:1 path
    expect(_vadState.handler).not.toBeNull();
    expect(_vadState.handler?.speechEndHangoverMs).toBe(CONVERSATION_PAUSE_DEFAULT_MS);
  });

  // T8 (section 4), updated by BF-1088 (#2183): an utterance while the reply signal says pending is held, not submitted at once; with the signal stuck true it goes 4 s after the last trusted look (179 s), 3 s after the 180 s bound.
  it('a_captain_utterance_during_the_hold_is_held_and_sent_after_the_bound', async () => {
    armCall({ replyActive: () => true });
    await submitFirstTurn();

    await runTo(100);
    expectArmed();
    await captainSpeaks('and one more thing');
    expect(submitTranscript).toHaveBeenCalledTimes(1);
    expectArmed();

    await runTo(182);
    expect(submitTranscript).toHaveBeenCalledTimes(1);

    await runTo(183);
    expect(submitTranscript).toHaveBeenCalledTimes(2);
    expect(submitTranscript.mock.calls[1][0]).toBe('and one more thing');

    await runTo(250);
    expectArmed();

    await runTo(391);
    expectArmed();

    await runTo(393);
    expectReleased();
  });

  // T9 (section 4).
  it('disarm_during_the_hold_leaves_no_timer', async () => {
    const replyActive = vi.fn(() => true);
    armCall({ replyActive });
    await submitFirstTurn();

    await runTo(45);
    expectArmed();
    expect(replyActive).toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(1);

    disarmConversationMode();
    expect(getConversationState()).toBe('inactive');
    expect(vi.getTimerCount()).toBe(0);

    const polls = replyActive.mock.calls.length;
    await vi.advanceTimersByTimeAsync(300_000);
    expect(replyActive).toHaveBeenCalledTimes(polls);
  });

  // T10 (section 4).
  it('the_release_time_comes_from_silenceTimeoutMs_in_hold_mode', async () => {
    const replyActive = vi.fn(() => false);
    armCall({ replyActive, silenceTimeoutMs: 45_000 });
    await submitFirstTurn();

    await runTo(44);
    expect(replyActive).toHaveBeenCalled();
    expectArmed();

    await runTo(46);
    expectReleased();
  });
});
