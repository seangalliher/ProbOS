/* ProbOS HXI — the room-link reader (AD-1308 slice 3d, 6.3)
 *
 * applyRoomDeepLink waits for the roster, asks the server about the thread once, and opens the room only when the
 * server says it exists and a crew member can host it. The fake store is slice 1's (destinations.ad1308.test.ts): a
 * recording store whose getState() and notifications stay consistent, with no setState. It also holds the open room
 * (activeProfileAgent, activeProfileThreadId) and a shared log, so the cases can assert the ORDER of the writes. The
 * server's answer is an injected fake, so each case decides what it is and when it settles.
 */
import { describe, it, expect, vi } from 'vitest';

import {
  applyRoomDeepLink,
  type DestinationOutcome,
  type DestinationPresenter,
  type RoomLinkDeps,
} from '../destinations';
import type { ThreadPresence } from '../../components/sidebar/threadApi';
import type { Agent } from '../../store/types';
import type { AD791aChatThreadView } from '../../store/useStore';

function mkAgent(id: string, isCrew: boolean): Agent {
  return {
    id,
    agentType: isCrew ? 'crew' : 'utility',
    callsign: id,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew,
    position: [0, 0, 0],
  };
}

/** Crew first, in roster order, then agents that are not crew. */
function roster(crewIds: readonly string[], otherIds: readonly string[] = []): Map<string, Agent> {
  return new Map([
    ...crewIds.map((id): [string, Agent] => [id, mkAgent(id, true)]),
    ...otherIds.map((id): [string, Agent] => [id, mkAgent(id, false)]),
  ]);
}

function thread(id: string, participants: string[]): AD791aChatThreadView {
  return { id, title: '', participants, created_at: 0, last_active_at: 0, metadata: {} };
}

const found = (id: string, participants: string[]): ThreadPresence => ({ kind: 'found', thread: thread(id, participants) });

type Read = RoomLinkDeps['readThreadPresence'];

function makeFakes(initialCrew: readonly string[] = [], others: readonly string[] = []) {
  // One log for every write, so a case can assert which came first.
  const calls: string[] = [];
  const actions = {
    openAgentProfile: vi.fn(),
    openGroupChatThread: vi.fn((hostId: string, threadId: string) => { calls.push(`open:${hostId}:${threadId}`); }),
    openWardRoom: vi.fn(),
    setChatThread: vi.fn((hydrated: AD791aChatThreadView) => { calls.push(`hydrate:${hydrated.id}`); }),
  };
  let state = {
    agents: roster(initialCrew, others),
    activeProfileAgent: null as string | null,
    activeProfileThreadId: null as string | null,
    ...actions,
  };
  const listeners = new Set<(next: typeof state) => void>();
  const subscribe = vi.fn((listener: (next: typeof state) => void) => {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  });
  const read = vi.fn<Read>();
  const deps = { store: { getState: () => state, subscribe }, readThreadPresence: read } as unknown as RoomLinkDeps;
  const notify = (crewIds: readonly string[], otherIds: readonly string[] = []): void => {
    state = { ...state, agents: roster(crewIds, otherIds) };
    for (const listener of [...listeners]) listener(state);
  };
  const openRoom = (agent: string | null, threadId: string | null): void => {
    state = { ...state, activeProfileAgent: agent, activeProfileThreadId: threadId };
  };
  return { deps, listeners, subscribe, notify, openRoom, read, calls, ...actions };
}

type Fakes = ReturnType<typeof makeFakes>;

function expectNothingWritten(fakes: Fakes, label?: string): void {
  expect(fakes.calls, label).toEqual([]);
  expect(fakes.setChatThread, label).not.toHaveBeenCalled();
  expect(fakes.openGroupChatThread, label).not.toHaveBeenCalled();
  expect(fakes.openAgentProfile, label).not.toHaveBeenCalled();
  expect(fakes.openWardRoom, label).not.toHaveBeenCalled();
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

/** A macrotask drains every pending microtask, so a settled promise has delivered by the time it returns. */
const settle = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));

const LINK = '#view=room&thread=g1';

