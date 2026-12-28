/** BF-1148 (#2034 F342): the page's one reading of "speech plays now", alone and written by the real voice.ts. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { isSpeechPlaying, noteSpeechEvent, onSpeechPlayingChange } from '../speechPlaying';
import * as voice from '../voice';

class UtteranceDouble {
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  text: string;
  constructor(text: string) { this.text = text; }
}

beforeEach(() => {
  voice._resetTtsStatusForTests();
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('BF-1148 the reading', () => {
  it('S-1 a start plays, an end is over, and a listener hears each change once', () => {
    const heard: boolean[] = [];
    const off = onSpeechPlayingChange((playing) => { heard.push(playing); });
    noteSpeechEvent({ type: 'dropped' });
    expect(isSpeechPlaying()).toBe(false);
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'dropped' });
    expect(isSpeechPlaying()).toBe(true);
    noteSpeechEvent({ type: 'end' });
    noteSpeechEvent({ type: 'end' });
    expect(isSpeechPlaying()).toBe(false);
    expect(heard).toEqual([true, false]);
    off();
    noteSpeechEvent({ type: 'start' });
    expect(heard).toEqual([true, false]);
  });

  it('S-2 with no end it is over at the ceiling, which each start sets again', () => {
    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(44_999);
    expect(isSpeechPlaying()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(isSpeechPlaying()).toBe(false);

    noteSpeechEvent({ type: 'start', expected_ms: 100_000 });
    vi.advanceTimersByTime(129_999);
    expect(isSpeechPlaying(), 'a long chunk has a longer ceiling').toBe(true);
    vi.advanceTimersByTime(1);
    expect(isSpeechPlaying()).toBe(false);

    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(10_000);
    noteSpeechEvent({ type: 'end' });
    vi.advanceTimersByTime(10_000);
    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(30_000);
    expect(isSpeechPlaying(), 'the first speech left no timer').toBe(true);
  });

  it('S-3 between two sentences it still plays, for at most 5 s', () => {
    noteSpeechEvent({ type: 'end', final: false });
    expect(isSpeechPlaying(), 'an end alone starts nothing').toBe(false);
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'end', final: false });
    vi.advanceTimersByTime(4_999);
    expect(isSpeechPlaying()).toBe(true);
    noteSpeechEvent({ type: 'start' });
    vi.advanceTimersByTime(5_001);
    expect(isSpeechPlaying(), 'the next sentence replaced the 5 s').toBe(true);
    noteSpeechEvent({ type: 'end', final: false });
    vi.advanceTimersByTime(5_000);
    expect(isSpeechPlaying()).toBe(false);
  });

  it('S-4 the tail counts from the end', () => {
    expect(isSpeechPlaying(500), 'nothing has played').toBe(false);
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'end' });
    vi.advanceTimersByTime(499);
    expect(isSpeechPlaying(500)).toBe(true);
    expect(isSpeechPlaying()).toBe(false);
    vi.advanceTimersByTime(1);
    expect(isSpeechPlaying(500)).toBe(false);
  });

  it('S-8 the ceiling holds by the clock, also before its timer has run', () => {
    const heard: boolean[] = [];
    onSpeechPlayingChange((playing) => { heard.push(playing); });
    const startedAt = Date.now();
    noteSpeechEvent({ type: 'start' });
    vi.setSystemTime(startedAt + 44_999); // this moves the clock and runs no timer
    expect(isSpeechPlaying()).toBe(true);
    vi.setSystemTime(startedAt + 45_000);
    expect(isSpeechPlaying()).toBe(false);
    expect(isSpeechPlaying(500), 'the tail counts from the ceiling').toBe(true);
    vi.setSystemTime(startedAt + 45_500);
    expect(isSpeechPlaying(500)).toBe(false);
    expect(heard, 'premise: the timer has not run').toEqual([true]);
    vi.advanceTimersByTime(45_000);
    expect(heard).toEqual([true, false]);
    expect(isSpeechPlaying(500), 'the late timer does not move the end').toBe(false);

    // Again, and now a view opens and new speech starts before the late timer has run.
    noteSpeechEvent({ type: 'start' });
    vi.setSystemTime(Date.now() + 45_000);
    let view = isSpeechPlaying(); // as a view does it: read, then listen
    onSpeechPlayingChange((playing) => { view = playing; });
    expect(view, 'premise: over by the clock').toBe(false);
    expect(heard, 'premise: this timer has not run either').toEqual([true, false, true]);
    noteSpeechEvent({ type: 'start' });
    expect(view, 'the new view hears of the next speech').toBe(true);
    expect(heard, 'and the first listener hears both changes').toEqual([true, false, true, false, true]);
  });

  it('S-9 a late end of an older utterance does not end the one that plays', () => {
    noteSpeechEvent({ type: 'start', utterance_id: 1 });
    noteSpeechEvent({ type: 'start', utterance_id: 2 });
    noteSpeechEvent({ type: 'end', utterance_id: 1, final: false });
    vi.advanceTimersByTime(5_000);
    expect(isSpeechPlaying(), 'nor does it set the 5 s').toBe(true);
    noteSpeechEvent({ type: 'end', utterance_id: 1 });
    expect(isSpeechPlaying()).toBe(true);
    noteSpeechEvent({ type: 'end', utterance_id: 2 });
    expect(isSpeechPlaying()).toBe(false);
  });
});

describe('BF-1148 voice.ts writes it', () => {
  it('S-5 with every event, before its listeners hear the event', () => {
    const spoken: { utterance: UtteranceDouble | null } = { utterance: null };
    vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
    vi.stubGlobal('speechSynthesis', {
      cancel: () => undefined,
      speak: (utterance: UtteranceDouble) => { spoken.utterance = utterance; utterance.onstart?.(); },
      getVoices: () => [],
      addEventListener: () => undefined,
    });
    vi.stubGlobal('fetch', undefined); // voice.ts then speaks through the browser at once
    const seen: Array<[string, boolean]> = [];
    const off = voice.onSpeechEvent((event) => { seen.push([event.type, isSpeechPlaying()]); });
    voice.speakResponse('Report.', undefined, 'peer');
    expect(spoken.utterance, 'premise: the browser speaks it').not.toBeNull();
    spoken.utterance!.onend?.();
    off();
    expect(seen).toEqual([['start', true], ['end', false]]);
  });

  it('S-6 a stop between two sentences ends it at once', () => {
    noteSpeechEvent({ type: 'start' });
    noteSpeechEvent({ type: 'end', final: false });
    expect(isSpeechPlaying()).toBe(true);
    voice.stopSpeaking();
    expect(isSpeechPlaying()).toBe(false);
  });

  it('S-7 a stop for a surface that is not speaking leaves it', () => {
    noteSpeechEvent({ type: 'start' });
    voice.stopSpeakingFor('another-surface', 'test');
    expect(isSpeechPlaying()).toBe(true);
  });

  it('S-10 a new dispatch that cancels what plays ends it at once, before any event says so', async () => {
    const spoken: UtteranceDouble[] = [];
    vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
    vi.stubGlobal('speechSynthesis', {
      cancel: () => undefined, // it reports nothing yet
      speak: (utterance: UtteranceDouble) => { spoken.push(utterance); },
      getVoices: () => [],
      addEventListener: () => undefined,
    });
    vi.stubGlobal('fetch', undefined); // voice.ts then speaks through the browser at once
    const heard: string[] = [];
    const off = voice.onSpeechEvent((event) => { heard.push(event.type); });
    voice.speakResponse('A long report.', undefined, 'peer');
    voice.speakResponse('The next one.', undefined, 'peer');
    await vi.advanceTimersByTimeAsync(1_000);
    spoken[0].onstart?.(); // so its ceiling is 1 s later than the end of the queue's wait
    await vi.advanceTimersByTimeAsync(43_999);
    expect(spoken, 'premise: the queue still waits for the first').toHaveLength(1);
    expect(isSpeechPlaying(), 'premise: the first plays').toBe(true);
    await vi.advanceTimersByTimeAsync(1);
    expect(spoken, 'premise: the next one is dispatched').toHaveLength(2);
    expect(heard, 'premise: no end has come, and the next one has not started').toEqual(['start']);
    expect(isSpeechPlaying()).toBe(false);
    spoken[0].onerror?.(); // the late report of the cancel
    expect(isSpeechPlaying()).toBe(false);
    spoken[1].onstart?.();
    expect(isSpeechPlaying(), 'the next one counts from its own start').toBe(true);
    off();
  });
});
