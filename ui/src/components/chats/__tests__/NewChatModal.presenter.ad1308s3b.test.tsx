/* ProbOS HXI -- NewChatModal presents through the shell's presenter (AD-1308 slice 3b, 6.8)
 *
 * The modal reads the presenter of the shell it is mounted in (DestinationPresenterContext); the full App has no
 * provider, so NewChatModal.test.tsx keeps pinning the desktop path through navigate. Here a recording presenter is
 * the provider. The harness is NewChatModal.test.tsx / NewChatModal.hydrate.test.tsx: threadApi mocked, the real store.
 * The modal never waits for the presenter (a Crew 1:1 that is not hydrated is still on the wire), so the first case
 * hands it one that never settles. 6.8-5 and 6.8-7 have no provider: they mount the real ChatsPanel (the full App) to pin
 * what an open Conversations list shows after a Cancel, 6.8-7 with the modal opened from a room's own header. 6.8-8 and
 * 6.8-9 pin the channel (createdThreads.ts) that carries a created room to that list, and when the list listens to it.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { StrictMode, type ReactElement } from 'react';

import type { DestinationOutcome, DestinationPresenter } from '../../../navigation/destinations';
import { DestinationPresenterContext } from '../../../navigation/presenterContext';
import type { Agent } from '../../../store/types';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';

vi.mock('../../sidebar/threadApi', () => ({
  listThreads: vi.fn(),
  addParticipant: vi.fn(),
  getThread: vi.fn(),
  repairRoomSummaries: vi.fn(),
  createThread: vi.fn(),
}));

// The real channel, recorded: the cases that mount the real ChatsPanel and modal still run on it.
vi.mock('../createdThreads', async (importOriginal) => {
  const real = await importOriginal<typeof import('../createdThreads')>();
  return {
    ...real,
    subscribeThreadCreated: vi.fn((listener: Parameters<typeof real.subscribeThreadCreated>[0]) => vi.fn(real.subscribeThreadCreated(listener))),
  };
});

import { createThread, listThreads, repairRoomSummaries } from '../../sidebar/threadApi';
import ChatsPanel from '../ChatsPanel';
import { NewChatModal } from '../NewChatModal';
import { announceThreadCreated, subscribeThreadCreated } from '../createdThreads';
import { GroupChatHeader } from '../../profile/GroupChatHeader';

let storeBefore: ReturnType<typeof useStore.getState>;
// ChatsPanel persists its layout here; every case that mounts it leaves the key as it found it.
const CHATS_SIZE_KEY = 'probos.chatsPanel.size';
let sizeBefore: string | null;

function mkAgent(p: { id: string; callsign: string }): Agent {
  return {
    id: p.id,
    agentType: 'crew',
    callsign: p.callsign,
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

function mkThread(over: Partial<AD791aChatThreadView> & { id: string }): AD791aChatThreadView {
  return { title: 'Room', participants: [], created_at: 0, last_active_at: 0, ...over };
}

function seedStore(): void {
  // Insertion order drives the picker's row order: [Bones (mccoy), Scott (scotty)].
  useStore.setState({
    agents: new Map([
      ['mccoy', mkAgent({ id: 'mccoy', callsign: 'Bones' })],
      ['scotty', mkAgent({ id: 'scotty', callsign: 'Scott' })],
    ]),
    chatsOpen: true,
    chatThreads: new Map(),
    threadIdByAgent: new Map(),
    activeProfileAgent: null,
    activeProfileThreadId: null,
  });
}

function renderUnder(present: DestinationPresenter, modal: ReactElement): void {
  render(<DestinationPresenterContext.Provider value={present}>{modal}</DestinationPresenterContext.Provider>);
}

const quarters = () => {
  const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
  return { activeProfileAgent, activeProfileThreadId };
};

beforeEach(() => {
  storeBefore = useStore.getState();
  sizeBefore = localStorage.getItem(CHATS_SIZE_KEY);
});

afterEach(() => {
  cleanup();
  useStore.setState({
    agents: storeBefore.agents,
    chatsOpen: storeBefore.chatsOpen,
    chatThreads: storeBefore.chatThreads,
    threadIdByAgent: storeBefore.threadIdByAgent,
    activeProfileAgent: storeBefore.activeProfileAgent,
    activeProfileThreadId: storeBefore.activeProfileThreadId,
    roomSummariesByThread: storeBefore.roomSummariesByThread,
    crewSessionSummariesByThread: storeBefore.crewSessionSummariesByThread,
  });
  if (sizeBefore === null) localStorage.removeItem(CHATS_SIZE_KEY);
  else localStorage.setItem(CHATS_SIZE_KEY, sizeBefore);
  vi.clearAllMocks();
});

describe('NewChatModal under a shell presenter (AD-1308 S3b)', () => {
  it('6.8-1 under a provider, one crew member calls the presenter with a crew ref synchronously, then closes; activeProfileAgent stays null', () => {
    seedStore();
    const order: string[] = [];
    // Still waiting on the server: the modal must not wait for it.
    const present = vi.fn<DestinationPresenter>(() => {
      order.push('present');
      return new Promise<DestinationOutcome>(() => {});
    });
    const onClose = vi.fn(() => { order.push('close'); });
    renderUnder(present, <NewChatModal onClose={onClose} />);
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
    fireEvent.click(screen.getByTestId('new-chat-start'));

    // Nothing below awaits: the whole Start has already run.
    expect(present).toHaveBeenCalledTimes(1);
    expect(present).toHaveBeenCalledWith({ kind: 'crew', agentId: 'mccoy' });
    expect(order).toEqual(['present', 'close']);
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(createThread).not.toHaveBeenCalled();
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
  });

  it('6.8-2 under a provider, two crew members create the thread, hydrate it, call the presenter with the room ref on the first selected, then close', async () => {
    vi.mocked(createThread).mockResolvedValue(
      mkThread({ id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'] }),
    );
    seedStore();
    const onClose = vi.fn();
    const seen: Array<{ hydrated: boolean; closed: boolean }> = [];
    const present = vi.fn<DestinationPresenter>(() => {
      seen.push({ hydrated: useStore.getState().chatThreads.has('new-1'), closed: onClose.mock.calls.length > 0 });
      return 'opened';
    });
    renderUnder(present, <NewChatModal onClose={onClose} />);
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty); mccoy dropped out of the picker
    fireEvent.click(screen.getByTestId('new-chat-start'));

    await vi.waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
    expect(createThread).toHaveBeenCalledTimes(1);
    expect(createThread).toHaveBeenCalledWith({ title: 'Bones, Scott', participants: ['mccoy', 'scotty'] });
    expect(present).toHaveBeenCalledTimes(1);
    expect(present).toHaveBeenCalledWith({ kind: 'room', hostId: 'mccoy', threadId: 'new-1' });
    // The thread was hydrated before the presenter ran, and the presenter ran before the modal closed.
    expect(seen).toEqual([{ hydrated: true, closed: false }]);
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
    expect(useStore.getState().threadIdByAgent.get('mccoy')).toBeUndefined();
  });

  it('6.8-3 a seeded (in-room) modal under a provider presents the seeded host', async () => {
    vi.mocked(createThread).mockResolvedValue(
      mkThread({ id: 'grp-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'] }),
    );
    seedStore();
    const onClose = vi.fn();
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    renderUnder(present, <NewChatModal onClose={onClose} seedParticipantId="mccoy" />);
    // The host is locked in; one pick makes the group.
    expect(screen.getByTestId('new-chat-seed-mccoy')).toBeTruthy();
    expect(screen.getAllByTestId('add-participant-row')).toHaveLength(1);
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty)
    fireEvent.click(screen.getByTestId('new-chat-start'));

    await vi.waitFor(() => expect(onClose).toHaveBeenCalledTimes(1));
    expect(createThread).toHaveBeenCalledWith({ title: 'Bones, Scott', participants: ['mccoy', 'scotty'] });
    expect(present).toHaveBeenCalledTimes(1);
    expect(present).toHaveBeenCalledWith({ kind: 'room', hostId: 'mccoy', threadId: 'grp-1' });
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
    // AD-937 holds under a shell's presenter: the host's 1:1 slot is not taken by the new room.
    expect(useStore.getState().threadIdByAgent.get('mccoy')).toBeUndefined();
  });

  it('6.8-4 a group Start whose creation resolves after the modal unmounted hydrates the thread and calls neither the presenter, closeChats nor onClose', async () => {
    let created!: (thread: AD791aChatThreadView) => void;
    vi.mocked(createThread).mockReturnValueOnce(new Promise<AD791aChatThreadView>((resolve) => { created = resolve; }));
    seedStore();
    const closeChats = vi.fn(storeBefore.closeChats);
    useStore.setState({ closeChats });
    try {
      const onClose = vi.fn();
      const present = vi.fn<DestinationPresenter>(() => 'opened');
      renderUnder(present, <NewChatModal onClose={onClose} />);
      fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
      fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty)
      fireEvent.click(screen.getByTestId('new-chat-start'));
      // The creation is pending and the modal is still open: nothing has been presented or closed.
      expect(createThread).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('new-chat-modal')).toBeTruthy();
      expect(present).not.toHaveBeenCalled();
      expect(onClose).not.toHaveBeenCalled();

      // Cancel closed the modal (its parent unmounted it) before the server answered.
      cleanup();
      created(mkThread({ id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'] }));
      // Hydration is the first step after the answer: once it shows, the rest of the continuation has run or been skipped.
      await vi.waitFor(() => expect(useStore.getState().chatThreads.has('new-1')).toBe(true));
      expect(useStore.getState().chatThreads.get('new-1')?.participants).toEqual(['mccoy', 'scotty']);
      expect(present).not.toHaveBeenCalled();
      expect(closeChats).not.toHaveBeenCalled();
      expect(useStore.getState().chatsOpen).toBe(true);
      expect(onClose).not.toHaveBeenCalled();
      expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
    } finally {
      useStore.setState({ closeChats: storeBefore.closeChats });
    }
  });

  it("6.8-5 a cancelled group creation's room appears in the open full-App Conversations list once it resolves", async () => {
    vi.mocked(listThreads).mockResolvedValue([
      mkThread({ id: 'g1', title: 'Bridge Sync', participants: ['mccoy', 'scotty'], last_active_at: 10 }),
    ]);
    vi.mocked(repairRoomSummaries).mockResolvedValue({ kind: 'success', summaries: {} });
    let created!: (thread: AD791aChatThreadView) => void;
    vi.mocked(createThread).mockReturnValueOnce(new Promise<AD791aChatThreadView>((resolve) => { created = resolve; }));
    seedStore();
    // No presenter provider: this is the full App, where the modal opens the room through navigate.
    render(<ChatsPanel />);
    // The initial list fetch has settled: the list shows the existing room only.
    await screen.findByTestId('chat-row-g1');
    expect(screen.queryByTestId('chat-row-new-1')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'New chat' }));
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty); mccoy dropped out of the picker
    fireEvent.click(screen.getByTestId('new-chat-start'));
    // The creation is pending and the modal is still open.
    expect(createThread).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('new-chat-modal')).toBeTruthy();

    fireEvent.click(screen.getByTestId('new-chat-cancel'));
    // Cancel closed the modal and left Chats open; the room does not exist yet.
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useStore.getState().chatThreads.has('new-1')).toBe(false);

    created(mkThread({ id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'], last_active_at: 20 }));
    await waitFor(() => expect(screen.getAllByTestId('chat-row-new-1')).toHaveLength(1));
    // The existing room is still listed and Chats is still open; the room did not open (navigate would have set the
    // quarters and closed Chats).
    expect(screen.getByTestId('chat-row-g1')).toBeTruthy();
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
  });

  it('6.8-6 under StrictMode, a held group creation presents the room after release', async () => {
    let created!: (thread: AD791aChatThreadView) => void;
    vi.mocked(createThread).mockReturnValueOnce(new Promise<AD791aChatThreadView>((resolve) => { created = resolve; }));
    seedStore();
    const onClose = vi.fn();
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    // StrictMode runs the modal's effect as mount, cleanup, mount: the live flag has to be re-armed by the second mount.
    // StrictMode wraps the provider: nested inside it, React does not replay the modal's effect on a fresh mount.
    render(
      <StrictMode>
        <DestinationPresenterContext.Provider value={present}>
          <NewChatModal onClose={onClose} />
        </DestinationPresenterContext.Provider>
      </StrictMode>,
    );
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty)
    fireEvent.click(screen.getByTestId('new-chat-start'));
    // The creation is pending and the modal is still mounted.
    expect(createThread).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('new-chat-modal')).toBeTruthy();

    created(mkThread({ id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'] }));
    await vi.waitFor(() => expect(present).toHaveBeenCalledTimes(1));
    expect(present).toHaveBeenCalledWith({ kind: 'room', hostId: 'mccoy', threadId: 'new-1' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("6.8-7 a cancelled in-room group creation's room appears in an independently open Conversations list once it resolves", async () => {
    vi.mocked(listThreads).mockResolvedValue([
      mkThread({ id: 'g1', title: 'Bridge Sync', participants: ['mccoy', 'scotty'], last_active_at: 10 }),
    ]);
    vi.mocked(repairRoomSummaries).mockResolvedValue({ kind: 'success', summaries: {} });
    let created!: (thread: AD791aChatThreadView) => void;
    vi.mocked(createThread).mockReturnValueOnce(new Promise<AD791aChatThreadView>((resolve) => { created = resolve; }));
    seedStore();
    // Bones' 1:1 home DM: the add control of its header opens the modal inside the room, with Bones locked in as the seed.
    useStore.setState({
      chatThreads: new Map([['dm-1', mkThread({ id: 'dm-1', title: 'Bones', participants: ['captain', 'mccoy'], metadata: { is_default: true } })]]),
    });
    // No presenter provider: the full App, with the Conversations list open beside the room's own header.
    render(<><ChatsPanel /><GroupChatHeader threadId="dm-1" /></>);
    // The initial list fetch has settled: the list shows the existing room only.
    await screen.findByTestId('chat-row-g1');
    expect(screen.queryByTestId('chat-row-new-1')).toBeNull();

    fireEvent.click(screen.getByTestId('add-participant-button'));
    expect(screen.getByTestId('new-chat-modal')).toBeTruthy();
    fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty); Bones (mccoy) is the locked seed
    fireEvent.click(screen.getByTestId('new-chat-start'));
    // The creation is pending and the modal is still open.
    expect(createThread).toHaveBeenCalledTimes(1);
    expect(createThread).toHaveBeenCalledWith({ title: 'Bones, Scott', participants: ['mccoy', 'scotty'] });
    expect(screen.getByTestId('new-chat-modal')).toBeTruthy();

    fireEvent.click(screen.getByTestId('new-chat-cancel'));
    // Cancel closed the modal and left Chats open; the room does not exist yet.
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(useStore.getState().chatThreads.has('new-1')).toBe(false);

    created(mkThread({ id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'], last_active_at: 20 }));
    await waitFor(() => expect(useStore.getState().chatThreads.has('new-1')).toBe(true));
    await waitFor(() => expect(screen.getAllByTestId('chat-row-new-1')).toHaveLength(1));
    // The existing room is still listed and Chats is still open; the room did not open (navigate would have set the
    // quarters and closed Chats).
    expect(screen.getByTestId('chat-row-g1')).toBeTruthy();
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(quarters()).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
  });

  it('6.8-8 the created-thread channel delivers to every subscriber, stops after unsubscribe, and survives listeners that unsubscribe during an announcement', () => {
    const [t1, t2, t3, t4, t5, t6] = ['c-1', 'c-2', 'c-3', 'c-4', 'c-5', 'c-6'].map((id) => mkThread({ id }));
    const a = vi.fn();
    const b = vi.fn();
    const offA = subscribeThreadCreated(a);
    const offB = subscribeThreadCreated(b);
    announceThreadCreated(t1);
    expect(a.mock.calls).toEqual([[t1]]);
    expect(b.mock.calls).toEqual([[t1]]);

    // After one unsubscribes, only the other receives the next announcement.
    offA();
    announceThreadCreated(t2);
    expect(a.mock.calls).toEqual([[t1]]);
    expect(b.mock.calls).toEqual([[t1], [t2]]);
    offB();

    // A listener that unsubscribes itself during the loop does not stop the next one, and is gone afterwards.
    const self = vi.fn(() => { offSelf(); });
    const offSelf = subscribeThreadCreated(self);
    const afterSelf = vi.fn();
    const offAfterSelf = subscribeThreadCreated(afterSelf);
    announceThreadCreated(t3);
    announceThreadCreated(t4);
    expect(self.mock.calls).toEqual([[t3]]);
    expect(afterSelf.mock.calls).toEqual([[t3], [t4]]);
    offAfterSelf();

    // A listener that unsubscribes a later one during the loop does not stop it from receiving this announcement (the
    // loop runs over a copy); the later one receives nothing on the next.
    const remover = vi.fn(() => { offLater(); });
    const offRemover = subscribeThreadCreated(remover);
    const later = vi.fn();
    const offLater = subscribeThreadCreated(later);
    announceThreadCreated(t5);
    announceThreadCreated(t6);
    expect(remover.mock.calls).toEqual([[t5], [t6]]);
    expect(later.mock.calls).toEqual([[t5]]);
    offRemover();
    offLater();
  });

  it('6.8-9 the Conversations list listens for created rooms only while it is open and stops when it closes', () => {
    vi.mocked(listThreads).mockResolvedValue([]);
    vi.mocked(repairRoomSummaries).mockResolvedValue({ kind: 'success', summaries: {} });
    seedStore();
    useStore.setState({ chatsOpen: false });
    render(<ChatsPanel />);
    // A closed list refetches when it next opens, so it has no snapshot to correct and listens to nothing.
    expect(subscribeThreadCreated).toHaveBeenCalledTimes(0);

    act(() => { useStore.setState({ chatsOpen: true }); });
    expect(subscribeThreadCreated).toHaveBeenCalledTimes(1);
    const unsubscribe = vi.mocked(subscribeThreadCreated).mock.results[0].value as () => void;
    expect(unsubscribe).not.toHaveBeenCalled();

    act(() => { useStore.setState({ chatsOpen: false }); });
    expect(unsubscribe).toHaveBeenCalledTimes(1);
    expect(subscribeThreadCreated).toHaveBeenCalledTimes(1);
  });
});
