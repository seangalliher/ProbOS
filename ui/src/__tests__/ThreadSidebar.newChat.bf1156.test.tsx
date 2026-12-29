/** BF-1156 (#2034 F303): the sidebar's New chat sends one request at a time and says when it gave no chat. The sidebar, its
 * requests and the store are real, and so is the mobile shell of N-8, but for its chat, its socket and its settings. `fetch`
 * answers the planned creations and the lists that a sidebar reads when it mounts; any other request fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: (state: unknown) => unknown) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => null }));

import MobileShell from '../MobileShell';
import { ThreadSidebar } from '../components/sidebar/ThreadSidebar';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

type Layout = 'rail' | 'header' | 'drawer';
type Reply = () => Response | Promise<Response>;

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

const LISTS: Record<string, unknown> = {
  'GET /api/threads?include_archived=false&limit=100': { threads: [] },
  'GET /api/projects?include_archived=false&limit=100': { projects: [] },
};
const WHY = 'No new chat opened. Why?';
const REFUSED = 'The vessel refused to create the chat (503).';
const UNREADABLE = "The vessel's answer about the new chat could not be read. The chat may have been created.";
const YEO: Agent = {
  id: 'yeo', agentType: 'crew', callsign: 'Yeo', displayName: '', pool: 'bridge', state: 'active',
  confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
};

const thread = (id: string, title: string): AD791aChatThreadView => ({
  id, title, participants: ['yeo'], created_at: 1, last_active_at: 1, pinned: false, archived: false,
});
const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const refusal = (): Response => json({ detail: 'Chat thread store not available' }, 503);

const FAILURES: Array<{ name: string; reply: Reply; text: string }> = [
  { name: 'a refusal', reply: refusal, text: REFUSED },
  {
    name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
    text: 'Creating the chat got no answer from the vessel. The chat may still have been created.',
  },
  { name: 'not JSON', reply: () => new Response('<html></html>', { status: 200 }), text: UNREADABLE },
  { name: 'no id', reply: () => json({}), text: UNREADABLE },
];

/** The answers to the creations, in order. */
let replies: Reply[] = [];
let heldReplies: HeldReply[] = [];
/** What the creations asked for. */
let created: unknown[] = [];
/** The threads the shell was told to show. */
let opened: string[] = [];
let unexpected: string[] = [];

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key in LISTS) return json(LISTS[key]);
  if (key === 'POST /api/threads') {
    created.push(JSON.parse(String(init?.body)));
    const reply = replies.shift();
    if (reply) return reply();
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const value = await response;
      held.state = 'answered';
      return value;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

const sidebar = (): HTMLElement => screen.getByTestId('thread-sidebar');
const newChat = (): HTMLElement => screen.getByTestId('sidebar-new-chat');
const press = (): void => { fireEvent.click(newChat()); };
const status = (): HTMLElement => screen.getByTestId('sidebar-new-chat-status');
const toggle = (name: 'Expand sidebar' | 'Collapse sidebar'): HTMLElement => screen.getByRole('button', { name });
/** The status row stands in the sidebar itself, right after the block that holds Crew, and not inside that block. */
const underCrew = (): void => {
  expect(status().parentElement).toBe(sidebar());
  expect(status().previousElementSibling).toBe(screen.getByTestId('sidebar-crew').parentElement);
};
const says = (text: string): Promise<void> => waitFor(() => expect(status().textContent).toBe(text));
const free = (): Promise<void> => waitFor(() => expect(newChat()).not.toHaveAttribute('aria-busy'));
const inTheStore = (id: string): Promise<void> => (
  waitFor(() => expect(useStore.getState().chatThreads.has(id)).toBe(true))
);

/** The sidebar alone, in one of its layouts. A parent under 600 px makes the wide one a drawer. */
function mount(layout: Layout): void {
  if (layout === 'drawer') vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(390);
  render(
    <ThreadSidebar
      initialCollapsed={layout === 'rail'}
      onThreadSelected={(id) => { opened.push(id); }}
      onCrew={() => {}}
      activeThreadId={null}
    />,
  );
  if (layout === 'drawer') fireEvent.click(toggle('Expand sidebar'));
  expect(sidebar()).toHaveAttribute('data-collapsed', String(layout === 'rail'));
  if (layout !== 'rail') expect(sidebar()).toHaveAttribute('data-overlay', String(layout === 'drawer'));
}

beforeEach(() => {
  replies = [];
  heldReplies = [];
  created = [];
  opened = [];
  unexpected = [];
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useStore.setState({ agents: new Map([['yeo', YEO]]) });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open.
  for (const held of heldReplies) held.settle(refusal());
  await new Promise<void>((resolve) => { setTimeout(resolve, 0); });
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
});

describe('BF-1156: one creation at a time', () => {
  it.each<Layout>(['rail', 'header', 'drawer'])('N-1 [%s] a second press sends nothing, and the answer opens the chat once', async (layout) => {
    const held = hold();
    replies = [held.reply];
    mount(layout);
    expect(newChat()).toBeEnabled();

    press();
    expect(created).toEqual([{ title: 'Yeo', participants: ['yeo'] }]);
    expect(newChat()).toHaveAttribute('aria-busy', 'true');
    expect(newChat()).toBeEnabled();
    expect(newChat()).toHaveAttribute('title', 'Creating the new chat…');
    expect(newChat().style.opacity).toBe('0.4');
    expect(status().textContent).toBe('');

    press();
    expect(created).toHaveLength(1);
    expect(held.state).toBe('held');

    held.settle(json(thread('new-1', 'Yeo')));
    await inTheStore('new-1');
    await free();
    expect(opened).toEqual(['new-1']);
    expect(useStore.getState().activeThreadId).toBe('new-1');
    expect(useStore.getState().threadIdByAgent.get('yeo')).toBe('new-1');
    expect(newChat()).toHaveAttribute('title', 'New chat');
    expect(newChat().style.opacity).toBe('1');
    expect(status().textContent).toBe('');
    expect(sidebar()).toHaveAttribute('data-collapsed', String(layout !== 'header'));
    expect(created).toHaveLength(1);
  });

  it.each<Layout>(['header', 'drawer'])('N-6 [%s] a sidebar that is collapsed meanwhile stays busy and shows the failure', async (layout) => {
    const held = hold();
    replies = [held.reply];
    mount(layout);
    press();
    fireEvent.click(toggle('Collapse sidebar'));
    expect(sidebar()).toHaveAttribute('data-collapsed', 'true');
    expect(newChat()).toHaveAttribute('aria-busy', 'true');
    press();
    expect(created).toHaveLength(1);

    held.settle(refusal());
    await says(WHY);
    expect(newChat()).not.toHaveAttribute('aria-busy');
    fireEvent.click(screen.getByTestId('sidebar-new-chat-why'));
    expect(sidebar()).toHaveAttribute('data-collapsed', 'false');
    expect(status().textContent).toBe(REFUSED);
  });

  it('N-9 New chat is disabled when Yeo leaves the store', () => {
    mount('header');
    expect(newChat()).toBeEnabled();
    act(() => useStore.setState({ agents: new Map() }));
    expect(newChat()).toBeDisabled();
    press();
    expect(created).toEqual([]);
  });
});

describe('BF-1156: a creation that gives no chat', () => {
  it.each(FAILURES)('N-2 [$name] the header layout says why', async ({ reply, text }) => {
    replies = [reply];
    mount('header');
    press();
    expect(created).toHaveLength(1);

    await says(text);
    expect(status()).toHaveAttribute('role', 'status');
    underCrew();
    expect(status().compareDocumentPosition(screen.getByTestId('sidebar-search-input')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(newChat()).not.toHaveAttribute('aria-busy');
    expect(newChat()).toBeEnabled();
    expect(opened).toEqual([]);
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(useStore.getState().chatThreads.size).toBe(0);
  });

  it.each(FAILURES)('N-3 [$name] the rail says so, and its line leads to the reason', async ({ reply, text }) => {
    replies = [reply];
    mount('rail');
    press();
    await says(WHY);
    expect(status()).toHaveAttribute('role', 'status');
    underCrew();
    const why = screen.getByTestId('sidebar-new-chat-why');
    expect(why).toHaveAttribute('title', text);
    expect(opened).toEqual([]);

    fireEvent.click(why);
    expect(sidebar()).toHaveAttribute('data-collapsed', 'false');
    expect(status().textContent).toBe(text);
    expect(toggle('Collapse sidebar')).toHaveFocus();
    expect(created).toHaveLength(1);
  });

  it.each([
    { layout: 'rail', text: WHY },
    { layout: 'header', text: REFUSED },
  ] as const)('N-4 [$layout] the next press clears the text', async ({ layout, text }) => {
    const second = hold();
    replies = [refusal, second.reply];
    mount(layout);
    press();
    await says(text);

    press();
    expect(created).toHaveLength(2);
    expect(second.state).toBe('held');
    expect(status().textContent).toBe('');
  });

  it('N-5 a failure after a pick is still said, and the next pick clears it', async () => {
    const held = hold();
    replies = [held.reply];
    useStore.setState({ chatThreads: new Map([['old-1', thread('old-1', 'Old chat')]]) });
    mount('header');
    press();
    fireEvent.click(screen.getByTestId('thread-row-old-1'));
    held.settle(refusal());
    await says(REFUSED);

    fireEvent.click(screen.getByTestId('thread-row-old-1'));
    expect(status().textContent).toBe('');
    expect(opened).toEqual(['old-1', 'old-1']);
  });
});

describe('BF-1156: an answer that comes after the Captain moved on', () => {
  it('N-7 a thread picked meanwhile stays, and the new chat is in the list', async () => {
    const held = hold();
    replies = [held.reply];
    useStore.setState({ chatThreads: new Map([['old-1', thread('old-1', 'Old chat')]]) });
    mount('header');
    press();
    fireEvent.click(screen.getByTestId('thread-row-old-1'));
    expect(opened).toEqual(['old-1']);

    held.settle(json(thread('new-1', 'Yeo')));
    await inTheStore('new-1');
    expect(opened).toEqual(['old-1']);
    expect(useStore.getState().activeThreadId).toBe('old-1');
    expect(useStore.getState().threadIdByAgent.size).toBe(0);
    await free();
    expect(screen.getByTestId('thread-row-new-1')).toBeInTheDocument();
    expect(status().textContent).toBe('');
  });

  it('N-8 on a phone the mesh stays, and the new chat is in the list', async () => {
    const held = hold();
    replies = [held.reply];
    render(<MobileShell />);
    press();
    expect(held.state).toBe('held');
    fireEvent.click(screen.getByTestId('mobile-toggle-mesh'));
    expect(screen.queryByTestId('thread-sidebar')).toBeNull();

    held.settle(json(thread('new-1', 'Yeo')));
    await inTheStore('new-1');
    expect(screen.getByTestId('mobile-mesh')).toBeInTheDocument();
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(useStore.getState().threadIdByAgent.size).toBe(0);

    fireEvent.click(screen.getByTestId('mobile-toggle-chat'));
    expect(screen.getByTestId('thread-row-new-1')).toBeInTheDocument();
    expect(screen.getByTestId('mobile-conversation')).toHaveAttribute('data-thread-id', '');
    expect(newChat()).not.toHaveAttribute('aria-busy');
  });
});
