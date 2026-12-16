/** AD-738e-1 (Wave 158): voice.ts per-emotion POST body.
 *  Two tests pinning the emotion-forwarding contract. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';

let createdUtterances: any[] = [];
let speakCalls: any[] = [];
let createdAudios: any[] = [];

class FakeUtterance {
  text: string;
  rate = 1; pitch = 1; volume = 1;
  voice: any = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  constructor(text: string) { this.text = text; createdUtterances.push(this); }
}

class FakeAudio {
  src: string;
  volume = 1;
  playbackRate = 1;
  preservesPitch = true;
  paused = false;
  pause = vi.fn(() => { this.paused = true; });
  play = vi.fn(async () => {});
  private _listeners: Record<string, Array<() => void>> = {};
  constructor(src: string) { this.src = src; createdAudios.push(this); }
  addEventListener(ev: string, fn: () => void): void {
    (this._listeners[ev] ||= []).push(fn);
  }
  emit(ev: string): void {
    for (const fn of this._listeners[ev] ?? []) fn();
  }
}

function _installGlobals() {
  createdUtterances = [];
  speakCalls = [];
  createdAudios = [];
  (globalThis as any).SpeechSynthesisUtterance = FakeUtterance;
  (globalThis as any).Audio = FakeAudio;
  (globalThis as any).window = globalThis;
  (globalThis as any).speechSynthesis = {
    cancel: vi.fn(),
    speak: vi.fn((u: any) => speakCalls.push(u)),
    getVoices: () => [],
    addEventListener: vi.fn(),
  };
  if (!(globalThis as any).localStorage) {
    (globalThis as any).localStorage = {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {},
    };
  }
}

async function _flush(): Promise<void> {
  for (let i = 0; i < 15; i++) await Promise.resolve();
}

beforeEach(() => { _installGlobals(); });

afterEach(() => {
  vi.restoreAllMocks();
  cleanup();
});

function _makeFetchMock(
  status: Record<string, unknown> = { enabled: true, backend: 'piper' },
  postOk = true,
): { fetch: any; postBodies: string[] } {
  const postBodies: string[] = [];
  const fetchMock = vi.fn(async (url: string, init?: any) => {
    if (url.endsWith('/api/avatars/tts/status')) {
      return {
        ok: true,
        json: async () => status,
      } as any;
    }
    if (url.endsWith('/api/avatars/tts')) {
      if (init && typeof init.body === 'string') {
        postBodies.push(init.body);
      }
      if (!postOk) return { ok: false, json: async () => ({}) } as any;
      return {
        ok: true,
        json: async () => ({
          backend: 'piper',
          audio_attachment_id: 'a'.repeat(64),
          mime: 'audio/wav',
          visemes: [],
          duration_ms: 0,
        }),
      } as any;
    }
    throw new Error(`unexpected fetch to ${url}`);
  });
  return { fetch: fetchMock, postBodies };
}

describe('AD-738e-1 speakResponse emotion forwarding', () => {
  // #1910: the cases of the #1910 describe below reset the module registry, and the global setup's per-test queue
  // reset cannot reach a registry that came after it; so each case here starts on a fresh one and none can inherit
  // a queue entry the previous case left in flight, whatever the order.
  beforeEach(() => { vi.resetModules(); });
  afterEach(async () => {
    // Settles the entry the case left in flight on the registry the case imported (the one its voice import used), so
    // its join timer and listeners do not outlive the case: the global setup's reset cannot reach a registry that came
    // after it.
    (await import('../speechQueueStore')).resetSpeechArbiterForTests();
  });
  it('includes emotion field in POST body when provided', async () => {
    const { fetch, postBodies } = _makeFetchMock();
    (globalThis as any).fetch = fetch;
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();

    voiceMod.speakResponse('hello', undefined, 'counselor', 'concerned');
    await _flush();
    await _flush();

    expect(postBodies.length).toBe(1);
    expect(JSON.parse(postBodies[0])).toEqual({
      text: 'hello',
      emotion: 'concerned',
      defer_visemes: true, // BF-918
      agent_id: 'counselor', // AD-738f (#1868): the caller's agent id travels with each sentence
    });
  });

  it('omits emotion field when undefined (backward compat)', async () => {
    const { fetch, postBodies } = _makeFetchMock();
    (globalThis as any).fetch = fetch;
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();

    voiceMod.speakResponse('hello', undefined, 'counselor');
    await _flush();
    await _flush();

    expect(postBodies.length).toBe(1);
    // AD-738f (#1868): this case passes the agent id 'counselor', which travels with each sentence.
    expect(JSON.parse(postBodies[0])).toEqual({ text: 'hello', defer_visemes: true, agent_id: 'counselor' }); // BF-918
  });
});

// #1910 A and E: the reply's intent (the queue entry's `emotion`) on each speech path. Every case runs on a fresh
// module registry (a fresh queue, and a fresh store whose idle signals leave the profile unmodulated) and speaks with
// the profile and agent below, so each expected value is the intent rule's own factor.
describe('#1910 A and E: the reply intent on each speech path', () => {
  const PROFILE = { pitch: 1.0, rate: 1.0, volume: 1.0 };
  let liveQueue: typeof import('../speechQueueStore') | null = null;

  async function _freshVoice(): Promise<typeof import('../voice')> {
    vi.resetModules();
    const voiceMod = await import('../voice');
    liveQueue = await import('../speechQueueStore');
    return voiceMod;
  }

  function _statusProbes(fetch: any): number {
    return fetch.mock.calls.filter((c: any[]) => String(c[0]).endsWith('/api/avatars/tts/status')).length;
  }

  afterEach(() => {
    // Settles the entry the case left in flight, so its join timer does not outlive the case.
    liveQueue?.resetSpeechArbiterForTests();
    liveQueue = null;
  });

  it('A1: the browser voice speaks the intent rule in full when fetch is unavailable', async () => {
    (globalThis as any).fetch = undefined;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('hello', PROFILE, 'counselor', 'excited');
    await _flush();

    expect(createdUtterances.length).toBe(1);
    expect(createdUtterances[0].rate).toBeCloseTo(1.05, 9);
    expect(createdUtterances[0].pitch).toBeCloseTo(1.06, 9);
    expect(createdUtterances[0].volume).toBeCloseTo(1.0, 9);
  });

  it('A2: the browser voice speaks the intent rule after the status probe says browser', async () => {
    const { fetch, postBodies } = _makeFetchMock({ enabled: false, backend: 'browser' });
    (globalThis as any).fetch = fetch;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('hello', PROFILE, 'counselor', 'apologetic');
    await _flush();

    expect(_statusProbes(fetch)).toBe(1);
    expect(postBodies).toEqual([]);
    expect(createdUtterances.length).toBe(1);
    expect(createdUtterances[0].pitch).toBeCloseTo(0.96, 9);
    expect(createdUtterances[0].rate).toBeCloseTo(1.0, 9);
    expect(createdUtterances[0].volume).toBeCloseTo(0.94, 9);
  });

  it('A3: the browser voice speaks the intent rule on a later reply, from the cached status', async () => {
    const { fetch } = _makeFetchMock({ enabled: false, backend: 'browser' });
    (globalThis as any).fetch = fetch;
    const voiceMod = await _freshVoice();
    voiceMod.speakResponse('first', PROFILE, 'counselor');
    await _flush();
    expect(createdUtterances.length).toBe(1);
    createdUtterances[0].onend?.();
    await _flush();

    voiceMod.speakResponse('second', PROFILE, 'counselor', 'apologetic');
    await _flush();

    expect(_statusProbes(fetch)).toBe(1);
    expect(createdUtterances.length).toBe(2);
    expect(createdUtterances[1].volume).toBeCloseTo(0.94, 9);
  });

  it.each([[undefined], ['constructor'], ['nonexistent']] as Array<[string | undefined]>)(
    'A4: the browser voice applies no factor for no intent or a name that is not a rule (%s)',
    async (emotion) => {
      (globalThis as any).fetch = undefined;
      const voiceMod = await _freshVoice();

      voiceMod.speakResponse('hello', PROFILE, 'counselor', emotion);
      await _flush();

      expect(createdUtterances.length).toBe(1);
      expect(createdUtterances[0].rate).toBe(1);
      expect(createdUtterances[0].pitch).toBe(1);
      expect(createdUtterances[0].volume).toBe(1);
    },
  );

  it('A5: the browser voice speaks the intent rule when the server POST fails', async () => {
    const { fetch, postBodies } = _makeFetchMock({ enabled: true, backend: 'piper' }, false);
    (globalThis as any).fetch = fetch;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('hello', PROFILE, 'counselor', 'apologetic');
    await _flush();
    await _flush();

    expect(postBodies.length).toBe(1);
    expect(createdAudios.length).toBe(0);
    expect(createdUtterances.length).toBe(1);
    expect(createdUtterances[0].volume).toBeCloseTo(0.94, 9);
  });

  it('A6: the browser voice speaks the intent rule when the server audio refuses to play', async () => {
    const { fetch } = _makeFetchMock();
    (globalThis as any).fetch = fetch;
    // The autoplay policy refuses play() (the rejection the speechHold and prefetch tests build), so the browser speaks.
    class RefusingAudio extends FakeAudio {
      play = vi.fn(async (): Promise<void> => {
        throw new DOMException('play() failed because the user did not interact with the document first.', 'NotAllowedError');
      });
    }
    (globalThis as any).Audio = RefusingAudio;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('hello', PROFILE, 'counselor', 'apologetic');
    await _flush();
    await _flush();

    expect(createdAudios.length).toBe(1);
    expect(createdAudios[0].play).toHaveBeenCalledTimes(1);
    expect(speakCalls.length).toBe(1);
    expect(speakCalls[0].volume).toBeCloseTo(0.94, 9);
  });

  it('E1: server audio takes the intent volume and keeps the profile playback rate', async () => {
    const { fetch, postBodies } = _makeFetchMock();
    (globalThis as any).fetch = fetch;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('hello', PROFILE, 'counselor', 'apologetic');
    await _flush();
    await _flush();

    expect(JSON.parse(postBodies[0]).emotion).toBe('apologetic');
    expect(createdAudios.length).toBe(1);
    expect(createdAudios[0].volume).toBeCloseTo(0.94, 9);
    expect(createdAudios[0].playbackRate).toBe(1);
  });

  it('E2: server audio does not take the intent rate, which the server voice owns', async () => {
    const { fetch } = _makeFetchMock();
    (globalThis as any).fetch = fetch;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('hello', PROFILE, 'counselor', 'excited');
    await _flush();
    await _flush();

    expect(createdAudios.length).toBe(1);
    expect(createdAudios[0].playbackRate).toBe(1);
    expect(createdAudios[0].volume).toBe(1);
  });

  it.each([[undefined], ['warm']] as Array<[string | undefined]>)(
    'E3: server audio is unchanged for no intent and for an intent whose volume is 1.00 (%s)',
    async (emotion) => {
      const { fetch } = _makeFetchMock();
      (globalThis as any).fetch = fetch;
      const voiceMod = await _freshVoice();

      voiceMod.speakResponse('hello', PROFILE, 'counselor', emotion);
      await _flush();
      await _flush();

      expect(createdAudios.length).toBe(1);
      expect(createdAudios[0].volume).toBe(1);
      expect(createdAudios[0].playbackRate).toBe(1);
    },
  );

  it('E4: every sentence of a pipelined reply takes the intent volume and the profile playback rate', async () => {
    const { fetch } = _makeFetchMock({ enabled: true, backend: 'piper', sentence_pipelining_enabled: true });
    (globalThis as any).fetch = fetch;
    const voiceMod = await _freshVoice();

    voiceMod.speakResponse('One. Two.', PROFILE, 'counselor', 'apologetic');
    await _flush();
    await _flush();
    await _flush();
    expect(createdAudios.length).toBe(2);
    createdAudios[0].emit('ended'); // the first sentence ends, so the second one plays
    await _flush();
    await _flush();

    expect(createdAudios.map((a) => a.play.mock.calls.length)).toEqual([1, 1]);
    for (const audio of createdAudios) {
      expect(audio.volume).toBeCloseTo(0.94, 9);
      expect(audio.playbackRate).toBe(1);
    }
  });
});
