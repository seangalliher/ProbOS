/* ProbOS HXI -- MobileShell as a conversation shell: the threads list, crew links, the Crew control and the shell's
 * presenter (AD-1308 slice 3b, 6.10)
 *
 * The harness is MobileShell.test.tsx's and CompactApp.shell.ad1308s3b.test.tsx's: the WebSocket and settings are
 * mocked, and ProfileChatTab is a stub that shows the agent and thread it was given, holds a composer input and mounts the in-room picker
 * (EmptyChatAddPeople and GroupChatHeader mount the same modal, seeded with the chat's agent). The sidebar, the picker
 * and the presenter are real. The network is a routed fetch stub: every request is recorded as `METHOD path?query`, the
 * thread reads the cases drive answer from the table (or are held back), and anything else answers 404. The two thread
 * routes answer with a bare fetch-like object, so a case can wait for them with one macrotask inside act.
 *
 * What the pane shows is read from `mobile-conversation`'s data-agent-id and data-thread-id and, where the stub is
 * mounted, checked against what the stub was given. The store, the address and localStorage are put back after each case.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { DestinationPresenter } from '../navigation/destinations';
import { navigate } from '../navigation/navigate';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

const hoisted = vi.hoisted(() => ({ present: null as DestinationPresenter | null }));

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: (state: unknown) => unknown) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../components/profile/ProfileChatTab', async () => {
  const { useDestinationPresenter } = await import('../navigation/presenterContext');
  const { NewChatModal } = await import('../components/chats/NewChatModal');
  const { useState } = await import('react');
  return {
    ProfileChatTab: (props: { agentId: string; threadId?: string }) => {
      // The probe of 6.10-9: the presenter this chat subtree gets from the context, and the in-room picker it mounts.
      hoisted.present = useDestinationPresenter();
      const [roomPicker, setRoomPicker] = useState(false);
      return (
        <div data-testid="profile-chat-stub" data-agent-id={props.agentId} data-thread-id={props.threadId ?? ''}>
          <button type="button" data-testid="stub-room-picker" onClick={() => setRoomPicker(true)}>room</button>
          <input data-testid="stub-composer" placeholder="Message..." />
          {roomPicker && <NewChatModal seedParticipantId={props.agentId} onClose={() => setRoomPicker(false)} />}
        </div>
      );
    },
  };
});

import MobileShell from '../MobileShell';

const HOME = window.location.href;
const DM = (agentId: string): string => `POST /api/agent/${agentId}/thread`;
const ROOMS = 'POST /api/threads';
const DELETE_THREAD = (threadId: string): string => `DELETE /api/threads/${threadId}`;
const CALLSIGNS: Record<string, string> = { yeo: 'Yeo', alpha: 'Alpha', beta: 'Beta' };

type User = ReturnType<typeof userEvent.setup>;
type Reply = () => Response | Promise<Response>;

let storeBefore: ReturnType<typeof useStore.getState>;
let storageBefore: Array<[string, string]>;

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

function restoreStorage(entries: Array<[string, string]>): void {
  localStorage.clear();
  for (const [key, value] of entries) localStorage.setItem(key, value);
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

const roster = (): Map<string, Agent> => new Map([
  ['yeo', mkAgent('yeo', 'Yeo')],
  ['alpha', mkAgent('alpha', 'Alpha')],
  ['beta', mkAgent('beta', 'Beta')],
]);

function mkThread(id: string, participants: string[], title: string = id): AD791aChatThreadView {
  return { id, title, participants, created_at: 1, last_active_at: Date.now() / 1000, pinned: false, archived: false };
}

/** The server's default 1:1 of an agent: titled by the callsign, as the header shows it. */
const dm = (agentId: string): AD791aChatThreadView => mkThread(`${agentId}-dm`, [agentId], CALLSIGNS[agentId] ?? agentId);

/** A hydrated 1:1 for each agent, bound in threadIdByAgent: the presenter selects it with no request. */
function hydrateDms(...agentIds: string[]): void {
  useStore.setState({
    chatThreads: new Map(agentIds.map((id): [string, AD791aChatThreadView] => [`${id}-dm`, dm(id)])),
    threadIdByAgent: new Map(agentIds.map((id): [string, string] => [id, `${id}-dm`])),
  });
}

function answer(body: unknown, onRead?: () => void): Response {
  return { ok: true, status: 200, redirected: false, json: async () => { onRead?.(); return body; } } as unknown as Response;
}

