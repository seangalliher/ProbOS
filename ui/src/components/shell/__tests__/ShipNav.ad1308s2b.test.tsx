/**
 * AD-1308 S2b 6.2: the navigation band. The real stores are used and reset to their initial state after each case;
 * the width is set per case (and the original restored). `mountAt` sets it, renders the band and dispatches a resize as a
 * browser does; 6.2-12 sets the width and renders IntentSurface directly. CommercialOverlayBadge
 * is a marker so its mount count is observable. 6.2-12 renders the band inside the real IntentSurface, stubbing only what
 * hostPaths.ad1308s2.test.tsx stubs for it (fetch, speech output and input).
 */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { IntentSurface } from '../../IntentSurface';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ShipNav } from '../ShipNav';
import appSource from '../../../App.tsx?raw';

vi.mock('../../CommercialOverlayBadge', () => ({ default: () => <span data-testid="badge-marker" /> }));
vi.mock('../../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../../audio/speechInput', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/speechInput')>()),
  isSpeechRecognitionSupported: () => false,
  startListening: vi.fn(),
}));

const initialViewport = window.innerWidth;
const FIVE = ['Crew', 'Conversations', 'Work', 'Knowledge', 'Settings'];

const json = (body: unknown): Promise<Response> => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL): Promise<Response> => {
    const path = String(input);
    if (path === '/api/config/avatars-enabled') return json({ enabled: false });
    if (path === '/api/recreation/active') return json({ game: null });
    if (path.startsWith('/api/capability-requests')) return json({ view: 'actionable', requests: [] });
    if (path.startsWith('/api/skill-requests')) return json({ requests: [] });
    if (path === '/api/threads/summaries') return json({ summaries: {} });
    if (path.startsWith('/api/threads?')) return json({ threads: [] });
    return json([]);
  }));
}

const setWidth = (width: number): void => {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
};

function mountAt(width: number): HTMLElement {
  setWidth(width);
  render(<ShipNav />);
  act(() => { window.dispatchEvent(new Event('resize')); });
  const nav = screen.getByRole('navigation', { name: 'Ship navigation' });
  expect(window.innerWidth).toBe(width);
  return nav;
}

const names = (root: HTMLElement): Array<string | null> => within(root).getAllByRole('button').map((b) => b.getAttribute('aria-label') ?? b.textContent);

beforeEach(() => {
  stubFetch();
});

afterEach(() => {
  cleanup();
  useStore.getState().cancelPendingApprovals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  vi.unstubAllGlobals();
  setWidth(initialViewport);
});

