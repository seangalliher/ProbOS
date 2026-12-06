/* ProbOS HXI — the conversation shell's presenter, tests (AD-1308 slice 3b, 6.4)
 *
 * The REAL store holds the roster and the threads, so the cases see the writes the presenter makes. The shell's
 * selection (`select`) and the server read (`getOrCreateAgentThread`) are injected recording fakes. The store's
 * two desktop initializers are wrapped by spies for case 7 and put back afterwards.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { Agent } from '../../store/types';
import { useStore, type AD791aChatThreadView } from '../../store/useStore';
import { createShellPresenter, presentInConversationShell, type ConversationShellDeps } from '../conversationShell';
import type { DestinationPresenter } from '../destinations';

function mkAgent(id: string): Agent {
  return {
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function thread(id: string, participants: string[]): AD791aChatThreadView {
  return { id, title: '', participants, created_at: 0, last_active_at: 0, metadata: {} };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => { resolve = res; });
  return { promise, resolve };
}

const ORIGINAL = {
  openAgentProfile: useStore.getState().openAgentProfile,
  openGroupChatThread: useStore.getState().openGroupChatThread,
};

type Read = NonNullable<ConversationShellDeps['getOrCreateAgentThread']>;

let select: ReturnType<typeof vi.fn<(threadId: string) => void>>;
let read: ReturnType<typeof vi.fn<Read>>;

function deps(): ConversationShellDeps {
  return { store: useStore, select, getOrCreateAgentThread: read };
}

function seed(patch: Partial<Pick<ReturnType<typeof useStore.getState>, 'threadIdByAgent' | 'chatThreads'>> = {}): void {
  useStore.setState({
    agents: new Map(['yeo', 'alpha', 'beta'].map((id): [string, Agent] => [id, mkAgent(id)])),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    openAgentProfile: ORIGINAL.openAgentProfile,
    openGroupChatThread: ORIGINAL.openGroupChatThread,
    ...patch,
  });
}

beforeEach(() => {
  select = vi.fn<(threadId: string) => void>();
  read = vi.fn<Read>();
  seed();
});

afterEach(() => {
  seed();
  useStore.setState({ agents: new Map() });
});

const alpha = { kind: 'crew', agentId: 'alpha' } as const;
const beta = { kind: 'crew', agentId: 'beta' } as const;

describe('presentInConversationShell', () => {
  it('6.4-1 a crew member with a hydrated 1:1 is selected synchronously, with no request', () => {
    seed({
      threadIdByAgent: new Map([['alpha', 'alpha-dm']]),
      chatThreads: new Map([['alpha-dm', thread('alpha-dm', ['alpha'])]]),
    });
    const outcome = presentInConversationShell(alpha, deps());
    // A string, not a promise: the caller never has to wait.
    expect(outcome).toBe('opened');
    expect(select.mock.calls).toEqual([['alpha-dm']]);
    expect(read).not.toHaveBeenCalled();
  });

  it('6.4-2 without a cached thread it posts once, hydrates chatThreads and threadIdByAgent, and selects the answer', async () => {
    const answer = thread('alpha-dm', ['alpha']);
    read.mockResolvedValue(answer);
    const hydratedAtSelect: boolean[] = [];
    select.mockImplementation((id) => {
      const state = useStore.getState();
      hydratedAtSelect.push(state.chatThreads.get(id) === answer && state.threadIdByAgent.get('alpha') === id);
    });
    const controller = new AbortController();

    const outcome = presentInConversationShell(alpha, deps(), controller.signal);
    expect(outcome).toBeInstanceOf(Promise);
    // Nothing is selected or written before the answer.
    expect(select).not.toHaveBeenCalled();
    expect(useStore.getState().chatThreads.size).toBe(0);

    await expect(outcome).resolves.toBe('opened');
    expect(read).toHaveBeenCalledTimes(1);
    expect(read).toHaveBeenCalledWith('alpha', controller.signal);
    expect(useStore.getState().chatThreads.get('alpha-dm')).toBe(answer);
    expect(useStore.getState().threadIdByAgent.get('alpha')).toBe('alpha-dm');
    expect(select.mock.calls).toEqual([['alpha-dm']]);
    // The store was hydrated before the shell was told to select.
    expect(hydratedAtSelect).toEqual([true]);
  });

  it('6.4-3 a cached id whose thread is not hydrated still posts', async () => {
    for (const cached of ['alpha-dm', '']) {
      select.mockClear();
      read.mockReset().mockResolvedValue(thread('alpha-dm', ['alpha']));
      seed({ threadIdByAgent: new Map([['alpha', cached]]), chatThreads: new Map() });

      const outcome = presentInConversationShell(alpha, deps());
      expect(outcome, JSON.stringify(cached)).toBeInstanceOf(Promise);
      await expect(outcome).resolves.toBe('opened');
      expect(read, JSON.stringify(cached)).toHaveBeenCalledTimes(1);
      expect(select.mock.calls, JSON.stringify(cached)).toEqual([['alpha-dm']]);
    }
  });

  it('6.4-4 an agent missing from the roster is unknown_agent, with no request and no selection', () => {
    const threadIds = useStore.getState().threadIdByAgent;
    const threads = useStore.getState().chatThreads;
    const outcome = presentInConversationShell({ kind: 'crew', agentId: 'ghost' }, deps());
    expect(outcome).toBe('unknown_agent');
    expect(read).not.toHaveBeenCalled();
    expect(select).not.toHaveBeenCalled();
    expect(useStore.getState().threadIdByAgent).toBe(threadIds);
    expect(useStore.getState().chatThreads).toBe(threads);
  });

  it('6.4-5 a null answer, or a rejected read, is unavailable and writes nothing', async () => {
    read.mockResolvedValue(null);
    const threadIds = useStore.getState().threadIdByAgent;
    const threads = useStore.getState().chatThreads;

    const outcome = presentInConversationShell(alpha, deps());
    await expect(outcome).resolves.toBe('unavailable');
    expect(read).toHaveBeenCalledTimes(1);
    expect(select).not.toHaveBeenCalled();
    // The same Map instances: not even a no-op write reached the store.
    expect(useStore.getState().threadIdByAgent).toBe(threadIds);
    expect(useStore.getState().chatThreads).toBe(threads);

    // The real read answers null on a failure and never rejects; an injected one can, and a rejection is unavailable too.
    read.mockReset().mockRejectedValue(new Error('network down'));
    await expect(presentInConversationShell(alpha, deps())).resolves.toBe('unavailable');
    expect(read).toHaveBeenCalledTimes(1);
    expect(select).not.toHaveBeenCalled();
    expect(useStore.getState().threadIdByAgent).toBe(threadIds);
    expect(useStore.getState().chatThreads).toBe(threads);

    // The shell's presenter answers the same, and the rejected presentation is no longer in flight: a cancel after it
    // aborts nothing, and the next presentation runs.
    read.mockReset().mockRejectedValue(new Error('network down'));
    const shell = createShellPresenter(deps());
    await expect(shell.present(alpha)).resolves.toBe('unavailable');
    const settledSignal = read.mock.calls[0][1];
    shell.cancel();
    expect(settledSignal?.aborted).toBe(false);
    expect(select).not.toHaveBeenCalled();
    expect(useStore.getState().threadIdByAgent).toBe(threadIds);
    expect(useStore.getState().chatThreads).toBe(threads);

    read.mockReset().mockResolvedValue(thread('alpha-dm', ['alpha']));
    await expect(shell.present(alpha)).resolves.toBe('opened');
    expect(select.mock.calls).toEqual([['alpha-dm']]);
  });

  it('6.4-6 a room selects its thread synchronously, with no request', () => {
    const outcome = presentInConversationShell({ kind: 'room', hostId: 'alpha', threadId: 'room-ab' }, deps());
    expect(outcome).toBe('opened');
    expect(select.mock.calls).toEqual([['room-ab']]);
    expect(read).not.toHaveBeenCalled();

    // As openDestination does, a room opens as given: its host need not be in the roster.
    expect(presentInConversationShell({ kind: 'room', hostId: 'ghost', threadId: 'room-g' }, deps())).toBe('opened');
    expect(select.mock.calls).toEqual([['room-ab'], ['room-g']]);
  });

  it('6.4-7 no path sets activeProfileAgent or activeProfileThreadId, and none calls openAgentProfile or openGroupChatThread', async () => {
    const openAgentProfile = vi.fn(ORIGINAL.openAgentProfile);
    const openGroupChatThread = vi.fn(ORIGINAL.openGroupChatThread);
    useStore.setState({ openAgentProfile, openGroupChatThread });
    const written: string[] = [];
    const unsubscribe = useStore.subscribe((state, previous) => {
      if (state.activeProfileAgent !== previous.activeProfileAgent) written.push('activeProfileAgent');
      if (state.activeProfileThreadId !== previous.activeProfileThreadId) written.push('activeProfileThreadId');
    });
    try {
      // A cached 1:1, a read that answers, an unknown agent, a read that does not answer, and a room.
      useStore.setState({
        threadIdByAgent: new Map([['yeo', 'yeo-dm']]),
        chatThreads: new Map([['yeo-dm', thread('yeo-dm', ['yeo'])]]),
      });
      expect(presentInConversationShell({ kind: 'crew', agentId: 'yeo' }, deps())).toBe('opened');
      read.mockResolvedValueOnce(thread('alpha-dm', ['alpha']));
      await presentInConversationShell(alpha, deps());
      expect(presentInConversationShell({ kind: 'crew', agentId: 'ghost' }, deps())).toBe('unknown_agent');
      read.mockResolvedValueOnce(null);
      await expect(presentInConversationShell(beta, deps())).resolves.toBe('unavailable');
      expect(presentInConversationShell({ kind: 'room', hostId: 'alpha', threadId: 'room-ab' }, deps())).toBe('opened');
    } finally {
      unsubscribe();
      useStore.setState({ openAgentProfile: ORIGINAL.openAgentProfile, openGroupChatThread: ORIGINAL.openGroupChatThread });
    }
    // The probe's premise: each path that opens something ran and selected, so the silence below is not an idle run.
    expect(select.mock.calls).toEqual([['yeo-dm'], ['alpha-dm'], ['room-ab']]);
    expect(openAgentProfile).not.toHaveBeenCalled();
    expect(openGroupChatThread).not.toHaveBeenCalled();
    expect(written).toEqual([]);
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(useStore.getState().activeProfileThreadId).toBeNull();
  });

  it('6.4-8 an aborted signal before the answer selects nothing and writes nothing', async () => {
    const controller = new AbortController();
    const answer = deferred<AD791aChatThreadView | null>();
    read.mockReturnValue(answer.promise);
    const threadIds = useStore.getState().threadIdByAgent;
    const threads = useStore.getState().chatThreads;

    const outcome = presentInConversationShell(alpha, deps(), controller.signal);
    expect(read).toHaveBeenCalledTimes(1);
    controller.abort();
    answer.resolve(thread('alpha-dm', ['alpha']));

    // Nothing was opened, so the outcome says the place was not reached.
    await expect(outcome).resolves.toBe('unavailable');
    expect(select).not.toHaveBeenCalled();
    expect(useStore.getState().threadIdByAgent).toBe(threadIds);
    expect(useStore.getState().chatThreads).toBe(threads);

    // A signal already aborted at the call does nothing at all, on every path.
    const aborted = new AbortController();
    aborted.abort();
    read.mockClear();
    seed({
      threadIdByAgent: new Map([['alpha', 'alpha-dm']]),
      chatThreads: new Map([['alpha-dm', thread('alpha-dm', ['alpha'])]]),
    });
    expect(presentInConversationShell(alpha, deps(), aborted.signal)).toBe('unavailable');
    expect(presentInConversationShell(beta, deps(), aborted.signal)).toBe('unavailable');
    expect(presentInConversationShell({ kind: 'room', hostId: 'alpha', threadId: 'room-ab' }, deps(), aborted.signal)).toBe('unavailable');
    expect(read).not.toHaveBeenCalled();
    expect(select).not.toHaveBeenCalled();
  });
});

describe('createShellPresenter', () => {
  it('6.4-9 createShellPresenter: a second presentation aborts the first and only the second selects', async () => {
    for (const olderAnswersLast of [true, false]) {
      select.mockClear();
      read.mockReset();
      seed();
      const first = deferred<AD791aChatThreadView | null>();
      const second = deferred<AD791aChatThreadView | null>();
      read.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
      const shell = createShellPresenter(deps());

      const one = shell.present(alpha);
      const firstSignal = read.mock.calls[0][1];
      expect(firstSignal?.aborted).toBe(false);
      const two = shell.present(beta);
      expect(firstSignal?.aborted).toBe(true);
      expect(read.mock.calls[1][1]?.aborted).toBe(false);

      const answerFirst = (): void => first.resolve(thread('alpha-dm', ['alpha']));
      const answerSecond = (): void => second.resolve(thread('beta-dm', ['beta']));
      if (olderAnswersLast) { answerSecond(); answerFirst(); } else { answerFirst(); answerSecond(); }

      await expect(Promise.all([one, two]), `older last: ${olderAnswersLast}`).resolves.toEqual(['unavailable', 'opened']);
      expect(select.mock.calls, `older last: ${olderAnswersLast}`).toEqual([['beta-dm']]);
      expect(useStore.getState().threadIdByAgent.has('alpha')).toBe(false);
      expect(useStore.getState().threadIdByAgent.get('beta')).toBe('beta-dm');
    }
  });

  it('6.4-10 createShellPresenter: cancel aborts the one in flight', async () => {
    const answer = deferred<AD791aChatThreadView | null>();
    read.mockReturnValue(answer.promise);
    const shell = createShellPresenter(deps());

    const pending = shell.present(alpha);
    const signal = read.mock.calls[0][1];
    expect(signal?.aborted).toBe(false);
    shell.cancel();
    expect(signal?.aborted).toBe(true);
    answer.resolve(thread('alpha-dm', ['alpha']));
    await expect(pending).resolves.toBe('unavailable');
    expect(select).not.toHaveBeenCalled();
    expect(useStore.getState().chatThreads.size).toBe(0);

    // An outer signal aborts the presentation too, and a cancel with nothing in flight is harmless.
    const outer = new AbortController();
    const outerAnswer = deferred<AD791aChatThreadView | null>();
    read.mockReset().mockReturnValue(outerAnswer.promise);
    const outerPending = shell.present(beta, outer.signal);
    const outerSignal = read.mock.calls[0][1];
    outer.abort();
    expect(outerSignal?.aborted).toBe(true);
    outerAnswer.resolve(thread('beta-dm', ['beta']));
    await expect(outerPending).resolves.toBe('unavailable');
    expect(select).not.toHaveBeenCalled();
    expect(() => { shell.cancel(); shell.cancel(); }).not.toThrow();

    // A presentation that already finished is not in flight: the next one starts clean.
    seed({
      threadIdByAgent: new Map([['alpha', 'alpha-dm']]),
      chatThreads: new Map([['alpha-dm', thread('alpha-dm', ['alpha'])]]),
    });
    expect(shell.present(alpha)).toBe('opened');
    shell.cancel();
    expect(select.mock.calls).toEqual([['alpha-dm']]);
  });

  it('6.4-11 deferred() presents while nothing happened since it was made; after a cancel, or after another present, it is unavailable with no select, no write, no request', async () => {
    // Alpha is hydrated, so a stale presenter that ran would select it; Beta is not, so it would request and write.
    const fresh = () => {
      select.mockClear();
      read.mockReset();
      seed({
        threadIdByAgent: new Map([['alpha', 'alpha-dm']]),
        chatThreads: new Map([['alpha-dm', thread('alpha-dm', ['alpha'])]]),
      });
      return createShellPresenter(deps());
    };
    const expectInert = (stale: DestinationPresenter, label: string): void => {
      const selects = select.mock.calls.length;
      const reads = read.mock.calls.length;
      const threadIds = useStore.getState().threadIdByAgent;
      const threads = useStore.getState().chatThreads;
      expect(stale(alpha), label).toBe('unavailable');
      expect(stale(beta), label).toBe('unavailable');
      expect(select.mock.calls.length, label).toBe(selects);
      expect(read.mock.calls.length, label).toBe(reads);
      // The same Map instances: not even a no-op write reached the store.
      expect(useStore.getState().threadIdByAgent, label).toBe(threadIds);
      expect(useStore.getState().chatThreads, label).toBe(threads);
    };

    // (a) Made and used at once, it presents; the outer signal it is given reaches the read.
    let shell = fresh();
    expect(shell.deferred()(alpha)).toBe('opened');
    expect(select.mock.calls).toEqual([['alpha-dm']]);
    expect(read).not.toHaveBeenCalled();
    const outer = new AbortController();
    const answer = deferred<AD791aChatThreadView | null>();
    read.mockReturnValueOnce(answer.promise);
    const pending = shell.deferred()(beta, outer.signal);
    const readSignal = read.mock.calls[0][1];
    expect(readSignal?.aborted).toBe(false);
    outer.abort();
    expect(readSignal?.aborted).toBe(true);
    answer.resolve(thread('beta-dm', ['beta']));
    await expect(pending).resolves.toBe('unavailable');
    expect(select.mock.calls).toEqual([['alpha-dm']]);

    // (b) A cancel since it was made.
    shell = fresh();
    const beforeCancel = shell.deferred();
    shell.cancel();
    expectInert(beforeCancel, 'after a cancel');

    // (c) Another present since it was made: one that completed, and one that is still in flight.
    shell = fresh();
    const beforeCompleted = shell.deferred();
    expect(shell.present(alpha)).toBe('opened');
    expect(select.mock.calls, 'the other presentation ran').toEqual([['alpha-dm']]);
    expectInert(beforeCompleted, 'after another present completed');

    shell = fresh();
    const beforeStarted = shell.deferred();
    const hold = deferred<AD791aChatThreadView | null>();
    read.mockReturnValueOnce(hold.promise);
    const other = shell.present({ kind: 'crew', agentId: 'yeo' });
    expect(read.mock.calls.length, 'the other presentation is in flight').toBe(1);
    expectInert(beforeStarted, 'after another present started');
    hold.resolve(null);
    await expect(other).resolves.toBe('unavailable');

    // (d) A presenter made after a cancel, or after another present, is a later application: it presents.
    shell = fresh();
    shell.cancel();
    expect(shell.deferred()(alpha)).toBe('opened');
    expect(shell.present(alpha)).toBe('opened');
    expect(shell.deferred()(alpha)).toBe('opened');
    expect(select.mock.calls).toEqual([['alpha-dm'], ['alpha-dm'], ['alpha-dm']]);
  });

  it('6.4-12 current() is a guard that is true until the next present or cancel; a later guard is true again; a deferred() presenter is unavailable exactly when its guard is false', () => {
    select.mockClear();
    read.mockReset();
    seed({
      threadIdByAgent: new Map([['alpha', 'alpha-dm']]),
      chatThreads: new Map([['alpha-dm', thread('alpha-dm', ['alpha'])]]),
    });
    const shell = createShellPresenter(deps());

    // Nothing happens between taking a guard and asking it: it holds, however often it is asked.
    const untouched = shell.current();
    expect(untouched()).toBe(true);
    expect(untouched()).toBe(true);

    const afterCancel = shell.current();
    shell.cancel();
    expect(afterCancel()).toBe(false);
    expect(untouched()).toBe(false);

    // A guard taken after that is true again, and so is the presenter made with it.
    const afterPresent = shell.current();
    const presenter = shell.deferred();
    expect(afterPresent()).toBe(true);
    expect(shell.present(alpha)).toBe('opened');
    expect(afterPresent()).toBe(false);
    expect(presenter(alpha)).toBe('unavailable');
    expect(select.mock.calls).toEqual([['alpha-dm']]);

    // While its guard holds a deferred() presenter presents (and that present is the next one, so the guard then falls).
    const held = shell.current();
    const live = shell.deferred();
    expect(held()).toBe(true);
    expect(live(alpha)).toBe('opened');
    expect(select.mock.calls).toEqual([['alpha-dm'], ['alpha-dm']]);
    expect(held()).toBe(false);
    expect(shell.current()()).toBe(true);
  });
});
