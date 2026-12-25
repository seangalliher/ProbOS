/** AD-1434 (#2261): the call status, its order of rules and its timers. */
import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  deriveCallStatus, isNoReplyLine, useCallStatus,
  type CallStatusInputs, type CallStatusKind, type CallTurn,
} from '../callStatus';

type HookProps = Parameters<typeof useCallStatus>[0];
const LIVE: HookProps = { inCall: true, threadId: 'dm', speaking: false, micHears: true, sending: false };
const BUSY: HookProps = { ...LIVE, sending: true };

function mount(initialProps: HookProps = LIVE) {
  const view = renderHook((props: HookProps) => useCallStatus(props), { initialProps });
  return {
    ...view,
    kind: (): CallStatusKind => view.result.current.status.kind,
    /** Begins a turn as sendText does: the send is in flight from the same moment. */
    begin(words: string | null, threadId = 'dm'): number {
      let id = 0;
      act(() => { id = view.result.current.beginTurn(threadId, words); });
      view.rerender(BUSY);
      return id;
    },
    settle(id: number, replied: boolean): void {
      act(() => { view.result.current.settleTurn(id, replied); });
      view.rerender(LIVE);
    },
  };
}

function pass(ms: number): void {
  act(() => { vi.advanceTimersByTime(ms); });
}

beforeEach(() => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe('AD-1434 deriveCallStatus', () => {
  it('S1 the first rule that matches wins', () => {
    const turn: CallTurn = { id: 1, threadId: 'dm', words: 'hello', phase: 'pending', spoken: false };
    const base: CallStatusInputs = { ...BUSY, turn, elapsedMs: 0 };
    const rows: Array<[string, Partial<CallStatusInputs>, CallStatusKind]> = [
      ['not in a call', { inCall: false, speaking: true }, 'idle'],
      ['the voice beats a pending turn', { speaking: true }, 'speaking'],
      ['heard', {}, 'heard'],
      ['after 2 s', { elapsedMs: 2000 }, 'thinking'],
      ['after 10 s', { elapsedMs: 10000 }, 'still_thinking'],
      ['typed', { turn: { ...turn, words: null } }, 'thinking'],
      ['pending, its reply already heard', { turn: { ...turn, spoken: true } }, 'idle'],
      ['failed', { turn: { ...turn, phase: 'failed' }, sending: false }, 'failed'],
      ['another thread is sending', { threadId: 'other' }, 'idle'],
      ['reply just came', { turn: { ...turn, phase: 'replied' }, sending: false }, 'idle'],
      ['reply came 2 s ago', { turn: { ...turn, phase: 'replied' }, sending: false, elapsedMs: 2000 }, 'listening'],
      ['nothing pending', { turn: null, sending: false }, 'listening'],
      ['no microphone', { turn: null, sending: false, micHears: false }, 'idle'],
    ];
    for (const [name, over, kind] of rows) expect(deriveCallStatus({ ...base, ...over }).kind, name).toBe(kind);
    const heard = deriveCallStatus(base);
    expect(heard.text).toBe('\u201chello\u201d');
    expect(heard.announcement).toBe('Heard you');
  });

  it('S2 only the lines that stand in for a reply count as no reply', () => {
    for (const line of [
      '(no response)', '(no reply \u2014 agent did not respond to intent)', '(error: timed out)',
      '(holding that \u2014 my language model is cooling down. I\'ll answer it here once the model recovers.)',
      '(I\'m still holding your message from 2 minutes ago and I answer that one first)', '  (no response)  ',
      '', ' \n ',
    ]) expect(isNoReplyLine(line), line).toBe(true);
    for (const line of ['(smiles) Hello.', '(No, thank you.)', 'An error: none.', 'Hello.']) {
      expect(isNoReplyLine(line), line).toBe(false);
    }
  });
});

describe('AD-1434 useCallStatus', () => {
  it('S3 a spoken turn is heard, then thinking at 2 s, then still thinking at 10 s', () => {
    const view = mount();
    expect(view.kind()).toBe('listening');
    view.begin('hello');
    expect(view.kind()).toBe('heard');
    pass(1999);
    expect(view.kind()).toBe('heard');
    pass(1);
    expect(view.kind()).toBe('thinking');
    pass(7999);
    expect(view.kind()).toBe('thinking');
    pass(1);
    expect(view.kind()).toBe('still_thinking');
  });

  it('S4 a typed turn goes straight to thinking', () => {
    const view = mount();
    view.begin(null);
    expect(view.kind()).toBe('thinking');
    pass(10000);
    expect(view.kind()).toBe('still_thinking');
  });

  it('S5 a reply ends the pending timers, and listening returns after its own 2 s', () => {
    const view = mount();
    const id = view.begin('hello');
    pass(1000);
    view.settle(id, true);
    expect(view.kind()).toBe('idle');
    pass(1999);
    expect(view.kind()).toBe('idle');
    pass(1);
    expect(view.kind()).toBe('listening');
    pass(20000);
    expect(view.kind()).toBe('listening');
    expect(vi.getTimerCount()).toBe(0);
  });

  it('S6 a failed turn stays until the next one, and a late end of the old turn changes nothing', () => {
    const view = mount();
    const first = view.begin('one');
    view.settle(first, false);
    expect(view.kind()).toBe('failed');
    expect(vi.getTimerCount()).toBe(0);
    pass(60000);
    expect(view.kind()).toBe('failed');
    view.begin('two');
    expect(view.kind()).toBe('heard');
    act(() => { view.result.current.settleTurn(first, false); });
    expect(view.kind()).toBe('heard');
  });

  it('S7 leaving the call drops the turn and its timers, and returning does not bring it back', () => {
    const view = mount();
    view.begin('hello');
    expect(vi.getTimerCount()).toBe(2);
    view.rerender({ ...BUSY, inCall: false });
    expect(view.kind()).toBe('idle');
    expect(vi.getTimerCount()).toBe(0);
    view.rerender(BUSY);
    expect(view.kind()).toBe('idle');
    view.rerender(LIVE);
    expect(view.kind()).toBe('listening');
  });

  it('S8 a reply cut off is listening at once, not after the 2 s', () => {
    const view = mount();
    const id = view.begin('hello');
    view.settle(id, true);
    view.rerender({ ...LIVE, speaking: true });
    expect(view.kind()).toBe('speaking');
    view.rerender(LIVE);
    expect(view.kind()).toBe('listening');
  });

  it('S9 a reply heard before its request ends is never called a failure', () => {
    const view = mount();
    const id = view.begin('hello');
    view.rerender({ ...BUSY, speaking: true });
    expect(view.kind()).toBe('speaking');
    view.rerender(BUSY);
    expect(view.kind()).toBe('idle');
    view.settle(id, false);
    expect(view.kind()).toBe('listening');
  });

  it('S10 an unmount clears the timers', () => {
    const view = mount();
    view.begin('hello');
    expect(vi.getTimerCount()).toBe(2);
    view.unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('S11 showing another live call and coming back drops the turn and its timers', () => {
    const view = mount();
    view.begin('hello');
    expect(vi.getTimerCount()).toBe(2);
    view.rerender({ ...BUSY, threadId: 'other' });
    expect(view.kind()).toBe('idle');
    expect(vi.getTimerCount()).toBe(0);
    view.rerender(BUSY);
    expect(view.kind()).toBe('idle');
    view.rerender(LIVE);
    expect(view.kind()).toBe('listening');
  });
});
