/** AD-792 (Wave 195) vitest — right-click on a ThreadRow opens the
 * context menu; each menu item (Rename / Pin / Archive / Delete) fires
 * the correct API + store update. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react';
import { useStore } from '../store/useStore';
import { ThreadSidebar } from '../components/sidebar/ThreadSidebar';

interface FetchCall {
  url: string;
  method: string;
  body: unknown;
}

let fetchCalls: FetchCall[] = [];

function makeThread(id: string, overrides: Partial<{ pinned: boolean; archived: boolean; title: string }> = {}) {
  return {
    id,
    title: overrides.title ?? `Thread ${id}`,
    participants: ['yeo-id'],
    created_at: 1,
    last_active_at: Date.now() / 1000,
    pinned: overrides.pinned ?? false,
    archived: overrides.archived ?? false,
  };
}

function confirmDeleteOf(threadId: string): void {
  fireEvent.contextMenu(screen.getByTestId(`thread-row-${threadId}`));
  fireEvent.click(screen.getByTestId('ctx-delete'));
  fireEvent.click(screen.getByTestId('thread-delete-confirm-btn'));
}

/** The default 1:1 mapping of t1's agent and of another agent, and the group override that names t1. */
function seedReferencesToT1(): void {
  useStore.setState({
    threadIdByAgent: new Map([['yeo-id', 't1'], ['other-agent', 't2']]),
    activeProfileThreadId: 't1',
  });
}

beforeEach(() => {
  localStorage.clear();
  fetchCalls = [];
  useStore.setState({
    agents: new Map(),
    chatThreads: new Map([['t1', makeThread('t1', { title: 'Original title' })]]),
    activeThreadId: null,
    threadIdByAgent: new Map(),
  });
  global.fetch = vi.fn((url: any, init?: any) => {
    const u = String(url);
    const method = (init?.method || 'GET').toUpperCase();
    const body = init?.body ? JSON.parse(init.body) : null;
    fetchCalls.push({ url: u, method, body });
    if (u.includes('/api/threads') && method === 'PATCH') {
      return Promise.resolve({
        ok: true,
        json: async () => ({ ...makeThread('t1'), ...body }),
      }) as any;
    }
    if (u.includes('/api/threads/t1') && method === 'DELETE') {
      return Promise.resolve({ ok: true, json: async () => ({ deleted: true, thread_id: 't1' }) }) as any;
    }
    return Promise.resolve({ ok: true, json: async () => ({ threads: [] }) }) as any;
  });
});

afterEach(() => {
  cleanup();
  useStore.setState({ activeProfileThreadId: null, activeProfileAgent: null });
});

