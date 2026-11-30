/** AD-1378 S2-H (#1935): the server-path 'start' event carries `expected_ms`, the synthesizer's duration at the
 *  profile's rate. Additive: absent when the duration is unknown, and absent on the browser path.
 *  The fakes are voice.serverTts.test.tsx's, with a way to fire the audio element's events. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';

let createdUtterances: any[] = [];
let createdAudios: FakeAudio[] = [];

class FakeUtterance {
  text: string;
  rate = 1; pitch = 1; volume = 1;
  voice: SpeechSynthesisVoice | null = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  constructor(text: string) {
    this.text = text;
    createdUtterances.push(this);
  }
}

class FakeAudio {
  src: string;
  volume = 1;
  playbackRate = 1;
  preservesPitch = true;
  pause = vi.fn();
  play = vi.fn(async () => {});
  private _listeners: Record<string, Array<() => void>> = {};
  constructor(src: string) {
    this.src = src;
    createdAudios.push(this);
  }
  addEventListener(ev: string, fn: () => void): void {
    (this._listeners[ev] ||= []).push(fn);
  }
  fire(ev: string): void {
    for (const fn of this._listeners[ev] ?? []) fn();
  }
}

function installGlobals(): void {
  createdUtterances = [];
  createdAudios = [];
  (globalThis as any).SpeechSynthesisUtterance = FakeUtterance;
  (globalThis as any).Audio = FakeAudio;
  (globalThis as any).window = globalThis;
  (globalThis as any).speechSynthesis = {
    cancel: vi.fn(),
    speak: vi.fn(),
    getVoices: () => [{ name: 'Microsoft Aria Online (Natural)', lang: 'en-US' }],
    addEventListener: vi.fn(),
  };
}

async function flush(): Promise<void> {
  for (let i = 0; i < 10; i++) await Promise.resolve();
}

function serverFetch(durationMs: number, sha = 'a'.repeat(64)) {
  return vi.fn(async (url: string) => {
    if (url.endsWith('/api/avatars/tts/status')) {
      return { ok: true, json: async () => ({ enabled: true, backend: 'piper' }) } as any;
    }
    return {
      ok: true,
      json: async () => ({ backend: 'piper', audio_attachment_id: sha, mime: 'audio/wav', visemes: [], duration_ms: durationMs }),
    } as any;
  });
}

let unsubscribe: (() => void) | undefined;

async function startEvents(): Promise<{ voice: typeof import('../voice'); events: any[] }> {
  const voice = await import('../voice');
  voice._resetTtsStatusForTests();
  const events: any[] = [];
  unsubscribe = voice.onSpeechEvent((e) => events.push(e));
  return { voice, events };
}

beforeEach(() => {
  installGlobals();
});

afterEach(() => {
  unsubscribe?.();
  unsubscribe = undefined;
  vi.restoreAllMocks();
});

describe('AD-1378 expected_ms on the speech start event', () => {
  it('server_start_carries_expected_ms', async () => {
    (globalThis as any).fetch = serverFetch(1000);
    const { voice, events } = await startEvents();

    voice.speakResponse('hi', { rate: 1 }, 'counselor-0');
    await flush();
    createdAudios[0].fire('play');

    const starts = events.filter((e) => e.type === 'start');
    expect(starts).toHaveLength(1);
    expect(starts[0].source).toBe('server');
    expect(starts[0].agent_id).toBe('counselor-0');
    expect(typeof starts[0].utterance_id).toBe('number');
    expect(starts[0].expected_ms).toBe(1000);
  });

  it('expected_ms_is_the_duration_at_the_profile_rate', async () => {
    (globalThis as any).fetch = serverFetch(1000);
    const { voice, events } = await startEvents();

    voice.speakResponse('hi', { rate: 2 }, 'counselor-0');
    await flush();
    createdAudios[0].fire('play');

    expect(events.find((e) => e.type === 'start').expected_ms).toBe(500);
  });

  it('zero_duration_start_has_no_expected_ms', async () => {
    (globalThis as any).fetch = serverFetch(0);
    const { voice, events } = await startEvents();

    voice.speakResponse('hi', { rate: 1 }, 'counselor-0');
    await flush();
    createdAudios[0].fire('play');

    const start = events.find((e) => e.type === 'start');
    expect(start.source).toBe('server');
    expect('expected_ms' in start).toBe(false);
  });

  it('browser_start_has_no_expected_ms', async () => {
    (globalThis as any).fetch = vi.fn(async (url: string) => {
      if (url.endsWith('/api/avatars/tts/status')) {
        return { ok: true, json: async () => ({ enabled: true, backend: 'browser' }) } as any;
      }
      throw new Error(`unexpected fetch to ${url}`);
    });
    const { voice, events } = await startEvents();

    voice.speakResponse('hi', { rate: 1 }, 'counselor-0');
    await flush();
    createdUtterances[0].onstart?.();

    const start = events.find((e) => e.type === 'start');
    expect(start.source).toBe('browser');
    expect('expected_ms' in start).toBe(false);
  });

  it('the_end_event_does_not_carry_expected_ms', async () => {
    (globalThis as any).fetch = serverFetch(1000);
    const { voice, events } = await startEvents();

    voice.speakResponse('hi', { rate: 1 }, 'counselor-0');
    await flush();
    createdAudios[0].fire('play');
    createdAudios[0].fire('ended');

    const end = events.find((e) => e.type === 'end');
    expect(end).toBeDefined();
    expect('expected_ms' in end).toBe(false);
  });
});
