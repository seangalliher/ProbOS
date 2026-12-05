/** AD-738f S2 (#1868) 10B.1: `getServerVoiceCatalogue`, the one GET the profile picker reads the server's voices from.
 *  The real function runs; `fetch` is the only double (`vi.stubGlobal`, put back after each case). Each case checks that
 *  its double is the `fetch` in place before it acts and that the GET reached it, so a `null` cannot come from a call
 *  that never ran. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { getServerVoiceCatalogue } from '../voice';

const amy = { name: 'en_US-amy-medium', lang: 'en_US', voice: 'amy', quality: 'medium', size_mb: 60.3 };
const alan = { name: 'en_GB-alan-low', lang: 'en_GB', voice: 'alan', quality: 'low', size_mb: 59.1 };

const heart = { name: 'af_heart', lang: 'en-US', gender: 'female', grade: 'A', license: 'Apache-2.0' };
const bella = { name: 'af_bella', lang: 'en-US', gender: 'female', grade: 'A-', license: 'Apache-2.0' };
const emma = { name: 'bf_emma', lang: 'en-GB', gender: 'female', grade: 'B-', license: 'Apache-2.0' };
const liam = { name: 'am_liam', lang: 'en-US', gender: 'male', grade: 'D', license: 'Apache-2.0' };

type FetchImpl = (url: string, init?: RequestInit) => Promise<unknown>;

const respond = (body: unknown, ok = true): FetchImpl => async () => ({ ok, json: async () => body });

async function run(impl: FetchImpl) {
  const fetchMock = vi.fn(impl);
  vi.stubGlobal('fetch', fetchMock);
  expect(globalThis.fetch).toBe(fetchMock);
  const result = await getServerVoiceCatalogue();
  expect(fetchMock).toHaveBeenCalledTimes(1);
  return { result, fetchMock };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('AD-738f S2 getServerVoiceCatalogue', () => {
  it('V1 piper with voices gives the piper list as before', async () => {
    const { result } = await run(respond({
      backend: 'piper', current: 'en_US-amy-medium',
      voices: [amy, { lang: 'en_US' }, null, 'en_US-bare', { name: 7 }, alan],
    }));
    expect(result).toEqual({ backend: 'piper', voices: [amy, alan] });

    // BF-291 checks the raw length before it filters: only nameless entries is an empty list, not null.
    const nameless = await run(respond({
      backend: 'piper', current: '', voices: [{ lang: 'en_US' }, { name: 7 }, null],
    }));
    expect(nameless.result).toEqual({ backend: 'piper', voices: [] });
  });

  it('V2 piper with no voice gives null', async () => {
    const { result } = await run(respond({ backend: 'piper', current: 'en_US-amy-medium', voices: [] }));
    expect(result).toBeNull();
  });

  it('V3 kokoro enabled gives the validated catalogue', async () => {
    const edgeNote = 'g'.repeat(600);
    const { result } = await run(respond({
      backend: 'kokoro',
      enabled: true,
      current: 'af_heart',
      voices: [
        heart,
        { ...bella, name: 'af_bella2' },
        bella,
        { ...liam, name: 'am_adam', gender: 'other' },
        emma,
        { ...emma, name: 'bf_alice', grade: 'Z' },
        liam,
        { ...liam, name: 'am_onyx', license: '' },
        { ...emma, name: 'bf_lily', lang: 'fr-FR' },
        { ...liam, name: 'am_echo', license: 'L'.repeat(65) },
      ],
      role_voices: { counselor: 'af_bella', security: 'am_liam', bogus: 'Aria', empty: '', count: 7, path: '../af_bella' },
      license_note: 'n'.repeat(601),
      grade_note: edgeNote,
    }));
    expect(result).toEqual({
      backend: 'kokoro',
      voices: [heart, bella, emma, liam],
      current: 'af_heart',
      roleVoices: { counselor: 'af_bella', security: 'am_liam' },
      licenseNote: '',
      gradeNote: edgeNote,
    });
  });

  it('V4 kokoro disabled gives null', async () => {
    const answer = {
      backend: 'kokoro', current: 'af_heart', voices: [heart, bella], role_voices: {}, license_note: '', grade_note: '',
    };
    const accepted = await run(respond({ ...answer, enabled: true }));
    expect(accepted.result).toMatchObject({ backend: 'kokoro', voices: [heart, bella] });

    const { result } = await run(respond({ ...answer, enabled: false }));
    expect(result).toBeNull();
  });

  it('V5 kokoro with no valid entry gives null', async () => {
    const answer = {
      backend: 'kokoro', enabled: true, current: 'af_heart', role_voices: { counselor: 'af_bella' }, license_note: '', grade_note: '',
    };
    const accepted = await run(respond({ ...answer, voices: [heart] }));
    expect(accepted.result).toMatchObject({ backend: 'kokoro', voices: [heart] });

    const none = await run(respond({ ...answer, voices: [] }));
    expect(none.result).toBeNull();

    const invalid = await run(respond({
      ...answer,
      voices: [{ ...heart, name: 'af_heart2' }, { ...bella, gender: 'x' }, null, 'af_bella', { name: 'af_nicole' }],
    }));
    expect(invalid.result).toBeNull();
  });

  it('V6 browser, a failed response, a throw and a non-object give null', async () => {
    const cases: Array<[string, FetchImpl]> = [
      ['browser', respond({ backend: 'browser', current: '', voices: [amy] })],
      ['a failed response', respond({ backend: 'piper', current: '', voices: [amy] }, false)],
      ['a throw', async () => { throw new Error('network down'); }],
      ['a non-object', respond('not an object')],
    ];
    for (const [label, impl] of cases) {
      const { result } = await run(impl);
      expect(result, label).toBeNull();
      vi.unstubAllGlobals();
    }
  });

  it('V7 one GET to the voices route', async () => {
    const { result, fetchMock } = await run(respond({
      backend: 'kokoro', enabled: true, current: 'af_heart', voices: [heart], role_voices: {}, license_note: '', grade_note: '',
    }));
    expect(result?.backend).toBe('kokoro');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenNthCalledWith(1, '/api/avatars/tts/voices', { method: 'GET' });
  });
});
