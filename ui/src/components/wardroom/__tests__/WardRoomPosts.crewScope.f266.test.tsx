/** BF-1109 (#2034 F266): the Ward Room's posts carry the page's crew-scope token, and a refused channel reply or
 *  nested reply keeps the Captain's text and names the refusal on the thread it was raised on. Real
 *  WardRoomThreadDetail, WardRoomPostItem, crewScopeFetch and store; the network is the only double. */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { WardRoomThreadDetail } from '../WardRoomThreadDetail';
import { WardRoomPostItem } from '../WardRoomPostItem';
import { useStore } from '../../../store/useStore';
import type { WardRoomPost, WardRoomThread } from '../../../store/types';

const THREAD_A = 'f266-a';
const THREAD_B = 'f266-b';
const AGENT = 'f266-agent';
const TOKEN = 'tok-f266';
const TEXT = 'Status of the reactor drill?';
const TEXT_B = 'And the shuttle bay?';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';
const REFUSED_400 = 'The server refused this request (400). Nothing was sent.';
const NOTICE = 'wardroom-dm-policy-denial';
const REPLY_NOTICE = 'wardroom-reply-refusal';

type JsonValue = Record<string, unknown>;

/** What a post answers in the current case, unless its thread is `heldThread`. */
let postAnswer: { status: number; body: JsonValue };
/** Posts to this thread are held until `releasePost` answers them. */
let heldThread: string | null;
let pendingPost: ((response: Response) => void) | null;
/** The answers given to posts in the current case, in order. */
const postResponses: Response[] = [];

const POST: WardRoomPost = {
  id: 'f266-post', thread_id: THREAD_A, parent_id: null, author_id: AGENT, body: 'Drill complete.', created_at: 0,
  edited_at: null, deleted: false, delete_reason: '', deleted_by: '', net_score: 0, author_callsign: 'Aria',
};

function answer(status: number, body: JsonValue): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn(() => Promise.resolve(JSON.parse(serialised))),
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}

function threadOf(id: string): WardRoomThread {
  return {
    id, channel_id: 'f266-channel', author_id: 'captain', title: id, body: '', created_at: 0, last_activity: 0,
    pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 0, net_score: 0,
    author_callsign: 'Captain', channel_name: 'general', target_agent_id: AGENT,
  };
}

/** The posts made to `threadId`, in order, with their headers read through `Headers`. */
function posts(threadId: string): Array<{ body: JsonValue; headers: Headers }> {
  return vi.mocked(globalThis.fetch).mock.calls
    .filter(([input, init]) => String(input) === `/api/wardroom/threads/${threadId}/posts` && init?.method === 'POST')
    .map(([, init]) => ({ body: JSON.parse(String(init?.body)) as JsonValue, headers: new Headers(init?.headers) }));
}

/** How many times `threadId`'s detail was read (after a post, the open thread is read again). */
function detailReads(threadId: string): number {
  return vi.mocked(globalThis.fetch).mock.calls
    .filter(([input, init]) => String(input) === `/api/wardroom/threads/${threadId}` && (init?.method ?? 'GET') === 'GET')
    .length;
}

function releasePost(response: Response): void {
  const resolve = pendingPost;
  pendingPost = null;
  resolve?.(response);
}

function seedChannel(threadId: string): void {
  useStore.setState({
    wardRoomView: 'channels',
    wardRoomActiveChannel: 'f266-channel',
    wardRoomActiveThread: threadId,
    wardRoomThreadDetail: { thread: threadOf(threadId), posts: [] },
    wardRoomDmChannels: [],
    wardRoomDmPending: null,
  });
}

function seedDm(): void {
  useStore.setState({
    wardRoomView: 'dm-detail',
    wardRoomActiveChannel: 'f266-dm',
    wardRoomActiveThread: THREAD_A,
    wardRoomThreadDetail: { thread: threadOf(THREAD_A), posts: [] },
    wardRoomDmChannels: [{
      channel: { id: 'f266-dm', name: 'dm-captain-f266', description: '', created_at: 0 },
      latest_thread: null, thread_count: 1, target_agent_id: AGENT,
    }],
    wardRoomDmPending: null,
  });
}

function composer(): HTMLInputElement | HTMLTextAreaElement {
  return screen.getByPlaceholderText('Reply...') as HTMLInputElement | HTMLTextAreaElement;
}

function typeAndEnter(text: string): void {
  fireEvent.change(composer(), { target: { value: text } });
  fireEvent.keyDown(composer(), { key: 'Enter' });
}

