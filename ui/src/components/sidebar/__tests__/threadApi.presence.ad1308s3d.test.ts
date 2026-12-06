/* ProbOS HXI — the presence read (AD-1308 slice 3d, 6.1)
 *
 * readThreadPresence tells a thread the server does not have (404) from one it could not be asked about. `fetch` is
 * a stub that answers as the real one does: a status and a body, a rejection, or an abort when its signal aborts.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import { getThread, readThreadPresence } from '../threadApi';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const sampleThread = {
  id: 't1',
  title: 'Bridge crew',
  participants: ['captain', 'a1'],
  created_at: 0,
  last_active_at: 0,
};

function response(body: unknown, status = 200): Response {
  return { ok: status >= 200 && status < 300, status, json: async () => body } as Response;
}

function unparsable(status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.reject(new SyntaxError('Unexpected token < in JSON at position 0')),
  } as Response;
}

/** A fetch that honours its signal, as the real one does: it rejects with an AbortError when the signal aborts. */
function honouringFetch() {
  return vi.fn((_url: string, init?: RequestInit) => new Promise<Response>((_resolve, reject) => {
    const abort = (): void => reject(new DOMException('The operation was aborted.', 'AbortError'));
    if (init?.signal?.aborted) abort();
    else init?.signal?.addEventListener('abort', abort);
  }));
}

