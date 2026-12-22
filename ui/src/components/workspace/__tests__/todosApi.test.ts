import { afterEach, describe, expect, it, vi } from 'vitest';

import { fetchTaskSteps, startRoomWork, type StartWorkRequest } from '../todosApi';

function response(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  } as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('AD-1133 bounded Todo repair', () => {
  it('returns exact steps and uses the 1001 discriminator', async () => {
    const steps = [{ label: 'Review report', status: 'submitted', submitted_by: 'agent-1' }];
    const fetchMock = vi.fn().mockResolvedValue(response({
      steps, gate_completion: true,
    }));
    vi.stubGlobal('fetch', fetchMock);
    expect(await fetchTaskSteps('parent-1')).toEqual(steps);
    expect(fetchMock).toHaveBeenCalledWith('/api/work-items/parent-1/steps?limit=1001');
  });

  it('accepts authoritative empty', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({
      steps: [], gate_completion: false,
    })));
    expect(await fetchTaskSteps('parent-1')).toEqual([]);
  });

  it('rejects count overflow, unknown fields, invalid status, and malformed body whole', async () => {
    const tooMany = Array.from({ length: 1001 }, (_, index) => ({
      label: `Step ${index}`, status: 'pending',
    }));
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response({ steps: tooMany, gate_completion: false }))
      .mockResolvedValueOnce(response({ steps: [{ label: 'x', status: 'pending', raw: true }], gate_completion: false }))
      .mockResolvedValueOnce(response({ steps: [{ label: 'x', status: 'unknown' }], gate_completion: false }))
      .mockResolvedValueOnce(response({ steps: [] }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('count_exceeded');
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('malformed_row');
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('malformed_row');
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('malformed_response');
  });

  it('rejects an over-budget response before JSON parsing', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => ' '.repeat(1024 * 1024 + 1),
    } as Response));
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('response_too_large');
  });
});

describe('BF-1109 (#2034) -- Start Work carries the page\'s crew-scope token; a crew-scope refusal says what to do', () => {
  const REQUEST: StartWorkRequest = {
    goal: 'Prepare the report', success_criteria: ['Done'], expected_deliverable: 'A report', retry_blocked: false,
  };

  afterEach(() => { window.history.replaceState({}, '', '/'); });

  function notOk(status: number, detail: string): Response {
    return { ok: false, status, json: async () => ({ detail }) } as Response;
  }

  it('S1 the Start Work request carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', '/?token=tok-f266');
    const fetchMock = vi.fn().mockResolvedValue(notOk(409, 'crew_session_retry_not_authorized'));
    vi.stubGlobal('fetch', fetchMock);

    const message = await startRoomWork('t1', REQUEST).then(() => 'resolved', (error: Error) => error.message);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/threads/t1/start-work');
    expect(message).toBe('crew_session_retry_not_authorized');
    expect(new Headers((fetchMock.mock.calls[0][1] as RequestInit).headers).get('Authorization')).toBe('Bearer tok-f266');
  });

  it('S2 with no token in the page the request carries only its Content-Type and today\'s body, and another detail is kept', async () => {
    const fetchMock = vi.fn().mockResolvedValue(notOk(409, 'crew_session_retry_not_authorized'));
    vi.stubGlobal('fetch', fetchMock);

    const message = await startRoomWork('t1', REQUEST).then(() => 'resolved', (error: Error) => error.message);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(message).toBe('crew_session_retry_not_authorized');
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.method).toBe('POST');
    expect([...new Headers(init.headers).keys()]).toEqual(['content-type']);
    expect(JSON.parse(String(init.body))).toEqual(REQUEST);
  });

  it('S3 a crew-scope 401 says what to do', async () => {
    const fetchMock = vi.fn().mockResolvedValue(notOk(401, 'missing_or_malformed_authorization'));
    vi.stubGlobal('fetch', fetchMock);

    const message = await startRoomWork('t1', REQUEST).then(() => 'resolved', (error: Error) => error.message);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(message).toBe('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
  });
});