function openNestedReply(): void {
  seedChannel(THREAD_A); // BF-1142: a thread is read again after a reply (N4) only while it is the open one
  render(<WardRoomPostItem post={POST} threadId={THREAD_A} depth={0} />);
  fireEvent.click(screen.getByText('Reply'));
}

async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 40; i += 1) await Promise.resolve(); });
}

beforeEach(() => {
  postAnswer = { status: 200, body: { id: 'srv-post' } };
  heldThread = null;
  pendingPost = null;
  postResponses.length = 0;
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const post = /^\/api\/wardroom\/threads\/([^/]+)\/posts$/.exec(url);
    if (post !== null && method === 'POST') {
      if (post[1] === heldThread) return new Promise<Response>((resolve) => { pendingPost = resolve; });
      const response = answer(postAnswer.status, postAnswer.body);
      postResponses.push(response);
      return Promise.resolve(response);
    }
    const detail = /^\/api\/wardroom\/threads\/([^/]+)$/.exec(url);
    if (detail !== null && method === 'GET') {
      return Promise.resolve(answer(200, { thread: threadOf(detail[1]), posts: [] }));
    }
    if (url === `/api/agent/${AGENT}/chat` && method === 'POST') {
      return Promise.resolve(answer(200, { response: 'Acknowledged.' }));
    }
    if (url === '/api/chat/attachments/multipart' && method === 'POST') {
      return Promise.resolve(answer(200, { attachment_id: 'f266-att', mime: 'image/png' }));
    }
    return Promise.resolve(answer(200, {}));
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  window.history.replaceState({}, '', '/');
  useStore.setState({
    wardRoomView: 'channels', wardRoomActiveChannel: null, wardRoomActiveThread: null,
    wardRoomThreadDetail: null, wardRoomDmChannels: [], wardRoomDmPending: null, composerDrafts: new Map(),
  });
});

describe('BF-1109 the channel reply carries the page\'s crew-scope token; a refusal keeps the text and is named on its thread', () => {
  it('C1 the channel reply carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toMatchObject({ author_id: 'captain', body: TEXT });
    expect(posts(THREAD_A)[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('C2 with no token in the page the channel reply carries only its Content-Type and today\'s body', async () => {
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toEqual({ author_id: 'captain', body: TEXT, author_callsign: 'Captain' });
    expect([...posts(THREAD_A)[0].headers.keys()]).toEqual(['content-type']);
  });

  it('C3 a crew-scope 401 names what to do above the composer, keeps the text, and an accepted retry clears it', async () => {
    postAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REQUIRED);
    expect(composer().value).toBe(TEXT);

    postAnswer = { status: 200, body: { id: 'srv-post' } };
    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(2));
    await flush();

    expect(screen.queryByTestId(NOTICE)).toBeNull();
    expect(composer().value).toBe('');
  });

  it('C4 a 403 crew_scope_token_unavailable says the token cannot be read and keeps the text', async () => {
    postAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(UNAVAILABLE);
    expect(composer().value).toBe(TEXT);
  });

  it('C5 another 4xx keeps BF-812\'s text and the Captain\'s text, and its body is not read', async () => {
    postAnswer = { status: 400, body: { detail: 'Thread is locked' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(postResponses).toHaveLength(1);
    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REFUSED_400);
    expect(composer().value).toBe(TEXT);
    expect(postResponses[0].json).not.toHaveBeenCalled();
  });

  // BF-1143 (#2034 F279): this case pinned the defect ("no notice, the text cleared"): a 500 took his words with no line.
  it('C6 a 500 keeps the Captain\'s text, gives the vessel\'s words, and the thread is read again', async () => {
    postAnswer = { status: 500, body: { detail: 'internal_error' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await waitFor(() => expect(detailReads(THREAD_A)).toBe(1));
    expect(screen.queryByTestId(NOTICE)?.textContent).toBe('The vessel answered with an error (status 500): internal_error');
    expect(composer().value).toBe(TEXT);
  });

  it('K1 each thread keeps its own notice; a late refusal neither moves the view nor fills another thread\'s composer', async () => {
    heldThread = THREAD_A;
    postAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);
    try {
      typeAndEnter(TEXT);
      await waitFor(() => expect(pendingPost).not.toBeNull());
      await act(async () => { seedChannel(THREAD_B); });
      expect(composer().value).toBe('');

      typeAndEnter(TEXT_B);
      await waitFor(() => expect(posts(THREAD_B)).toHaveLength(1));
      await flush();
      expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REQUIRED);
      expect(composer().value).toBe(TEXT_B);
      fireEvent.change(composer(), { target: { value: '' } });

      await act(async () => {
        releasePost(answer(403, { detail: 'crew_scope_token_unavailable' }));
      });
      await flush();

      expect(useStore.getState().wardRoomActiveThread).toBe(THREAD_B);
      expect(detailReads(THREAD_A)).toBe(0);
      expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REQUIRED);
      expect(composer().value).toBe('');

      await act(async () => { seedChannel(THREAD_A); });

      expect(screen.queryByTestId(NOTICE)?.textContent).toBe(UNAVAILABLE);
    } finally {
      releasePost(answer(200, {}));
    }
  });

  it('C7 a notice outside a DM shows none of the DM\'s staged attachments or its upload error', async () => {
    postAnswer = { status: 400, body: { detail: 'Thread is locked' } };
    seedDm();
    render(<WardRoomThreadDetail />);
    const picker = document.querySelector('input[type="file"]') as HTMLInputElement;
    expect(picker).not.toBeNull();
    const oversized = new File(['x'], 'big.png', { type: 'image/png' });
    Object.defineProperty(oversized, 'size', { value: 10 * 1024 * 1024 + 1 });
    Object.defineProperty(picker, 'files', {
      value: [new File(['x'], 'drill.png', { type: 'image/png' }), oversized], configurable: true,
    });
    fireEvent.change(picker);
    await waitFor(() => expect(screen.queryByText(/^Too large: big\.png/)).not.toBeNull());
    expect(screen.queryByText('drill.png')).not.toBeNull();

    await act(async () => { useStore.getState().setWardRoomView('channels'); });
    expect(screen.queryByTestId('wardroom-dm-attach-button')).toBeNull();

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(posts(THREAD_A)[0].body).toEqual({ author_id: 'captain', body: TEXT, author_callsign: 'Captain' });
    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REFUSED_400);
    expect(screen.queryByText('drill.png')).toBeNull();
    expect(screen.queryByText(/^Too large: big\.png/)).toBeNull();
  });
});

