/* ProbOS HXI — destination core tests (AD-1308 slice 1)
 *
 * The module is pure/DI, so these tests feed REAL hash strings plus a recording
 * fake store (BF-287 discipline, as deepLinkView.test.ts — no React, no jsdom
 * needed). The fake keeps getState() and the notifications it sends consistent,
 * as the real store does, and has no setState: a state write would throw.
 */

import { describe, it, expect, vi } from 'vitest';
import {
  openDestination,
  crewRefForInstance,
  parseCrewDeepLink,
  applyCrewDeepLink,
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
  const actions = { openAgentProfile: vi.fn(), openGroupChatThread: vi.fn(), openWardRoom: vi.fn() };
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

describe('openDestination', () => {
  it('crew for a known agent calls openAgentProfile once and returns opened', () => {
    const fakes = makeFakes(['a1', 'a2']);
    expect(openDestination({ kind: 'crew', agentId: 'a1' }, fakes.deps)).toBe('opened');
    expect(fakes.openAgentProfile).toHaveBeenCalledTimes(1);
    expect(fakes.openAgentProfile).toHaveBeenCalledWith('a1');
  });

  it('crew for an unknown agent calls nothing and returns unknown_agent', () => {
    const fakes = makeFakes(['a1']);
    expect(openDestination({ kind: 'crew', agentId: 'ghost' }, fakes.deps)).toBe('unknown_agent');
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
    expect(fakes.openWardRoom).not.toHaveBeenCalled();
  });

  it('crew with an empty id returns unknown_agent', () => {
    const fakes = makeFakes(['a1']);
    expect(openDestination({ kind: 'crew', agentId: '' }, fakes.deps)).toBe('unknown_agent');
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
  });

  it('room calls openGroupChatThread(hostId, threadId) once and returns opened', () => {
    const fakes = makeFakes(['a1']);
    expect(openDestination({ kind: 'room', hostId: 'a1', threadId: 't1' }, fakes.deps)).toBe('opened');
    expect(fakes.openGroupChatThread).toHaveBeenCalledTimes(1);
    expect(fakes.openGroupChatThread).toHaveBeenCalledWith('a1', 't1');
  });

  it('room with a host not in agents still opens (unchanged behaviour, S1-D2)', () => {
    const fakes = makeFakes(['a1']);
    expect(openDestination({ kind: 'room', hostId: 'ghost', threadId: 't1' }, fakes.deps)).toBe('opened');
    expect(fakes.openGroupChatThread).toHaveBeenCalledWith('ghost', 't1');
  });

  // AD-1308 S3d (P5): retitled, assertions unchanged. The wardroom kind now calls openWardRoom (wardroomDestination.ad1308s3d.test.ts, 6.6-1); crew and room still never do.
  it('neither crew nor room calls openWardRoom or any other action', () => {
    const fakes = makeFakes(['a1']);
    openDestination({ kind: 'crew', agentId: 'a1' }, fakes.deps);
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
    openDestination({ kind: 'room', hostId: 'a1', threadId: 't1' }, fakes.deps);
    expect(fakes.openAgentProfile).toHaveBeenCalledTimes(1);
    expect(fakes.openGroupChatThread).toHaveBeenCalledTimes(1);
    expect(fakes.openWardRoom).not.toHaveBeenCalled();
  });
});

describe('crewRefForInstance', () => {
  const agents = [mkAgent('a0'), mkAgent('a1'), mkAgent('a2')];

  it("a valid index resolves to that agent's identity", () => {
    expect(crewRefForInstance(agents, 0)).toEqual({ kind: 'crew', agentId: 'a0' });
    expect(crewRefForInstance(agents, 2)).toEqual({ kind: 'crew', agentId: 'a2' });
  });

  it('undefined resolves to null', () => {
    expect(crewRefForInstance(agents, undefined)).toBeNull();
  });

  it('an index equal to the length resolves to null', () => {
    expect(crewRefForInstance(agents, agents.length)).toBeNull();
    expect(crewRefForInstance([], 0)).toBeNull();
  });

  it('a negative or fractional index resolves to null', () => {
    expect(crewRefForInstance(agents, -1)).toBeNull();
    expect(crewRefForInstance(agents, 0.5)).toBeNull();
    expect(crewRefForInstance(agents, 1.5)).toBeNull();
    expect(crewRefForInstance(agents, Number.NaN)).toBeNull();
  });
});

describe('parseCrewDeepLink', () => {
  it('#view=crew&agent=a1 gives the crew ref', () => {
    expect(parseCrewDeepLink('#view=crew&agent=a1')).toEqual({ kind: 'crew', agentId: 'a1' });
  });

  it('#desktop&view=crew&agent=a1 gives the crew ref', () => {
    expect(parseCrewDeepLink('#desktop&view=crew&agent=a1')).toEqual({ kind: 'crew', agentId: 'a1' });
  });

  it("#view=CREW&agent=A1 keeps the id's case", () => {
    expect(parseCrewDeepLink('#view=CREW&agent=A1')).toEqual({ kind: 'crew', agentId: 'A1' });
  });

  it('#view=crew without agent, or with agent= empty, gives null', () => {
    expect(parseCrewDeepLink('#view=crew')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent=')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent')).toBeNull();
  });

  it('a padded id or one with a control character gives null', () => {
    expect(parseCrewDeepLink('#view=crew&agent=%20a1')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent=a1%20')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent=a1+')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent=a%001')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent=a%0A1')).toBeNull();
    expect(parseCrewDeepLink('#view=crew&agent=a%7F1')).toBeNull();
  });

  it('an id of 129 characters gives null, and one of 128 passes', () => {
    expect(parseCrewDeepLink(`#view=crew&agent=${'a'.repeat(129)}`)).toBeNull();
    expect(parseCrewDeepLink(`#view=crew&agent=${'a'.repeat(128)}`))
      .toEqual({ kind: 'crew', agentId: 'a'.repeat(128) });
  });

  it('#view=agents&agent=a1 and #view=bogus give null', () => {
    expect(parseCrewDeepLink('#view=agents&agent=a1')).toBeNull();
    expect(parseCrewDeepLink('#view=bogus')).toBeNull();
  });

  it('an empty hash or # gives null', () => {
    expect(parseCrewDeepLink('')).toBeNull();
    expect(parseCrewDeepLink('#')).toBeNull();
  });
});