function installNetwork(routes: Record<string, Reply> = {}) {
  const requests: Array<{ key: string; body: unknown }> = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = new URL(String(input), 'http://localhost/');
    const key = `${init?.method ?? 'GET'} ${url.pathname}${url.search}`;
    requests.push({ key, body: typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : undefined });
    return (await routes[key]?.()) ?? new Response('{}', { status: 404 });
  }));
  return {
    requests,
    posts: (): string[] => requests.map((request) => request.key).filter((key) => key.startsWith('POST ')),
    count: (key: string): number => requests.filter((request) => request.key === key).length,
  };
}

/** A route held until the case releases it; consumed() says whether the presenter read the late answer. */
function held() {
  let release!: (response: Response) => void;
  let consumed = false;
  const pending = new Promise<Response>((resolve) => { release = resolve; });
  return {
    reply: (): Promise<Response> => pending,
    release: (body: unknown): void => release(answer(body, () => { consumed = true; })),
    consumed: (): boolean => consumed,
  };
}

const tick = (): Promise<void> => new Promise<void>((resolve) => setTimeout(resolve, 0));
const conversation = (): HTMLElement => screen.getByTestId('mobile-conversation');
const shown = () => ({ agent: conversation().getAttribute('data-agent-id'), thread: conversation().getAttribute('data-thread-id') });
const rendered = () => {
  const stub = screen.getByTestId('profile-chat-stub');
  return { agent: stub.getAttribute('data-agent-id'), thread: stub.getAttribute('data-thread-id') };
};
/** The header's label: the span before the CHAT / MESH toggle. */
const header = (): string => screen.getByTestId('mobile-view-toggle').previousElementSibling?.textContent ?? '';
const quarters = () => {
  const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
  return { activeProfileAgent, activeProfileThreadId };
};
const NO_QUARTERS = { activeProfileAgent: null, activeProfileThreadId: null };
const crewControl = (): HTMLElement | null => document.getElementById('hxi-sidebar-crew');
/** The sidebar marks the displayed conversation's row with the amber left border. */
const expectHighlighted = (highlighted: string, other: string): void => {
  expect(screen.getByTestId(`thread-row-${highlighted}`).style.borderLeft).toMatch(/rgb\(240,\s*176,\s*96\)/);
  expect(screen.getByTestId(`thread-row-${other}`).style.borderLeft).toContain('transparent');
};

/** Set the address the way a typed or pasted link would have: no event, no history entry. */
function linkTo(hash: string): void {
  window.history.replaceState(null, '', hash);
}

async function hashChange(hash: string): Promise<void> {
  window.history.replaceState(null, '', hash);
  await act(async () => {
    window.dispatchEvent(new HashChangeEvent('hashchange'));
    await tick();
  });
}

async function openPicker(user: User): Promise<HTMLElement> {
  await user.click(screen.getByTestId('sidebar-crew'));
  return screen.findByTestId('new-chat-modal');
}

async function pick(user: User, picker: HTMLElement, callsign: string): Promise<void> {
  const row = within(picker).getAllByTestId('add-participant-row').find((candidate) => candidate.textContent?.includes(callsign));
  if (!row) throw new Error(`no crew row for ${callsign}`);
  await user.click(row);
}

async function start(user: User): Promise<void> {
  await user.click(screen.getByTestId('new-chat-start'));
}

/** The sidebar's own delete path: the row's context menu, Delete, the confirm. The routed stub answers the DELETE. */
async function deleteThroughSidebar(threadId: string): Promise<void> {
  fireEvent.contextMenu(screen.getByTestId(`thread-row-${threadId}`));
  fireEvent.click(screen.getByTestId('ctx-delete'));
  fireEvent.click(screen.getByTestId('thread-delete-confirm-btn'));
  await act(async () => { await tick(); });
}

/** Yeo's default 1:1 deleted through the sidebar: Yeo stays the agent with no thread, until the cold start writes one. */
async function deleteYeosDefaultThenColdStart(net: ReturnType<typeof installNetwork>): Promise<void> {
  await deleteThroughSidebar('yeo-dm');
  expect(net.count(DELETE_THREAD('yeo-dm'))).toBe(1);
  expect(useStore.getState().chatThreads.has('yeo-dm')).toBe(false);
  expect(useStore.getState().threadIdByAgent.has('yeo')).toBe(false);
  expect(useStore.getState().threadIdByAgent.get('alpha')).toBe('alpha-dm');
  expect(shown()).toEqual({ agent: 'yeo', thread: '' });
  expect(rendered()).toEqual({ agent: 'yeo', thread: '' });
  expect(useStore.getState().activeThreadId).toBeNull();
  expect(header()).toBe('Yeo');
  expect(quarters()).toEqual(NO_QUARTERS);
  expect(net.posts()).toEqual([]);

  // The cold start ProfileChatTab runs when Yeo has no thread (handleStartCall): the thread read, then both writes.
  act(() => {
    useStore.getState().setChatThread({ ...dm('yeo'), id: 'yeo-dm-2' });
    useStore.getState().setThreadForAgent('yeo', 'yeo-dm-2');
  });
  expect(shown()).toEqual({ agent: 'yeo', thread: 'yeo-dm-2' });
  expect(rendered()).toEqual({ agent: 'yeo', thread: 'yeo-dm-2' });
  expect(useStore.getState().activeThreadId).toBe('yeo-dm-2');
}