describe('ShipNav (AD-1308 S2b)', () => {
  it('6.2-1 at 1440 a nav landmark named Ship navigation holds five buttons, in order', () => {
    const nav = mountAt(1440);
    expect(useStore.getState().mainViewer).toBe('canvas');
    expect(nav.tagName).toBe('NAV');
    expect(names(nav)).toEqual(FIVE);
  });

  it('6.2-2 the Conversations button has id hxi-conversations and data-testid crew-collab-pill, and opens Chats', async () => {
    const user = userEvent.setup();
    const nav = mountAt(1440);
    const button = within(nav).getByRole('button', { name: 'Conversations' });
    expect(button).toHaveAttribute('id', 'hxi-conversations');
    expect(button).toHaveAttribute('data-testid', 'crew-collab-pill');
    expect(screen.getAllByTestId('crew-collab-pill')).toHaveLength(1);
    expect(useStore.getState().chatsOpen).toBe(false);
    await user.click(button);
    expect(useStore.getState().chatsOpen).toBe(true);
  });

  it('6.2-3 the open destination has aria-current=page and the others none', () => {
    const nav = mountAt(1440);
    const current = (): string[] => within(nav).getAllByRole('button')
      .filter((b) => b.getAttribute('aria-current') === 'page').map((b) => b.textContent ?? '');
    expect(current()).toEqual([]);
    act(() => { useStore.setState({ chatsOpen: true }); });
    expect(current()).toEqual(['Conversations']);
    act(() => { useSettingsStore.setState({ open: true }); });
    expect(current()).toEqual(['Conversations', 'Settings']);
    expect(within(nav).getByRole('button', { name: 'Crew' })).not.toHaveAttribute('aria-current');
  });

  it('6.2-4 at 390 only Conversations and Navigate show; Navigate has aria-expanded=false', () => {
    const nav = mountAt(390);
    expect(names(nav)).toEqual(['Conversations', 'Navigate']);
    expect(within(nav).getByRole('button', { name: 'Navigate' })).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('list')).toBeNull();
    setWidth(1440);
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(names(nav)).toEqual(FIVE);

    // A list opened at 390 does not come back when the band narrows again.
    setWidth(390);
    act(() => { window.dispatchEvent(new Event('resize')); });
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('list')).toBeInTheDocument();
    setWidth(1440);
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(names(nav)).toEqual(FIVE);
    setWidth(390);
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(within(nav).getByRole('button', { name: 'Navigate' })).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('list')).toBeNull();
  });

  it('6.2-5 Navigate expands a list (aria-controls points at it) holding Crew, Work, Knowledge and Settings', async () => {
    const user = userEvent.setup();
    const nav = mountAt(390);
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });
    expect(toggle).not.toHaveAttribute('aria-controls');
    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    const list = document.getElementById(toggle.getAttribute('aria-controls') ?? '');
    expect(list).not.toBeNull();
    expect(list?.tagName).toBe('UL');
    expect(names(list as HTMLElement)).toEqual(['Crew', 'Work', 'Knowledge', 'Settings']);
  });

  it('6.2-6 choosing Crew from the list opens the roster and closes the list', async () => {
    const user = userEvent.setup();
    const nav = mountAt(390);
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });
    await user.click(toggle);
    expect(useStore.getState().crewManifestOpen).toBe(false);
    await user.click(within(screen.getByRole('list')).getByRole('button', { name: 'Crew' }));
    expect(useStore.getState().crewManifestOpen).toBe(true);
    expect(screen.queryByRole('list')).toBeNull();
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
  });

  it('6.2-7 Escape in the list closes it and focuses Navigate; the event is defaultPrevented', async () => {
    const user = userEvent.setup();
    const nav = mountAt(390);
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });
    await user.click(toggle);
    const item = within(screen.getByRole('list')).getByRole('button', { name: 'Work' });
    item.focus();
    expect(document.activeElement).toBe(item);
    // fireEvent returns false when a handler called preventDefault.
    expect(fireEvent.keyDown(item, { key: 'Escape' })).toBe(false);
    expect(screen.queryByRole('list')).toBeNull();
    expect(document.activeElement).toBe(toggle);

    await user.click(toggle);
    expect(screen.getByRole('list')).toBeInTheDocument();
    expect(fireEvent.keyDown(toggle, { key: 'Escape' })).toBe(false);
    expect(screen.queryByRole('list')).toBeNull();
    expect(document.activeElement).toBe(toggle);
  });

  it('6.2-8 a pointerdown outside the band closes the list', async () => {
    const user = userEvent.setup();
    const nav = mountAt(390);
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });
    await user.click(toggle);
    expect(screen.getByRole('list')).toBeInTheDocument();
    fireEvent.pointerDown(screen.getByRole('list'));
    expect(screen.getByRole('list')).toBeInTheDocument();
    fireEvent.pointerDown(document.body);
    expect(screen.queryByRole('list')).toBeNull();
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
  });

  it('6.2-9 off the canvas at 1440 the stage tabs render inside the nav, after the five items, and not fixed', () => {
    act(() => { useStore.setState({ mainViewer: 'system' }); });
    const nav = mountAt(1440);
    expect(names(nav)).toEqual([...FIVE, 'CANVAS', 'SYSTEM', 'WORK', 'BILLS']);
    const tab = within(nav).getByRole('button', { name: 'SYSTEM' });
    const tabs = tab.parentElement as HTMLElement;
    expect(nav.contains(tabs)).toBe(true);
    expect(tabs.style.position).not.toBe('fixed');
    expect(tabs.style.flexDirection).not.toBe('column');
  });

  it('6.2-10 off the canvas at 390 the stage tabs render inside the list under View', async () => {
    const user = userEvent.setup();
    act(() => { useStore.setState({ mainViewer: 'system' }); });
    const nav = mountAt(390);
    expect(names(nav)).toEqual(['Conversations', 'Navigate']);
    await user.click(within(nav).getByRole('button', { name: 'Navigate' }));
    const list = screen.getByRole('list');
    expect(within(list).getByText('View')).toBeInTheDocument();
    expect(names(list)).toEqual(['Crew', 'Work', 'Knowledge', 'Settings', 'CANVAS', 'SYSTEM', 'WORK', 'BILLS']);
    const tabs = within(list).getByRole('button', { name: 'SYSTEM' }).parentElement as HTMLElement;
    expect(tabs.style.position).not.toBe('fixed');
    expect(tabs.style.flexDirection).toBe('column');

    expect(useStore.getState().mainViewer).toBe('system');
    await user.click(within(list).getByRole('button', { name: 'WORK' }));
    expect(useStore.getState().mainViewer).toBe('work');
    expect(screen.queryByRole('list')).toBeNull();
    expect(within(nav).getByRole('button', { name: 'Navigate' })).toHaveAttribute('aria-expanded', 'false');
  });

  it('6.2-11 the badge slot renders inside the nav exactly once, and App no longer mounts it', () => {
    expect(appSource).not.toContain('CommercialOverlayBadge');
    const wide = mountAt(1440);
    expect(screen.getAllByTestId('badge-marker')).toHaveLength(1);
    expect(within(wide).getAllByTestId('badge-marker')).toHaveLength(1);
    cleanup();
    const narrow = mountAt(390);
    expect(screen.getAllByTestId('badge-marker')).toHaveLength(1);
    expect(within(narrow).getAllByTestId('badge-marker')).toHaveLength(1);
  });

  it('6.2-12 rendered inside IntentSurface, the band stays visible while the intent surface is active', async () => {
    const user = userEvent.setup();
    setWidth(390);
    render(<IntentSurface />);
    const nav = screen.getByRole('navigation', { name: 'Ship navigation' });
    expect(within(nav).getByRole('button', { name: 'Conversations' })).toHaveAttribute('id', 'hxi-conversations');
    expect(screen.queryByPlaceholderText('Ask ProbOS...')).toBeNull();

    await user.click(screen.getByText('Ask ProbOS...'));
    expect(await screen.findByPlaceholderText('Ask ProbOS...')).toBeInTheDocument();

    const after = screen.getByRole('navigation', { name: 'Ship navigation' });
    expect(after).toBe(nav);
    expect(within(after).getByRole('button', { name: 'Conversations' })).toHaveAttribute('data-testid', 'crew-collab-pill');
    expect(within(after).getByRole('button', { name: 'Navigate' })).toBeVisible();
  });

  it('6.2-13 the Kanban fallback still runs while Navigate is closed', () => {
    act(() => { useStore.setState({ mainViewer: 'kanban', missionControlTasks: [{ id: 'b1', status: 'working' }] as never }); });
    const nav = mountAt(390);
    expect(useStore.getState().missionControlTasks).toHaveLength(1);
    expect(screen.queryByRole('list')).toBeNull();
    expect(within(nav).getByRole('button', { name: 'Navigate' })).toHaveAttribute('aria-expanded', 'false');
    expect(useStore.getState().mainViewer).toBe('kanban');

    act(() => { useStore.setState({ missionControlTasks: [] }); });
    expect(useStore.getState().mainViewer).toBe('work');
    expect(screen.queryByRole('list')).toBeNull();
  });

  it('6.2-14 the Kanban fallback writes once when the band and a mounted switcher both see the builds go', () => {
    act(() => { useStore.setState({ mainViewer: 'kanban', missionControlTasks: [{ id: 'b1', status: 'working' }] as never }); });
    const nav = mountAt(1440);
    expect(within(nav).getByRole('button', { name: 'KANBAN' })).toBeInTheDocument();
    expect(useStore.getState().mainViewer).toBe('kanban');

    const seen: Array<[string, string]> = [];
    const stop = useStore.subscribe((state, prev) => { seen.push([prev.mainViewer, state.mainViewer]); });
    try {
      act(() => { useStore.setState({ missionControlTasks: [] }); });
    } finally {
      stop();
    }
    expect(useStore.getState().mainViewer).toBe('work');
    expect(seen.filter(([from, to]) => from === 'kanban' && to === 'work')).toHaveLength(1);
    expect(seen.filter(([from, to]) => from === 'work' && to === 'work')).toHaveLength(0);
  });
});
