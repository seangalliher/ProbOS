/**
 * BF-318 — speechRecognitionArbiter contract tests.
 *
 * Pure logic tests (the arbiter has zero dependencies). Cover the
 * full boundary surface: happy + queue + preempt + release-fan-out
 * + tie + idempotency.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  acquire,
  release,
  currentHolder,
  _resetForTests,
  onHolderChange,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_CONVERSATION,
  PRIORITY_WAKE_WORD,
} from '../speechRecognitionArbiter';

beforeEach(() => {
  _resetForTests();
});

describe('BF-318 speechRecognitionArbiter', () => {
  it('acquire returns lease when no current holder', () => {
    const onAcquired = vi.fn();
    const lease = acquire({
      holder: 'press_to_talk',
      priority: PRIORITY_PRESS_TO_TALK,
      onAcquired,
    });
    expect(lease).not.toBeNull();
    expect(lease!.holder).toBe('press_to_talk');
    expect(lease!.priority).toBe(PRIORITY_PRESS_TO_TALK);
    expect(onAcquired).toHaveBeenCalledTimes(1);
    expect(currentHolder()).toEqual({
      holder: 'press_to_talk',
      priority: PRIORITY_PRESS_TO_TALK,
    });
  });

  it('lower-priority acquire while held returns null and queues', () => {
    const ptt = acquire({
      holder: 'press_to_talk',
      priority: PRIORITY_PRESS_TO_TALK,
    });
    const queuedAcquired = vi.fn();
    const queued = acquire({
      holder: 'wake_word',
      priority: PRIORITY_WAKE_WORD,
      onAcquired: queuedAcquired,
    });
    expect(queued).toBeNull();
    expect(queuedAcquired).not.toHaveBeenCalled();
    expect(currentHolder()!.holder).toBe('press_to_talk');

    // Release the press-to-talk lease — wake-word's queued onAcquired
    // should now fire.
    release(ptt!);
    expect(queuedAcquired).toHaveBeenCalledTimes(1);
    expect(currentHolder()!.holder).toBe('wake_word');
  });

  it('higher-priority acquire preempts current holder', () => {
    const wakePreempted = vi.fn();
    acquire({
      holder: 'wake_word',
      priority: PRIORITY_WAKE_WORD,
      onPreempted: wakePreempted,
    });
    const pttAcquired = vi.fn();
    const ptt = acquire({
      holder: 'press_to_talk',
      priority: PRIORITY_PRESS_TO_TALK,
      onAcquired: pttAcquired,
    });
    expect(ptt).not.toBeNull();
    expect(wakePreempted).toHaveBeenCalledWith('press_to_talk');
    expect(pttAcquired).toHaveBeenCalledTimes(1);
    expect(currentHolder()!.holder).toBe('press_to_talk');
  });

  it('release fires onReleased on queued waiters', () => {
    const ptt = acquire({
      holder: 'press_to_talk',
      priority: PRIORITY_PRESS_TO_TALK,
    });
    const wakeOnReleased = vi.fn();
    acquire({
      holder: 'wake_word',
      priority: PRIORITY_WAKE_WORD,
      onReleased: wakeOnReleased,
    });
    release(ptt!);
    expect(wakeOnReleased).toHaveBeenCalledTimes(1);
  });

  it('same-priority second acquire returns null (no preemption ties)', () => {
    const firstPreempted = vi.fn();
    const first = acquire({
      holder: 'conversation_a',
      priority: PRIORITY_CONVERSATION,
      onPreempted: firstPreempted,
    });
    const secondAcquired = vi.fn();
    const second = acquire({
      holder: 'conversation_b',
      priority: PRIORITY_CONVERSATION,
      onAcquired: secondAcquired,
    });
    expect(first).not.toBeNull();
    expect(second).toBeNull();
    expect(firstPreempted).not.toHaveBeenCalled();
    expect(secondAcquired).not.toHaveBeenCalled();
    expect(currentHolder()!.holder).toBe('conversation_a');
    // Releasing the first promotes the queued second.
    release(first!);
    expect(secondAcquired).toHaveBeenCalledTimes(1);
    expect(currentHolder()!.holder).toBe('conversation_b');
  });

  it('release with stale lease is a no-op', () => {
    const staleHolder = vi.fn();
    const stale = acquire({
      holder: 'wake_word',
      priority: PRIORITY_WAKE_WORD,
      onReleased: staleHolder,
    });
    acquire({
      holder: 'press_to_talk',
      priority: PRIORITY_PRESS_TO_TALK,
    });
    // Wake-word is now preempted; its lease is stale. Release should
    // be a no-op (NOT clear the active press-to-talk holder).
    release(stale!);
    expect(staleHolder).not.toHaveBeenCalled();
    expect(currentHolder()!.holder).toBe('press_to_talk');
  });

  it('PRIORITY_CONVERSATION constant exported for AD-747 consumer', () => {
    expect(PRIORITY_CONVERSATION).toBe(75);
    expect(PRIORITY_PRESS_TO_TALK).toBeGreaterThan(PRIORITY_CONVERSATION);
    expect(PRIORITY_CONVERSATION).toBeGreaterThan(PRIORITY_WAKE_WORD);
  });
});

describe('BF-1095 onHolderChange', () => {
  const HOLDER_OBSERVER_FAILED = '[voice] BF-1095: a speech-arbiter holder observer failed; the grant and the other observers went on, and that observer may show a stale holder.';

  function watch(): Array<string | null> {
    const seen: Array<string | null> = [];
    onHolderChange(() => { seen.push(currentHolder()?.holder ?? null); });
    return seen;
  }

  it('H1 a grant notifies once, and the listener reads the new holder', () => {
    // H1: with no holder, an acquire is granted at once and its observers read the granted holder.
    const seen = watch();
    expect(currentHolder()).toBeNull();
    acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(seen).toEqual(['conversation']);
  });

  it('H2 a queued acquire notifies no one; the release that promotes it notifies once with the promoted holder', () => {
    // H2: a lower request queues behind press-to-talk; its promotion happens inside the release.
    const ptt = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    const seen = watch();
    expect(acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD })).toBeNull();
    expect(seen).toEqual([]);
    release(ptt!);
    expect(seen).toEqual(['wake_word']);
  });

  it('H3 a preempting acquire notifies once with the new holder', () => {
    // H3: a higher request preempts the wake word and is granted in the same call.
    acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD });
    const seen = watch();
    acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(seen).toEqual(['conversation']);
  });

  it('H4 a stale release notifies no one; the last release notifies with no holder', () => {
    // H4: the preempted wake word's lease is stale; releasing press-to-talk with no waiter leaves no holder.
    const stale = acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD });
    const ptt = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    const seen = watch();
    release(stale!);
    expect(seen).toEqual([]);
    release(ptt!);
    expect(seen).toEqual([null]);
  });

  it('H5 an unsubscribed listener hears nothing, and a throwing listener stops neither the grant nor the next listener and is reported', () => {
    // H5: three observers in order: one unsubscribed, one that throws, one that records. The throw is reported once
    // with the fixed text and the thrown value (log-and-degrade, BF-1091's pattern).
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const removed = vi.fn();
      const off = onHolderChange(removed);
      off();
      const failure = new Error('observer failed');
      const thrower = vi.fn(() => { throw failure; });
      onHolderChange(thrower);
      const seen = watch();
      const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      expect(lease).not.toBeNull();
      expect(thrower).toHaveBeenCalledTimes(1);
      expect(seen).toEqual(['conversation']);
      expect(removed).not.toHaveBeenCalled();
      expect(warn).toHaveBeenCalledTimes(1);
      expect(warn).toHaveBeenCalledWith(HOLDER_OBSERVER_FAILED, failure);
    } finally {
      warn.mockRestore();
    }
  });

  it('H6 the test reset forgets every listener', () => {
    // H6: a listener registered before the reset is not called by a later grant.
    const forgotten = vi.fn();
    onHolderChange(forgotten);
    _resetForTests();
    acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(currentHolder()?.holder).toBe('conversation');
    expect(forgotten).not.toHaveBeenCalled();
  });

  it('H7 a throwing listener is reported once per page, and the test reset reports it again', () => {
    // H7: the same observer throws at a grant and at its release; only the first is reported until the reset.
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    try {
      const thrower = () => { throw new Error('observer failed again'); };
      onHolderChange(thrower);
      const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      release(lease!);
      expect(currentHolder()).toBeNull();
      expect(warn).toHaveBeenCalledTimes(1);
      _resetForTests();
      onHolderChange(thrower);
      acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      expect(warn).toHaveBeenCalledTimes(2);
    } finally {
      warn.mockRestore();
    }
  });

  it('H8 a console that throws while reporting stops neither the grant, the release nor the next listener', () => {
    // H8: the report is best effort. The warning sink itself throws, first at a grant and then, after the reset, at a
    // release; each call returns, the state is settled, and the later observer reads the holder.
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => { throw new Error('console failed'); });
    try {
      onHolderChange(() => { throw new Error('observer failed'); });
      const granted = watch();
      const lease = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      expect(lease).not.toBeNull();
      expect(currentHolder()?.holder).toBe('conversation');
      expect(granted).toEqual(['conversation']);
      expect(warn).toHaveBeenCalledTimes(1);
      _resetForTests();
      const held = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
      onHolderChange(() => { throw new Error('observer failed at the release'); });
      const released = watch();
      release(held!);
      expect(currentHolder()).toBeNull();
      expect(released).toEqual([null]);
      expect(warn).toHaveBeenCalledTimes(2);
    } finally {
      warn.mockRestore();
    }
  });
});