describe('ThreadSidebar context menu', () => {
  it('right-click opens the menu with all four items', () => {
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    fireEvent.contextMenu(screen.getByTestId('thread-row-t1'));
    expect(screen.getByTestId('thread-context-menu')).toBeInTheDocument();
    expect(screen.getByTestId('ctx-rename')).toBeInTheDocument();
    expect(screen.getByTestId('ctx-pin')).toBeInTheDocument();
    expect(screen.getByTestId('ctx-archive')).toBeInTheDocument();
    expect(screen.getByTestId('ctx-delete')).toBeInTheDocument();
  });

  it('Rename submits PATCH with title + title_locked: true (Wave 194 contract)', async () => {
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    fireEvent.contextMenu(screen.getByTestId('thread-row-t1'));
    fireEvent.click(screen.getByTestId('ctx-rename'));
    const input = screen.getByTestId('thread-rename-input-t1') as HTMLInputElement;
    fireEvent.change(input, { target: { value: 'Renamed thread' } });
    fireEvent.keyDown(input, { key: 'Enter' });
    await waitFor(() => {
      const patch = fetchCalls.find((c) => c.method === 'PATCH');
      expect(patch).toBeDefined();
      expect(patch!.url).toContain('/api/threads/t1');
      expect(patch!.body).toMatchObject({ title: 'Renamed thread', title_locked: true });
    });
  });

  it('Pin toggles PATCH {pinned: true} and re-sorts', async () => {
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    fireEvent.contextMenu(screen.getByTestId('thread-row-t1'));
    fireEvent.click(screen.getByTestId('ctx-pin'));
    await waitFor(() => {
      const patch = fetchCalls.find((c) => c.method === 'PATCH');
      expect(patch?.body).toMatchObject({ pinned: true });
    });
    // Optimistic update.
    expect(useStore.getState().chatThreads.get('t1')?.pinned).toBe(true);
  });

  it('Archive sends PATCH {archived: true} and removes the row from sections', async () => {
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    fireEvent.contextMenu(screen.getByTestId('thread-row-t1'));
    fireEvent.click(screen.getByTestId('ctx-archive'));
    await waitFor(() => {
      const patch = fetchCalls.find((c) => c.method === 'PATCH');
      expect(patch?.body).toMatchObject({ archived: true });
    });
    expect(useStore.getState().chatThreads.get('t1')?.archived).toBe(true);
    // Filtered out of recents.
    expect(screen.queryByText('Original title')).toBeNull();
  });

  it('Delete shows confirm modal then sends DELETE on confirm', async () => {
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    fireEvent.contextMenu(screen.getByTestId('thread-row-t1'));
    fireEvent.click(screen.getByTestId('ctx-delete'));
    expect(screen.getByTestId('thread-delete-confirm')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('thread-delete-confirm-btn'));
    await waitFor(() => {
      const del = fetchCalls.find((c) => c.method === 'DELETE');
      expect(del).toBeDefined();
      expect(del!.url).toContain('/api/threads/t1');
    });
    await waitFor(() => {
      expect(useStore.getState().chatThreads.has('t1')).toBe(false);
    });
  });

  it('a confirmed delete also drops the default mapping and the group override that name the deleted thread, and keeps the others', async () => {
    seedReferencesToT1();
    // The premises: both mappings are there and the override names the thread.
    expect(useStore.getState().threadIdByAgent.get('yeo-id')).toBe('t1');
    expect(useStore.getState().threadIdByAgent.get('other-agent')).toBe('t2');
    expect(useStore.getState().activeProfileThreadId).toBe('t1');
    const onThreadDeleted = vi.fn();
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} onThreadDeleted={onThreadDeleted} />);
    // Every state the store passes through: the thread gone with a reference to it left is a torn write.
    const torn: boolean[] = [];
    const stop = useStore.subscribe((state) => {
      torn.push(!state.chatThreads.has('t1') && (state.threadIdByAgent.get('yeo-id') === 't1' || state.activeProfileThreadId === 't1'));
    });
    try {
      confirmDeleteOf('t1');
      await waitFor(() => {
        expect(useStore.getState().chatThreads.has('t1')).toBe(false);
      });
    } finally {
      stop();
    }

    const state = useStore.getState();
    expect(state.threadIdByAgent.has('yeo-id')).toBe(false);
    expect(state.threadIdByAgent.get('other-agent')).toBe('t2');
    expect(state.activeProfileThreadId).toBeNull();
    // The premise of the check below: the delete's write was observed.
    expect(torn.length).toBeGreaterThan(0);
    expect(torn).not.toContain(true);
    expect(onThreadDeleted).toHaveBeenCalledTimes(1);
    expect(onThreadDeleted).toHaveBeenCalledWith('t1');
  });

  it('a refused delete changes nothing', async () => {
    seedReferencesToT1();
    const onThreadDeleted = vi.fn();
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} onThreadDeleted={onThreadDeleted} />);
    const accepting = global.fetch as any;
    global.fetch = vi.fn((url: any, init?: any) => {
      if (String(url).includes('/api/threads/t1') && (init?.method || 'GET').toUpperCase() === 'DELETE') {
        fetchCalls.push({ url: String(url), method: 'DELETE', body: null });
        return Promise.resolve({ ok: false, json: async () => ({}) }) as any;
      }
      return accepting(url, init);
    });
    confirmDeleteOf('t1');
    // The premise: the request went out and was refused. One macrotask lets the handler's continuation run.
    await waitFor(() => {
      expect(fetchCalls.some((call) => call.method === 'DELETE')).toBe(true);
    });
    await new Promise<void>((resolve) => setTimeout(resolve, 0));

    const state = useStore.getState();
    expect(state.chatThreads.has('t1')).toBe(true);
    expect([...state.threadIdByAgent]).toEqual([['yeo-id', 't1'], ['other-agent', 't2']]);
    expect(state.activeProfileThreadId).toBe('t1');
    expect(onThreadDeleted).not.toHaveBeenCalled();
  });

  it('a confirmed delete leaves a group override that names another thread alone', async () => {
    seedReferencesToT1();
    useStore.setState({ activeProfileThreadId: 't2' });
    expect(useStore.getState().threadIdByAgent.get('yeo-id')).toBe('t1');
    expect(useStore.getState().activeProfileThreadId).toBe('t2');
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    confirmDeleteOf('t1');
    await waitFor(() => {
      expect(useStore.getState().chatThreads.has('t1')).toBe(false);
    });

    const state = useStore.getState();
    expect(state.threadIdByAgent.has('yeo-id')).toBe(false);
    expect(state.activeProfileThreadId).toBe('t2');
  });

  it('a confirmed delete leaves the open profile agent alone', async () => {
    seedReferencesToT1();
    useStore.setState({ activeProfileAgent: 'yeo-id' });
    expect(useStore.getState().activeProfileAgent).toBe('yeo-id');
    expect(useStore.getState().activeProfileThreadId).toBe('t1');
    render(<ThreadSidebar onThreadSelected={() => {}} activeThreadId={null} />);
    confirmDeleteOf('t1');
    await waitFor(() => {
      expect(useStore.getState().chatThreads.has('t1')).toBe(false);
    });

    const state = useStore.getState();
    expect(state.activeProfileThreadId).toBeNull();
    expect(state.activeProfileAgent).toBe('yeo-id');
  });
});
