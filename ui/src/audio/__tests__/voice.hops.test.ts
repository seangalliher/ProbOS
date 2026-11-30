/** AD-1378 UH2 r2b: the no-hold path of the first-sound gate costs no microtask at a sentence boundary
 *  (finding 5), and the hold's take-only hook (`onSpeechHoldTaken`) fires on a take and never on a renewal. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import * as voice from '../voice';

let audios: FakeAudio[] = [];

class FakeUtterance {
  text: string;
  rate = 1; pitch = 1; volume = 1; voice = null;
  constructor(text: string) { this.text = text; }
}

class FakeAudio {
  src: string;
  volume = 1;
  playbackRate = 1;
  preservesPitch = true;
  played = 0;
  private listeners: Record<string, Array<() => void>> = {};
  constructor(src: string) { this.src = src; audios.push(this); }
  addEventListener(kind: string, fn: () => void): void { (this.listeners[kind] ??= []).push(fn); }
  emit(kind: string): void { for (const fn of this.listeners[kind] ?? []) fn(); }
  play(): Promise<void> { this.played += 1; this.emit('play'); return Promise.resolve(); }
  pause(): void { this.emit('pause'); }
  removeAttribute(): void {}
  load(): void {}
}

/** Microtask turns until `done`; the harness counts, it never sleeps. */
async function hops(done: () => boolean): Promise<number> {
  let turns = 0;
  while (!done() && turns < 500) { await Promise.resolve(); turns += 1; }
  expect(done()).toBe(true);
  return turns;
}

describe('AD-1378 UH2 r2b no-hold pipelining costs no microtask between sentences (finding 5)', () => {
  beforeEach(() => {
    audios = [];
    voice._resetTtsStatusForTests();
    vi.stubGlobal('window', globalThis);
    vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance);
    vi.stubGlobal('Audio', FakeAudio);
    vi.stubGlobal('speechSynthesis', { cancel: vi.fn(), speak: vi.fn(), getVoices: () => [], addEventListener: vi.fn() });
    let nth = 0;
    vi.stubGlobal('fetch', async (url: string) => (url.endsWith('/status')
      ? { ok: true, json: async () => ({ enabled: true, backend: 'piper', sentence_pipelining_enabled: true }) }
      : { ok: true, json: async () => ({ backend: 'piper', audio_attachment_id: String.fromCharCode(98 + nth++).repeat(64), visemes: [], duration_ms: 0 }) }));
  });

  afterEach(() => {
    voice.stopSpeaking();
    voice._resetSpeechHoldForTests();
    vi.unstubAllGlobals();
  });

  it('p28_without_a_hold_each_sentence_boundary_takes_three_microtask_turns_as_before_the_gate', async () => {
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    voice.speakResponse('First. Second. Third.');
    await hops(() => audios[0]?.played === 1);
    await hops(() => audios.length === 3);
    audios[0].emit('ended');
    const firstToSecond = await hops(() => audios[1]?.played === 1);
    audios[1].emit('ended');
    const secondToThird = await hops(() => audios[2]?.played === 1);
    audios[2].emit('ended');
    // Measured on the code before the gate existed (UH1-b): 3 and 3.
    expect({ firstToSecond, secondToThird }).toEqual({ firstToSecond: 3, secondToThird: 3 });
  });
});

describe('AD-1378 UH2 r2b the hold-taken hook (property 30)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  async function freshHold() {
    vi.resetModules();
    return import('../speechHold');
  }

  it('p30a_the_listener_runs_once_on_the_take_after_the_hold_is_set_and_never_on_a_renewal', async () => {
    const hold = await freshHold();
    const heldWhenCalled: boolean[] = [];
    const listener = vi.fn(() => { heldWhenCalled.push(hold.isSpeechPlaybackHeld()); });
    hold.onSpeechHoldTaken(listener);
    hold.setSpeechPlaybackHold(true);
    expect(heldWhenCalled).toEqual([true]);
    hold.renewSpeechPlaybackHold();
    hold.setSpeechPlaybackHold(true);
    expect(listener).toHaveBeenCalledTimes(1);
    hold.setSpeechPlaybackHold(false);
    hold.setSpeechPlaybackHold(true);
    expect(listener).toHaveBeenCalledTimes(2);
    hold._resetSpeechHoldForTests();
  });

  it('p30b_a_throwing_listener_still_lets_the_hold_be_taken_and_logs_one_warning', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const hold = await freshHold();
    hold.onSpeechHoldTaken(() => { throw new Error('listener failed'); });
    expect(() => hold.renewSpeechPlaybackHold()).not.toThrow();
    expect(hold.isSpeechPlaybackHeld()).toBe(true);
    expect(warn).toHaveBeenCalledTimes(1);
    hold._resetSpeechHoldForTests();
  });

  it('p30d_registering_again_replaces_the_listener_and_a_hold_with_no_listener_is_taken_as_before', async () => {
    const hold = await freshHold();
    hold.setSpeechPlaybackHold(true);
    expect(hold.isSpeechPlaybackHeld()).toBe(true);
    hold.setSpeechPlaybackHold(false);
    const first = vi.fn();
    const second = vi.fn();
    hold.onSpeechHoldTaken(first);
    hold.onSpeechHoldTaken(second);
    hold.setSpeechPlaybackHold(true);
    expect(first).not.toHaveBeenCalled();
    expect(second).toHaveBeenCalledTimes(1);
    hold._resetSpeechHoldForTests();
  });
});
