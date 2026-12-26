/** BF-1140 (#2034 F370): the three surfaces that rendered an agent's Markdown before the shared component, each through
 *  its real panel: a remote image is a link in a new tab, not an image. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../audio/voice', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../audio/voice')>();
  return { ...actual, speakResponse: vi.fn() };
});

import { IntentSurface } from '../components/IntentSurface';
import { ArtifactDrawer } from '../components/artifacts/ArtifactDrawer';
import { WardRoomThreadDetail } from '../components/wardroom/WardRoomThreadDetail';
import { useStore, type ArtifactView } from '../store/useStore';
import type { WardRoomThread } from '../store/types';

const REMOTE = 'https://evil.example/p.png?d=1';
const TEXT = `Look: **bold**\nnext ![chart](${REMOTE})`;

const ARTIFACT: ArtifactView = {
  id: 'bf1140-artifact', thread_id: 'bf1140-thread', name: 'doc.md', version: 1, content_hash: 'h',
  mime: 'text/markdown', size_bytes: 1, created_by: 'agent', created_at: 1, supersedes: null,
  _pinned_from_project: false,
};

const THREAD: WardRoomThread = {
  id: 'bf1140-ward', channel_id: 'bf1140-channel', author_id: 'agent-1', title: 'Report', body: TEXT, created_at: 0,
  last_activity: 0, pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 0,
  net_score: 0, author_callsign: 'Aria', channel_name: 'general', target_agent_id: 'agent-1',
};

function resetStore(): void {
  useStore.setState({
    chatHistory: [],
    wardRoomView: 'channels', wardRoomActiveChannel: null, wardRoomActiveThread: null, wardRoomThreadDetail: null,
    wardRoomDmChannels: [], wardRoomDmPending: null,
    activeThreadId: null, chatThreads: new Map(), artifactsByThread: new Map(), selectedArtifactId: null,
  });
}

/** The text is on screen, its image is not an `<img>`, and the link that stands for it opens in a new tab. */
async function expectSafeText(): Promise<HTMLElement> {
  expect((await screen.findByText('bold')).tagName).toBe('STRONG');
  expect(document.querySelectorAll('img[src*="evil.example"]')).toHaveLength(0);
  const link = screen.getByRole('link', { name: 'chart' });
  expect(link).toHaveAttribute('href', REMOTE);
  expect(link).toHaveAttribute('target', '_blank');
  return link.closest('p')!;
}

beforeEach(() => {
  localStorage.clear();
  resetStore();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith('/content')) {
      return {
        ok: true, status: 200,
        headers: { get: (key: string) => (key.toLowerCase() === 'content-type' ? 'text/markdown' : null) },
        blob: async () => new Blob([TEXT], { type: 'text/markdown' }),
      };
    }
    const body = url.includes('/artifacts')
      ? { thread_id: ARTIFACT.thread_id, artifacts: [ARTIFACT] }
      : { response: '', mentions: [], per_agent_replies: [] };
    return { ok: true, status: 200, json: async () => body, text: async () => JSON.stringify(body) };
  }));
});

afterEach(() => {
  cleanup();
  resetStore();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('BF-1140 the surfaces', () => {
  it('S-1 the main chat: an agent text is safe and keeps its line break, and his own stays as he typed it', async () => {
    useStore.setState({
      chatHistory: [
        { id: 'bf1140-1', role: 'agent', text: TEXT, timestamp: 1 },
        { id: 'bf1140-2', role: 'user', text: '**mine**', timestamp: 2 },
      ],
    });
    render(<IntentSurface />);
    fireEvent.click(screen.getByText(/Ask ProbOS/));

    expect((await expectSafeText()).querySelectorAll('br')).toHaveLength(1);
    expect(screen.getByText('**mine**')).toBeInTheDocument();
  });

  it('S-2 the first post of a Ward Room thread is safe', async () => {
    useStore.setState({ wardRoomActiveThread: THREAD.id, wardRoomThreadDetail: { thread: THREAD, posts: [] } });
    render(<WardRoomThreadDetail />);

    await expectSafeText();
  });

  it('S-3 a Markdown artifact is safe, and its line break flows', async () => {
    useStore.setState({
      activeThreadId: ARTIFACT.thread_id,
      chatThreads: new Map([[ARTIFACT.thread_id, {
        id: ARTIFACT.thread_id, title: 'T', participants: ['a'], created_at: 1, last_active_at: 1,
      }]]),
      artifactsByThread: new Map([[ARTIFACT.thread_id, [ARTIFACT]]]),
      selectedArtifactId: ARTIFACT.id,
      artifactDrawerCollapsed: false,
    });
    render(<ArtifactDrawer />);

    expect((await expectSafeText()).querySelectorAll('br')).toHaveLength(0);
  });
});
