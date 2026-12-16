/** BF-1027 (#1961, review round 1) -- `stopSpeakingFor(owner, reason)`.
 *
 *  A tab that loses a live call to another tab stops the call audio it had admitted: its queued entries and
 *  the utterance now playing when it queued that one. These run the REAL `voice.ts` against the fake browser
 *  engine of `voice.arbiter.test.ts` (its owner harness, `:360-395`), because the ownership scoping being
 *  tested lives in that module. Review round 2 (V4 to V6): the owner of the utterance now playing is the
 *  device's, so it is still known after the queue let go of the entry at its join timeout.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';
import { speechQueueState } from '../speechQueueStore';

interface CapturedEvent {
  type: string;
  utterance_id?: number;
  reason?: string;
}

let speakCalls: FakeUtterance[] = [];

class FakeUtterance {
  text: string;
  rate = 1; pitch = 1; volume = 1;
  voice: SpeechSynthesisVoice | null = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(text: string) {
    this.text = text;
  }
}

function _installGlobals(): { cancel: ReturnType<typeof vi.fn> } {
  speakCalls = [];
  const cancel = vi.fn();
  (globalThis as any).SpeechSynthesisUtterance = FakeUtterance;
  (globalThis as any).window = globalThis;
  // No fetch: the synchronous browser path, so every dispatch is observable in the same tick.
  (globalThis as any).fetch = undefined;
  (globalThis as any).speechSynthesis = {
    cancel,
    speak: vi.fn((u: FakeUtterance) => { speakCalls.push(u); u.onstart?.(); }),
    getVoices: () => [],
    addEventListener: vi.fn(),
  };
  if (!(globalThis as any).localStorage) {
    (globalThis as any).localStorage = {
      getItem: () => null, setItem: () => {}, removeItem: () => {},
    };
  }
  return { cancel };
}

async function _flush(): Promise<void> {
  for (let i = 0; i < 12; i++) await Promise.resolve();
}

const _unsubs: Array<() => void> = [];

async function _capture(): Promise<CapturedEvent[]> {
  const events: CapturedEvent[] = [];
  const voiceMod = await import('../voice');
  _unsubs.push(voiceMod.onSpeechEvent((e) => {
    events.push({ type: e.type, utterance_id: e.utterance_id, reason: e.reason });
  }));
  return events;
}

function spokenTexts(): string[] {
  return speakCalls.map((u) => u.text);
}

let cancel: ReturnType<typeof vi.fn>;

beforeEach(() => { ({ cancel } = _installGlobals()); });
afterEach(() => {
  while (_unsubs.length) { try { _unsubs.pop()!(); } catch { /* ignore */ } }
  vi.restoreAllMocks();
  vi.useRealTimers();
  cleanup();
});

describe('BF-1027 stopSpeakingFor: one surface stops, the others do not', () => {
  it('stopping a surface stops its own utterance and drops its queue', async () => {
    // V-R2: without the active-utterance stop, the audio this surface admitted keeps playing.
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();
    const events = await _capture();

    voiceMod.speakResponse('A one.', undefined, 'ezri', undefined, 'narration', 'surface-a');
    const queued = voiceMod.speakResponse('A two.', undefined, 'ezri', undefined, 'narration', 'surface-a');
    await _flush();
    expect(spokenTexts()).toEqual(['A one.']);
    cancel.mockClear(); // the dispatch itself cancels before it speaks

    voiceMod.stopSpeakingFor('surface-a', 'call-played-elsewhere');

    expect(cancel).toHaveBeenCalledTimes(1);
    const drops = events.filter((e) => e.type === 'dropped');
    expect(drops.map((d) => d.utterance_id)).toEqual([queued]);
    expect(drops[0].reason).toBe('call-played-elsewhere');
  });

  it('stopping a surface leaves another surface\'s utterance playing', async () => {
    // V-R1: without the owner check, any surface's stop silences whatever is playing.
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();

    voiceMod.speakResponse('B one.', undefined, 'ezri', undefined, 'narration', 'surface-b');
    await _flush();
    expect(spokenTexts()).toEqual(['B one.']);
    cancel.mockClear();

    voiceMod.stopSpeakingFor('surface-a', 'call-played-elsewhere');

    expect(cancel).not.toHaveBeenCalled();
  });

  it('stopping a surface leaves another surface\'s queued speech', async () => {
    // V-R3: without the owner scope on the flush, the other surface's queued entry is dropped.
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();
    const events = await _capture();

    voiceMod.speakResponse('A one.', undefined, 'ezri', undefined, 'narration', 'surface-a');
    voiceMod.speakResponse('B one.', undefined, 'ezri', undefined, 'narration', 'surface-b');
    await _flush();
    expect(spokenTexts()).toEqual(['A one.']);

    voiceMod.stopSpeakingFor('surface-a', 'call-played-elsewhere');
    speakCalls[0].onend?.();
    await _flush();

    expect(events.filter((e) => e.type === 'dropped')).toEqual([]);
    expect(spokenTexts()).toEqual(['A one.', 'B one.']);
  });
});

