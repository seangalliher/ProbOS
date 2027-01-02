// AD-920: unit tests for the setMeetingActive threadApi wrapper. Plain
// fetch-mock pattern (vi.stubGlobal('fetch', ...)), mirroring
// threadApi.participants.test.ts. Verifies the PATCH endpoint, method, body
// {meeting_active}, the updated-thread return, the Tier-2 null degrade, and a
// no-emoji guard on the serialized request body.
// BF-1218 (#2034 F502): the deadline of a Start or an End, in a describe of its own. Its doubles: a `fetch` that
// answers one PATCH and holds that answer back, the fake clock, and a recorder in the place of `publish`, which
// tells the other tabs.
import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest';
import { callLiveChannel } from '../../../store/callLiveChannel';
import { callLiveMark } from '../../../store/callLiveFence';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';
import { setMeetingActive } from '../threadApi';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const sampleThread = {
  id: 't1',
  title: 'Quarterly sync',
  participants: ['captain', 'a1'],
  created_at: 0,
  last_active_at: 0,
  metadata: { meeting_active: true },
};

describe('AD-920 threadApi setMeetingActive', () => {
  it('PATCHes /api/threads/{id} with {meeting_active}', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(sampleThread),
    });
    vi.stubGlobal('fetch', fetchMock);

    await setMeetingActive('t1', true);

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/threads/t1',
      expect.objectContaining({
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ meeting_active: true }),
      }),
    );
  });

  it('returns the updated thread on ok', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(sampleThread) }),
    );
    const result = await setMeetingActive('t1', true);
    expect(result?.id).toBe('t1');
  });

  it('returns null on !res.ok', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, json: () => Promise.resolve({}) }));
    expect(await setMeetingActive('t1', false)).toBeNull();
  });

  it('no-emoji guard: the serialized PATCH body carries no emoji', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(sampleThread),
    });
    vi.stubGlobal('fetch', fetchMock);
    await setMeetingActive('t1', true);
    const body = String((fetchMock.mock.calls[0][1] as { body: string }).body);
    expect(body).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});

/** BF-1218 (#2034 F502). Three doubles: `fetch`, which refuses every request but the PATCH of `t1`, records them all and
 *  holds its one answer until `give`; the clock; and `publish`, which
 *  records the notices to the other tabs. The fence's record is real: `callLiveMark()` counts what was recorded. */
describe('BF-1218: a Start or an End that gets no answer', () => {
  type Mode = 'as a real fetch' | 'ignores the abort' | 'late body';
  let notices: unknown[] = [];

  function holdPatch(mode: Mode): { sent: Array<[string, RequestInit]>; aborted: () => boolean; give: () => void } {
    const sent: Array<[string, RequestInit]> = [];
    let give = (): void => {};
    const body = new Promise<unknown>((resolve) => { give = () => { resolve(sampleThread); }; });
    vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
      sent.push([url, init]); // a refused one too: the code under test may swallow the refusal, so each case checks the list
      if (init.method !== 'PATCH' || url !== '/api/threads/t1') return Promise.reject(new Error(`a surprise request: ${url}`));
      const answer = { ok: true, json: () => body };
      if (mode === 'late body') return Promise.resolve(answer);
      const answered = body.then(() => answer);
      if (mode === 'ignores the abort') return answered;
      const ended = new Promise<never>((_resolve, reject) => {
        init.signal?.addEventListener('abort', () => { reject(new DOMException('The operation was aborted.', 'AbortError')); });
      });
      return Promise.race([answered, ended]);
    });
    return { sent, aborted: () => sent[0]?.[1].signal?.aborted ?? false, give: () => { give(); } };
  }

  /** What the press came to: empty while it waits. */
  function press(active: boolean): unknown[] {
    const outcomes: unknown[] = [];
    void setMeetingActive('t1', active).then((outcome) => { outcomes.push(outcome); });
    return outcomes;
  }

  const wait = (ms: number) => vi.advanceTimersByTimeAsync(ms);
  const requests = (sent: Array<[string, RequestInit]>) => sent.map(([url, init]) => [init.method, url, init.body]);
  const patch = (active: boolean) => ['PATCH', '/api/threads/t1', JSON.stringify({ meeting_active: active })];

  beforeEach(() => {
    vi.useFakeTimers();
    notices = [];
    vi.spyOn(callLiveChannel(), 'publish').mockImplementation((notice) => { notices.push(notice); });
  });

  afterEach(() => { vi.useRealTimers(); });

  it.each([['Start', true], ['End', false]] as const)('D-1 [%s] answers null at the deadline and ends the request', async (_label, active) => {
    const held = holdPatch('as a real fetch');
    const outcomes = press(active);
    try {
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expect(requests(held.sent), 'premise: one request').toEqual([patch(active)]);
      expect(outcomes, 'still waiting').toEqual([]);
      expect(held.aborted()).toBe(false);

      await wait(1);
      expect(outcomes).toEqual([null]);
      expect(held.aborted(), 'the request was ended').toBe(true);
    } finally {
      held.give();
      await wait(0);
    }
    expect(outcomes).toEqual([null]);
    expect(requests(held.sent)).toEqual([patch(active)]);
    expect(notices).toEqual([]);
    expect(callLiveMark()).toBe(0);
  });

  it.each(['ignores the abort', 'late body'] as const)('D-2 [%s] drops what comes after the deadline', async (mode) => {
    const held = holdPatch(mode);
    const outcomes = press(true);
    try {
      await wait(0);
      expect(requests(held.sent), 'premise: one request').toEqual([patch(true)]);
      expect(outcomes, 'premise: it waits').toEqual([]);

      await wait(RESOURCE_TIMEOUT_MS);
      expect(outcomes).toEqual([null]);
    } finally {
      held.give();
      await wait(0);
    }
    expect(outcomes).toEqual([null]);
    expect(requests(held.sent)).toEqual([patch(true)]);
    expect(notices, 'no other tab was told').toEqual([]);
    expect(callLiveMark(), 'nothing was recorded').toBe(0);
  });

  it('D-3 an answer just before the deadline counts, and the deadline goes with it', async () => {
    const held = holdPatch('as a real fetch');
    const outcomes = press(true);
    try {
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expect(requests(held.sent), 'premise: one request').toEqual([patch(true)]);
      expect(outcomes, 'premise: it waits').toEqual([]);
    } finally {
      held.give();
      await wait(0);
    }
    expect(outcomes).toEqual([sampleThread]);
    expect(notices).toEqual([{ threadId: 't1', live: true }]);
    expect(callLiveMark()).toBe(1);
    expect(vi.getTimerCount(), 'no timer is left').toBe(0);
    await wait(RESOURCE_TIMEOUT_MS);
    expect(held.aborted()).toBe(false);
    expect(requests(held.sent)).toEqual([patch(true)]);
  });
});
