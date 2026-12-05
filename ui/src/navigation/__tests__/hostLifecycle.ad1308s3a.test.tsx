/**
 * AD-1308 S3a 6.10: the crossing of the band, the shell host and the lifecycle (S3a-D1, S3a-D3; section 8, "the host and two
 * lifecycles in one commit"). The real ShipNav, CrewRosterPanel, ChatsPanel and KnowledgeBrowserPanel, in the order App mounts
 * them, with installShellHost installed on the real stores as App.tsx installs it, and every opener a real click. Stubbed, and
 * nothing else: fetch (the crew manifest, presence and the records answer empty), the thread API (the list answers empty, the rest
 * answer nothing), the graph view, the badge, and the store's fetchPresence (the roster polls it while open). The store, innerWidth
 * and localStorage are put back after each case.
 */
import { act, cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../components/knowledge/RecordsGraphView', () => ({
  default: () => <div data-testid="mock-records-graph-view" />,
}));
vi.mock('../../components/CommercialOverlayBadge', () => ({ default: () => null }));
vi.mock('../../components/sidebar/threadApi', () => ({
  listThreads: vi.fn(),
  addParticipant: vi.fn(),
  getThread: vi.fn(),
  repairRoomSummaries: vi.fn(),
  createThread: vi.fn(),
}));

import ChatsPanel from '../../components/chats/ChatsPanel';
import CrewRosterPanel from '../../components/CrewRosterPanel';
import KnowledgeBrowserPanel from '../../components/KnowledgeBrowserPanel';
import { ShipNav } from '../../components/shell/ShipNav';
import { listThreads, repairRoomSummaries } from '../../components/sidebar/threadApi';
import { resetLessonsStoreForTests } from '../../store/useLessonsStore';
import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import { installShellHost } from '../host';

const initialViewport = window.innerWidth;
const stops: Array<() => void> = [];

const setWidth = (width: number): void => {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
};

function mountAt(width: number): HTMLElement {
  setWidth(width);
  render(<><ShipNav /><CrewRosterPanel /><KnowledgeBrowserPanel /></>);
  act(() => { window.dispatchEvent(new Event('resize')); });
  return screen.getByRole('navigation', { name: 'Ship navigation' });
}

function mountWithChatsAt(width: number): HTMLElement {
  setWidth(width);
  render(<><ShipNav /><ChatsPanel /><KnowledgeBrowserPanel /></>);
  act(() => { window.dispatchEvent(new Event('resize')); });
  return screen.getByRole('navigation', { name: 'Ship navigation' });
}

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let i = 0; i < localStorage.length; i += 1) {
    const key = localStorage.key(i);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

let storageBefore: Array<[string, string]> = [];

beforeEach(() => {
  storageBefore = snapshotStorage();
  localStorage.clear();
  resetLessonsStoreForTests();
  vi.mocked(listThreads).mockResolvedValue([]);
  vi.mocked(repairRoomSummaries).mockResolvedValue({ kind: 'success', summaries: {} });
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({ documents: [], manifest: [], presence: {} }), {
    status: 200, headers: { 'Content-Type': 'application/json' },
  }))));
  useStore.setState({
    crewManifestOpen: false,
    crewManifest: [],
    knowledgeBrowserOpen: false,
    chatsOpen: false,
    wardRoomOpen: false,
    bridgeOpen: false,
    activeProfileAgent: null,
    activeProfileThreadId: null,
    fetchPresence: vi.fn(async () => {}),
  });
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  stops.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => window.innerWidth }));
});

afterEach(() => {
  cleanup();
  while (stops.length > 0) stops.pop()?.();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  setWidth(initialViewport);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('the band, the shell host and the lifecycle (AD-1308 S3a)', () => {
  it("Crew then Knowledge from the band: the host closes the roster and focus is inside Ship's Records", async () => {
    const user = userEvent.setup();
    const band = mountAt(1440);

    await user.click(within(band).getByRole('button', { name: 'Crew' }));
    expect(useStore.getState().crewManifestOpen).toBe(true);
    expect(screen.getByTestId('crew-roster-panel')).toHaveFocus();

    // One click opens Records, and the host closes the roster in that same commit; the roster has no focus to give back.
    await user.click(within(band).getByRole('button', { name: 'Knowledge' }));

    expect(useStore.getState().crewManifestOpen).toBe(false);
    expect(screen.queryByTestId('crew-roster-panel')).toBeNull();
    expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
    const records = screen.getByTestId('knowledge-browser-panel');
    expect(records.contains(document.activeElement)).toBe(true);
  });

  it("at 1440, Escape in Ship's Records returns focus to the Knowledge item", async () => {
    const user = userEvent.setup();
    const band = mountAt(1440);
    const knowledge = within(band).getByRole('button', { name: 'Knowledge' });
    expect(knowledge).toHaveAttribute('id', 'hxi-nav-knowledge');

    await user.click(knowledge);
    expect(screen.getByTestId('knowledge-browser-panel')).toHaveFocus();
    await user.keyboard('{Escape}');

    expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
    expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();
    expect(knowledge).toHaveFocus();
  });

  it('at 390, Knowledge chosen in the Navigate list, then Escape: focus is on Navigate', async () => {
    const user = userEvent.setup();
    const band = mountAt(390);
    const toggle = within(band).getByRole('button', { name: 'Navigate' });
    expect(toggle).toHaveAttribute('id', 'hxi-nav-more');

    await user.click(toggle);
    await user.click(within(screen.getByRole('list')).getByRole('button', { name: 'Knowledge' }));

    // The list closed with the choice, so the item that opened Records is gone: Records has no opener to return to.
    expect(screen.queryByRole('list')).toBeNull();
    expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
    expect(screen.getByTestId('knowledge-browser-panel')).toHaveFocus();
    await user.keyboard('{Escape}');

    expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
    expect(toggle).toHaveFocus();
  });

  it('with Conversations open, at 390 and at 850, Knowledge chosen in the Navigate list, then Escape: focus is on Navigate', async () => {
    for (const width of [390, 850]) {
      const user = userEvent.setup();
      const band = mountWithChatsAt(width);
      const conversations = within(band).getByRole('button', { name: /Conversations/ });
      const toggle = within(band).getByRole('button', { name: 'Navigate' });

      await user.click(conversations);
      expect(useStore.getState().chatsOpen).toBe(true);
      expect(await screen.findByTestId('chats-panel')).toHaveFocus();
      expect(conversations.isConnected).toBe(true);

      await user.click(toggle);
      const item = within(screen.getByRole('list')).getByRole('button', { name: 'Knowledge' });
      await user.click(item);

      // The host closed Conversations in the commit that opened Records and removed the item that held focus: focus fell to
      // body, and Conversations, no longer the last to hold it, gives none back (its opener is still connected), so Records captures none.
      expect(useStore.getState().chatsOpen).toBe(false);
      expect(item.isConnected).toBe(false);
      expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
      expect(screen.getByTestId('knowledge-browser-panel')).toHaveFocus();
      await user.keyboard('{Escape}');

      expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
      expect(toggle).toHaveFocus();
      expect(conversations).not.toHaveFocus();
      cleanup();
    }
  });
});