describe('BF-1109 the DM\'s two thread copies carry the page\'s crew-scope token', () => {
  it('D1 both copies of the DM dual-write carry the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedDm();
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(2));
    expect(posts(THREAD_A).map((post) => post.body.author_id)).toEqual(['captain', AGENT]);
    expect(posts(THREAD_A).map((post) => post.headers.get('Authorization'))).toEqual([`Bearer ${TOKEN}`, `Bearer ${TOKEN}`]);
  });

  it('D2 with no token in the page both copies carry only their Content-Type and today\'s bodies', async () => {
    seedDm();
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(2));
    expect(posts(THREAD_A).map((post) => post.body)).toEqual([
      { author_id: 'captain', body: TEXT, author_callsign: 'Captain' },
      { author_id: AGENT, body: 'Acknowledged.' },
    ]);
    expect(posts(THREAD_A).map((post) => [...post.headers.keys()])).toEqual([['content-type'], ['content-type']]);
  });
});

describe('BF-1109 the nested reply carries the page\'s crew-scope token; a refusal keeps it open with its text', () => {
  it('N1 the nested reply carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    openNestedReply();

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toMatchObject({ author_id: 'captain', body: TEXT, parent_id: POST.id });
    expect(posts(THREAD_A)[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('N2 with no token in the page the nested reply carries only its Content-Type and today\'s body', async () => {
    openNestedReply();

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toEqual({
      author_id: 'captain', body: TEXT, parent_id: POST.id, author_callsign: 'Captain',
    });
    expect([...posts(THREAD_A)[0].headers.keys()]).toEqual(['content-type']);
  });

  it('N3 a crew-scope 401 keeps the nested reply open with its text and names what to do below it', async () => {
    postAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    openNestedReply();

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(screen.queryByTestId(REPLY_NOTICE)?.textContent).toBe(REQUIRED);
    expect(composer().value).toBe(TEXT);
  });

  it('N4 an accepted nested reply closes its input and reads the thread again, as today', async () => {
    openNestedReply();

    typeAndEnter(TEXT);

    await waitFor(() => expect(detailReads(THREAD_A)).toBe(1));
    expect(screen.queryByPlaceholderText('Reply...')).toBeNull();
    expect(screen.queryByTestId(REPLY_NOTICE)).toBeNull();
  });
});
