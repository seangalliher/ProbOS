/* ProbOS HXI — the conversation shell's readers, tests (AD-1308 slice 3b, 6.5)
 *
 * installConversationShellReaders is pure/DI: a recording fake store (slice 1's idiom, with every store action the
 * full App's readers could reach recorded), a fake hashchange target, a mutable location, and a recording presenter
 * (case 7: a real createShellPresenter over the same fake store).
 * Case 4 puts spies on the real window.history, to prove that no outcome reaches the address.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { DestinationOutcome, DestinationPresenter } from '../destinations';
import {
  conversationAgentOf, createShellPresenter, installConversationShellReaders,
  type ConversationShellDeps, type ShellPresenter,
} from '../conversationShell';
import type { Agent } from '../../store/types';
import type { AD791aChatThreadView } from '../../store/useStore';

type StoreHook = typeof import('../../store/useStore').useStore;

function mkAgent(id: string): Agent {
  return {
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function roster(ids: readonly string[]): Map<string, Agent> {
  return new Map(ids.map((id): [string, Agent] => [id, mkAgent(id)]));
}

function makeFakes(initialIds: readonly string[] = [], extra: object = {}) {
  const actions = {
    openAgentProfile: vi.fn(), openGroupChatThread: vi.fn(), openWardRoom: vi.fn(), openCrewManifest: vi.fn(),
    setActiveThread: vi.fn(), setState: vi.fn(),
  };
  let state = { agents: roster(initialIds), ...actions, ...extra };
  const listeners = new Set<(next: typeof state) => void>();
  const subscribe = vi.fn((listener: (next: typeof state) => void) => {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  });
  const store = { getState: () => state, subscribe, setState: actions.setState } as unknown as StoreHook;
  const notify = (ids: readonly string[]): void => {
    state = { ...state, agents: roster(ids) };
    for (const listener of [...listeners]) listener(state);
  };
  const actionCalls = (): number => Object.values(actions).reduce((sum, action) => sum + action.mock.calls.length, 0);
  return { store, subscribe, listeners, notify, actionCalls };
}

function makeTarget() {
  const listeners = new Set<() => void>();
  const target = {
    addEventListener: vi.fn((_type: 'hashchange', listener: () => void): void => { listeners.add(listener); }),
    removeEventListener: vi.fn((_type: 'hashchange', listener: () => void): void => { listeners.delete(listener); }),
  };
  const fire = (): void => { for (const listener of [...listeners]) listener(); };
  return { target, listeners, fire };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => { resolve = res; });
  return { promise, resolve };
}

const settle = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));

afterEach(() => {
  vi.restoreAllMocks();
});

describe('installConversationShellReaders', () => {
  it('6.5-1 the boot hash #compact&view=crew&agent=a1 presents a1 once the roster fills', async () => {
    const fakes = makeFakes();
    const events = makeTarget();
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    const stop = installConversationShellReaders({
      // AD-1308 S3d (P9): the readers also take the shell's currentness.
      target: events.target, location: { hash: '#compact&view=crew&agent=a1' }, store: fakes.store, presenter: { deferred: () => present, current: () => () => true },
    });
    expect(present).not.toHaveBeenCalled();
    expect(fakes.subscribe).toHaveBeenCalledTimes(1);

    fakes.notify(['a1', 'a2']);
    await Promise.resolve();
    expect(present).toHaveBeenCalledTimes(1);
    expect(present.mock.calls[0][0]).toEqual({ kind: 'crew', agentId: 'a1' });
    expect(present.mock.calls[0][1]).toBeInstanceOf(AbortSignal);
    fakes.notify(['a1']);
    await settle();
    expect(present).toHaveBeenCalledTimes(1);
    stop();

    // With the roster already there, the link is presented at install.
    const ready = makeFakes(['a1']);
    const readyPresent = vi.fn<DestinationPresenter>(() => 'opened');
    installConversationShellReaders({
      target: makeTarget().target, location: { hash: '#compact&view=crew&agent=a1' }, store: ready.store, presenter: { deferred: () => readyPresent, current: () => () => true },
    })();
    expect(readyPresent).toHaveBeenCalledTimes(1);
  });

  it('6.5-2 a hashchange to another crew link presents it and aborts the previous one', async () => {
    const fakes = makeFakes(['a1', 'a2']);
    const events = makeTarget();
    const location = { hash: '#compact&view=crew&agent=a1' };
    const first = deferred<DestinationOutcome>();
    const present = vi.fn<DestinationPresenter>((ref) => (ref.kind === 'crew' && ref.agentId === 'a1' ? first.promise : 'opened'));
    const stop = installConversationShellReaders({ target: events.target, location, store: fakes.store, presenter: { deferred: () => present, current: () => () => true } });

    expect(present).toHaveBeenCalledTimes(1);
    const firstSignal = present.mock.calls[0][1];
    expect(firstSignal?.aborted).toBe(false);

    location.hash = '#view=crew&agent=a2';
    events.fire();
    expect(firstSignal?.aborted).toBe(true);
    expect(present).toHaveBeenCalledTimes(2);
    expect(present.mock.calls[1][0]).toEqual({ kind: 'crew', agentId: 'a2' });
    expect(present.mock.calls[1][1]?.aborted).toBe(false);

    first.resolve('opened');
    await settle();
    stop();
  });

  it('6.5-3 non-crew hashes (#compact&view=system, #view=wardroom) present nothing and call no store action', async () => {
    for (const hash of ['#compact&view=system', '#view=wardroom', '#view=agents&agent=a1', '#compact', '']) {
      const fakes = makeFakes(['a1']);
      const events = makeTarget();
      const location = { hash };
      const present = vi.fn<DestinationPresenter>(() => 'opened');
      const stop = installConversationShellReaders({ target: events.target, location, store: fakes.store, presenter: { deferred: () => present, current: () => () => true } });

      // At boot, and again on a hashchange to the same kind of hash.
      location.hash = hash === '' ? '#compact&view=system' : hash;
      events.fire();
      fakes.notify(['a1', 'a2']);
      await settle();

      expect(present, hash).not.toHaveBeenCalled();
      expect(fakes.actionCalls(), hash).toBe(0);
      expect(fakes.subscribe, hash).not.toHaveBeenCalled();

      // The probe's premise: the same wiring does present a crew link, so the silence above is not an idle run.
      location.hash = '#view=crew&agent=a1';
      events.fire();
      expect(present, `${hash} then a crew link`).toHaveBeenCalledTimes(1);
      stop();
    }
  });

  it('6.5-4 no outcome writes history, unknown_agent included', async () => {
    const replaceState = vi.spyOn(window.history, 'replaceState');
    const pushState = vi.spyOn(window.history, 'pushState');
    for (const outcome of ['opened', 'unknown_agent', 'unavailable'] as const) {
      for (const asPromise of [false, true]) {
        const fakes = makeFakes(['a1']);
        const events = makeTarget();
        const hash = '#compact&view=crew&agent=ghost';
        const location = { hash };
        const present = vi.fn<DestinationPresenter>(() => (asPromise ? Promise.resolve(outcome) : outcome));
        const stop = installConversationShellReaders({ target: events.target, location, store: fakes.store, presenter: { deferred: () => present, current: () => () => true } });
        // The probe's premise: the outcome was decided, so the silence below is not an idle run.
        expect(present, `${outcome} ${asPromise}`).toHaveBeenCalledTimes(1);
        await settle();

        // The same link again through a hashchange.
        location.hash = '#view=crew&agent=ghost';
        events.fire();
        expect(present, `${outcome} ${asPromise} (hashchange)`).toHaveBeenCalledTimes(2);
        await settle();
        stop();

        expect(location.hash, `${outcome} ${asPromise}`).toBe('#view=crew&agent=ghost');
      }
    }
    expect(replaceState).not.toHaveBeenCalled();
    expect(pushState).not.toHaveBeenCalled();
  });

  it('6.5-5 teardown removes the listener and aborts the presentation in flight', async () => {
    const fakes = makeFakes(['a1']);
    const events = makeTarget();
    const answer = deferred<DestinationOutcome>();
    const present = vi.fn<DestinationPresenter>(() => answer.promise);
    const stop = installConversationShellReaders({
      target: events.target, location: { hash: '#compact&view=crew&agent=a1' }, store: fakes.store, presenter: { deferred: () => present, current: () => () => true },
    });
    const signal = present.mock.calls[0][1];
    expect(signal?.aborted).toBe(false);
    expect(events.listeners.size).toBe(1);

    stop();
    expect(events.listeners.size).toBe(0);
    expect(events.target.removeEventListener).toHaveBeenCalledWith('hashchange', expect.any(Function));
    expect(signal?.aborted).toBe(true);
    answer.resolve('opened');
    await settle();
    // Nothing listens any more.
    events.fire();
    expect(present).toHaveBeenCalledTimes(1);

    // A teardown while the roster is still awaited removes the wait: the link is never presented.
    const waiting = makeFakes();
    const waitingPresent = vi.fn<DestinationPresenter>(() => 'opened');
    const stopWaiting = installConversationShellReaders({
      target: makeTarget().target, location: { hash: '#compact&view=crew&agent=a1' }, store: waiting.store, presenter: { deferred: () => waitingPresent, current: () => () => true },
    });
    expect(waiting.listeners.size).toBe(1);
    stopWaiting();
    expect(waiting.listeners.size).toBe(0);
    waiting.notify(['a1']);
    await settle();
    expect(waitingPresent).not.toHaveBeenCalled();
  });

  it('6.5-6 conversationAgentOf gives the first participant, else the fallback (unknown, empty participants, null id)', () => {
    const threads = new Map([
      ['t1', { participants: ['alpha', 'beta'] }],
      ['t2', { participants: [] as string[] }],
    ]);
    expect(conversationAgentOf('t1', threads, 'yeo')).toBe('alpha');
    expect(conversationAgentOf('t2', threads, 'yeo')).toBe('yeo');
    expect(conversationAgentOf('missing', threads, 'yeo')).toBe('yeo');
    expect(conversationAgentOf(null, threads, 'yeo')).toBe('yeo');
    expect(conversationAgentOf(undefined, threads, 'yeo')).toBe('yeo');
    expect(conversationAgentOf('', threads, 'yeo')).toBe('yeo');
    expect(conversationAgentOf('t2', threads, null)).toBeNull();
    expect(conversationAgentOf(null, new Map(), null)).toBeNull();
  });

  it('6.5-7 a cancel before the roster arrives drops the waiting boot link (no select, no request); a later hashchange still presents', async () => {
    const dm = (agentId: string): AD791aChatThreadView => (
      { id: `${agentId}-dm`, title: '', participants: [agentId], created_at: 0, last_active_at: 0, metadata: {} }
    );
    const select = vi.fn<(threadId: string) => void>();
    const read = vi.fn<NonNullable<ConversationShellDeps['getOrCreateAgentThread']>>(async (agentId) => dm(agentId));
    // a2 is hydrated, so its link selects at once; a1 is not, so its link would request.
    const fakes = makeFakes([], {
      threadIdByAgent: new Map([['a2', 'a2-dm']]),
      chatThreads: new Map([['a2-dm', dm('a2')]]),
      setChatThread: vi.fn(),
      setThreadForAgent: vi.fn(),
    });
    const presenter = createShellPresenter({ store: fakes.store, select, getOrCreateAgentThread: read });
    // What each application's presenter answered: it tells a link that was dropped from one that never ran.
    const answers: Array<DestinationOutcome | Promise<DestinationOutcome>> = [];
    const recording: Pick<ShellPresenter, 'deferred' | 'current'> = {
      current: presenter.current,
      deferred: () => {
        const inner = presenter.deferred();
        return (ref, signal) => {
          const outcome = inner(ref, signal);
          answers.push(outcome);
          return outcome;
        };
      },
    };
    const events = makeTarget();
    const location = { hash: '#compact&view=crew&agent=a1' };
    const stop = installConversationShellReaders({ target: events.target, location, store: fakes.store, presenter: recording });

    // The link waits for the roster: nothing is selected, requested or answered yet.
    expect(fakes.listeners.size).toBe(1);
    expect(answers).toEqual([]);
    expect(select).not.toHaveBeenCalled();
    expect(read).not.toHaveBeenCalled();

    presenter.cancel();
    fakes.notify(['a1', 'a2']);
    await settle();
    // The roster arrived and the waiting link was decided, and dropped: it asked, and was told it is unavailable.
    expect(fakes.store.getState().agents.has('a1')).toBe(true);
    expect(fakes.listeners.size).toBe(0);
    expect(answers).toEqual(['unavailable']);
    expect(select).not.toHaveBeenCalled();
    expect(read).not.toHaveBeenCalled();
    expect(fakes.actionCalls()).toBe(0);

    // A later hashchange is a new application with a presenter of its own: it presents.
    location.hash = '#view=crew&agent=a2';
    events.fire();
    expect(answers).toEqual(['unavailable', 'opened']);
    expect(select.mock.calls).toEqual([['a2-dm']]);
    expect(read).not.toHaveBeenCalled();
    stop();
  });
});
