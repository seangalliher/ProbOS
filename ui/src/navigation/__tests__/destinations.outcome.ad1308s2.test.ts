/* ProbOS HXI — destination outcome tests (AD-1308 slice 2a, 6.3)
 *
 * The two additive changes of slice 2a to destinations.ts: the shared id rule
 * (validCrewLinkId) and the outcome callback of applyCrewDeepLink. The fake
 * store is slice 1's (destinations.ad1308.test.ts): a recording store whose
 * getState() and notifications stay consistent, with no setState.
 */
import { describe, it, expect, vi } from 'vitest';

import {
  applyCrewDeepLink,
  parseCrewDeepLink,
  validCrewLinkId,
  type DestinationDeps,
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

describe('validCrewLinkId', () => {
  it("6.3-1 validCrewLinkId matches slice 1's parse rule on its boundary cases (128 passes, 129 fails, padded fails)", () => {
    const cases: ReadonlyArray<readonly [string, boolean]> = [
      ['a1', true],
      ['a b', true],
      ['a'.repeat(128), true],
      ['a'.repeat(129), false],
      ['', false],
      [' a1', false],
      ['a1 ', false],
      ['\ta1', false],
      ['a\u0000b', false],
      ['a\nb', false],
      ['a\u007fb', false],
    ];
    for (const [id, expected] of cases) {
      const label = JSON.stringify(id).slice(0, 24);
      expect(validCrewLinkId(id), label).toBe(expected);
      // The reader applies the same rule to the decoded id.
      expect(parseCrewDeepLink(`#view=crew&agent=${encodeURIComponent(id)}`) !== null, label).toBe(expected);
    }
  });
});

describe('applyCrewDeepLink onOutcome', () => {
  it('6.3-2 applyCrewDeepLink calls onOutcome once with opened when the roster is present', () => {
    const fakes = makeFakes(['a1']);
    const opensAtReport: number[] = [];
    const onOutcome = vi.fn(() => { opensAtReport.push(fakes.openAgentProfile.mock.calls.length); });
    const cleanup = applyCrewDeepLink('#view=crew&agent=a1', fakes.deps, onOutcome);
    expect(fakes.openAgentProfile).toHaveBeenCalledWith('a1');
    expect(onOutcome.mock.calls).toEqual([['opened']]);
    // The report comes after the open, never before it.
    expect(opensAtReport).toEqual([1]);
    cleanup();
    expect(onOutcome).toHaveBeenCalledTimes(1);

    // It reports what openDestination decided: an agent the roster lacks is unknown_agent.
    const refused = makeFakes(['a1']);
    const onRefused = vi.fn();
    applyCrewDeepLink('#view=crew&agent=ghost', refused.deps, onRefused);
    expect(onRefused.mock.calls).toEqual([['unknown_agent']]);

    // With no crew link there is nothing to report.
    for (const hash of ['', '#', '#view=work', '#view=crew', '#view=crew&agent=']) {
      const none = makeFakes(['a1']);
      const onNone = vi.fn();
      applyCrewDeepLink(hash, none.deps, onNone)();
      expect(onNone, hash).not.toHaveBeenCalled();
    }
  });

  it('6.3-3 deferred: onOutcome is called once with unknown_agent after the first non-empty roster, and never after cleanup', async () => {
    const refused = makeFakes();
    const onRefused = vi.fn();
    applyCrewDeepLink('#view=crew&agent=ghost', refused.deps, onRefused);
    refused.notify([]);
    await Promise.resolve();
    expect(onRefused).not.toHaveBeenCalled();
    // The roster arrives: the report waits for the microtask, after the snapshot handler returns.
    refused.notify(['a1']);
    expect(onRefused).not.toHaveBeenCalled();
    await Promise.resolve();
    expect(onRefused.mock.calls).toEqual([['unknown_agent']]);
    // Later roster changes never report again.
    refused.notify(['a1', 'ghost']);
    refused.notify([]);
    await Promise.resolve();
    expect(onRefused).toHaveBeenCalledTimes(1);

    // The same path reports opened for an agent the first roster holds.
    const known = makeFakes();
    const opensAtKnownReport: number[] = [];
    const onKnown = vi.fn(() => { opensAtKnownReport.push(known.openAgentProfile.mock.calls.length); });
    applyCrewDeepLink('#view=crew&agent=a1', known.deps, onKnown);
    known.notify(['a1', 'a2']);
    await Promise.resolve();
    expect(known.openAgentProfile).toHaveBeenCalledWith('a1');
    expect(onKnown.mock.calls).toEqual([['opened']]);
    expect(opensAtKnownReport).toEqual([1]);

    // Cleanup before the roster arrives: never reported.
    const early = makeFakes();
    const onEarly = vi.fn();
    const cleanupEarly = applyCrewDeepLink('#view=crew&agent=ghost', early.deps, onEarly);
    cleanupEarly();
    early.notify(['a1']);
    await Promise.resolve();
    expect(onEarly).not.toHaveBeenCalled();

    // Cleanup between the decision and its microtask: never reported either.
    const pending = makeFakes();
    const onPending = vi.fn();
    const cleanupPending = applyCrewDeepLink('#view=crew&agent=ghost', pending.deps, onPending);
    pending.notify(['a1']);
    cleanupPending();
    await Promise.resolve();
    expect(onPending).not.toHaveBeenCalled();
  });
});