describe('applyCrewDeepLink', () => {
  it('no crew link: nothing subscribes and nothing opens', async () => {
    for (const hash of ['', '#', '#view=work', '#view=agents&agent=a1', '#view=crew', '#view=crew&agent=']) {
      const fakes = makeFakes();
      const cleanup = applyCrewDeepLink(hash, fakes.deps);
      expect(fakes.subscribe, hash).not.toHaveBeenCalled();
      fakes.notify(['a1']);
      await Promise.resolve();
      cleanup();
      expect(fakes.openAgentProfile, hash).not.toHaveBeenCalled();
      expect(fakes.openGroupChatThread, hash).not.toHaveBeenCalled();
    }
  });

  it('roster already present: opens at once and does not subscribe', () => {
    const fakes = makeFakes(['a1']);
    const cleanup = applyCrewDeepLink('#view=crew&agent=a1', fakes.deps);
    expect(fakes.openAgentProfile).toHaveBeenCalledTimes(1);
    expect(fakes.openAgentProfile).toHaveBeenCalledWith('a1');
    expect(fakes.subscribe).not.toHaveBeenCalled();
    cleanup();
    expect(fakes.openAgentProfile).toHaveBeenCalledTimes(1);
  });

  it('empty roster: subscribes, then opens once after the first non-empty roster', async () => {
    const fakes = makeFakes();
    applyCrewDeepLink('#view=crew&agent=a1', fakes.deps);
    expect(fakes.subscribe).toHaveBeenCalledTimes(1);
    fakes.notify([]);
    await Promise.resolve();
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.listeners.size).toBe(1);

    fakes.notify(['a1', 'a2']);
    expect(fakes.listeners.size).toBe(0);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    await Promise.resolve();
    expect(fakes.openAgentProfile).toHaveBeenCalledTimes(1);
    expect(fakes.openAgentProfile).toHaveBeenCalledWith('a1');
  });

  it('unknown agent in the first roster: opens nothing and unsubscribes', async () => {
    const fakes = makeFakes();
    applyCrewDeepLink('#view=crew&agent=ghost', fakes.deps);
    fakes.notify(['a1']);
    expect(fakes.listeners.size).toBe(0);
    await Promise.resolve();
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
  });

  it('later roster changes after the decision never open again', async () => {
    const opened = makeFakes();
    applyCrewDeepLink('#view=crew&agent=a1', opened.deps);
    opened.notify(['a1']);
    await Promise.resolve();
    opened.notify(['a1', 'a2']);
    opened.notify([]);
    opened.notify(['a1']);
    await Promise.resolve();
    expect(opened.openAgentProfile).toHaveBeenCalledTimes(1);

    const refused = makeFakes();
    applyCrewDeepLink('#view=crew&agent=ghost', refused.deps);
    refused.notify(['a1']);
    await Promise.resolve();
    refused.notify(['a1', 'ghost']);
    await Promise.resolve();
    expect(refused.openAgentProfile).not.toHaveBeenCalled();
  });

  it('cleanup before the roster arrives: unsubscribes and never opens, even with the microtask pending', async () => {
    const early = makeFakes();
    const cleanupEarly = applyCrewDeepLink('#view=crew&agent=a1', early.deps);
    cleanupEarly();
    expect(early.listeners.size).toBe(0);
    early.notify(['a1']);
    await Promise.resolve();
    expect(early.openAgentProfile).not.toHaveBeenCalled();

    const pending = makeFakes();
    const cleanupPending = applyCrewDeepLink('#view=crew&agent=a1', pending.deps);
    pending.notify(['a1']);
    cleanupPending();
    await Promise.resolve();
    expect(pending.openAgentProfile).not.toHaveBeenCalled();
  });
});