describe('BF-1027 stopSpeakingFor: the owner is the device\'s, not the queue\'s', () => {
  // Kills V-R4 (the owner of the playing utterance not kept with the device). At its join timeout the queue lets go
  // of an entry whose audio can still be playing, so the queue can no longer say whose utterance holds the device.
  it('a surface\'s stop still stops its utterance after the queue let go of it at the join timeout', async () => {
    vi.useFakeTimers();
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();

    voiceMod.speakResponse('A one.', undefined, 'ezri', undefined, 'narration', 'surface-a');
    await _flush();
    expect(spokenTexts()).toEqual(['A one.']);
    await vi.advanceTimersByTimeAsync(voiceMod.SPEECH_JOIN_TIMEOUT_MS + 1);
    expect(speechQueueState().entries).toEqual([]);
    cancel.mockClear();

    voiceMod.stopSpeakingFor('surface-b', 'call-played-elsewhere');
    expect(cancel).not.toHaveBeenCalled();
    voiceMod.stopSpeakingFor('surface-a', 'call-played-elsewhere');

    expect(cancel).toHaveBeenCalledTimes(1);
  });

  // Kills V-R5 (the owner kept after the Captain's stop). The fake engine fires no `end` on `cancel`, so the queue
  // still lists the stopped utterance as started; a later stop for its surface must not cancel the device again.
  it('after the Captain\'s stop, a surface\'s stop cancels nothing more', async () => {
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();

    voiceMod.speakResponse('A one.', undefined, 'ezri', undefined, 'narration', 'surface-a');
    await _flush();
    expect(spokenTexts()).toEqual(['A one.']);
    voiceMod.stopSpeaking();
    expect(cancel).toHaveBeenCalled();
    cancel.mockClear();

    voiceMod.stopSpeakingFor('surface-a', 'call-played-elsewhere');

    expect(cancel).not.toHaveBeenCalled();
  });
});

describe('BF-1027 stopSpeakingFor: a synthesis in flight', () => {
  class FakeAudio {
    src: string;
    volume = 1;
    playbackRate = 1;
    preservesPitch = true;
    paused = false;
    pause = vi.fn(() => { this.paused = true; });
    play = vi.fn(async () => undefined);
    constructor(src: string) {
      this.src = src;
      createdAudios.push(this);
    }
    addEventListener(): void { /* this audio never reports an end */ }
  }
  let createdAudios: FakeAudio[] = [];

  afterEach(() => { vi.unstubAllGlobals(); });

  /** The server path of `voice.serverTts.test.tsx`: the status probe says `piper`, and the synthesis POST is held. */
  function holdSynthesis(): { posts: () => number; release: () => void } {
    let posts = 0;
    let answer: (() => void) | null = null;
    createdAudios = [];
    vi.stubGlobal('Audio', FakeAudio);
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.endsWith('/api/avatars/tts/status')) {
        return Promise.resolve({ ok: true, json: async () => ({ enabled: true, backend: 'piper' }) });
      }
      posts += 1;
      return new Promise((resolve) => {
        answer = () => resolve({
          ok: true,
          json: async () => ({
            backend: 'piper', audio_attachment_id: 'a'.repeat(64), mime: 'audio/wav', visemes: [], duration_ms: 1000,
          }),
        });
      });
    }));
    return {
      posts: () => posts,
      release: () => {
        if (answer === null) throw new Error('no synthesis request is waiting');
        answer();
      },
    };
  }

  function plays(): number {
    return createdAudios.reduce((total, audio) => total + audio.play.mock.calls.length, 0);
  }

  // Kills no section 6 row (a boundary). The utterance's server synthesis is still out when the queue lets go of it
  // at the join timeout; a stop for its own surface must still keep the audio from ever playing, and another
  // surface's stop, or one for an utterance with no surface, must not.
  it.each<[string, string | undefined, string, number]>([
    ['owner a / stop a', 'surface-a', 'surface-a', 0],
    ['owner a / stop b', 'surface-a', 'surface-b', 1],
    ['no owner / stop a', undefined, 'surface-a', 1],
  ])('a synthesis still in flight when its surface stops never plays; another surface\'s or no surface\'s does: %s', async (_label, owner, stopper, expectedPlays) => {
    vi.useFakeTimers();
    const synthesis = holdSynthesis();
    const voiceMod = await import('../voice');
    voiceMod._resetTtsStatusForTests();

    voiceMod.speakResponse('A one.', undefined, 'ezri', undefined, 'narration', owner);
    await _flush();
    expect(synthesis.posts()).toBe(1);
    await vi.advanceTimersByTimeAsync(voiceMod.SPEECH_JOIN_TIMEOUT_MS + 1);
    expect(speechQueueState().entries).toEqual([]);
    voiceMod.stopSpeakingFor(stopper, 'call-played-elsewhere');
    synthesis.release();
    await _flush();

    expect(plays()).toBe(expectedPlays);
  });
});
