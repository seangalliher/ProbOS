/* ProbOS HXI -- the Crew control of ThreadSidebar (AD-1308 slice 3b, 6.7)
 *
 * The shell opts in with `onCrew`; without it the sidebar is the one slices 1a to 2c shipped. The control is one button
 * in either layout, named "Talk to a crew member" and carrying the id `hxi-sidebar-crew`, so a shell can return focus
 * to it by id whichever layout is mounted. The harness is ThreadSidebar.collapse.test.tsx's: the real store, a fetch
 * stub, and the clientWidth stub that makes the sidebar the narrow rail. The store, localStorage and fetch are put back
 * after each case.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { SIDEBAR_CREW_ID, ThreadSidebar } from '../components/sidebar/ThreadSidebar';
import { useStore } from '../store/useStore';

const CREW_NAME = 'Talk to a crew member';
const CREW_ID = 'hxi-sidebar-crew';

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

const crewButtons = (): HTMLElement[] => screen.queryAllByRole('button', { name: CREW_NAME });

beforeEach(() => {
  storeBefore = useStore.getState();
  storageBefore = snapshotStorage();
  localStorage.clear();
  useStore.setState({ agents: new Map(), chatThreads: new Map(), activeThreadId: null, threadIdByAgent: new Map() });
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ threads: [] }) })));
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useStore.setState({
    agents: storeBefore.agents,
    chatThreads: storeBefore.chatThreads,
    activeThreadId: storeBefore.activeThreadId,
    threadIdByAgent: storeBefore.threadIdByAgent,
  });
  restoreStorage(storageBefore);
});

describe('ThreadSidebar Crew control (AD-1308 S3b)', () => {
  it('6.7-1 without onCrew there is no Crew control, expanded or collapsed', () => {
    for (const collapsed of [false, true]) {
      const layout = collapsed ? 'collapsed' : 'expanded';

      // The premise: the same layout with onCrew has the control, so the absence below is the prop's doing.
      const withCrew = render(
        <ThreadSidebar initialCollapsed={collapsed} onThreadSelected={() => {}} activeThreadId={null} onCrew={() => {}} />,
      );
      expect(screen.getByTestId('thread-sidebar'), layout).toHaveAttribute('data-collapsed', String(collapsed));
      expect(crewButtons(), `${layout} with onCrew`).toHaveLength(1);
      withCrew.unmount();

      render(<ThreadSidebar initialCollapsed={collapsed} onThreadSelected={() => {}} activeThreadId={null} />);
      expect(screen.getByTestId('thread-sidebar'), layout).toHaveAttribute('data-collapsed', String(collapsed));
      expect(crewButtons(), layout).toHaveLength(0);
      expect(screen.queryByTestId('sidebar-crew'), layout).toBeNull();
      expect(document.getElementById(CREW_ID), layout).toBeNull();
      expect(screen.getByTestId('sidebar-new-chat'), `${layout}: the rest of the header is there`).toBeInTheDocument();
      cleanup();
    }
  });

  it('6.7-2 expanded: a button named Talk to a crew member, id hxi-sidebar-crew, minimum 24 px, showing CREW; click and Enter call onCrew once each', async () => {
    const onCrew = vi.fn();
    const user = userEvent.setup();
    render(<ThreadSidebar initialCollapsed={false} onThreadSelected={() => {}} activeThreadId={null} onCrew={onCrew} />);
    expect(screen.getByTestId('thread-sidebar')).toHaveAttribute('data-collapsed', 'false');

    const crew = screen.getByRole('button', { name: CREW_NAME });
    expect(SIDEBAR_CREW_ID).toBe(CREW_ID);
    expect(crew).toHaveAttribute('id', CREW_ID);
    expect(crew).toHaveAttribute('data-testid', 'sidebar-crew');
    expect(crew).toHaveAttribute('title', CREW_NAME);
    expect(crew.textContent).toBe('CREW');
    expect(crew).toHaveStyle({ minWidth: '24px', minHeight: '24px' });
    // After NEW in the header, so it is next in the tab order.
    expect(screen.getByTestId('sidebar-new-chat').compareDocumentPosition(crew) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(onCrew).not.toHaveBeenCalled();

    await user.click(crew);
    expect(onCrew).toHaveBeenCalledTimes(1);
    // The shell is asked, not handed the click event.
    expect(onCrew.mock.calls[0]).toEqual([]);

    crew.focus();
    expect(crew).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(onCrew).toHaveBeenCalledTimes(2);
    expect(onCrew.mock.calls[1]).toEqual([]);
  });

  it('6.7-3 collapsed rail: the same name and id, glyph only, calls onCrew', async () => {
    const onCrew = vi.fn();
    const user = userEvent.setup();
    render(<ThreadSidebar initialCollapsed onThreadSelected={() => {}} activeThreadId={null} onCrew={onCrew} />);
    expect(screen.getByTestId('thread-sidebar')).toHaveAttribute('data-collapsed', 'true');

    const crew = screen.getByRole('button', { name: CREW_NAME });
    expect(crew).toHaveAttribute('id', CREW_ID);
    expect(crew).toHaveAttribute('data-testid', 'sidebar-crew');
    expect(crew).toHaveAttribute('title', CREW_NAME);
    expect(crew.textContent).toBe('');
    expect(crew.querySelector('svg')).not.toBeNull();
    expect(crew).toHaveStyle({ minWidth: '24px', minHeight: '24px' });
    expect(screen.getByTestId('sidebar-new-chat').compareDocumentPosition(crew) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(onCrew).not.toHaveBeenCalled();

    await user.click(crew);
    expect(onCrew).toHaveBeenCalledTimes(1);
    expect(onCrew.mock.calls[0]).toEqual([]);
  });

  it("6.7-4 narrow drawer open: Crew closes the drawer, then calls onCrew; the rail's Crew control is then in the document by id", async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(390);
    const onCrew = vi.fn();
    const user = userEvent.setup();
    render(<ThreadSidebar initialCollapsed={false} onThreadSelected={() => {}} activeThreadId={null} onCrew={onCrew} />);
    // A 390 px parent makes the sidebar the rail, and the rail's toggle opens the drawer.
    expect(screen.getByTestId('thread-sidebar')).toHaveAttribute('data-collapsed', 'true');
    await user.click(screen.getByRole('button', { name: 'Expand sidebar' }));
    const drawer = screen.getByRole('dialog', { name: 'Thread navigation' });
    const inDrawer = within(drawer).getByRole('button', { name: CREW_NAME });
    expect(inDrawer.textContent).toBe('CREW');
    expect(onCrew).not.toHaveBeenCalled();

    await user.click(inDrawer);
    expect(onCrew).toHaveBeenCalledTimes(1);
    expect(onCrew.mock.calls[0]).toEqual([]);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(inDrawer).not.toBeInTheDocument();

    const onRail = document.getElementById(CREW_ID);
    expect(onRail).not.toBeNull();
    expect(onRail).toBe(screen.getByRole('button', { name: CREW_NAME }));
    expect(screen.getByTestId('thread-sidebar')).toHaveAttribute('data-collapsed', 'true');
    expect(onRail?.textContent).toBe('');
  });
});
