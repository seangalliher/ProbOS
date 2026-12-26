/** AD-1202, the safe rich content slice (#1142, #2034 F3): the replies of a Ward Room thread keep their lines and lists,
 *  and load no remote image. The real thread view, posts and store; the network is the only double. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { WardRoomThreadDetail } from '../WardRoomThreadDetail';
import { useStore } from '../../../store/useStore';
import type { WardRoomPost, WardRoomThread } from '../../../store/types';

const THREAD_ID = 'ad1202-thread';
const REMOTE = 'https://evil.example/p.png?d=1';

const THREAD: WardRoomThread = {
  id: THREAD_ID, channel_id: 'ad1202-channel', author_id: 'agent-1', title: 'Report', body: '', created_at: 0,
  last_activity: 0, pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 3,
  net_score: 0, author_callsign: 'Aria', channel_name: 'general', target_agent_id: 'agent-1',
};

function post(id: string, over: Partial<WardRoomPost>): WardRoomPost {
  return {
    id, thread_id: THREAD_ID, parent_id: null, author_id: 'agent-1', body: '', created_at: 0, edited_at: null,
    deleted: false, delete_reason: '', deleted_by: '', net_score: 0, author_callsign: 'Aria', ...over,
  };
}

const POSTS: WardRoomPost[] = [
  post('p1', {
    body: 'First line\nSecond line\n\n- hull\n- reactor', created_at: 1,
    children: [post('p2', { parent_id: 'p1', body: `![chart](${REMOTE})`, created_at: 2 })],
  }),
  post('p3', { author_id: 'captain', author_callsign: 'Captain', body: '**mine**', created_at: 3 }),
];

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}), text: async () => '{}' })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({
    wardRoomView: 'channels', wardRoomActiveChannel: null, wardRoomActiveThread: null, wardRoomThreadDetail: null,
    wardRoomDmChannels: [], wardRoomDmPending: null,
  });
});

describe('AD-1202 safe rich content in Ward Room replies', () => {
  it.each(['channels', 'dm-detail'] as const)('W-1 replies keep lines and lists, load no image, and his own is formatted: %s', (view) => {
    useStore.setState({
      wardRoomView: view, wardRoomActiveChannel: 'ad1202-channel', wardRoomActiveThread: THREAD_ID,
      wardRoomThreadDetail: { thread: THREAD, posts: POSTS }, wardRoomDmChannels: [], wardRoomDmPending: null,
    });
    render(<WardRoomThreadDetail />);

    expect(screen.getByText(/First line/).querySelectorAll('br')).toHaveLength(1);
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(document.querySelectorAll('img[src*="evil.example"]')).toHaveLength(0);
    expect(screen.getByRole('link', { name: 'chart' })).toHaveAttribute('target', '_blank');
    expect(screen.getByText('mine').tagName).toBe('STRONG');
  });
});
