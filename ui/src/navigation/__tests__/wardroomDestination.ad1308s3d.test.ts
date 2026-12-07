/* ProbOS HXI — the Ward Room as a destination (AD-1308 slice 3d, 6.6)
 *
 * The `wardroom` kind opens through openWardRoom, naming a channel only when the reference holds one. The fake store is
 * slice 1's (destinations.ad1308.test.ts): a recording store with no setState. The shell's case (6.6-4) runs on the REAL
 * store, whose Ward Room state and initializer it puts back afterwards.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { createShellPresenter, presentInConversationShell, type ConversationShellDeps } from '../conversationShell';
import { openDestination, type DestinationDeps, type DestinationRef } from '../destinations';
import type { Agent } from '../../store/types';
import { useStore } from '../../store/useStore';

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

function makeFakes() {
  const actions = { openAgentProfile: vi.fn(), openGroupChatThread: vi.fn(), openWardRoom: vi.fn() };
  const state = { agents: new Map<string, Agent>([['a1', mkAgent('a1')]]), ...actions };
  const deps = { store: { getState: () => state, subscribe: vi.fn() } } as unknown as DestinationDeps;
  return { deps, ...actions };
}

describe('openDestination for the wardroom kind', () => {
  it('6.6-1 wardroom without a channel calls openWardRoom with no argument, opens, and calls no other initializer', () => {
    const fakes = makeFakes();
    expect(openDestination({ kind: 'wardroom' }, fakes.deps)).toBe('opened');
    expect(fakes.openWardRoom).toHaveBeenCalledTimes(1);
    // No argument at all: not an undefined one (stations.test.tsx pins toHaveBeenCalledWith()).
    expect(fakes.openWardRoom.mock.calls[0]).toHaveLength(0);
    expect(fakes.openWardRoom).toHaveBeenCalledWith();
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();

    // A reference that names an undefined channel names none.
    expect(openDestination({ kind: 'wardroom', channelId: undefined }, fakes.deps)).toBe('opened');
    expect(fakes.openWardRoom.mock.calls).toEqual([[], []]);
    expect(fakes.openWardRoom.mock.calls[1]).toHaveLength(0);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
  });

  it("6.6-2 wardroom with channelId ch2 calls openWardRoom('ch2')", () => {
    const fakes = makeFakes();
    expect(openDestination({ kind: 'wardroom', channelId: 'ch2' }, fakes.deps)).toBe('opened');
    expect(fakes.openWardRoom).toHaveBeenCalledTimes(1);
    expect(fakes.openWardRoom).toHaveBeenCalledWith('ch2');
    expect(fakes.openWardRoom.mock.calls[0]).toHaveLength(1);
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();
  });

  it("6.6-3 a channelId of '', with a control character, or of 257 characters is invalid and calls nothing", () => {
    for (const channelId of ['', 'ch\u0000', 'c\nh', 'c\u007fh', 'c'.repeat(257)]) {
      const fakes = makeFakes();
      const label = JSON.stringify(channelId).slice(0, 24);
      expect(openDestination({ kind: 'wardroom', channelId }, fakes.deps), label).toBe('invalid');
      expect(fakes.openWardRoom, label).not.toHaveBeenCalled();
      expect(fakes.openAgentProfile, label).not.toHaveBeenCalled();
      expect(fakes.openGroupChatThread, label).not.toHaveBeenCalled();
    }

    // The premise: the same fakes open the Ward Room at the widest channel id, so the silence above is the refusal.
    const fakes = makeFakes();
    const widest = 'c'.repeat(256);
    expect(openDestination({ kind: 'wardroom', channelId: widest }, fakes.deps)).toBe('opened');
    expect(fakes.openWardRoom.mock.calls).toEqual([[widest]]);
  });

  it('6.6-8 both presenters throw "unknown destination" for a kind they do not know', () => {
    const unknown = { kind: 'bridge' } as unknown as DestinationRef;
    const fakes = makeFakes();
    expect(() => openDestination(unknown, fakes.deps)).toThrow('unknown destination');
    expect(fakes.openWardRoom).not.toHaveBeenCalled();
    expect(fakes.openAgentProfile).not.toHaveBeenCalled();
    expect(fakes.openGroupChatThread).not.toHaveBeenCalled();

    const select = vi.fn<(threadId: string) => void>();
    const shell: ConversationShellDeps = { store: useStore, select };
    expect(() => presentInConversationShell(unknown, shell)).toThrow('unknown destination');
    expect(() => createShellPresenter(shell).present(unknown)).toThrow('unknown destination');
    expect(select).not.toHaveBeenCalled();

    // The premise: both accept the kinds they do know.
    expect(openDestination({ kind: 'wardroom' }, fakes.deps)).toBe('opened');
    expect(presentInConversationShell({ kind: 'room', hostId: 'alpha', threadId: 'room-ab' }, shell)).toBe('opened');
    expect(select.mock.calls).toEqual([['room-ab']]);
  });
});

describe('presentInConversationShell for the wardroom kind', () => {
  const ORIGINAL = { openWardRoom: useStore.getState().openWardRoom };

  function seed(): void {
    useStore.setState({
      agents: new Map(['alpha'].map((id): [string, Agent] => [id, mkAgent(id)])),
      threadIdByAgent: new Map(),
      chatThreads: new Map(),
      activeProfileAgent: null,
      activeProfileThreadId: null,
      activeThreadId: null,
      wardRoomOpen: false,
      wardRoomView: 'channels',
      openWardRoom: ORIGINAL.openWardRoom,
    });
  }

  beforeEach(seed);

  afterEach(() => {
    seed();
    useStore.setState({ agents: new Map() });
  });

  it('6.6-4 the conversation shell answers unavailable for wardroom and selects or writes nothing', () => {
    const select = vi.fn<(threadId: string) => void>();
    const read = vi.fn<NonNullable<ConversationShellDeps['getOrCreateAgentThread']>>();
    const shell: ConversationShellDeps = { store: useStore, select, getOrCreateAgentThread: read };
    const openWardRoom = vi.fn();
    useStore.setState({ openWardRoom });
    const before = useStore.getState();
    const changes = vi.fn();
    const unsubscribe = useStore.subscribe(changes);
    try {
      const refs: DestinationRef[] = [{ kind: 'wardroom' }, { kind: 'wardroom', channelId: 'ch2' }];
      for (const ref of refs) {
        const label = JSON.stringify(ref);
        expect(presentInConversationShell(ref, shell), label).toBe('unavailable');
        // Through the shell's presenter too, at once and deferred.
        const presenter = createShellPresenter(shell);
        expect(presenter.present(ref), label).toBe('unavailable');
        expect(presenter.deferred()(ref), label).toBe('unavailable');
      }
      expect(select).not.toHaveBeenCalled();
      expect(read).not.toHaveBeenCalled();
      expect(openWardRoom).not.toHaveBeenCalled();
      expect(changes).not.toHaveBeenCalled();

      // The premise: the same shell selects a room, so the silence above is the Ward Room's.
      expect(presentInConversationShell({ kind: 'room', hostId: 'alpha', threadId: 'room-ab' }, shell)).toBe('opened');
      expect(select.mock.calls).toEqual([['room-ab']]);
    } finally {
      unsubscribe();
    }
    const after = useStore.getState();
    expect(after.wardRoomOpen).toBe(false);
    expect(after.wardRoomView).toBe('channels');
    expect(after.activeProfileAgent).toBeNull();
    expect(after.activeProfileThreadId).toBeNull();
    expect(after.chatThreads).toBe(before.chatThreads);
    expect(after.threadIdByAgent).toBe(before.threadIdByAgent);
  });
});