describe('readThreadPresence', () => {
  it('6.1-1 a 200 with the same id and a participant list is found, with the thread; one GET to /api/threads/<encoded id> (a/b is a%2Fb)', async () => {
    const body = { ...sampleThread, id: 'a/b' };
    const fetchMock = vi.fn().mockResolvedValue(response(body));
    vi.stubGlobal('fetch', fetchMock);

    const presence = await readThreadPresence('a/b');

    expect(presence).toEqual({ kind: 'found', thread: body });
    // The thread is the parsed body itself, with everything the server sent.
    expect(presence.kind === 'found' && presence.thread === body).toBe(true);
    // One request, a plain GET: fetch got the URL and nothing else.
    expect(fetchMock.mock.calls).toEqual([['/api/threads/a%2Fb']]);
  });

  it('6.1-2 a 404 is missing', async () => {
    // The status decides: a 404 whose body holds nothing, a thread, or no JSON at all is missing all the same.
    const answers = [response({ detail: 'Thread not found' }, 404), response(sampleThread, 404), unparsable(404)];
    for (const [index, answer] of answers.entries()) {
      const fetchMock = vi.fn().mockResolvedValue(answer);
      vi.stubGlobal('fetch', fetchMock);
      await expect(readThreadPresence('t1'), `answer ${index}`).resolves.toEqual({ kind: 'missing' });
      expect(fetchMock, `answer ${index}`).toHaveBeenCalledTimes(1);
    }
  });

  it('6.1-3 500, 503 and 401 are unavailable', async () => {
    // Each answer carries a body that would be found at 200, so only the status can decide. Only a 200 is found:
    // another 2xx is another status.
    for (const status of [500, 503, 401, 403, 201]) {
      const fetchMock = vi.fn().mockResolvedValue(response(sampleThread, status));
      vi.stubGlobal('fetch', fetchMock);
      await expect(readThreadPresence('t1'), `status ${status}`).resolves.toEqual({ kind: 'unavailable' });
      expect(fetchMock, `status ${status}`).toHaveBeenCalledTimes(1);
    }

    // A real 204 has no body to read.
    const noContent = vi.fn().mockResolvedValue(unparsable(204));
    vi.stubGlobal('fetch', noContent);
    await expect(readThreadPresence('t1')).resolves.toEqual({ kind: 'unavailable' });
    expect(noContent).toHaveBeenCalledTimes(1);
  });

  it('6.1-4 a rejected fetch is unavailable and never throws', async () => {
    const rejecting = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'));
    vi.stubGlobal('fetch', rejecting);
    await expect(readThreadPresence('t1')).resolves.toEqual({ kind: 'unavailable' });
    expect(rejecting).toHaveBeenCalledTimes(1);

    // A fetch that throws before it returns a promise is the same answer.
    const throwing = vi.fn(() => { throw new TypeError('fetch is not available'); });
    vi.stubGlobal('fetch', throwing);
    await expect(readThreadPresence('t1')).resolves.toEqual({ kind: 'unavailable' });
    expect(throwing).toHaveBeenCalledTimes(1);
  });

  it('6.1-5 a 200 with another id, unparsable JSON, a non-object, or participants that are not a string array is unavailable', async () => {
    const malformed: ReadonlyArray<readonly [string, Response]> = [
      ['another id', response({ ...sampleThread, id: 'other' })],
      ['an id that is not a string', response({ ...sampleThread, id: 1 })],
      ['unparsable JSON', unparsable()],
      ['null', response(null)],
      ['an array of threads', response([sampleThread])],
      ['a string', response('t1')],
      ['a number', response(1)],
      ['no participants', response({ id: 't1', title: 'x' })],
      ['participants that are a string', response({ ...sampleThread, participants: 'a1' })],
      ['a participant that is not a string', response({ ...sampleThread, participants: ['a1', 2] })],
      ['a null participant', response({ ...sampleThread, participants: [null] })],
    ];
    for (const [label, answer] of malformed) {
      const fetchMock = vi.fn().mockResolvedValue(answer);
      vi.stubGlobal('fetch', fetchMock);
      await expect(readThreadPresence('t1'), label).resolves.toEqual({ kind: 'unavailable' });
      expect(fetchMock, label).toHaveBeenCalledTimes(1);
    }

    // The same stubs do answer found for a well-formed body, even one with no participants (the main chat's roster is
    // empty): only the shapes above are refused.
    for (const body of [sampleThread, { ...sampleThread, participants: [] }]) {
      vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(body)));
      await expect(readThreadPresence('t1')).resolves.toEqual({ kind: 'found', thread: body });
    }
  });

  it('6.1-6 the signal is passed to fetch only when given; an aborted read is unavailable', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(sampleThread));
    vi.stubGlobal('fetch', fetchMock);

    await expect(readThreadPresence('t1')).resolves.toEqual({ kind: 'found', thread: sampleThread });
    expect(fetchMock.mock.calls[0]).toHaveLength(1);

    const given = new AbortController();
    await expect(readThreadPresence('t1', given.signal)).resolves.toEqual({ kind: 'found', thread: sampleThread });
    expect(fetchMock.mock.calls[1]).toHaveLength(2);
    expect(fetchMock.mock.calls[1][0]).toBe('/api/threads/t1');
    expect(fetchMock.mock.calls[1][1].signal).toBe(given.signal);

    // A read aborted while it is in flight, and one that was aborted before it started.
    const honouring = honouringFetch();
    vi.stubGlobal('fetch', honouring);
    const inFlight = new AbortController();
    const pending = readThreadPresence('t1', inFlight.signal);
    expect(honouring).toHaveBeenCalledTimes(1);
    inFlight.abort();
    await expect(pending).resolves.toEqual({ kind: 'unavailable' });

    const early = new AbortController();
    early.abort();
    await expect(readThreadPresence('t1', early.signal)).resolves.toEqual({ kind: 'unavailable' });
    expect(honouring).toHaveBeenCalledTimes(2);
    expect(honouring.mock.calls[1][1]?.signal).toBe(early.signal);
  });

  it('6.1-7 getThread is unchanged: the same request, null for a 404 and for a rejection', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(sampleThread));
    vi.stubGlobal('fetch', fetchMock);

    // The same request as the presence read, with and without a signal.
    const signal = new AbortController().signal;
    await getThread('x y');
    await readThreadPresence('x y');
    await getThread('x y', signal);
    await readThreadPresence('x y', signal);
    expect(fetchMock.mock.calls).toHaveLength(4);
    expect(fetchMock.mock.calls[0]).toEqual(['/api/threads/x%20y']);
    expect(fetchMock.mock.calls[1]).toEqual(fetchMock.mock.calls[0]);
    expect(fetchMock.mock.calls[2]).toEqual(['/api/threads/x%20y', { signal }]);
    expect(fetchMock.mock.calls[3]).toEqual(fetchMock.mock.calls[2]);

    // Its answers: the thread for any ok answer with a string id (as before), null for a non-ok status and for a rejection.
    await expect(getThread('t1')).resolves.toBe(sampleThread);
    const bare = { id: 'other' };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(bare)));
    await expect(getThread('t1')).resolves.toBe(bare);
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(sampleThread, 201)));
    await expect(getThread('t1')).resolves.toBe(sampleThread);
    for (const status of [404, 500]) {
      vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response(sampleThread, status)));
      await expect(getThread('t1'), `status ${status}`).resolves.toBeNull();
    }
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(getThread('t1')).resolves.toBeNull();
  });
});
