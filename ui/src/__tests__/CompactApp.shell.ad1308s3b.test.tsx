/* ProbOS HXI -- CompactApp as a conversation shell: crew links, the Crew control and the shell's presenter
 * (AD-1308 slice 3b, 6.9)
 *
 * The harness is CompactApp.sidebar-integration.test.tsx's: the WebSocket, settings, audio and chips are mocked, and
 * ProfileChatTab is a stub that shows the agent and thread it was given (or the real chat renderer in case 3). The
 * sidebar, the picker and the presenter are real. The network is a routed fetch stub: every request is recorded as
 * `METHOD path?query`, the thread reads the cases drive answer from the table (or are held back), and anything else
 * answers 404. The two thread routes answer with a bare fetch-like object, so a case can wait for them with one
 * macrotask inside act.
 *
 * What the pane shows is read from `compact-conversation`'s data-agent-id and data-thread-id and, where the stub is
 * mounted, checked against what the stub was given. The store, the address and localStorage are put back after each case.
 *
 * Also doubled: the camera cleanup (stopCameraStream) and the empty greeting in every case, `scrollIntoView` in 6.9-3
 * and `clientWidth` in 6.9-5.
 *
 * BF-1207 (the last describe): the title bar names the conversation that is open. It adds no double. Each of its cases
 * lists the reads that Compact makes and fails on any other request.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { DestinationPresenter } from '../navigation/destinations';
import { navigate } from '../navigation/navigate';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

const scrollIntoViewDescriptor = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollIntoView');
const hoisted = vi.hoisted(() => ({ realChat: false, present: null as DestinationPresenter | null }));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(), getServerVoiceCatalogue: vi.fn(async () => null), setSpeechPlaybackHold: vi.fn(),
  speakResponse: vi.fn(), stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false, startListening: vi.fn() }));
vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../hooks/useCameraStream', () => ({ stopCameraStream: vi.fn() }));
vi.mock('../audio/voiceActivity', () => ({
  startVoiceActivity: vi.fn(),
  stopVoiceActivity: vi.fn(),
  subscribePcm: vi.fn(() => () => {}),
}));
vi.mock('../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: (state: unknown) => unknown) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../components/profile/ProfileChatTab', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../components/profile/ProfileChatTab')>();
  const { useDestinationPresenter } = await import('../navigation/presenterContext');
  const { NewChatModal } = await import('../components/chats/NewChatModal');
  const { useState } = await import('react');
  return {
    ProfileChatTab: (props: React.ComponentProps<typeof actual.ProfileChatTab>) => {
      // The probe of 6.9-6: the presenter this chat subtree gets from the context, and the in-room picker it mounts
      // (EmptyChatAddPeople and GroupChatHeader mount the same modal, seeded with the chat's agent).
      hoisted.present = useDestinationPresenter();
      const [roomPicker, setRoomPicker] = useState(false);
      return hoisted.realChat
        ? <actual.ProfileChatTab {...props} />
        : (
          <div data-testid="profile-chat-stub" data-agent-id={props.agentId} data-thread-id={props.threadId ?? ''}>
            <button type="button" data-testid="stub-room-picker" onClick={() => setRoomPicker(true)}>room</button>
            {roomPicker && <NewChatModal seedParticipantId={props.agentId} onClose={() => setRoomPicker(false)} />}
          </div>
        );
    },
  };
});
vi.mock('../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));

import CompactApp from '../CompactApp';

const HOME = window.location.href;
const DM = (agentId: string): string => `POST /api/agent/${agentId}/thread`;
const ROOMS = 'POST /api/threads';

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

/** A hydrated 1:1 for each agent, bound in threadIdByAgent: the presenter selects it with no request. */
function hydrateDms(...agentIds: string[]): void {
  useStore.setState({
    chatThreads: new Map(agentIds.map((id): [string, AD791aChatThreadView] => [`${id}-dm`, mkThread(`${id}-dm`, [id])])),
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
const conversation = (): HTMLElement => screen.getByTestId('compact-conversation');
const shown = () => ({ agent: conversation().getAttribute('data-agent-id'), thread: conversation().getAttribute('data-thread-id') });
const rendered = () => {
  const stub = screen.getByTestId('profile-chat-stub');
  return { agent: stub.getAttribute('data-agent-id'), thread: stub.getAttribute('data-thread-id') };
};
const quarters = () => {
  const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
  return { activeProfileAgent, activeProfileThreadId };
};
const NO_QUARTERS = { activeProfileAgent: null, activeProfileThreadId: null };
const crewControl = (): HTMLElement | null => document.getElementById('hxi-sidebar-crew');

/** Set the address the way a typed link or the tray's #compact would have: no event, no history entry. */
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

beforeEach(() => {
  hoisted.realChat = false;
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
  if (scrollIntoViewDescriptor) Object.defineProperty(Element.prototype, 'scrollIntoView', scrollIntoViewDescriptor);
  else Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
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

describe('CompactApp as a conversation shell (AD-1308 S3b)', () => {
  it("6.9-1 a crew link at boot opens that crew member's conversation once the roster arrives", async () => {
    const net = installNetwork({ [DM('alpha')]: () => answer(mkThread('alpha-dm', ['alpha'])) });
    linkTo('#compact&view=crew&agent=alpha');
    render(<CompactApp />);

    // No roster yet: nothing is shown, and nothing is asked.
    expect(shown()).toEqual({ agent: '', thread: '' });
    expect(net.count(DM('alpha'))).toBe(0);

    await act(async () => {
      useStore.setState({ agents: roster() });
      await tick();
    });
    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' }));
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(net.count(DM('alpha'))).toBe(1);
    expect(useStore.getState().threadIdByAgent.get('alpha')).toBe('alpha-dm');
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(true);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-2 a hashchange to another crew link switches the conversation', async () => {
    hydrateDms('alpha', 'beta');
    useStore.setState({ agents: roster() });
    const net = installNetwork();
    linkTo('#compact&view=crew&agent=alpha');
    const entries = window.history.length;
    render(<CompactApp />);
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });

    await hashChange('#compact&view=crew&agent=beta');
    expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' });
    expect(rendered()).toEqual({ agent: 'beta', thread: 'beta-dm' });

    // A link that opens nothing leaves the conversation alone, and no outcome writes the address.
    await hashChange('#compact&view=system');
    expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' });
    await hashChange('#compact&view=crew&agent=ghost');
    expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' });
    expect(window.location.hash).toBe('#compact&view=crew&agent=ghost');
    expect(window.history.length).toBe(entries);
    expect(net.posts()).toEqual([]);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-3 Crew, one crew member: the picker opens over the conversation, Start selects their 1:1, and the composer is focused', async () => {
    hoisted.realChat = true;
    Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
    hydrateDms('alpha');
    useStore.setState({ agents: roster() });
    const net = installNetwork();
    const user = userEvent.setup();
    render(<CompactApp />);
    await screen.findByPlaceholderText('Message...');
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });

    const picker = await openPicker(user);
    // Over the conversation: a layer of the row that holds the sidebar and the conversation, not of the conversation.
    expect(picker.parentElement).toBe(conversation().parentElement);
    expect(picker).toHaveStyle({ position: 'absolute' });
    expect(conversation()).not.toContainElement(picker);
    await pick(user, picker, 'Alpha');
    await start(user);

    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' });
    expect(net.posts()).toEqual([]);
    await waitFor(() => expect(screen.getByPlaceholderText('Message...')).toHaveFocus());
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-4 Crew, two crew members: createThread, then the room is the conversation', async () => {
    useStore.setState({ agents: roster() });
    const net = installNetwork({ [ROOMS]: () => answer(mkThread('room-ab', ['alpha', 'beta'], 'Alpha, Beta')) });
    const user = userEvent.setup();
    render(<CompactApp />);

    const picker = await openPicker(user);
    await pick(user, picker, 'Alpha');
    await pick(user, picker, 'Beta');
    await start(user);

    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'room-ab' }));
    expect(rendered()).toEqual({ agent: 'alpha', thread: 'room-ab' });
    expect(net.requests.filter((request) => request.key === ROOMS)).toEqual([
      { key: ROOMS, body: { title: 'Alpha, Beta', participants: ['alpha', 'beta'] } },
    ]);
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(useStore.getState().chatThreads.get('room-ab')?.participants).toEqual(['alpha', 'beta']);
    // A room is a conversation of its own: no agent's 1:1 slot is taken.
    expect(useStore.getState().threadIdByAgent.size).toBe(0);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-5 Cancel and Escape close the picker and focus returns to the Crew control', async () => {
    useStore.setState({ agents: roster() });
    installNetwork();
    const user = userEvent.setup();
    render(<CompactApp />);
    const before = shown();

    await openPicker(user);
    // The premise: focus moved into the picker, so what follows is the close's doing.
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();
    await user.click(screen.getByTestId('new-chat-cancel'));
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(crewControl()).not.toBeNull();
    expect(crewControl()).toHaveFocus();

    await openPicker(user);
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(crewControl()).toHaveFocus();
    expect(shown()).toEqual(before);

    // The phone-sized layout: the rail's control is the glyph button, the drawer's is CREW, and the id finds whichever is mounted.
    cleanup();
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(390);
    render(<CompactApp />);
    await user.click(screen.getByRole('button', { name: 'Expand sidebar' }));
    await user.click(within(screen.getByRole('dialog', { name: 'Thread navigation' })).getByTestId('sidebar-crew'));
    expect(screen.queryByRole('dialog', { name: 'Thread navigation' })).toBeNull();
    expect(screen.getByTestId('add-participant-filter')).toHaveFocus();
    await user.click(screen.getByTestId('new-chat-cancel'));
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(crewControl()).toHaveFocus();
    expect(crewControl()?.textContent).toBe('');
  });

  it("6.9-6 the room subtree receives Compact's presenter, not navigate", async () => {
    useStore.setState({ agents: roster() });
    const net = installNetwork({ [ROOMS]: () => answer(mkThread('room-ya', ['yeo', 'alpha'], 'Yeo, Alpha')) });
    const user = userEvent.setup();
    render(<CompactApp />);
    await screen.findByTestId('profile-chat-stub');

    // The probe ran inside the chat subtree, and it was not handed the full App's presenter.
    expect(hoisted.present).not.toBeNull();
    expect(hoisted.present).not.toBe(navigate);

    // The in-room picker of Yeo's chat, seeded with Yeo: a room made there is presented in the pane. navigate would have
    // opened the quarters (activeProfileThreadId) and left the pane on Yeo's chat.
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
    await user.click(screen.getByTestId('stub-room-picker'));
    const picker = await screen.findByTestId('new-chat-modal');
    expect(within(picker).getByTestId('new-chat-seed-yeo')).toBeInTheDocument();
    await pick(user, picker, 'Alpha');
    await start(user);

    await waitFor(() => expect(shown()).toEqual({ agent: 'yeo', thread: 'room-ya' }));
    expect(rendered()).toEqual({ agent: 'yeo', thread: 'room-ya' });
    expect(net.posts()).toEqual([ROOMS]);
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-7 activeProfileAgent and activeProfileThreadId stay null through a link, a Crew 1:1 and a Crew room', async () => {
    const net = installNetwork({
      [DM('alpha')]: () => answer(mkThread('alpha-dm', ['alpha'])),
      [DM('beta')]: () => answer(mkThread('beta-dm', ['beta'])),
      [ROOMS]: () => answer(mkThread('room-ab', ['alpha', 'beta'], 'Alpha, Beta')),
    });
    useStore.setState({ agents: roster() });
    linkTo('#compact&view=crew&agent=alpha');
    const user = userEvent.setup();
    render(<CompactApp />);

    // A link.
    await waitFor(() => expect(shown()).toEqual({ agent: 'alpha', thread: 'alpha-dm' }));
    expect(quarters()).toEqual(NO_QUARTERS);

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

    // The premise: every step went out through the presenter, so the nulls above are not an idle run.
    expect(net.posts()).toEqual([DM('alpha'), DM('beta'), ROOMS]);
  });

  it('6.9-8 a sidebar pick made while a Crew presentation is in flight wins', async () => {
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')]]),
    });
    const gate = held();
    const net = installNetwork({ [DM('alpha')]: gate.reply });
    const user = userEvent.setup();
    render(<CompactApp />);

    await pick(user, await openPicker(user), 'Alpha');
    await start(user);
    // In flight: the picker is gone, the request is out, nothing is selected yet.
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(net.count(DM('alpha'))).toBe(1);
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });

    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });

    // The late answer arrives and is read: it selects nothing and writes nothing.
    await act(async () => {
      gate.release(mkThread('alpha-dm', ['alpha']));
      await tick();
    });
    expect(gate.consumed()).toBe(true);
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(rendered()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(useStore.getState().activeThreadId).toBe('side-1');
    expect(useStore.getState().threadIdByAgent.has('alpha')).toBe(false);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(false);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-9 unmount aborts a Crew 1:1 in flight: after the held read resolves nothing is selected or hydrated', async () => {
    useStore.setState({ agents: roster() });
    const gate = held();
    const net = installNetwork({ [DM('alpha')]: gate.reply });
    const user = userEvent.setup();
    const { unmount } = render(<CompactApp />);

    await pick(user, await openPicker(user), 'Alpha');
    await start(user);
    // In flight: Alpha's 1:1 is not cached, so the read went out once and is held, and nothing is selected yet.
    expect(net.count(DM('alpha'))).toBe(1);
    expect(gate.consumed()).toBe(false);
    const selectedBefore = useStore.getState().activeThreadId;

    unmount();
    const focusedBefore = document.activeElement;
    await act(async () => {
      gate.release(mkThread('alpha-dm', ['alpha']));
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

  it('6.9-10 a group creation cancelled while pending does not replace a newer sidebar pick when its answer arrives, and the room is still hydrated', async () => {
    useStore.setState({
      agents: roster(),
      chatThreads: new Map([['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')]]),
    });
    const gate = held();
    const net = installNetwork({ [ROOMS]: gate.reply });
    const user = userEvent.setup();
    render(<CompactApp />);

    const picker = await openPicker(user);
    await pick(user, picker, 'Alpha');
    await pick(user, picker, 'Beta');
    await start(user);
    // The create request is out and held, and the modal is still mounted with its Cancel control.
    expect(net.count(ROOMS)).toBe(1);
    expect(screen.queryByTestId('new-chat-cancel')).not.toBeNull();
    await user.click(screen.getByTestId('new-chat-cancel'));
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    await user.click(screen.getByTestId('thread-row-side-1'));
    // The newer pick is shown, and focus is where the pick left it, not on the Crew control that Cancel focused.
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(crewControl()).not.toBeNull();
    const focused = document.activeElement;
    expect(focused).not.toBe(crewControl());
    expect(focused).toBe(screen.getByTestId('thread-row-side-1'));

    await act(async () => {
      gate.release(mkThread('room-ab', ['alpha', 'beta'], 'Alpha, Beta'));
      await tick();
    });
    // The answer is read: the room exists on the server, so the store says so, and nothing else moves.
    expect(gate.consumed()).toBe(true);
    expect(useStore.getState().chatThreads.get('room-ab')?.participants).toEqual(['alpha', 'beta']);
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(rendered()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(useStore.getState().activeThreadId).toBe('side-1');
    expect(document.activeElement).toBe(focused);
    expect(quarters()).toEqual(NO_QUARTERS);
    // The sidebar lists the room at once because it reads the store.
    expect(screen.queryByTestId('thread-row-room-ab')).not.toBeNull();
  });

  it('6.9-11 a boot link still waiting for the roster does not replace a later sidebar pick, and a later hashchange still presents', async () => {
    const net = installNetwork({
      [DM('alpha')]: () => answer(mkThread('alpha-dm', ['alpha'])),
      [DM('beta')]: () => answer(mkThread('beta-dm', ['beta'])),
    });
    useStore.setState({ chatThreads: new Map([['side-1', mkThread('side-1', ['beta'], 'Sidebar thread')]]) });
    linkTo('#compact&view=crew&agent=alpha');
    const user = userEvent.setup();
    render(<CompactApp />);
    // The link is waiting: no roster, nothing shown, nothing asked.
    expect(shown()).toEqual({ agent: '', thread: '' });
    expect(net.count(DM('alpha'))).toBe(0);

    await user.click(screen.getByTestId('thread-row-side-1'));
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    await act(async () => {
      useStore.setState({ agents: roster() });
      await tick();
    });
    await act(async () => { await tick(); });
    // The roster arrived (the link was decided) and the pick stays: nothing was asked for the link.
    expect(useStore.getState().agents.has('alpha')).toBe(true);
    expect(shown()).toEqual({ agent: 'beta', thread: 'side-1' });
    expect(net.posts()).toEqual([]);

    // A later hashchange is a new application: it presents.
    await hashChange('#compact&view=crew&agent=beta');
    await waitFor(() => expect(shown()).toEqual({ agent: 'beta', thread: 'beta-dm' }));
    expect(net.posts()).toEqual([DM('beta')]);
    expect(quarters()).toEqual(NO_QUARTERS);
  });

  it('6.9-12 a crew read still in flight when its default thread is deleted does not restore or select it', async () => {
    // alpha's default 1:1 is listed by the sidebar (hydrated) but not bound in threadIdByAgent: the crew presentation needs a read.
    useStore.setState({ agents: roster(), chatThreads: new Map([['alpha-dm', mkThread('alpha-dm', ['alpha'])]]), threadIdByAgent: new Map() });
    const gate = held();
    const net = installNetwork({
      [DM('alpha')]: gate.reply,
      'DELETE /api/threads/alpha-dm': () => answer({ deleted: true, thread_id: 'alpha-dm' }),
    });
    const user = userEvent.setup();
    render(<CompactApp />);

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
    expect(net.count('DELETE /api/threads/alpha-dm')).toBe(1);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(false);
    expect(gate.consumed()).toBe(false);

    await act(async () => { gate.release(mkThread('alpha-dm', ['alpha'])); await tick(); });
    expect(gate.consumed(), 'the late read was consumed').toBe(true);
    expect(useStore.getState().chatThreads.has('alpha-dm')).toBe(false);
    expect(useStore.getState().threadIdByAgent.has('alpha')).toBe(false);
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
  });
});

describe('BF-1207 the title bar names the conversation that is open', () => {
  /** The reads Compact makes here: the sidebar's two lists, the hearing state and the artifacts of an open thread. */
  const READS = /^GET \/api\/(?:(?:threads|projects)\?include_archived=false&limit=100|hearing\/state|artifacts\/thread\/[\w-]+\?limit=1001)$/;
  const surprises = (net: ReturnType<typeof installNetwork>): string[] =>
    net.requests.map((request) => request.key).filter((key) => !READS.test(key));

  const fullHxi = (): HTMLElement => screen.getByRole('button', { name: 'FULL HXI' });
  /** The dot and the title, beside the button. The dot has no text. */
  const lead = (): HTMLElement => fullHxi().previousElementSibling as HTMLElement;
  const title = (): string => lead().textContent ?? '';

  /** As the vessel sends them: a crew member has a role in displayName, and Yeo, who has no profile file, has none. */
  const bones = (callsign = 'Bones'): Agent => ({ ...mkAgent('bones', callsign), displayName: 'Diagnostician' });
  const aboard = (doctor: Agent = bones()): Map<string, Agent> => roster().set('bones', doctor);

  async function change(write: () => void): Promise<void> {
    await act(async () => { write(); await tick(); });
  }

  async function open(threads: AD791aChatThreadView[], agents: Map<string, Agent> = aboard()) {
    useStore.setState({
      agents,
      chatThreads: new Map(threads.map((thread): [string, AD791aChatThreadView] => [thread.id, thread])),
    });
    const net = installNetwork();
    await change(() => { render(<CompactApp />); });
    return net;
  }

  const choose = (threadId: string): Promise<void> =>
    change(() => { fireEvent.click(screen.getByTestId(`thread-row-${threadId}`)); });

  it('T-1 a picked crew member is named by callsign, Yeo again on his own thread, and a crew link names its member', async () => {
    useStore.setState({ threadIdByAgent: new Map([['bones', 'bones-dm']]) });
    const net = await open([mkThread('yeo-dm', ['yeo'], 'Morning brief'), mkThread('bones-dm', ['bones'], 'A headache')]);
    expect(shown(), 'premise: no thread is open').toEqual({ agent: 'yeo', thread: '' });
    expect(title()).toBe('Yeo');

    await choose('bones-dm');
    expect(shown(), "premise: the chat is Bones's").toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(title()).toBe('Bones');

    await choose('yeo-dm');
    expect(shown(), "premise: the chat is Yeo's").toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(title()).toBe('Yeo');

    await hashChange('#compact&view=crew&agent=bones');
    expect(shown(), 'premise: the link was followed').toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(title()).toBe('Bones');
    expect(surprises(net)).toEqual([]);
  });

  it('T-2 a room is named by its crew, without the Captain, and a name that he gave it wins', async () => {
    const named = { ...mkThread('named', ['alpha', 'bones', 'captain'], 'Launch Planning'), metadata: { title_locked: true } };
    const net = await open([mkThread('room', ['alpha', 'bones', 'captain'], 'Hello Alpha'), named]);

    await choose('room');
    expect(shown(), 'premise: the room is open').toEqual({ agent: 'alpha', thread: 'room' });
    expect(title()).toBe('Alpha, Bones');

    await choose('named');
    expect(shown(), 'premise: the named room is open').toEqual({ agent: 'alpha', thread: 'named' });
    expect(title()).toBe('Launch Planning');
    expect(surprises(net)).toEqual([]);
  });

  it('T-3 where the chat falls back to Yeo, so does the title: a thread without participants, and one the store does not hold', async () => {
    const log = { ...mkThread('log', [], 'Ship log'), metadata: { title_locked: true } };
    const net = await open([log]);

    await choose('log');
    expect(shown(), "premise: the chat is Yeo's").toEqual({ agent: 'yeo', thread: 'log' });
    expect(title()).toBe('Yeo');

    await change(() => { useStore.setState({ activeThreadId: 'gone' }); });
    expect(useStore.getState().chatThreads.has('gone'), 'premise: the store does not hold it').toBe(false);
    expect(shown(), "premise: the chat is Yeo's").toEqual({ agent: 'yeo', thread: 'gone' });
    expect(title()).toBe('Yeo');
    expect(surprises(net)).toEqual([]);
  });

  it('T-4 the title follows the roster, a callsign and the members while the same thread stays open', async () => {
    const net = await open([mkThread('bones-dm', ['bones'], 'A headache')], new Map());
    await choose('bones-dm');
    expect(shown(), 'premise: the thread is open, and nobody is aboard yet').toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(title()).toBe('A headache');

    await change(() => { useStore.setState({ agents: aboard() }); });
    expect(title()).toBe('Bones');
    await change(() => { useStore.setState({ agents: aboard(bones('McCoy')) }); });
    expect(title()).toBe('McCoy');
    await change(() => { useStore.getState().setChatThread(mkThread('bones-dm', ['bones', 'alpha'], 'A headache')); });
    expect(title()).toBe('McCoy, Alpha');
    expect(shown(), 'the same thread is open').toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(surprises(net)).toEqual([]);
  });

  it('T-5 a long title is one line cut with an ellipsis, with its whole text in title, and the dot and FULL HXI keep their size', async () => {
    const net = await open([mkThread('room', ['alpha', 'bones', 'beta'], 'Hello')]);
    await choose('room');
    expect(shown(), 'premise: the room is open').toEqual({ agent: 'alpha', thread: 'room' });
    expect(title()).toBe('Alpha, Bones, Beta');

    // jsdom has no layout: this pins the styles; the lab probe measures the pixels.
    const dot = lead().firstElementChild as HTMLElement;
    const label = lead().lastElementChild as HTMLElement;
    expect(label.getAttribute('title')).toBe('Alpha, Bones, Beta');
    expect(label.style.minWidth).toBe('0px');
    expect(label.style.overflow).toBe('hidden');
    expect(label.style.textOverflow).toBe('ellipsis');
    expect(label.style.whiteSpace).toBe('nowrap');
    expect(lead().style.minWidth).toBe('0px');
    expect(dot.style.flexShrink).toBe('0');
    expect(fullHxi().style.flexShrink).toBe('0');
    expect(surprises(net)).toEqual([]);
  });
});
