/* ProbOS HXI — the injected presenter of applyCrewDeepLink (AD-1308 slice 3b, 6.3)
 *
 * The fake store is slice 1's (destinations.ad1308.test.ts): a recording store whose getState() and notifications
 * stay consistent, with no setState. The presenters here are plain functions, so the cases decide what a
 * presenter returns and when a promise settles.
 */
import { describe, it, expect, vi } from 'vitest';

import {
  applyCrewDeepLink,
  type DestinationDeps,
  type DestinationOutcome,
  type DestinationPresenter,
} from '../destinations';
import type { Agent } from '../../store/types';

function mkAgent(id: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign: id,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
  };
}

function roster(ids: readonly string[]): Map<string, Agent> {
  return new Map(ids.map((id): [string, Agent] => [id, mkAgent(id)]));
}

function makeFakes(initialIds: readonly string[] = []) {
  const actions = { openAgentProfile: vi.fn(), openGroupChatThread: vi.fn() };
  let state = { agents: roster(initialIds), ...actions };
  const listeners = new Set<(next: typeof state) => void>();
  const subscribe = vi.fn((listener: (next: typeof state) => void) => {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  });
  const deps = { store: { getState: () => state, subscribe } } as unknown as DestinationDeps;
  const notify = (ids: readonly string[]): void => {
    state = { ...state, agents: roster(ids) };
    for (const listener of [...listeners]) listener(state);
  };
  return { deps, listeners, subscribe, notify, ...actions };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

/** A macrotask drains every pending microtask, so a settled promise has delivered by the time it returns. */
const settle = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));

const LINK = '#view=crew&agent=a1';

describe('applyCrewDeepLink with an injected presenter', () => {
  it('6.3-1 a synchronous presenter receives the parsed ref and a signal, and its outcome is delivered at once', () => {
    const fakes = makeFakes(['a1']);
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    const onOutcome = vi.fn();

    const cleanup = applyCrewDeepLink(LINK, fakes.deps, onOutcome, present);

    expect(present).toHaveBeenCalledTimes(1);
    expect(present.mock.calls[0][0]).toEqual({ kind: 'crew', agentId: 'a1' });
    expect(present.mock.calls[0][1]).toBeInstanceOf(AbortSignal);
    expect(present.mock.calls[0][1]?.aborted).toBe(false);
    // Delivered before applyCrewDeepLink returns, and the default presenter is not used.
    expect(onOutcome.mock.calls).toEqual([['opened']]);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.subscribe).not.toHaveBeenCalled();

    // The outcome was final at return: the cleanup delivers nothing more.
    cleanup();
    expect(onOutcome).toHaveBeenCalledTimes(1);

    // Any outcome the presenter names is delivered as given.
    for (const outcome of ['unknown_agent', 'unavailable'] as const) {
      const again = makeFakes(['a1']);
      const reported = vi.fn();
      applyCrewDeepLink(LINK, again.deps, reported, () => outcome);
      expect(reported.mock.calls, outcome).toEqual([[outcome]]);
    }
  });

  it("6.3-2 a promise presenter's outcome is delivered when it settles", async () => {
    const fakes = makeFakes(['a1']);
    const answer = deferred<DestinationOutcome>();
    const present = vi.fn<DestinationPresenter>(() => answer.promise);
    const onOutcome = vi.fn();

    applyCrewDeepLink(LINK, fakes.deps, onOutcome, present);
    expect(present).toHaveBeenCalledTimes(1);
    await settle();
    expect(onOutcome).not.toHaveBeenCalled();

    answer.resolve('unknown_agent');
    await settle();
    expect(onOutcome.mock.calls).toEqual([['unknown_agent']]);
    expect(present).toHaveBeenCalledTimes(1);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
  });

  it('6.3-3 a cleanup before it settles aborts the signal and no outcome is delivered', async () => {
    const fakes = makeFakes(['a1']);
    const answer = deferred<DestinationOutcome>();
    const present = vi.fn<DestinationPresenter>(() => answer.promise);
    const onOutcome = vi.fn();

    const cleanup = applyCrewDeepLink(LINK, fakes.deps, onOutcome, present);
    const signal = present.mock.calls[0][1];
    expect(signal).toBeInstanceOf(AbortSignal);
    expect(signal?.aborted).toBe(false);

    cleanup();
    expect(signal?.aborted).toBe(true);
    answer.resolve('opened');
    await settle();
    expect(onOutcome).not.toHaveBeenCalled();

    // The deferred path too: the roster arrived, the presenter is in flight, then the cleanup runs.
    const late = makeFakes();
    const lateAnswer = deferred<DestinationOutcome>();
    const latePresent = vi.fn<DestinationPresenter>(() => lateAnswer.promise);
    const onLate = vi.fn();
    const lateCleanup = applyCrewDeepLink(LINK, late.deps, onLate, latePresent);
    late.notify(['a1']);
    await settle();
    expect(latePresent).toHaveBeenCalledTimes(1);
    const lateSignal = latePresent.mock.calls[0][1];
    lateCleanup();
    expect(lateSignal?.aborted).toBe(true);
    lateAnswer.resolve('opened');
    await settle();
    expect(onLate).not.toHaveBeenCalled();
  });

  it('6.3-4 with an empty roster the presenter is called once, after the first non-empty roster', async () => {
    const fakes = makeFakes();
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    const onOutcome = vi.fn();

    applyCrewDeepLink(LINK, fakes.deps, onOutcome, present);
    expect(fakes.subscribe).toHaveBeenCalledTimes(1);
    expect(present).not.toHaveBeenCalled();

    fakes.notify([]);
    await Promise.resolve();
    expect(present).not.toHaveBeenCalled();

    // The roster arrives: the call waits for the microtask, after the snapshot handler returns.
    fakes.notify(['a1', 'a2']);
    expect(fakes.listeners.size).toBe(0);
    expect(present).not.toHaveBeenCalled();
    await Promise.resolve();
    expect(present).toHaveBeenCalledTimes(1);
    expect(present.mock.calls[0][0]).toEqual({ kind: 'crew', agentId: 'a1' });
    expect(onOutcome.mock.calls).toEqual([['opened']]);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();

    // Later roster changes never present again.
    fakes.notify([]);
    fakes.notify(['a1']);
    await settle();
    expect(present).toHaveBeenCalledTimes(1);
    expect(onOutcome).toHaveBeenCalledTimes(1);
  });

  it('6.3-5 a rejected presenter is delivered as unavailable', async () => {
    const fakes = makeFakes(['a1']);
    const onOutcome = vi.fn();
    applyCrewDeepLink(LINK, fakes.deps, onOutcome, () => Promise.reject(new Error('the server did not answer')));
    await settle();
    expect(onOutcome.mock.calls).toEqual([['unavailable']]);

    // A rejection that arrives after the cleanup is delivered to nobody.
    const answer = deferred<DestinationOutcome>();
    const quiet = vi.fn();
    const cleanup = applyCrewDeepLink(LINK, fakes.deps, quiet, () => answer.promise);
    cleanup();
    answer.reject(new Error('late'));
    await settle();
    expect(quiet).not.toHaveBeenCalled();
  });
});