beforeEach(() => {
  hoisted.present = null;
  storageBefore = snapshotStorage();
  localStorage.clear();
  storeBefore = useStore.getState();
  useStore.setState({
    agents: new Map(), chatThreads: new Map(), activeThreadId: null, threadIdByAgent: new Map(),
    activeProfileAgent: null, activeProfileThreadId: null, agentConversations: new Map(),
    threadMessages: new Map(), chatsOpen: false,
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', HOME);
  useStore.setState({
    agents: storeBefore.agents,
    chatThreads: storeBefore.chatThreads,
    activeThreadId: storeBefore.activeThreadId,
    threadIdByAgent: storeBefore.threadIdByAgent,
    activeProfileAgent: storeBefore.activeProfileAgent,
    activeProfileThreadId: storeBefore.activeProfileThreadId,
    agentConversations: storeBefore.agentConversations,
    threadMessages: storeBefore.threadMessages,
    chatsOpen: storeBefore.chatsOpen,
  });
  restoreStorage(storageBefore);
});

describe('MobileShell as a conversation shell (AD-1308 S3b)', () => {
  it("6.10-1 the thread sidebar renders beside the chat, and with no selection the conversation is Yeo's", () => {
    useStore.setState({ agents: roster() });
    installNetwork();
    render(<MobileShell />);

    // Beside the chat: the sidebar and the conversation are the two columns of the chat row.
    const row = screen.getByTestId('mobile-shell-chat');
    expect(screen.getByTestId('thread-sidebar').parentElement).toBe(row);
    expect(conversation().parentElement).toBe(row);
    expect(row).toHaveStyle({ display: 'flex', flexDirection: 'row', position: 'relative' });

    // With no selection the pane is what it was before the sidebar: Yeo, and Yeo's thread once one is bound.
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
    expect(rendered()).toEqual({ agent: 'yeo', thread: '' });
    expect(header()).toBe('Yeo');
    act(() => useStore.getState().setThreadForAgent('yeo', 'yeo-dm'));
    expect(shown()).toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(rendered()).toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(header()).toBe('Yeo');
    expect(useStore.getState().activeThreadId).toBe('yeo-dm');
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-2 a sidebar pick shows that conversation (first participant, that thread) and the header names it', async () => {
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([
        ['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')],
        ['side-2', mkThread('side-2', ['alpha'], '')],
      ]),
    });
    const net = installNetwork();
    const user = userEvent.setup();
    render(<MobileShell />);
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
    expect(header()).toBe('Yeo');

    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(rendered()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(header()).toBe('Sidebar thread');

    // A thread with no title is named by its agent.
    await user.click(screen.getByTestId('thread-row-side-2'));
    expect(shown()).toEqual({ agent: 'alpha', thread: 'side-2' });
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'side-2' });
    expect(header()).toBe('Alpha');
    expect(net.posts()).toEqual([]);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-3 after a sidebar pick Mobile adds no claim of its own, and unmount leaves the selection', async () => {
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([
        ['yeo-dm', dm('yeo')],
        ['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')],
      ]),
      threadIdByAgent: new Map([['yeo', 'yeo-dm']]),
    });
    installNetwork();
    const user = userEvent.setup();
    const { unmount } = render(<MobileShell />);
    // The premise: Mobile claims Yeo's thread while it shows it, so a claim of the pick would be released on unmount.
    expect(useStore.getState().activeThreadId).toBe('yeo-dm');

    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    // The sidebar wrote it; Mobile's own claim on Yeo's thread was relinquished and none replaced it.
    expect(useStore.getState().activeThreadId).toBe('side-1');

    unmount();
    expect(useStore.getState().activeThreadId).toBe('side-1');
  });

  it('6.10-4 a later setThreadForAgent for Yeo does not move a selected conversation', async () => {
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([
        ['yeo-dm', dm('yeo')],
        ['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')],
      ]),
      threadIdByAgent: new Map([['yeo', 'yeo-dm']]),
    });
    installNetwork();
    const user = userEvent.setup();
    render(<MobileShell />);

    await user.click(screen.getByTestId('thread-row-side-1'));
    const picked = { agent: 'beta', thread: 'side-1' };
    expect(shown()).toEqual(picked);

    act(() => useStore.getState().setThreadForAgent('yeo', 'yeo-next'));
    // The premise: Yeo's binding did move, and the selection did not follow it.
    expect(useStore.getState().threadIdByAgent.get('yeo')).toBe('yeo-next');
    expect(shown()).toEqual(picked);
    expect(rendered()).toEqual(picked);
    expect(header()).toBe('Sidebar thread');
    expect(useStore.getState().activeThreadId).toBe('side-1');

    // A foreign selection and its release do not move it either: the pane follows the shell's own selection.
    act(() => useStore.getState().setActiveThread('foreign-thread'));
    expect(shown()).toEqual(picked);
    expect(rendered()).toEqual(picked);
    act(() => useStore.getState().setActiveThread(null));
    expect(shown()).toEqual(picked);
    expect(rendered()).toEqual(picked);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it("6.10-5 a crew link at boot opens that crew member's conversation once the roster arrives", async () => {
    const net = installNetwork({ [DM('alpha')]: () => answer(dm('alpha')) });
    linkTo('#view=crew&agent=alpha');
    render(<MobileShell />);

    // No roster yet: nothing is shown, and nothing is asked.
    expect(shown()).toEqual({ agent: '', thread: '' });
    expect(net.count(DM('alpha'))).toBe(0);

    await act(async () => {
      useStore.setState({ agents: roster() });
      await tick();
    });
    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' }));
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(header()).toBe('Alpha');
    expect(net.count(DM('alpha'))).toBe(1);
    expect(useStore.getState().threadIdByAgent.get('alpha')).toBe('alpha-dm');
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(true);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-6 a crew link arriving while the mesh is shown switches to the chat with that conversation', async () => {
    hydrateDms('alpha');
    useStore.setState({ agents: roster() });
    const net = installNetwork();
    render(<MobileShell />);
    fireEvent.click(screen.getByTestId('mobile-toggle-mesh'));
    // The premise: the mesh is what is shown, so the switch below is the link's doing.
    expect(screen.getByTestId('mobile-mesh')).toBeInTheDocument();
    expect(screen.queryByTestId('mobile-shell-chat')).toBeNull();

    await hashChange('#view=crew&agent=alpha');
    expect(screen.queryByTestId('mobile-mesh')).toBeNull();
    expect(screen.getByTestId('mobile-shell-chat')).toBeInTheDocument();
    expect(screen.getByTestId('mobile-toggle-chat')).toHaveAttribute('aria-pressed', 'true');
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(header()).toBe('Alpha');
    expect(net.posts()).toEqual([]);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-7 Crew: one crew member shows their 1:1; two show the room', async () => {
    hydrateDms('alpha');
    useStore.setState({ agents: roster() });
    const net = installNetwork({ [ROOMS]: () => answer(mkThread('room-ab', ['alpha', 'beta'], 'Alpha, Beta')) });
    const user = userEvent.setup();
    render(<MobileShell />);
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });

    // One: the picker opens over the chat row (a layer of the row that holds the sidebar and the conversation).
    const picker = await openPicker(user);
    expect(picker.parentElement).toBe(screen.getByTestId('mobile-shell-chat'));
    expect(picker).toHaveStyle({ position: 'absolute' });
    expect(conversation()).not.toContainElement(picker);
    await pick(user, picker, 'Alpha');
    await start(user);
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(header()).toBe('Alpha');
    expect(net.posts()).toEqual([]);

    // Two: createThread, then the room is the conversation, led by the first selected.
    const roomPicker = await openPicker(user);
    await pick(user, roomPicker, 'Alpha');
    await pick(user, roomPicker, 'Beta');
    await start(user);
    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'room-ab' }));
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'room-ab' });
    expect(header()).toBe('Alpha, Beta');
    expect(net.requests.filter((request) => request.key === ROOMS)).toEqual([
      { key: ROOMS, body: { title: 'Alpha, Beta', participants: ['alpha', 'beta'] } },
    ]);
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(useStore.getState().chatThreads.get('room-ab')?.participants).toEqual(['alpha', 'beta']);
    // A room is a conversation of its own: it takes no agent's 1:1 slot.
    expect([...useStore.getState().threadIdByAgent]).toEqual([['alpha', 'alpha-dm']]);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-8 Cancel and Start both return focus to the Crew control', async () => {
    hydrateDms('alpha');
    useStore.setState({ agents: roster() });
    const net = installNetwork();
    const user = userEvent.setup();
    render(<MobileShell />);
    const before = shown();

    await openPicker(user);
    // The premise: focus moved into the picker, so what follows is the close's doing.
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();
    await user.click(screen.getByTestId('new-chat-cancel'));
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(crewControl()).not.toBeNull();
    expect(crewControl()).toHaveFocus();
    expect(shown()).toEqual(before);

    // Start changes the conversation, and focus stays on the Crew control: no composer takes it, so no keyboard opens.
    await pick(user, await openPicker(user), 'Alpha');
    expect(screen.getByTestId('add-participant-filter')).toBeInTheDocument();
    await start(user);
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(crewControl()).toHaveFocus();
    await act(async () => { await tick(); });
    expect(crewControl()).toHaveFocus();

    // Escape closes it the same way.
    await openPicker(user);
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(crewControl()).toHaveFocus();
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(net.posts()).toEqual([]);
  });

  it('6.10-9 activeProfileAgent and activeProfileThreadId stay null through every path', async () => {
    const rooms = [mkThread('room-ab', ['alpha', 'beta'], 'Alpha, Beta'), mkThread('room-ba', ['beta', 'alpha'], 'Beta, Alpha')];
    const net = installNetwork({
      [DM('alpha')]: () => answer(dm('alpha')),
      [DM('beta')]: () => answer(dm('beta')),
      [ROOMS]: () => answer(rooms.shift()),
    });
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')]]),
    });
    linkTo('#view=crew&agent=alpha');
    const user = userEvent.setup();
    render(<MobileShell />);

    // A link.
    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' }));
    expect(quarters()).toEqual(NO_QUARTERS);
    // The premise: the chat subtree holds the presenter of this shell, not the full App's navigate.
    expect(hoisted.present).not.toBeNull();
    expect(hoisted.present).not.toBe(navigate);

    // A Crew 1:1.
    await pick(user, await openPicker(user), 'Beta');
    await start(user);
    await waitFor(() => expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' }));
    expect(quarters()).toEqual(NO_QUARTERS);

    // A Crew room.
    const picker = await openPicker(user);
    await pick(user, picker, 'Alpha');
    await pick(user, picker, 'Beta');
    await start(user);
    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'room-ab' }));
    expect(quarters()).toEqual(NO_QUARTERS);

    // A sidebar pick.
    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(quarters()).toEqual(NO_QUARTERS);

    // A room made from inside the conversation: the in-room picker, seeded with the conversation's agent.
    await user.click(screen.getByTestId('stub-room-picker'));
    const roomPicker = await screen.findByTestId('new-chat-modal');
    expect(within(roomPicker).getByTestId('new-chat-seed-beta')).toBeInTheDocument();
    await pick(user, roomPicker, 'Alpha');
    await start(user);
    await waitFor(() => expect(shown()).toEqual({ agent: 'beta', thread: 'room-ba' }));
    expect(rendered()).toEqual({ agent: 'beta', thread: 'room-ba' });
    expect(quarters()).toEqual(NO_QUARTERS);

    // The premise: every step went out through the presenter, so the nulls above are not an idle run.
    expect(net.posts()).toEqual([DM('alpha'), DM('beta'), ROOMS, ROOMS]);
    expect(rooms).toEqual([]);
  });

  it('6.10-10 with a 390 px parent the sidebar is the 56 px rail and opens as the Thread navigation dialog; Escape closes it', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(390);
    useStore.setState({ agents: roster() });
    installNetwork();
    const user = userEvent.setup();
    render(<MobileShell />);

    // The rail is a column of the chat row, and the row is the containing block of the drawer and the picker.
    const rail = screen.getByTestId('thread-sidebar');
    expect(rail.parentElement).toBe(screen.getByTestId('mobile-shell-chat'));
    expect(screen.getByTestId('mobile-shell-chat')).toHaveStyle({ position: 'relative' });
    expect(rail).toHaveAttribute('data-collapsed', 'true');
    expect(rail).toHaveStyle({ width: '56px' });
    expect(screen.queryByRole('dialog', { name: 'Thread navigation' })).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Expand sidebar' }));
    const drawer = screen.getByRole('dialog', { name: 'Thread navigation' });
    expect(drawer).toHaveAttribute('data-overlay', 'true');
    expect(drawer).toHaveStyle({ position: 'absolute' });
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: 'Thread navigation' })).toBeNull();
    expect(screen.getByTestId('thread-sidebar')).toHaveAttribute('data-collapsed', 'true');
    expect(screen.getByRole('button', { name: 'Expand sidebar' })).toHaveFocus();

    // The drawer's Crew control closes it first, so the picker never opens under it.
    await user.click(screen.getByRole('button', { name: 'Expand sidebar' }));
    await user.click(within(screen.getByRole('dialog', { name: 'Thread navigation' })).getByTestId('sidebar-crew'));
    expect(screen.queryByRole('dialog', { name: 'Thread navigation' })).toBeNull();
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();
    await user.click(screen.getByTestId('new-chat-cancel'));
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(crewControl()).toHaveFocus();
    // The rail's control is the glyph button.
    expect(crewControl()?.textContent).toBe('');
  });

  it('6.10-11 a presented conversation is claimed as activeThreadId, released on mesh and claimed again on chat', async () => {
    hydrateDms('alpha', 'beta');
    useStore.setState({ agents: roster() });
    installNetwork();
    linkTo('#view=crew&agent=alpha');
    render(<MobileShell />);
    // The boot link selected Alpha's 1:1, and Mobile claims what it shows.
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(useStore.getState().activeThreadId).toBe('alpha-dm');

    // A later link replaces the selection, and the claim follows it.
    await hashChange('#view=crew&agent=beta');
    expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' });
    expect(useStore.getState().activeThreadId).toBe('beta-dm');

    fireEvent.click(screen.getByTestId('mobile-toggle-mesh'));
    expect(useStore.getState().activeThreadId).toBeNull();
    fireEvent.click(screen.getByTestId('mobile-toggle-chat'));
    expect(useStore.getState().activeThreadId).toBe('beta-dm');
    expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' });
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-12 one store subscription per chat mount still holds with the sidebar and the readers mounted', async () => {
    const originalSubscribe = useStore.subscribe;
    const unsubscribers: ReturnType<typeof vi.fn>[] = [];
    const subscribe = vi.spyOn(useStore, 'subscribe').mockImplementation((listener) => {
      const unsubscribe = vi.fn(originalSubscribe(listener));
      unsubscribers.push(unsubscribe);
      return unsubscribe;
    });
    const added = vi.spyOn(window, 'addEventListener');
    const removed = vi.spyOn(window, 'removeEventListener');
    const hashListeners = (calls: unknown[][]): unknown[][] => calls.filter((call) => call[0] === 'hashchange');
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')]]),
      threadIdByAgent: new Map([['yeo', 'yeo-dm']]),
    });
    installNetwork();
    const user = userEvent.setup();
    const mounted = render(<MobileShell />);
    // The premises: the sidebar is mounted and the readers listen for the address, so the count below is not of a bare shell.
    expect(screen.getByTestId('thread-sidebar')).toBeInTheDocument();
    expect(hashListeners(added.mock.calls)).toHaveLength(1);
    expect(subscribe).toHaveBeenCalledTimes(1);
    act(() => useStore.getState().setThreadForAgent('yeo', 'changed-thread'));
    expect(subscribe).toHaveBeenCalledTimes(1);
    // A selection reaches the claim through the ref, not through a new subscription.
    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(subscribe).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('mobile-toggle-mesh'));
    expect(unsubscribers[0]).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByTestId('mobile-toggle-chat'));
    expect(subscribe).toHaveBeenCalledTimes(2);
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    mounted.unmount();
    expect(unsubscribers[1]).toHaveBeenCalledTimes(1);
    expect(subscribe).toHaveBeenCalledTimes(2);
    // The readers' listener is the one removed.
    expect(hashListeners(removed.mock.calls)).toHaveLength(1);
    expect(hashListeners(removed.mock.calls)[0][1]).toBe(hashListeners(added.mock.calls)[0][1]);
  });

  it('6.10-13 unmount aborts a Crew 1:1 in flight: after the held read resolves nothing is selected or hydrated', async () => {
    useStore.setState({ agents: roster() });
    const gate = held();
    const net = installNetwork({ [DM('alpha')]: gate.reply });
    const user = userEvent.setup();
    const { unmount } = render(<MobileShell />);

    await pick(user, await openPicker(user), 'Alpha');
    await start(user);
    // In flight: Alpha's 1:1 is not cached, so the read went out once and is held, and nothing is selected yet.
    expect(net.count(DM('alpha'))).toBe(1);
    expect(gate.consumed()).toBe(false);
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
    const selectedBefore = useStore.getState().activeThreadId;

    unmount();
    const focusedBefore = document.activeElement;
    await act(async () => {
      gate.release(dm('alpha'));
      await tick();
    });
    // The late answer is read, and it selects nothing, moves no focus and writes nothing.
    expect(gate.consumed()).toBe(true);
    expect(useStore.getState().activeThreadId).toBe(selectedBefore);
    expect(document.activeElement).toBe(focusedBefore);
    expect(useStore.getState().threadIdByAgent.has('alpha')).toBe(false);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(false);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-14 a sidebar pick made before the roster arrives is kept when the roster arrives, and no DM is requested', async () => {
    const net = installNetwork({
      [DM('alpha')]: () => answer(dm('alpha')),
      [DM('beta')]: () => answer(dm('beta')),
    });
    useStore.setState({ chatThreads: new Map([['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')]]) });
    linkTo('#view=crew&agent=alpha');
    const realSubscribe = useStore.subscribe;
    const unsubscribers: Array<ReturnType<typeof vi.fn>> = [];
    vi.spyOn(useStore, 'subscribe').mockImplementation((listener) => {
      const stop = vi.fn(realSubscribe(listener));
      unsubscribers.push(stop);
      return stop;
    });
    const user = userEvent.setup();
    render(<MobileShell />);
    // The link is waiting: no roster, nothing shown, nothing asked.
    expect(shown()).toEqual({ agent: '', thread: '' });
    expect(net.count(DM('alpha'))).toBe(0);
    expect(unsubscribers).toHaveLength(2);
    expect(unsubscribers.map((stop) => stop.mock.calls.length)).toEqual([0, 0]);

    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    await act(async () => {
      useStore.setState({ agents: roster() });
      await tick();
    });
    // The roster arrived (the link was decided) and the pick stays: nothing was asked for the link.
    expect(unsubscribers.map((stop) => stop.mock.calls.length)).toEqual([0, 1]);
    expect(useStore.getState().agents.has('alpha')).toBe(true);
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(rendered()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(net.posts()).toEqual([]);

    // A later hashchange is a new application: it presents.
    await hashChange('#view=crew&agent=beta');
    await waitFor(() => expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' }));
    expect(net.posts()).toEqual([DM('beta')]);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.10-15 a selected conversation that is deleted falls back to Yeo, and the selection comes back if its thread is hydrated again', async () => {
    const side = mkThread('side-1', ['beta'], 'Sidebar thread');
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([
        ['yeo-dm', dm('yeo')],
        ['side-1', side],
      ]),
      threadIdByAgent: new Map([['yeo', 'yeo-dm']]),
    });
    installNetwork();
    const user = userEvent.setup();
    render(<MobileShell />);

    await user.click(screen.getByTestId('thread-row-side-1'));
    // The premises: the pick is shown and named, and the sidebar made it the active thread.
    const picked = { agent: 'beta', thread: 'side-1' };
    expect(shown()).toEqual(picked);
    expect(rendered()).toEqual(picked);
    expect(header()).toBe('Sidebar thread');
    expect(useStore.getState().activeThreadId).toBe('side-1');

    // The sidebar's delete once the server confirmed it (handleDeleteConfirm), in its own order: the map without the
    // thread (no mapping names this one; Yeo's default is 6.10-16), then the active selection cleared if it was that thread.
    act(() => {
      const next = new Map(useStore.getState().chatThreads);
      next.delete('side-1');
      useStore.setState({ chatThreads: next });
      if (useStore.getState().activeThreadId === 'side-1') useStore.getState().setActiveThread(null);
    });
    // A selection whose thread is gone counts as none: Yeo's conversation, and Mobile's normal claim of Yeo's thread.
    const yeo = { agent: 'yeo', thread: 'yeo-dm' };
    expect(useStore.getState().chatThreads.has('side-1')).toBe(false);
    expect(shown()).toEqual(yeo);
    expect(rendered()).toEqual(yeo);
    expect(header()).toBe('Yeo');
    expect(useStore.getState().activeThreadId).toBe('yeo-dm');
    expect(useStore.getState().activeThreadId).not.toBe('side-1');
    expect(quarters()).toEqual(NO_QUARTERS);

    // The selection itself was kept: the thread hydrated again brings it back.
    act(() => useStore.getState().setChatThread(side));
    expect(shown()).toEqual(picked);
    expect(rendered()).toEqual(picked);
    expect(header()).toBe('Sidebar thread');
    expect(useStore.getState().activeThreadId).toBe('side-1');
  });

  it("6.10-16 Yeo's default 1:1 selected in the list and then deleted leaves Yeo with no thread until the cold start writes one", async () => {
    hydrateDms('yeo', 'alpha');
    useStore.setState({ agents: roster() });
    const net = installNetwork({ [DELETE_THREAD('yeo-dm')]: () => answer({ deleted: true, thread_id: 'yeo-dm' }) });
    const user = userEvent.setup();
    render(<MobileShell />);

    await user.click(screen.getByTestId('thread-row-yeo-dm'));
    // The premises: the default 1:1 is selected in the list, shown, and the active thread.
    expect(shown()).toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(useStore.getState().activeThreadId).toBe('yeo-dm');
    expectHighlighted('yeo-dm', 'alpha-dm');

    // The click must pin the selection: moving the default mapping away does not move the display.
    act(() => useStore.getState().setThreadForAgent('yeo', 'yeo-other'));
    expect(shown()).toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(useStore.getState().activeThreadId).toBe('yeo-dm');
    act(() => useStore.getState().setThreadForAgent('yeo', 'yeo-dm'));

    await deleteYeosDefaultThenColdStart(net);
  });

  it("6.10-17 Yeo's default 1:1 deleted while shown by default (nothing selected) behaves the same", async () => {
    hydrateDms('yeo', 'alpha');
    useStore.setState({ agents: roster() });
    const net = installNetwork({ [DELETE_THREAD('yeo-dm')]: () => answer({ deleted: true, thread_id: 'yeo-dm' }) });
    render(<MobileShell />);
    // The premises: nothing was picked, Yeo's default is shown, and the active thread is Mobile's own claim of it.
    expect(shown()).toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(useStore.getState().activeThreadId).toBe('yeo-dm');
    expectHighlighted('yeo-dm', 'alpha-dm');

    await deleteYeosDefaultThenColdStart(net);
  });

  it('6.10-18 a crew read still in flight when its default thread is deleted does not restore or select it', async () => {
    // alpha's default 1:1 is listed by the sidebar (hydrated) but not bound in threadIdByAgent: the crew presentation needs a read.
    useStore.setState({ agents: roster(), chatThreads: new Map([['alpha-dm', dm('alpha')]]), threadIdByAgent: new Map() });
    const gate = held();
    const net = installNetwork({ [DM('alpha')]: gate.reply, [DELETE_THREAD('alpha-dm')]: () => answer({ deleted: true, thread_id: 'alpha-dm' }) });
    const user = userEvent.setup();
    render(<MobileShell />);

    await pick(user, await openPicker(user), 'Alpha');
    await start(user);
    // Premises: the read is in flight and held, the thread is listed but unbound, nothing is selected yet.
    expect(net.count(DM('alpha'))).toBe(1);
    expect(gate.consumed()).toBe(false);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(true);
    expect(useStore.getState().threadIdByAgent.has('alpha')).toBe(false);
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });

    await deleteThroughSidebar('alpha-dm');
    // Premise: the delete was confirmed before the read settles.
    expect(net.count(DELETE_THREAD('alpha-dm'))).toBe(1);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(false);
    expect(gate.consumed()).toBe(false);

    await act(async () => { gate.release(dm('alpha')); await tick(); });
    expect(gate.consumed(), 'the late read was consumed').toBe(true);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(false);
    expect(useStore.getState().threadIdByAgent.has('alpha')).toBe(false);
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
  });

  it('6.10-19 the header label is one line cut with an ellipsis, and the controls keep their size', async () => {
    const longTitle = 'Alpha, Beta, Gamma, Delta, Epsilon, Zeta';
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([['long-1', mkThread('long-1', ['alpha', 'beta'], longTitle)]]),
    });
    installNetwork();
    const user = userEvent.setup();
    render(<MobileShell />);
    await user.click(screen.getByTestId('thread-row-long-1'));
    // Premise: the long title is the header's label.
    expect(header()).toBe(longTitle);

    // jsdom has no layout: this pins the CSS contract; the browser spec measures the pixels.
    const label = screen.getByTestId('mobile-view-toggle').previousElementSibling as HTMLElement;
    expect(label.style.minWidth).toBe('0px');
    expect(label.style.overflow).toBe('hidden');
    expect(label.style.textOverflow).toBe('ellipsis');
    expect(label.style.whiteSpace).toBe('nowrap');
    expect(label.getAttribute('title')).toBe(longTitle);
    expect(screen.getByTestId('mobile-view-toggle').style.flexShrink).toBe('0');
    expect(screen.getByRole('button', { name: 'FULL HXI' }).style.flexShrink).toBe('0');
  });
});
