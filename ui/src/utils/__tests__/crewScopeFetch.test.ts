/**
 * AD-1378 (#1935) S1-H/S2-H: the shared crew-scope fetch helper.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import { crewScopeFetch, errorCode, errorMessage, jsonPost, pageToken, readJson } from '../crewScopeFetch';

function stubFetch(): ReturnType<typeof vi.fn> {
  const fetchMock = vi.fn().mockResolvedValue(new Response('{}'));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function initOf(fetchMock: ReturnType<typeof vi.fn>): RequestInit & { headers: Headers } {
  return fetchMock.mock.calls[0][1] as RequestInit & { headers: Headers };
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('crewScopeFetch', () => {
  it('sends_bearer_from_page_token', async () => {
    window.history.replaceState({}, '', '/?token=page-token-1');
    const fetchMock = stubFetch();
    await crewScopeFetch('/api/hearing/state');
    expect(fetchMock.mock.calls[0][0]).toBe('/api/hearing/state');
    const init = initOf(fetchMock);
    expect(init.headers.get('Authorization')).toBe('Bearer page-token-1');
    expect(init.mode).toBe('same-origin');
    expect(init.redirect).toBe('error');
    expect(init.cache).toBe('no-store');
    expect(pageToken()).toBe('page-token-1');
  });

  it('merges_headers_on_post', async () => {
    window.history.replaceState({}, '', '/?token=page-token-2');
    const fetchMock = stubFetch();
    await jsonPost('/api/audio/tts-playback', { state: 'start' });
    const init = initOf(fetchMock);
    expect(init.method).toBe('POST');
    expect(init.body).toBe('{"state":"start"}');
    expect(init.headers.get('Content-Type')).toBe('application/json');
    expect(init.headers.get('Authorization')).toBe('Bearer page-token-2');
  });

  it.each([
    ['a record', { 'X-Trace': 'a' }],
    ['a Headers object', new Headers({ 'X-Trace': 'a' })],
    ['an entries list', [['X-Trace', 'a']] as [string, string][]],
  ])('keeps the caller headers beside the token (%s)', async (_label, headers) => {
    window.history.replaceState({}, '', '/?token=page-token-3');
    const fetchMock = stubFetch();
    await crewScopeFetch('/api/x', { method: 'POST', headers });
    const init = initOf(fetchMock);
    expect(init.method).toBe('POST');
    expect(init.headers.get('X-Trace')).toBe('a');
    expect(init.headers.get('Authorization')).toBe('Bearer page-token-3');
  });

  it('no_header_without_token', async () => {
    const fetchMock = stubFetch();
    await jsonPost('/api/x', {});
    const init = initOf(fetchMock);
    expect(pageToken()).toBe('');
    expect(init.headers.has('Authorization')).toBe(false);
    expect(init.headers.get('Content-Type')).toBe('application/json');
  });
});

describe('error envelope', () => {
  it('errorCode_reads_string_and_object_detail', () => {
    expect(errorCode({ detail: 'hearing_unavailable' })).toBe('hearing_unavailable');
    expect(errorCode({ detail: { code: 'mute_not_durable', applied_until_restart: true } })).toBe('mute_not_durable');
    expect(errorCode({ detail: { message: 'no code' } })).toBeNull();
    expect(errorCode({ detail: [{ msg: 'validation' }] })).toBeNull();
    expect(errorCode({})).toBeNull();
    expect(errorCode(null)).toBeNull();
    expect(errorCode('hearing_unavailable')).toBeNull();
  });

  it('errorMessage_reads_detail_message', () => {
    expect(errorMessage({ detail: { code: 'hearing_muted', message: 'Hearing is muted for Ezri.' } })).toBe('Hearing is muted for Ezri.');
    expect(errorMessage({ detail: 'hearing_muted' })).toBeNull();
    expect(errorMessage({ detail: { code: 'hearing_muted' } })).toBeNull();
    expect(errorMessage(undefined)).toBeNull();
  });
});

describe('readJson', () => {
  it('readJson_null_on_non_json', async () => {
    expect(await readJson(new Response('{"a":1}'))).toEqual({ a: 1 });
    expect(await readJson(new Response('<html>'))).toBeNull();
    expect(await readJson(new Response(null, { status: 204 }))).toBeNull();
  });
});
