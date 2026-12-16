/** BF-1027 (#1961, review round 1) -- `stopSpeakingFor(owner, reason)`.
 *
 *  A tab that loses a live call to another tab stops the call audio it had admitted: its queued entries and
 *  the utterance now playing when it queued that one. These run the REAL `voice.ts` against the fake browser
 *  engine of `voice.arbiter.test.ts` (its owner harness, `:360-395`), because the ownership scoping being
 *  tested lives in that module.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';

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