describe('applyRoomDeepLink', () => {
  it('6.3-1 a hash with no room link subscribes to nothing, reads nothing and returns a no-op cleanup', async () => {
    const hashes = [
      '', '#', '#desktop', '#view=work',
      '#view=crew&agent=a1',
      // another view with a thread segment, and a thread with no view
      '#view=crew&thread=t1', '#view=agents&thread=g1', '#view=wardroom&thread=g1', '#thread=g1', '#desktop&thread=g1',
      // a room view with no usable thread
      '#view=room', '#view=room&thread=', '#view=room&agent=a1', '#view=room&thread=%20g1', '#view=room&thread=g1%20',
      `#view=room&thread=${'t'.repeat(129)}`, '#view=room&thread=g%001',
    ];
    for (const hash of hashes) {
      const fakes = makeFakes();
      const onOutcome = vi.fn();
      const cleanup = applyRoomDeepLink(hash, fakes.deps, onOutcome);
      expect(fakes.subscribe, hash).not.toHaveBeenCalled();
      // The roster arrives and a macrotask passes: still nothing.
      fakes.notify(['a1']);
      await settle();
      expect(fakes.read, hash).not.toHaveBeenCalled();
      expect(cleanup(), hash).toBeUndefined();
      expect(fakes.listeners.size, hash).toBe(0);
      expect(onOutcome, hash).not.toHaveBeenCalled();
      expectNothingWritten(fakes, hash);
    }

    // The premise: the same harness does subscribe and read for a real room link, so the silence above is the parser's.
    const control = makeFakes();
    control.read.mockResolvedValue({ kind: 'missing' });
    const controlCleanup = applyRoomDeepLink(LINK, control.deps);
    expect(control.subscribe).toHaveBeenCalledTimes(1);
    control.notify(['a1']);
    await settle();
    expect(control.read).toHaveBeenCalledTimes(1);
    controlCleanup();
  });

  it('6.3-2 with an empty roster it waits, reads nothing, and reads once after the first non-empty roster', async () => {
    const fakes = makeFakes();
    fakes.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    expect(fakes.subscribe).toHaveBeenCalledTimes(1);
    expect(fakes.read).not.toHaveBeenCalled();

    fakes.notify([]);
    await settle();
    expect(fakes.read).not.toHaveBeenCalled();
    expect(fakes.listeners.size).toBe(1);

    // The roster arrives: the read waits for the microtask, after the snapshot handler returns.
    fakes.notify(['a1', 'a2']);
    expect(fakes.listeners.size).toBe(0);
    expect(fakes.read).not.toHaveBeenCalled();
    await Promise.resolve();
    expect(fakes.read).toHaveBeenCalledTimes(1);
    expect(fakes.read.mock.calls[0][0]).toBe('g1');
    expect(fakes.read.mock.calls[0][1]).toBeInstanceOf(AbortSignal);
    await settle();
    expect(onOutcome.mock.calls).toEqual([['opened']]);

    // Later roster changes never read again.
    fakes.notify([]);
    fakes.notify(['a1']);
    await settle();
    expect(fakes.read).toHaveBeenCalledTimes(1);
    expect(onOutcome).toHaveBeenCalledTimes(1);

    // With the roster already there the read starts at once, without a subscription.
    const ready = makeFakes(['a1']);
    ready.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    applyRoomDeepLink(LINK, ready.deps);
    expect(ready.subscribe).not.toHaveBeenCalled();
    expect(ready.read).toHaveBeenCalledTimes(1);
    await settle();

    // A cleanup while still waiting unsubscribes, and one between the roster and its microtask reads nothing.
    const early = makeFakes();
    const cleanupEarly = applyRoomDeepLink(LINK, early.deps);
    expect(early.subscribe).toHaveBeenCalledTimes(1);
    expect(early.listeners.size).toBe(1);
    cleanupEarly();
    expect(early.listeners.size).toBe(0);
    early.notify(['a1']);
    await settle();
    expect(early.read).not.toHaveBeenCalled();

    const pending = makeFakes();
    const cleanupPending = applyRoomDeepLink(LINK, pending.deps);
    expect(pending.subscribe).toHaveBeenCalledTimes(1);
    pending.notify(['a1']);
    // The roster has filled and the listener has run: the decision is only waiting for its microtask.
    expect(pending.listeners.size).toBe(0);
    cleanupPending();
    await settle();
    expect(pending.read).not.toHaveBeenCalled();
    expectNothingWritten(pending);
  });

  it('6.3-3 found: the thread is hydrated before openGroupChatThread(host, id), the host is the first crew participant (captain listed first), and the outcome is opened', async () => {
    // The Captain is listed first, a participant the roster lacks second; the roster's own first crew member is a1.
    const fakes = makeFakes(['a1', 'a2']);
    const hydrated = thread('g1', ['captain', 'ghost', 'a2', 'a1']);
    fakes.read.mockResolvedValue({ kind: 'found', thread: hydrated });
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    expect(fakes.read).toHaveBeenCalledTimes(1);
    // Nothing is written before the answer.
    expect(fakes.calls).toEqual([]);
    expect(onOutcome).not.toHaveBeenCalled();
    await settle();

    expect(fakes.calls).toEqual(['hydrate:g1', 'open:a2:g1']);
    expect(fakes.setChatThread.mock.calls[0][0]).toBe(hydrated);
    expect(fakes.openGroupChatThread.mock.calls).toEqual([['a2', 'g1']]);
    expect(onOutcome.mock.calls).toEqual([['opened']]);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openWardRoom).not.toHaveBeenCalled();
  });

  it('6.3-4 missing: unknown_room, and nothing is written', async () => {
    const fakes = makeFakes(['a1']);
    fakes.read.mockResolvedValue({ kind: 'missing' });
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    // The scenario ran: one read, and its answer was delivered, so the silence below is the decision's.
    expect(fakes.read).toHaveBeenCalledTimes(1);
    await settle();
    expect(onOutcome.mock.calls).toEqual([['unknown_room']]);
    expectNothingWritten(fakes);
  });

  it('6.3-5 unavailable: unavailable, and nothing is written', async () => {
    const fakes = makeFakes(['a1']);
    fakes.read.mockResolvedValue({ kind: 'unavailable' });
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    expect(fakes.read).toHaveBeenCalledTimes(1);
    await settle();
    expect(onOutcome.mock.calls).toEqual([['unavailable']]);
    expectNothingWritten(fakes);
  });

  it('6.3-6 found with no crew participant in the roster (system-main-chat, participants []): invalid, and nothing is written', async () => {
    const shapes: ReadonlyArray<readonly [string, string, string[]]> = [
      ['system-main-chat, no participants', 'system-main-chat', []],
      ['the Captain alone', 'g1', ['captain']],
      ['participants the roster lacks, and one that is not crew', 'g1', ['captain', 'ghost', 'bot']],
    ];
    for (const [label, threadId, participants] of shapes) {
      // a1 is crew and aboard, but not a participant; bot is aboard and a participant, but not crew.
      const fakes = makeFakes(['a1'], ['bot']);
      fakes.read.mockResolvedValue(found(threadId, participants));
      const onOutcome = vi.fn();

      applyRoomDeepLink(`#view=room&thread=${threadId}`, fakes.deps, onOutcome);
      expect(fakes.read, label).toHaveBeenCalledTimes(1);
      expect(fakes.read.mock.calls[0][0], label).toBe(threadId);
      await settle();
      expect(onOutcome.mock.calls, label).toEqual([['invalid']]);
      expectNothingWritten(fakes, label);
    }
  });

  it('6.3-7 a cleanup before the read settles aborts its signal, delivers no outcome and opens nothing', async () => {
    const fakes = makeFakes(['a1']);
    const answer = deferred<ThreadPresence>();
    let consumed = false;
    fakes.read.mockImplementation(() => answer.promise.then((presence) => { consumed = true; return presence; }));
    const onOutcome = vi.fn();

    const cleanup = applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    expect(fakes.read).toHaveBeenCalledTimes(1);
    const signal = fakes.read.mock.calls[0][1];
    expect(signal).toBeInstanceOf(AbortSignal);
    expect(signal?.aborted).toBe(false);

    cleanup();
    expect(signal?.aborted).toBe(true);

    // The server answers after the cleanup: the read settled, and still nothing is written or delivered.
    answer.resolve(found('g1', ['captain', 'a1']));
    await settle();
    expect(consumed).toBe(true);
    expect(onOutcome).not.toHaveBeenCalled();
    expectNothingWritten(fakes);
  });

  it('6.3-8 a read that settles after another room opened opens nothing and delivers unavailable (S3d-D8)', async () => {
    type Open = readonly [string | null, string | null];
    const changes: ReadonlyArray<readonly [string, Open, Open]> = [
      ['a room opened over nothing', [null, null], ['a1', 'g9']],
      ['a 1:1 opened over nothing', [null, null], ['a2', null]],
      ['the open room closed', ['a1', 'g1'], [null, null]],
      ['another room on the same host', ['a1', 'g1'], ['a1', 'g9']],
      ['the host\'s 1:1 over its room', ['a1', 'g1'], ['a1', null]],
    ];
    for (const [label, atStart, atSettle] of changes) {
      const fakes = makeFakes(['a1', 'a2']);
      fakes.openRoom(...atStart);
      const answer = deferred<ThreadPresence>();
      fakes.read.mockReturnValue(answer.promise);
      const onOutcome = vi.fn();

      applyRoomDeepLink(LINK, fakes.deps, onOutcome);
      expect(fakes.read, label).toHaveBeenCalledTimes(1);
      // The open room changes between the start of the read and its settling.
      fakes.openRoom(...atSettle);
      answer.resolve(found('g1', ['captain', 'a1']));
      await settle();

      expect(onOutcome.mock.calls, label).toEqual([['unavailable']]);
      expectNothingWritten(fakes, label);
    }

    // The premise: the guard compares with the room open when the read started, not with "nothing open". A room that
    // stays open the whole time does not stop the link.
    const same = makeFakes(['a1', 'a2']);
    same.openRoom('a1', 'g9');
    same.read.mockResolvedValue(found('g1', ['captain', 'a2']));
    const onSame = vi.fn();
    applyRoomDeepLink(LINK, same.deps, onSame);
    await settle();
    expect(onSame.mock.calls).toEqual([['opened']]);
    expect(same.calls).toEqual(['hydrate:g1', 'open:a2:g1']);
  });

  it("6.3-9 an injected presenter receives { kind: 'room', hostId, threadId } and the signal after the hydration; a presenter answering unavailable delivers unavailable", async () => {
    const fakes = makeFakes(['a1', 'a2']);
    fakes.read.mockResolvedValue(found('g1', ['captain', 'a2', 'a1']));
    const present = vi.fn<DestinationPresenter>(() => { fakes.calls.push('present'); return 'opened'; });
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome, present);
    await settle();

    expect(present).toHaveBeenCalledTimes(1);
    expect(present.mock.calls[0][0]).toEqual({ kind: 'room', hostId: 'a2', threadId: 'g1' });
    // The signal is the read's own, and it is live.
    expect(present.mock.calls[0][1]).toBeInstanceOf(AbortSignal);
    expect(present.mock.calls[0][1]).toBe(fakes.read.mock.calls[0][1]);
    expect(present.mock.calls[0][1]?.aborted).toBe(false);
    // Hydrated first, then presented; the default opener is not used.
    expect(fakes.calls).toEqual(['hydrate:g1', 'present']);
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
    expect(onOutcome.mock.calls).toEqual([['opened']]);

    // A presenter's outcome is delivered as given, after the hydration.
    const refused = makeFakes(['a1']);
    refused.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const onRefused = vi.fn();
    applyRoomDeepLink(LINK, refused.deps, onRefused, () => 'unavailable');
    await settle();
    expect(onRefused.mock.calls).toEqual([['unavailable']]);
    expect(refused.calls).toEqual(['hydrate:g1']);
    expect(refused.openGroupChatThread).not.toHaveBeenCalled();

    // A promise result is delivered when it settles; a cleanup before that aborts the signal and delivers nothing; a
    // rejection is delivered as unavailable.
    const later = makeFakes(['a1']);
    later.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const answer = deferred<DestinationOutcome>();
    const onLater = vi.fn();
    applyRoomDeepLink(LINK, later.deps, onLater, () => answer.promise);
    await settle();
    expect(onLater).not.toHaveBeenCalled();
    answer.resolve('opened');
    await settle();
    expect(onLater.mock.calls).toEqual([['opened']]);

    const cancelled = makeFakes(['a1']);
    cancelled.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const cancelledAnswer = deferred<DestinationOutcome>();
    const presentCancelled = vi.fn<DestinationPresenter>(() => cancelledAnswer.promise);
    const onCancelled = vi.fn();
    const cleanup = applyRoomDeepLink(LINK, cancelled.deps, onCancelled, presentCancelled);
    await settle();
    expect(presentCancelled).toHaveBeenCalledTimes(1);
    const presentedSignal = presentCancelled.mock.calls[0][1];
    expect(presentedSignal?.aborted).toBe(false);
    cleanup();
    expect(presentedSignal?.aborted).toBe(true);
    cancelledAnswer.resolve('opened');
    await settle();
    expect(onCancelled).not.toHaveBeenCalled();

    const rejecting = makeFakes(['a1']);
    rejecting.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const onRejecting = vi.fn();
    applyRoomDeepLink(LINK, rejecting.deps, onRejecting, () => Promise.reject(new Error('the shell went away')));
    await settle();
    expect(onRejecting.mock.calls).toEqual([['unavailable']]);
  });

  it('6.3-10 a readThreadPresence that rejects delivers unavailable', async () => {
    const fakes = makeFakes(['a1']);
    fakes.read.mockRejectedValue(new Error('the server did not answer'));
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    expect(fakes.read).toHaveBeenCalledTimes(1);
    await settle();
    expect(onOutcome.mock.calls).toEqual([['unavailable']]);
    expectNothingWritten(fakes);

    // A rejection that arrives after the cleanup is delivered to nobody.
    const late = makeFakes(['a1']);
    const answer = deferred<ThreadPresence>();
    late.read.mockReturnValue(answer.promise);
    const quiet = vi.fn();
    const cleanup = applyRoomDeepLink(LINK, late.deps, quiet);
    expect(late.read).toHaveBeenCalledTimes(1);
    cleanup();
    answer.reject(new Error('late'));
    await settle();
    expect(quiet).not.toHaveBeenCalled();
    expectNothingWritten(late);
  });

  it('6.3-11 a shell whose isCurrent turns false while the read is in flight: unavailable, nothing hydrated, the presenter and the opener not called', async () => {
    const fakes = makeFakes(['a1']);
    const answer = deferred<ThreadPresence>();
    fakes.read.mockReturnValue(answer.promise);
    let current = true;
    const isCurrent = vi.fn(() => current);
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, { ...fakes.deps, isCurrent }, onOutcome, present);
    expect(fakes.read).toHaveBeenCalledTimes(1);
    // The shell moved on (a sidebar pick) after the read started; the link's own signal and the open room are untouched.
    current = false;
    answer.resolve(found('g1', ['captain', 'a1']));
    await settle();

    expect(isCurrent).toHaveBeenCalled();
    expect(fakes.read.mock.calls[0][1]?.aborted).toBe(false);
    expect(onOutcome.mock.calls).toEqual([['unavailable']]);
    expect(present).not.toHaveBeenCalled();
    expectNothingWritten(fakes);

    // The premise: the same read with a guard that still holds is hydrated and presented.
    const control = makeFakes(['a1']);
    control.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const onControl = vi.fn();
    applyRoomDeepLink(LINK, { ...control.deps, isCurrent: () => true }, onControl, present);
    await settle();
    expect(control.calls).toEqual(['hydrate:g1']);
    expect(present).toHaveBeenCalledTimes(1);
    expect(onControl.mock.calls).toEqual([['opened']]);
  });

  it('6.3-12 an observer that changes the open room during the hydration: the presenter is not called and the outcome is unavailable', async () => {
    const fakes = makeFakes(['a1']);
    // What a synchronous store subscriber does when the write publishes: it opens another room before setChatThread returns.
    fakes.setChatThread.mockImplementation((hydrated: AD791aChatThreadView) => {
      fakes.calls.push(`hydrate:${hydrated.id}`);
      fakes.openRoom('a1', 'g9');
    });
    fakes.read.mockResolvedValue(found('g1', ['captain', 'a1']));
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome, present);
    await settle();

    // The re-check, not the first check, stopped it: the hydration happened once.
    expect(fakes.setChatThread).toHaveBeenCalledTimes(1);
    expect(fakes.calls).toEqual(['hydrate:g1']);
    expect(onOutcome.mock.calls).toEqual([['unavailable']]);
    expect(present).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
  });

  it('6.3-13 a missing answer that arrives after another room opened delivers unavailable, not unknown_room, and nothing is written', async () => {
    const fakes = makeFakes(['a1', 'a2']);
    fakes.openRoom('a1', 'g1');
    const answer = deferred<ThreadPresence>();
    fakes.read.mockReturnValue(answer.promise);
    const onOutcome = vi.fn();

    applyRoomDeepLink(LINK, fakes.deps, onOutcome);
    // The premise: one read, in flight, and the identity pair changes before it settles.
    expect(fakes.read).toHaveBeenCalledTimes(1);
    expect(onOutcome).not.toHaveBeenCalled();
    fakes.openRoom('a2', 'g9');
    answer.resolve({ kind: 'missing' });
    await settle();

    expect(onOutcome.mock.calls).toEqual([['unavailable']]);
    expectNothingWritten(fakes);

    // The control: with the pair unchanged, the same answer is still unknown_room.
    const same = makeFakes(['a1', 'a2']);
    same.openRoom('a1', 'g1');
    same.read.mockResolvedValue({ kind: 'missing' });
    const onSame = vi.fn();
    applyRoomDeepLink(LINK, same.deps, onSame);
    await settle();
    expect(same.read).toHaveBeenCalledTimes(1);
    expect(onSame.mock.calls).toEqual([['unknown_room']]);
    expectNothingWritten(same);
  });
});
