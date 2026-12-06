/**
 * AD-1308 S3a 6.11 (S3a-D9, F24): closing or minimizing a crew member's quarters never ends a call. A call is a thread whose
 * `metadata.meeting_active` is true, and only the Start and End call controls write it; the quarters' two close actions are
 * plain store writes. The real store with its open room (`activeProfileAgent` and `activeProfileThreadId`) set to a thread that
 * is in a call, and a spied `fetch`: no component is rendered and no agent is seeded, so this is store state, not a renderable
 * open quarters. The cases pin what is true today, so they pass before and after S3a: a close that also cleared the flag, or
 * asked the server to, would end the Captain's call. The store is put back after each case.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore, type AD791aChatThreadView } from '../useStore';

const HOST = 'a1';
const THREAD_ID = 'call-thread';

function callThread(): AD791aChatThreadView {
  return {
    id: THREAD_ID,
    title: 'Bridge call',
    participants: ['captain', HOST, 'a2'],
    created_at: 1,
    last_active_at: 1,
    metadata: { meeting_active: true },
  };
}

/** Sets the store's open room (`activeProfileAgent`, `activeProfileThreadId`) to `thread`, which is in a call. It seeds no agents: store state only, not a renderable open quarters. */
function openTheCall(thread: AD791aChatThreadView): void {
  useStore.setState({
    chatThreads: new Map([[THREAD_ID, thread]]),
    activeProfileAgent: HOST,
    activeProfileThreadId: THREAD_ID,
    agentConversations: new Map([[HOST, { agentId: HOST, messages: [], unreadCount: 0, minimized: false }]]),
  });
}

/** One macrotask: any request a close started synchronously, or in a microtask, has been made by now. */
const settle = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 0); });

let fetchSpy: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchSpy = vi.fn(async () => new Response('{}', { status: 200 }));
  vi.stubGlobal('fetch', fetchSpy);
});

afterEach(() => {
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
});

describe('closing the quarters never ends a call (AD-1308 S3a)', () => {
  it("closeAgentProfile leaves the call's flag and makes no request", async () => {
    const thread = callThread();
    openTheCall(thread);
    // Premise: the call is on and its thread is the open room.
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    expect(useStore.getState().activeProfileThreadId).toBe(THREAD_ID);

    useStore.getState().closeAgentProfile();
    await settle();

    // The action ran: the room is closed.
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    const after = useStore.getState().chatThreads.get(THREAD_ID);
    expect(after?.metadata?.meeting_active).toBe(true);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("minimizeAgentProfile leaves the call's flag and makes no request", async () => {
    const thread = callThread();
    openTheCall(thread);
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    expect(useStore.getState().agentConversations.get(HOST)?.minimized).toBe(false);

    useStore.getState().minimizeAgentProfile();
    await settle();

    // The action ran: the room is closed and the host's conversation is minimized.
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    expect(useStore.getState().agentConversations.get(HOST)?.minimized).toBe(true);
    const after = useStore.getState().chatThreads.get(THREAD_ID);
    expect(after?.metadata?.meeting_active).toBe(true);
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
