/** AD-1378 (#1935) S2-H: the speech hold. While a hearing capture is listening, new utterances wait in the
 *  queue (never dropped), the utterance already playing is not stopped, and the hold always ends. These run the
 *  REAL `voice.ts` against a fake browser engine, as voice.arbiter.test.ts does. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { cleanup } from '@testing-library/react';

import { clone, fixtures } from '../../__tests__/helpers/ad1378Routes';
import type { HearingAgentView } from '../../components/perception/hearingApi';
import { startHearingLink as startLink } from '../hearingLink';
import { isSpeechPlaybackHeld } from '../speechHold';
import { resetSpeechArbiterForTests } from '../speechQueueStore';
import { applyHearingEvent, resetHearingStoreForTests, useHearingStore, type HearingAgent } from '../../store/useHearingStore';

vi.mock('../ttsPlaybackSignal', () => ({
  startTtsPlaybackSignal: () => ({ resume: () => {}, stop: () => {} }),
}));

interface CapturedEvent {
  type: string;
  utterance_id?: number;
  reason?: string;
  final?: boolean;
}

let speakCalls: FakeUtterance[] = [];
/** UH2 r3: every `speak()` and `play()` made while a hold was live (the first-sound gate must make none). */
let soundsWhileHeld: string[] = [];

class FakeUtterance {
  text: string;
  rate = 1; pitch = 1; volume = 1;
  voice: SpeechSynthesisVoice | null = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(text: string) { this.text = text; }
}

function installGlobals(): void {
  speakCalls = [];
  soundsWhileHeld = [];
  (globalThis as any).SpeechSynthesisUtterance = FakeUtterance;
  (globalThis as any).window = globalThis;
  // No fetch: no server probe, so the browser fallback dispatches in the same tick.
  (globalThis as any).fetch = undefined;
  (globalThis as any).speechSynthesis = {
    cancel: vi.fn(),
    speak: vi.fn((u: FakeUtterance) => {
      if (isSpeechPlaybackHeld()) soundsWhileHeld.push('speak');
      speakCalls.push(u);
      u.onstart?.();
    }),
    getVoices: () => [],
    addEventListener: vi.fn(),
  };
}

async function flush(): Promise<void> {
  for (let i = 0; i < 12; i++) await Promise.resolve();
}

const unsubs: Array<() => void> = [];
const links: Array<() => void> = [];

/** A started link is stopped after the test, even one that failed before it could stop it itself. */
function startHearingLink(): () => void {
  const stop = startLink();
  links.push(stop);
  return stop;
}

async function capture(): Promise<CapturedEvent[]> {
  const events: CapturedEvent[] = [];
  const voice = await import('../voice');
  unsubs.push(voice.onSpeechEvent((e) => {
    events.push({ type: e.type, utterance_id: e.utterance_id, reason: e.reason, ...(e.final !== undefined ? { final: e.final } : {}) });
  }));
  return events;
}

const spoken = (): string[] => speakCalls.map((u) => u.text);

async function endSpoken(index: number): Promise<void> {
  speakCalls[index].onend?.();
  await flush();
}

async function freshVoice() {
  const voice = await import('../voice');
  voice._resetTtsStatusForTests();
  return voice;
}

beforeEach(() => {
  installGlobals();
  resetHearingStoreForTests();
});

afterEach(async () => {
  while (links.length) { try { links.pop()!(); } catch { /* ignore */ } }
  while (unsubs.length) { try { unsubs.pop()!(); } catch { /* ignore */ } }
  const voice = await import('../voice');
  voice._resetSpeechHoldForTests();
  vi.restoreAllMocks();
  vi.useRealTimers();
  cleanup();
});

describe('AD-1378 S2-H the speech hold', () => {
  it('held_entry_waits_then_plays_on_release', async () => {
    const voice = await freshVoice();
    voice.setSpeechPlaybackHold(true);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    voice.speakResponse('Held one.');
    await flush();
    expect(spoken()).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flush();
    expect(spoken()).toEqual(['Held one.']);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
  });

  it('held_entry_not_dropped', async () => {
    const voice = await freshVoice();
    const events = await capture();
    voice.setSpeechPlaybackHold(true);
    voice.speakResponse('One.');
    voice.speakResponse('Two.');
    await flush();
    expect(events.filter((e) => e.type === 'dropped')).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flush();
    expect(spoken()).toEqual(['One.']);
    await endSpoken(0);
    expect(spoken()).toEqual(['One.', 'Two.']);
    expect(events.filter((e) => e.type === 'dropped')).toEqual([]);
  });

  it('in_flight_utterance_not_stopped_by_hold', async () => {
    const voice = await freshVoice();
    const events = await capture();
    voice.speakResponse('Already playing.');
    await flush();
    expect(spoken()).toEqual(['Already playing.']);
    const cancel = (globalThis as any).speechSynthesis.cancel as ReturnType<typeof vi.fn>;
    const cancelsBefore = cancel.mock.calls.length;
    voice.setSpeechPlaybackHold(true);
    voice.speakResponse('Waits.');
    await flush();
    expect(cancel).toHaveBeenCalledTimes(cancelsBefore);
    expect(events.filter((e) => e.type === 'dropped' || e.type === 'end')).toEqual([]);
    // The playing utterance finishes in its own time and says so; the queued one stays held.
    await endSpoken(0);
    expect(events.filter((e) => e.type === 'end')).toHaveLength(1);
    expect(spoken()).toEqual(['Already playing.']);
    voice.setSpeechPlaybackHold(false);
    await flush();
    expect(spoken()).toEqual(['Already playing.', 'Waits.']);
  });

  it('barge_in_drops_held_entries_observably', async () => {
    const voice = await freshVoice();
    const events = await capture();
    voice.setSpeechPlaybackHold(true);
    const a = voice.speakResponse('Held A.');
    const b = voice.speakResponse('Held B.');
    await flush();
    voice.stopSpeaking();
    const drops = events.filter((e) => e.type === 'dropped');
    expect(drops.map((d) => d.utterance_id).sort()).toEqual([a, b].sort());
    expect(drops.every((d) => d.reason === 'barge-in')).toBe(true);
    voice.setSpeechPlaybackHold(false);
    await flush();
    expect(spoken()).toEqual([]);
  });

  it('hold_auto_releases_after_max', async () => {
    vi.useFakeTimers();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    voice.setSpeechPlaybackHold(true);
    voice.speakResponse('Late.');
    await flush();
    await vi.advanceTimersByTimeAsync(voice.SPEECH_HOLD_MAX_MS - 1);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    expect(spoken()).toEqual([]);
    expect(warn).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    await flush();
    expect(spoken()).toEqual(['Late.']);
    expect(warn).toHaveBeenCalledWith('[voice] AD-1378: speech hold released after 65 s without a listening:false');
  });

  it('holding_again_does_not_extend_the_first_hold', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    voice.setSpeechPlaybackHold(true);
    voice.speakResponse('Parked.');
    await flush();
    await vi.advanceTimersByTimeAsync(voice.SPEECH_HOLD_MAX_MS - 1000);
    // Asked for again: not a new hold (the parked entry waits on the first), and not a longer one.
    voice.setSpeechPlaybackHold(true);
    await vi.advanceTimersByTimeAsync(1000);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    await flush();
    expect(spoken()).toEqual(['Parked.']);
  });

  it('releasing_ends_the_timer_so_nothing_fires_later', async () => {
    vi.useFakeTimers();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    voice.setSpeechPlaybackHold(true);
    voice.setSpeechPlaybackHold(false);
    expect(vi.getTimerCount()).toBe(0);
    await vi.advanceTimersByTimeAsync(voice.SPEECH_HOLD_MAX_MS * 2);
    expect(warn).not.toHaveBeenCalled();
  });

  it('idle_queue_dispatch_stays_synchronous_when_not_held', async () => {
    const voice = await freshVoice();
    voice.speakResponse('Right now.');
    // No await between the call and the check: the dispatch ran inside the call, as before the hold existed.
    expect(spoken()).toEqual(['Right now.']);
    await endSpoken(0);
    voice.setSpeechPlaybackHold(true);
    voice.setSpeechPlaybackHold(false);
    voice.speakResponse('And again.');
    expect(spoken()).toEqual(['Right now.', 'And again.']);
  });
});

describe('AD-1378 S2-H the hearing link drives the hold', () => {
  const agent = (): HearingAgent => ({ ...(clone(fixtures.hearingState.agents[0]) as unknown as HearingAgentView), muteKnown: true });
  const ready = () => useHearingStore.setState({ status: 'ready', agents: { 'counselor-0': agent() } });

  it('hearing_link_holds_while_listening', async () => {
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    voice.speakResponse('Not while she listens.');
    await flush();
    expect(spoken()).toEqual([]);
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOff));
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    await flush();
    expect(spoken()).toEqual(['Not while she listens.']);
    stop();
  });

  it('the_link_holds_at_once_when_a_listen_is_already_open', async () => {
    const voice = await freshVoice();
    useHearingStore.setState({
      status: 'ready',
      agents: { 'counselor-0': { ...agent(), listening: true, listen_id: 'listen-1' } },
    });
    const stop = startHearingLink();
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    stop();
  });

  it('stopping_the_link_releases_the_hold', async () => {
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    stop();
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    // Unsubscribed: a later listen holds nothing.
    applyHearingEvent('hearing_listening_changed', { ...clone(fixtures.eventHearingListeningOn), listen_id: 'listen-2' });
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
  });

  it('a_hold_that_ended_itself_is_not_taken_again_by_unrelated_changes', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    await vi.advanceTimersByTimeAsync(voice.SPEECH_HOLD_MAX_MS);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    // The store still says she is listening (the false was lost); a change elsewhere must not hold again.
    useHearingStore.setState({ notice: { 'counselor-0': 'something else' } });
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    stop();
  });
});

/** UH2 r1b (Architect rev 1b, section 3): the first-sound gate and the listen identities. The server path is
 *  faked (fetch and Audio), as in voice.pipelining.test.tsx and voice.prefetch.bf918.test.tsx. */
let createdAudios: FakeAudio[] = [];
/** 'resolve': play() settles at once and fires 'play'. 'pendingNoPlay': play() stays pending with no 'play'
 *  event until the test rejects it, as when the autoplay policy refuses it later. */
let playMode: 'resolve' | 'pendingNoPlay' | 'pending' = 'resolve';
/** UH2 r2b: 'pending' models the HTML media element: play() queues 'play' and returns a promise that settles
 *  when `deliverData()` makes the media playable; pause() queues 'pause' and aborts the pending promise;
 *  events run when the test calls `runMedia()` (a browser task). `refusePlay` rejects play() with
 *  NotAllowedError and fires no 'play'. The other modes leave `paused` and `currentTime` undefined. */
let refusePlay = false;
/** The next this-many pause() calls on a pending-mode element throw, leaving it playing. */
let pauseThrows = 0;
/** UH2 r3: pause() on a pending-mode element keeps the AbortError of the play() it aborts until `deliverAbort()`
 *  (a browser may deliver it after later media events). */
let deferAbort = false;
/** UH2 r4: the 'playing' task is queued without moving the clock (the element has cached media, readyState 4);
 *  `advanceClock()` is the moment it sounds. Chrome can deliver 'playing' after a pause() or a re-play, with
 *  the clock still at 0. Default off. */
let onsetLag = false;
const mediaTasks: Array<() => void> = [];
function runMedia(): void {
  while (mediaTasks.length > 0) mediaTasks.shift()!();
}

class FakeAudio {
  src: string;
  volume = 1;
  playbackRate = 1;
  preservesPitch = true;
  discarded = false;
  paused: boolean | undefined;
  currentTime: number | undefined;
  readyState = 0;
  playingEvents = 0;
  private readonly _media = playMode === 'pending';
  private _listeners: Record<string, Array<() => void>> = {};
  private _rejectPlay: ((err: unknown) => void) | null = null;
  private _resolvePlay: (() => void) | null = null;
  private _heldAbort: ((err: unknown) => void) | null = null;
  pause = vi.fn(() => {
    if (this._media) {
      if (pauseThrows > 0) { pauseThrows -= 1; throw new Error('pause() failed'); }
      if (this.paused) return;
      this.paused = true;
      const reject = this._takePending();
      if (deferAbort) this._heldAbort = reject;
      mediaTasks.push(() => {
        this.emit('pause');
        if (!deferAbort) reject?.(new DOMException('The play() request was interrupted by a call to pause().', 'AbortError'));
      });
      return;
    }
    this.emit('pause');
    const reject = this._rejectPlay;
    this._rejectPlay = null;
    if (reject !== null) reject(new DOMException('The play() request was interrupted by a call to pause().', 'AbortError'));
  });
  play = vi.fn((): Promise<void> => {
    if (isSpeechPlaybackHeld()) soundsWhileHeld.push('play');
    if (this._media) return this._playMedia();
    if (playMode === 'pendingNoPlay') return new Promise<void>((_resolve, reject) => { this._rejectPlay = reject; });
    this.emit('play');
    return Promise.resolve();
  });
  removeAttribute = vi.fn(() => { this.discarded = true; });
  load = vi.fn();
  constructor(src: string) {
    this.src = src;
    if (this._media) { this.paused = true; this.currentTime = 0; if (onsetLag) this.readyState = 4; }
    createdAudios.push(this);
  }
  private _playMedia(): Promise<void> {
    if (refusePlay) return Promise.reject(new DOMException('play() failed because the user did not interact with the document first.', 'NotAllowedError'));
    const wasPaused = this.paused;
    this.paused = false;
    if (wasPaused) mediaTasks.push(() => this.emit('play'));
    if (this.readyState >= 4) {
      this._startSounding();
      return Promise.resolve();
    }
    return new Promise<void>((resolve, reject) => { this._resolvePlay = resolve; this._rejectPlay = reject; });
  }
  private _startSounding(): void {
    if (!onsetLag) this.currentTime = (this.currentTime ?? 0) + 0.1;
    mediaTasks.push(() => { this.playingEvents += 1; this.emit('playing'); });
  }
  /** With `onsetLag`: the element sounds, but only if it is playing. */
  advanceClock(): void {
    if (this.paused === false) this.currentTime = (this.currentTime ?? 0) + 0.1;
  }
  private _takePending(): ((err: unknown) => void) | null {
    const reject = this._rejectPlay;
    this._rejectPlay = null;
    this._resolvePlay = null;
    return reject;
  }
  /** The media data arrives: a playing element starts to sound (the clock advances, 'playing' is queued). */
  deliverData(): void {
    this.readyState = 4;
    if (this.paused !== false) return;
    this._startSounding();
    const resolve = this._resolvePlay;
    this._resolvePlay = null;
    this._rejectPlay = null;
    if (resolve !== null) resolve();
  }
  /** The AbortError of the play() that a deferred-abort pause() interrupted arrives. */
  deliverAbort(): void {
    const reject = this._heldAbort;
    this._heldAbort = null;
    reject?.(new DOMException('The play() request was interrupted by a call to pause().', 'AbortError'));
  }
  /** The attachment fails to load: one task fires 'error' and rejects a pending play(). */
  failLoad(): void {
    const reject = this._takePending();
    mediaTasks.push(() => {
      this.emit('error');
      reject?.(new DOMException('The element has no supported sources.', 'NotSupportedError'));
    });
  }
  addEventListener(ev: string, fn: () => void): void {
    (this._listeners[ev] ||= []).push(fn);
  }
  emit(ev: string): void {
    for (const fn of (this._listeners[ev] || [])) fn();
  }
  end(): void { this.emit('ended'); }
  rejectPlayNow(): void {
    const reject = this._rejectPlay;
    this._rejectPlay = null;
    if (reject !== null) reject(new DOMException('play() failed because the user did not interact with the document first.', 'NotAllowedError'));
  }
}

interface ServerPlan {
  pipelining: boolean;
  backend?: string;
  /** The first status probe stays pending until `release()`. */
  holdStatus?: boolean;
  /** The nth (1-based) TTS answer stays pending until `release()`. */
  holdTts?: number[];
  failTts?: number[];
}

function installServer(plan: ServerPlan) {
  createdAudios = [];
  playMode = 'resolve';
  refusePlay = false;
  pauseThrows = 0;
  deferAbort = false;
  onsetLag = false;
  mediaTasks.length = 0;
  (globalThis as any).Audio = FakeAudio;
  const posted: string[] = [];
  const held: Array<() => void> = [];
  let nth = 0;
  let holdStatus = plan.holdStatus === true;
  (globalThis as any).fetch = vi.fn(async (url: string, opts?: { body?: string }): Promise<any> => {
    if (url.endsWith('/api/avatars/tts/status')) {
      const status = { ok: true, json: async () => ({ enabled: true, backend: plan.backend ?? 'piper', sentence_pipelining_enabled: plan.pipelining }) };
      if (holdStatus) { holdStatus = false; return new Promise((resolve) => { held.push(() => resolve(status)); }); }
      return status;
    }
    if (url === '/api/avatars/tts') {
      posted.push(JSON.parse(opts?.body ?? '{}').text);
      nth += 1;
      const answer = plan.failTts?.includes(nth)
        ? { ok: false, json: async () => ({}) }
        : { ok: true, json: async () => ({ backend: 'piper', audio_attachment_id: String.fromCharCode(97 + nth).repeat(64), mime: 'audio/wav', visemes: [], duration_ms: 0 }) };
      if (plan.holdTts?.includes(nth)) return new Promise((resolve) => { held.push(() => resolve(answer)); });
      return answer;
    }
    throw new Error(`unexpected fetch to ${url}`);
  });
  return { posted, release: (): void => { const next = held.shift(); if (next) next(); } };
}

/** Enough microtask turns for a probe, a POST and a three-sentence prefetch (harness only). */
async function flushLong(): Promise<void> {
  for (let i = 0; i < 150; i++) await Promise.resolve();
}

async function hopsUntil(done: () => boolean, max = 400): Promise<number> {
  let hops = 0;
  while (!done() && hops < max) { await Promise.resolve(); hops += 1; }
  return hops;
}

const played = (): number[] => createdAudios.map((a) => a.play.mock.calls.length);
const ofType = (events: CapturedEvent[], type: string): CapturedEvent[] => events.filter((e) => e.type === type);

const hearingAgent = (id = 'counselor-0'): HearingAgent => ({
  ...(clone(fixtures.hearingState.agents[0]) as unknown as HearingAgentView), agent_id: id, muteKnown: true,
});
const readyHearing = (...ids: string[]) => useHearingStore.setState({
  status: 'ready',
  agents: Object.fromEntries((ids.length > 0 ? ids : ['counselor-0']).map((id) => [id, hearingAgent(id)])),
});
const listenOn = (listenId: string, agentId = 'counselor-0') => applyHearingEvent('hearing_listening_changed', { ...clone(fixtures.eventHearingListeningOn), agent_id: agentId, listen_id: listenId });
const listenOff = (listenId: string, agentId = 'counselor-0') => applyHearingEvent('hearing_listening_changed', { ...clone(fixtures.eventHearingListeningOff), agent_id: agentId, listen_id: listenId });

/** Measured on the code before the gate existed (see the hand-back): microtask turns from `speakResponse`
 *  until `audio.play()` on the first sound of a no-hold reply. */
const SINGLE_CALL_HOPS = 7;
const PIPELINED_HOPS = 11;

describe('AD-1378 UH2 r1b the first-sound gate (finding 4)', () => {
  afterEach(async () => {
    // A gated entry plays when the hold is reset: stop it first.
    const voice = await import('../voice');
    voice.stopSpeaking();
    voice._resetSpeechHoldForTests();
    vi.unstubAllGlobals();
    (globalThis as any).Audio = undefined;
    playMode = 'resolve';
    refusePlay = false;
    mediaTasks.length = 0;
  });

  it('p01_no_hold_adds_no_await_or_microtask', async () => {
    const single = installServer({ pipelining: false });
    const voice = await freshVoice();
    voice.speakResponse('One sentence here.');
    const singleHops = await hopsUntil(() => (createdAudios[0]?.play.mock.calls.length ?? 0) > 0);
    expect(single.posted).toEqual(['One sentence here.']);
    // Measured on the code before the gate existed; a gate awaited with no hold adds hops.
    expect(singleHops).toBe(SINGLE_CALL_HOPS);

    voice.stopSpeaking();
    voice._resetTtsStatusForTests();
    installServer({ pipelining: true });
    voice.speakResponse('One. Two.');
    const pipelinedHops = await hopsUntil(() => (createdAudios[0]?.play.mock.calls.length ?? 0) > 0);
    expect(pipelinedHops).toBe(PIPELINED_HOPS);
  });

  it('p02_hold_during_status_probe_keeps_browser_fallback_silent_until_release', async () => {
    const f = installServer({ pipelining: false, backend: 'browser', holdStatus: true });
    const voice = await freshVoice();
    voice.speakResponse('Probe me.');
    await flushLong();
    expect(spoken()).toEqual([]);
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    expect(spoken()).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual(['Probe me.']);
  });

  it('p03_hold_during_single_call_post_keeps_play_silent_until_release', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    voice.speakResponse('Single call.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    expect(createdAudios).toHaveLength(1);
    expect(played()).toEqual([0]);
    expect(ofType(events, 'start')).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(played()).toEqual([1]);
    expect(events.map((e) => e.type)).toEqual(['start']);
    createdAudios[0].end();
    await flushLong();
    expect(events.map((e) => e.type)).toEqual(['start', 'end']);
  });

  it('p04_hold_before_first_pipelined_sentence_holds_it_then_plays_in_order', async () => {
    const f = installServer({ pipelining: true, holdTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('One. Two. Three.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    expect(played().every((n) => n === 0)).toBe(true);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(f.posted).toEqual(['One.', 'Two.', 'Three.']);
    expect(played()).toEqual([1, 0, 0]);
    createdAudios[0].end();
    await flushLong();
    expect(played()).toEqual([1, 1, 0]);
    createdAudios[1].end();
    await flushLong();
    expect(played()).toEqual([1, 1, 1]);
  });

  it('p05_hold_after_sentence_zero_sounded_does_not_delay_later_sentences', async () => {
    installServer({ pipelining: true });
    const voice = await freshVoice();
    const events = await capture();
    voice.speakResponse('One. Two.');
    await flushLong();
    expect(played()).toEqual([1, 0]);
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].end();
    await flushLong();
    expect(played()).toEqual([1, 1]);
    expect(ofType(events, 'dropped')).toEqual([]);
  });

  it('p06_failed_preparation_while_held_keeps_the_browser_fallback_silent_until_release', async () => {
    const f = installServer({ pipelining: false, holdTts: [1], failTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('Fallback me.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    expect(spoken()).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual(['Fallback me.']);
  });

  it('p07_rejected_first_play_while_held_keeps_the_browser_fallback_silent_until_release', async () => {
    installServer({ pipelining: false });
    const voice = await freshVoice();
    const events = await capture();
    playMode = 'pendingNoPlay';
    voice.speakResponse('Refused once.');
    await flushLong();
    expect(played()).toEqual([1]);
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    expect(spoken()).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual(['Refused once.']);
    expect(ofType(events, 'dropped')).toEqual([]);
  });

  it('p08_a_sounding_utterance_is_never_paused_or_cancelled_by_a_hold', async () => {
    installServer({ pipelining: false });
    const voice = await freshVoice();
    const events = await capture();
    readyHearing();
    const stop = startHearingLink();
    voice.speakResponse('Already sounding.');
    await flushLong();
    expect(played()).toEqual([1]);
    const cancel = (globalThis as any).speechSynthesis.cancel as ReturnType<typeof vi.fn>;
    const cancelsBefore = cancel.mock.calls.length;
    voice.setSpeechPlaybackHold(true);
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    await flushLong();
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    expect(createdAudios[0].pause).not.toHaveBeenCalled();
    expect(cancel).toHaveBeenCalledTimes(cancelsBefore);
    expect(events.map((e) => e.type)).toEqual(['start']);
    createdAudios[0].end();
    await flushLong();
    expect(events.map((e) => e.type)).toEqual(['start', 'end']);
    stop();
  });

  it('p09_stop_while_gated_drops_once_at_once_and_discards_the_audio', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Gated.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    expect(createdAudios).toHaveLength(1);
    voice.stopSpeaking();
    await flush();
    const drops = ofType(events, 'dropped');
    expect(drops).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    expect(createdAudios[0].discarded).toBe(true);
    expect(played()).toEqual([0]);
    expect(ofType(events, 'start')).toEqual([]);
    expect(ofType(events, 'end')).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(ofType(events, 'dropped')).toHaveLength(1);
    expect(spoken()).toEqual([]);
  });

  it('p10_after_a_stop_cancels_a_gated_entry_the_next_one_dispatches_on_release_not_on_the_join_timeout', async () => {
    vi.useFakeTimers();
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('Gated.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.stopSpeaking();
    await flushLong();
    voice.speakResponse('Next.');
    await flushLong();
    expect(f.posted).toEqual(['Gated.']);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    // Fake time has not moved: only the release can have dispatched it.
    expect(f.posted).toEqual(['Gated.', 'Next.']);
    expect(played()).toEqual([0, 1]);
  });

  it('p11_a_gated_entry_survives_46_s_of_hold_with_no_timeout_no_drop_and_no_early_dispatch', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    voice.speakResponse('Gated.');
    voice.speakResponse('Behind.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    await vi.advanceTimersByTimeAsync(46_000);
    await flushLong();
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    expect(played()).toEqual([0]);
    expect(ofType(events, 'dropped')).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    // The join timeout never ran, so the entry behind waits for this one to end.
    expect(played()).toEqual([1]);
    expect(f.posted).toEqual(['Gated.']);
    createdAudios[0].end();
    await flushLong();
    expect(f.posted).toEqual(['Gated.', 'Behind.']);
  });

  it('p12_after_release_the_join_timer_is_re_armed_for_the_full_45_s_from_the_gate_passing', async () => {
    vi.useFakeTimers();
    const voice = await freshVoice();
    const f = installServer({ pipelining: false, holdTts: [1] });
    voice.speakResponse('First.');
    voice.speakResponse('Second.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    await vi.advanceTimersByTimeAsync(40_000);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(played()).toEqual([1]);
    await vi.advanceTimersByTimeAsync(voice.SPEECH_JOIN_TIMEOUT_MS - 1);
    await flushLong();
    expect(f.posted).toEqual(['First.']);
    await vi.advanceTimersByTimeAsync(1);
    await flushLong();
    expect(f.posted).toEqual(['First.', 'Second.']);
  });

  it('p13_at_the_65_s_max_the_hold_releases_itself_the_gated_entry_plays_and_one_warning_is_logged', async () => {
    vi.useFakeTimers();
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('Gated.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    await vi.advanceTimersByTimeAsync(voice.SPEECH_HOLD_MAX_MS - 1);
    await flushLong();
    expect(played()).toEqual([0]);
    expect(warn).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    await flushLong();
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    expect(played()).toEqual([1]);
    expect(warn).toHaveBeenCalledTimes(1);
  });

  it('p14_a_takeover_by_a_newer_dispatch_wakes_a_gated_entry_which_is_dropped_and_never_plays', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const a = voice.speakResponse('Old.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    // A new queue state: the old entry's wait ends, as when another surface takes the device.
    resetSpeechArbiterForTests();
    await flush();
    voice.speakResponse('New.');
    await flushLong();
    expect(f.posted).toEqual(['Old.']);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(ofType(events, 'dropped')).toEqual([{ type: 'dropped', utterance_id: a, reason: 'cancelled-before-audio' }]);
    expect(f.posted).toEqual(['Old.', 'New.']);
    expect(played()).toEqual([0, 1]);
  });

  it('p15_entries_behind_a_gated_one_stay_unstarted_and_flushable_then_play_after_it_in_order', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const a = voice.speakResponse('Gated.');
    const b = voice.speakResponse('Behind one.');
    const c = voice.speakResponse('Behind two.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    expect(f.posted).toEqual(['Gated.']);
    voice.flushSpeechQueue('tidy');
    expect(ofType(events, 'dropped').map((e) => [e.utterance_id, e.reason])).toEqual([[c, 'tidy'], [b, 'tidy']]);
    expect(ofType(events, 'dropped').some((e) => e.utterance_id === a)).toBe(false);
  });

  it('p15b_unflushed_entries_behind_a_gated_one_play_after_it_in_order', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('Gated.');
    voice.speakResponse('Behind one.');
    voice.speakResponse('Behind two.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(f.posted).toEqual(['Gated.']);
    expect(played()).toEqual([1]);
    createdAudios[0].end();
    await flushLong();
    expect(f.posted).toEqual(['Gated.', 'Behind one.']);
    createdAudios[1].end();
    await flushLong();
    expect(f.posted).toEqual(['Gated.', 'Behind one.', 'Behind two.']);
    expect(played()).toEqual([1, 1, 1]);
  });

  it('p16_a_gated_utterance_records_no_first_audio_measure', async () => {
    const measure = vi.fn();
    vi.stubGlobal('performance', { now: () => Date.now(), measure, getEntriesByName: () => [], clearMeasures: vi.fn() });
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('Gated.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    createdAudios[0].emit('playing');
    expect(measure).not.toHaveBeenCalled();
    // Control: an utterance that was never held is still measured.
    createdAudios[0].end();
    await flushLong();
    voice.speakResponse('Free.');
    await flushLong();
    createdAudios[1].emit('playing');
    expect(measure.mock.calls.map((c) => c[0])).toEqual(['bf918:first-audio']);
  });

  it('x01_a_new_hold_taken_as_the_old_one_ends_keeps_the_gated_entry_waiting', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    voice.speakResponse('Gated.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.setSpeechPlaybackHold(false);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(played()).toEqual([0]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(played()).toEqual([1]);
  });

  it('x02_a_renewed_hold_keeps_the_same_release_so_a_gated_entry_plays_when_the_last_listen_ends', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    readyHearing();
    const stop = startHearingLink();
    voice.speakResponse('Gated.');
    await flushLong();
    listenOn('listen-1');
    f.release();
    await flushLong();
    listenOn('listen-2');
    await flushLong();
    expect(played()).toEqual([0]);
    listenOff('listen-2');
    await flushLong();
    expect(played()).toEqual([1]);
    stop();
  });

  it('x03_the_test_reset_wakes_a_gated_entry_which_is_dropped', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Gated.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice._resetTtsStatusForTests();
    await flush();
    expect(ofType(events, 'dropped')).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
    expect(played()).toEqual([0]);
  });

  it('x04_a_first_play_rejected_after_its_play_event_is_not_held', async () => {
    installServer({ pipelining: false });
    const voice = await freshVoice();
    playMode = 'pendingNoPlay';
    voice.speakResponse('Started then refused.');
    await flushLong();
    createdAudios[0].emit('play');
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    expect(spoken()).toEqual(['Started then refused.']);
  });

  it('x05_stop_while_the_first_pipelined_sentence_is_gated_drops_once_and_discards_every_prepared_sentence', async () => {
    const f = installServer({ pipelining: true, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('One. Two. Three.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.stopSpeaking();
    await flushLong();
    expect(ofType(events, 'dropped')).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
    expect(ofType(events, 'start')).toEqual([]);
    expect(ofType(events, 'end')).toEqual([]);
    expect(createdAudios.every((a) => a.discarded)).toBe(true);
    expect(played().every((n) => n === 0)).toBe(true);
  });

  it('x06_stop_while_the_browser_fallback_waits_after_the_status_probe_drops_once', async () => {
    const f = installServer({ pipelining: false, backend: 'browser', holdStatus: true });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Probe me.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.stopSpeaking();
    await flush();
    expect(ofType(events, 'dropped')).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual([]);
  });

  it('x07_stop_while_a_rejected_first_play_waits_for_its_fallback_drops_once', async () => {
    installServer({ pipelining: false });
    const voice = await freshVoice();
    const events = await capture();
    playMode = 'pendingNoPlay';
    const id = voice.speakResponse('Refused once.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    voice.stopSpeaking();
    await flush();
    expect(ofType(events, 'dropped')).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
    expect(ofType(events, 'start')).toEqual([]);
    expect(ofType(events, 'end')).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual([]);
    expect(ofType(events, 'dropped')).toHaveLength(1);
    expect(createdAudios[0].discarded).toBe(true);
  });
});

/** UH2 r2b: a reply whose elements follow the HTML media model (see FakeAudio), spoken and dispatched. */
async function pendingReply(plan: ServerPlan, text: string) {
  const f = installServer(plan);
  playMode = 'pending';
  const voice = await freshVoice();
  const events = await capture();
  const id = voice.speakResponse(text);
  await flushLong();
  return { f, voice, events, id };
}

const kinds = (events: CapturedEvent[]): string[] => events.map((e) => e.type);

/** Lands a stop at the point where the first-sound gate has resolved and its caller has not yet resumed: the
 *  gate's last step re-arms the entry's join timer. Install it after the dispatch (which arms that timer too). */
function stopWhenTheGatePasses(voice: typeof import('../voice')): { landed: () => boolean } {
  const timers = globalThis.setTimeout;
  let landed = false;
  vi.spyOn(globalThis, 'setTimeout').mockImplementation(((fn: TimerHandler, ms?: number, ...args: unknown[]) => {
    if (!landed && ms === voice.SPEECH_JOIN_TIMEOUT_MS) { landed = true; voice.stopSpeaking(); }
    return timers(fn as () => void, ms, ...args);
  }) as typeof setTimeout);
  return { landed: () => landed };
}

/** The terminal rule: per utterance (single-call replies), one terminal; `end` if and only if a `start` was
 *  emitted, otherwise `dropped`; no `start` after the terminal. */
function expectTerminalRule(events: CapturedEvent[]): void {
  for (const id of new Set(events.map((e) => e.utterance_id))) {
    const mine = events.filter((e) => e.utterance_id === id);
    const starts = mine.filter((e) => e.type === 'start').length;
    const ends = mine.filter((e) => e.type === 'end').length;
    const drops = mine.filter((e) => e.type === 'dropped').length;
    expect(ends + drops, `terminals of utterance ${id}`).toBe(1);
    expect(ends, `ends of utterance ${id}`).toBe(starts);
    const terminalAt = mine.findIndex((e) => e.type === 'end' || e.type === 'dropped');
    expect(mine.slice(terminalAt + 1).some((e) => e.type === 'start')).toBe(false);
  }
}

describe('AD-1378 UH2 r2b the hold gate repaired (findings 1, 2, 3 and 5)', () => {
  afterEach(async () => {
    const voice = await import('../voice');
    voice.stopSpeaking();
    voice._resetSpeechHoldForTests();
    vi.unstubAllGlobals();
    (globalThis as any).Audio = undefined;
    playMode = 'resolve';
    refusePlay = false;
    onsetLag = false;
    mediaTasks.length = 0;
  });

  it('p24a_a_hold_taken_while_the_attachment_loads_keeps_a_single_reply_silent_until_release', async () => {
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    const audio = createdAudios[0];
    runMedia();
    expect(kinds(events)).toEqual(['start']);
    voice.setSpeechPlaybackHold(true);
    audio.deliverData();
    runMedia();
    await flushLong();
    expect(audio.paused).toBe(true);
    expect(audio.currentTime).toBe(0);
    expect(audio.playingEvents).toBe(0);
    expect(kinds(events)).toEqual(['start']);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    await flushLong();
    expect(audio.play).toHaveBeenCalledTimes(2);
    expect(audio.paused).toBe(false);
    expect(audio.playingEvents).toBe(1);
    audio.end();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expectTerminalRule(events);
  });

  it('p24b_a_hold_taken_while_sentence_zero_loads_keeps_it_silent_and_sentence_one_waits_for_the_release', async () => {
    const { voice, events } = await pendingReply({ pipelining: true }, 'One. Two. Three.');
    const first = createdAudios[0];
    voice.setSpeechPlaybackHold(true);
    runMedia();
    first.deliverData();
    runMedia();
    await flushLong();
    expect(first.currentTime).toBe(0);
    expect(first.playingEvents).toBe(0);
    expect(kinds(events)).toEqual(['start']);
    expect(played().slice(1)).toEqual([0, 0]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    await flushLong();
    expect(first.playingEvents).toBe(1);
    expect(played()[1]).toBe(0);
    first.end();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expect(played()[1]).toBe(1);
  });

  it('p25_a_re_play_after_a_held_pause_fires_no_second_start_and_a_second_listen_before_playing_holds_it_again', async () => {
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    const audio = createdAudios[0];
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    await flushLong();
    expect(audio.play).toHaveBeenCalledTimes(2);
    expect(ofType(events, 'start')).toHaveLength(1);
    // The gate's own pause() queued its 'pause' and the AbortError of the first attempt: both arrive after the re-play.
    expect(kinds(events)).toEqual(['start']);
    expect(spoken()).toEqual([]);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    runMedia();
    expect(audio.paused).toBe(true);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    expect(audio.play).toHaveBeenCalledTimes(3);
    audio.deliverData();
    runMedia();
    audio.end();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
  });

  type SweepSite = 'g1' | 'g2_single' | 'g2_pipeline' | 'g3' | 'held_pause';

  /** UH2 r3 F1: a hold released and then retaken `k` microtask turns later, at one first-sound site. The hold is
   *  taken and released either directly or as `hearingLink` does (accepted `listen_id`s). Returns the sound counts
   *  at the retake and after it, so a caller can tell a sound that was held back from one that came first. */
  async function retakeRun(site: SweepSite, k: number, viaLink: boolean) {
    installGlobals();
    resetHearingStoreForTests();
    resetSpeechArbiterForTests();
    const voice = await freshVoice();
    voice._resetSpeechHoldForTests();
    const events = await capture();
    if (viaLink) { readyHearing(); startHearingLink(); }
    const take = (n: number): void => { if (viaLink) listenOn(`listen-${n}`); else voice.setSpeechPlaybackHold(true); };
    const release = (n: number): void => { if (viaLink) listenOff(`listen-${n}`); else voice.setSpeechPlaybackHold(false); };
    let f: ReturnType<typeof installServer>;
    if (site === 'g1') f = installServer({ pipelining: false, backend: 'browser', holdStatus: true });
    else if (site === 'g2_single') f = installServer({ pipelining: false, holdTts: [1] });
    else if (site === 'g2_pipeline') f = installServer({ pipelining: true, holdTts: [1] });
    else f = installServer({ pipelining: false });
    if (site === 'g3') playMode = 'pendingNoPlay';
    if (site === 'held_pause') playMode = 'pending';
    voice.speakResponse(site === 'g2_pipeline' ? 'One. Two. Three.' : 'Single call.');
    await flushLong();
    if (site === 'held_pause') runMedia();
    take(1);
    if (site === 'g1' || site === 'g2_single' || site === 'g2_pipeline') f.release();
    if (site === 'g3') createdAudios[0].rejectPlayNow();
    await flushLong();
    if (site === 'held_pause') runMedia();
    // A first sound counts as made by `speak()`, or by the `play()` that is the re-play of the held-pause.
    const sounds = (): number => (site === 'g2_single' || site === 'g2_pipeline' ? played()[0]
      : site === 'held_pause' ? Math.max(0, played()[0] - 1) : speakCalls.length);
    expect(sounds()).toBe(0);
    release(1);
    for (let i = 0; i < k; i++) await Promise.resolve();
    const atRetake = sounds();
    take(2);
    await flushLong();
    if (site === 'held_pause') { runMedia(); await flushLong(); }
    const afterRetake = sounds();
    release(2);
    await flushLong();
    if (site === 'held_pause') { runMedia(); await flushLong(); }
    const final = sounds();
    if (site === 'g1' || site === 'g3') await endSpoken(0);
    else { voice.stopSpeaking(); runMedia(); await flushLong(); }
    const result = { atRetake, afterRetake, final, whileHeld: [...soundsWhileHeld], events: [...events] };
    voice.stopSpeaking();
    voice._resetSpeechHoldForTests();
    runMedia();
    await flush();
    while (links.length) { try { links.pop()!(); } catch { /* ignore */ } }
    while (unsubs.length) { try { unsubs.pop()!(); } catch { /* ignore */ } }
    return result;
  }

  const sweepSites: SweepSite[] = ['g1', 'g2_single', 'g2_pipeline', 'g3', 'held_pause'];
  for (const site of sweepSites) {
    it(`p38_${site}_a_hold_retaken_k_microtasks_after_its_release_keeps_the_first_sound_back_until_the_final_release`, async () => {
      let heldBack = 0;
      const bad: string[] = [];
      for (const viaLink of [false, true]) {
        for (let k = 0; k <= 10; k++) {
          const run = await retakeRun(site, k, viaLink);
          const why = `k=${k} viaLink=${viaLink}`;
          if (run.whileHeld.length > 0) bad.push(`${why}: ${run.whileHeld.join()} while held`);
          if (run.afterRetake !== run.atRetake) bad.push(`${why}: a first sound landed after the hold was retaken`);
          if (site === 'held_pause' ? run.final < 1 : run.final !== 1) bad.push(`${why}: ${run.final} first sounds after the final release`);
          try { expectTerminalRule(run.events); } catch { bad.push(`${why}: terminal rule broken`); }
          if (run.atRetake === 0) heldBack += 1;
        }
      }
      expect(bad).toEqual([]);
      // The sweep reaches the window: at some k the retake lands before the side effect.
      expect(heldBack).toBeGreaterThan(0);
    });
  }

  it('p40_an_element_failure_while_a_retaken_hold_has_the_gate_waiting_again_is_recorded_and_ends_the_utterance_only_at_the_final_release', async () => {
    for (const site of ['held_pause', 'g3'] as const) {
      for (let k = 0; k <= 5; k++) {
        installGlobals();
        resetSpeechArbiterForTests();
        const voice = await freshVoice();
        voice._resetSpeechHoldForTests();
        const events = await capture();
        installServer({ pipelining: false });
        playMode = site === 'g3' ? 'pendingNoPlay' : 'pending';
        voice.speakResponse('Single call.');
        await flushLong();
        if (site === 'held_pause') runMedia();
        voice.setSpeechPlaybackHold(true);
        if (site === 'g3') createdAudios[0].rejectPlayNow();
        await flushLong();
        runMedia();
        voice.setSpeechPlaybackHold(false);
        for (let i = 0; i < k; i++) await Promise.resolve();
        voice.setSpeechPlaybackHold(true);
        await flushLong();
        runMedia();
        if (site === 'g3') createdAudios[0].emit('error'); else createdAudios[0].failLoad();
        runMedia();
        await flushLong();
        runMedia();
        const why = `${site} k=${k}`;
        expect(ofType(events, 'end'), `${why}: an end while held`).toEqual([]);
        expect(soundsWhileHeld, why).toEqual([]);
        voice.setSpeechPlaybackHold(false);
        await flushLong();
        runMedia();
        await flushLong();
        if (site === 'g3') await endSpoken(0);
        expect(ofType(events, 'end'), `${why}: one end at the final release`).toHaveLength(1);
        expectTerminalRule(events);
        voice.stopSpeaking();
        voice._resetSpeechHoldForTests();
        runMedia();
        while (unsubs.length) { try { unsubs.pop()!(); } catch { /* ignore */ } }
      }
    }
  });

  it('p41_a_hold_retaken_after_a_release_keeps_the_join_timer_suspended_so_a_46_s_hold_drops_nothing_and_releases_nothing_early', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    for (const site of ['g2_single', 'g2_pipeline'] as const) {
      for (const viaLink of [false, true]) {
        let heldBack = 0;
        for (let k = 0; k <= 5; k++) {
          installGlobals();
          resetHearingStoreForTests();
          resetSpeechArbiterForTests();
          const voice = await freshVoice();
          voice._resetSpeechHoldForTests();
          const events = await capture();
          if (viaLink) { readyHearing(); startHearingLink(); }
          const take = (n: number): void => { if (viaLink) listenOn(`listen-${n}`); else voice.setSpeechPlaybackHold(true); };
          const release = (n: number): void => { if (viaLink) listenOff(`listen-${n}`); else voice.setSpeechPlaybackHold(false); };
          const f = installServer({ pipelining: site === 'g2_pipeline', holdTts: [1] });
          const why = `${site} k=${k} viaLink=${viaLink}`;
          voice.speakResponse(site === 'g2_pipeline' ? 'One. Two. Three.' : 'Gated.');
          voice.speakResponse('Behind.');
          await flushLong();
          take(1);
          f.release();
          await flushLong();
          release(1);
          for (let i = 0; i < k; i++) await Promise.resolve();
          const atRetake = played()[0];
          take(2);
          await flushLong();
          // Longer than the 45 s join timer, shorter than the 65 s hold maximum of the retaken hold.
          await vi.advanceTimersByTimeAsync(46_000);
          await flushLong();
          expect(soundsWhileHeld, why).toEqual([]);
          expect(voice.isSpeechPlaybackHeld(), why).toBe(true);
          if (atRetake === 0) {
            heldBack += 1;
            expect(played()[0], `${why}: a first sound while held`).toBe(0);
            expect(events, `${why}: an event while held`).toEqual([]);
          }
          release(2);
          await flushLong();
          // A sound that came before the retake legitimately ends the gate's job: the join timer then runs as usual.
          if (atRetake > 0) {
            voice.stopSpeaking();
            voice._resetSpeechHoldForTests();
            await flushLong();
            expectTerminalRule(events);
            while (links.length) { try { links.pop()!(); } catch { /* ignore */ } }
            while (unsubs.length) { try { unsubs.pop()!(); } catch { /* ignore */ } }
            continue;
          }
          // A join timer that ran during the hold would have settled this entry, and the one behind it would dispatch now.
          expect(f.posted.includes('Behind.'), `${why}: the entry behind dispatched at the release`).toBe(false);
          expect(ofType(events, 'dropped'), why).toEqual([]);
          expect(played()[0], `${why}: first sound after the final release`).toBe(1);
          // The re-armed timer runs a full 45 s from the final release, not from the first one.
          await vi.advanceTimersByTimeAsync(voice.SPEECH_JOIN_TIMEOUT_MS - 1);
          await flushLong();
          expect(f.posted.includes('Behind.'), `${why}: the join timer ran short`).toBe(false);
          voice.stopSpeaking();
          voice._resetSpeechHoldForTests();
          await flushLong();
          expectTerminalRule(events);
          while (links.length) { try { links.pop()!(); } catch { /* ignore */ } }
          while (unsubs.length) { try { unsubs.pop()!(); } catch { /* ignore */ } }
        }
        // The sweep reaches the retake before the side effect (k = 0..2 is the window).
        expect(heldBack, `${site} viaLink=${viaLink}`).toBeGreaterThanOrEqual(3);
      }
    }
  });

  it('p39_a_late_abort_error_after_a_gate_owned_settlement_fires_no_event_and_no_browser_speech', async () => {
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    deferAbort = true;
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    runMedia();
    createdAudios[0].failLoad();
    runMedia();
    await flushLong();
    expect(kinds(events)).toEqual(['start']);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    createdAudios[0].deliverAbort();
    runMedia();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expect(spoken()).toEqual([]);
    expectTerminalRule(events);
  });

  it('p08b_an_utterance_that_reported_playing_is_never_paused_and_a_hold_delays_none_of_its_sentences', async () => {
    const { voice, events } = await pendingReply({ pipelining: true }, 'One. Two.');
    runMedia();
    createdAudios[0].deliverData();
    runMedia();
    await flushLong();
    expect(createdAudios[0].playingEvents).toBe(1);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(createdAudios[0].pause).not.toHaveBeenCalled();
    createdAudios[0].end();
    await flushLong();
    expect(played()).toEqual([1, 1]);
    expect(kinds(events)).toEqual(['start', 'end']);
  });

  it('p08c_an_utterance_whose_media_clock_advanced_is_never_paused_even_before_its_playing_event', async () => {
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    runMedia();
    createdAudios[0].deliverData();
    expect(createdAudios[0].currentTime).toBeGreaterThan(0);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(createdAudios[0].pause).not.toHaveBeenCalled();
    runMedia();
    createdAudios[0].end();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
  });

  it('p08d_a_reported_playing_with_the_clock_still_at_zero_is_not_onset_and_a_hold_pauses_it', async () => {
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    const audio = createdAudios[0];
    runMedia();
    audio.deliverData();
    runMedia();
    audio.currentTime = 0;
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(audio.pause).toHaveBeenCalledTimes(1);
    expect(audio.paused).toBe(true);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    await flushLong();
    expect(audio.play).toHaveBeenCalledTimes(2);
    expect(audio.paused).toBe(false);
    audio.end();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expectTerminalRule(events);
  });

  it('p09b_a_stop_while_held_paused_after_its_start_fires_one_final_end_and_no_dropped', async () => {
    const { voice, events } = await pendingReply({ pipelining: true }, 'One. Two. Three.');
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    runMedia();
    expect(createdAudios[0].paused).toBe(true);
    voice.stopSpeaking();
    await flushLong();
    expect(events.map((e) => [e.type, e.final])).toEqual([['start', undefined], ['end', true]]);
    expect(createdAudios.every((a) => a.discarded)).toBe(true);
    expect(played()[0]).toBe(1);
    expect(played().slice(1)).toEqual([0, 0]);
  });

  it('p26a_an_attachment_error_while_g3_waits_fires_no_end_and_does_not_advance_the_pipeline', async () => {
    installServer({ pipelining: true });
    const voice = await freshVoice();
    const events = await capture();
    playMode = 'pendingNoPlay';
    voice.speakResponse('One. Two. Three.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    createdAudios[0].emit('error');
    await flushLong();
    expect(ofType(events, 'start')).toEqual([]);
    expect(ofType(events, 'end')).toEqual([]);
    expect(ofType(events, 'dropped')).toEqual([]);
    expect(played().slice(1)).toEqual([0, 0]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual(['One.']);
    expect(kinds(events)).toEqual(['start']);
    speakCalls[0].onend?.();
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expect(played()[1]).toBe(1);
  });

  it('p26b_an_attachment_error_while_held_paused_fires_no_end_until_release_and_sentence_one_waits', async () => {
    const { voice, events } = await pendingReply({ pipelining: true }, 'One. Two. Three.');
    runMedia();
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].failLoad();
    runMedia();
    await flushLong();
    expect(kinds(events)).toEqual(['start']);
    expect(played()[1]).toBe(0);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(events.map((e) => [e.type, e.final])).toEqual([['start', undefined], ['end', false]]);
    expect(played()[1]).toBe(1);
  });

  it('p26c_a_pause_event_while_g3_waits_is_not_a_stop_and_fires_no_end', async () => {
    installServer({ pipelining: false });
    const voice = await freshVoice();
    const events = await capture();
    playMode = 'pendingNoPlay';
    voice.speakResponse('Refused once.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    createdAudios[0].emit('pause');
    await flushLong();
    expect(events).toEqual([]);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(spoken()).toEqual(['Refused once.']);
  });

  it('p26d_an_ended_event_while_held_paused_is_recorded_and_ends_the_utterance_only_at_release', async () => {
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    createdAudios[0].end();
    await flushLong();
    expect(kinds(events)).toEqual(['start']);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expect(createdAudios[0].play).toHaveBeenCalledTimes(1);
  });

  it('p33_a_stop_while_sentence_zero_waits_in_g3_drops_the_pipelined_utterance_once', async () => {
    installServer({ pipelining: true });
    const voice = await freshVoice();
    const events = await capture();
    playMode = 'pendingNoPlay';
    const id = voice.speakResponse('One. Two. Three.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    voice.stopSpeaking();
    await flushLong();
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
    expect(played().slice(1)).toEqual([0, 0]);
  });

  it('p34_a_stop_while_held_paused_before_the_play_event_drops_once_and_no_start_follows_it', async () => {
    const { voice, events, id } = await pendingReply({ pipelining: true }, 'One. Two. Three.');
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    voice.stopSpeaking();
    await flushLong();
    runMedia();
    await flushLong();
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('p35_a_re_play_refused_after_a_held_pause_ends_the_started_utterance_with_one_end_and_speaks_nothing', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    runMedia();
    refusePlay = true;
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(kinds(events)).toEqual(['start', 'end']);
    expect(spoken()).toEqual([]);
    expect(warn).toHaveBeenCalledTimes(1);
  });

  it('p36_a_hold_taken_while_a_later_sentence_is_still_pending_neither_pauses_nor_delays_it', async () => {
    const { voice, events } = await pendingReply({ pipelining: true }, 'One. Two. Three.');
    const [first, second] = createdAudios;
    runMedia();
    first.deliverData();
    runMedia();
    first.end();
    await flushLong();
    runMedia();
    expect(second.play).toHaveBeenCalledTimes(1);
    expect(second.paused).toBe(false);
    expect(second.currentTime).toBe(0);
    expect(kinds(events)).toEqual(['start', 'end', 'start']);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    runMedia();
    expect(second.pause).not.toHaveBeenCalled();
    second.deliverData();
    runMedia();
    await flushLong();
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    expect(second.playingEvents).toBe(1);
    expect(second.currentTime).toBeGreaterThan(0);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    expect(second.play).toHaveBeenCalledTimes(1);
    expect(kinds(events)).toEqual(['start', 'end', 'start']);
  });

  it('p37_a_pause_that_throws_when_the_hold_pauses_a_pending_sentence_does_not_swallow_the_stops_pause_event', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const { voice, events } = await pendingReply({ pipelining: true }, 'One. Two. Three.');
    runMedia();
    pauseThrows = 1;
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(createdAudios[0].pause).toHaveBeenCalledTimes(1);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(createdAudios[0].play).toHaveBeenCalledTimes(2);
    voice.stopSpeaking();
    runMedia();
    await flushLong();
    expect(events.map((e) => [e.type, e.final])).toEqual([['start', undefined], ['end', true]]);
  });

  /** UH2 r4 F1: no media event is proof of onset. A queued 'playing' can arrive after the gate's pause() or after
   *  the re-play with the clock still at 0 (`onsetLag`); a hold retaken then must still pause the element. */
  async function onsetLagRun(site: 'single' | 'pipeline', k: number, staleWhilePaused: boolean, viaLink: boolean): Promise<void> {
    resetSpeechArbiterForTests();
    const voice = await freshVoice();
    voice._resetSpeechHoldForTests();
    const events = await capture();
    if (viaLink) { readyHearing(); startHearingLink(); }
    const take = (n: number): void => { if (viaLink) listenOn(`listen-${n}`); else voice.setSpeechPlaybackHold(true); };
    const release = (n: number): void => { if (viaLink) listenOff(`listen-${n}`); else voice.setSpeechPlaybackHold(false); };
    installServer({ pipelining: site === 'pipeline' });
    playMode = 'pending';
    onsetLag = true;
    voice.speakResponse(site === 'pipeline' ? 'One. Two. Three.' : 'Single call.');
    await flushLong();
    const audio = createdAudios[0];
    expect(audio.paused).toBe(false);
    expect(audio.currentTime).toBe(0);
    take(1);
    await flushLong();
    expect(audio.pause).toHaveBeenCalledTimes(1);
    expect(audio.paused).toBe(true);
    if (staleWhilePaused) runMedia();
    release(1);
    for (let i = 0; i < k; i++) await Promise.resolve();
    if (!staleWhilePaused) runMedia();
    await flushLong();
    runMedia();
    expect(audio.play).toHaveBeenCalledTimes(2);
    expect(audio.paused).toBe(false);
    expect(audio.currentTime).toBe(0);
    take(2);
    await flushLong();
    runMedia();
    expect(audio.pause, 'the retaken hold pauses the element').toHaveBeenCalledTimes(2);
    expect(audio.paused, 'paused while held').toBe(true);
    audio.advanceClock();
    expect(audio.currentTime, 'the clock stays at 0 while held').toBe(0);
    expect(soundsWhileHeld).toEqual([]);
    expect(kinds(events)).toEqual(['start']);
    release(2);
    await flushLong();
    expect(audio.play).toHaveBeenCalledTimes(3);
    expect(audio.paused).toBe(false);
    expect(audio.currentTime, 'no first sound before the final release').toBe(0);
    audio.advanceClock();
    expect(audio.currentTime).toBeGreaterThan(0);
    runMedia();
    if (site === 'single') audio.end(); else { voice.stopSpeaking(); runMedia(); }
    await flushLong();
    expect(soundsWhileHeld).toEqual([]);
    expect(kinds(events)).toEqual(['start', 'end']);
    expectTerminalRule(events);
  }

  for (const site of ['single', 'pipeline'] as const) {
    for (const k of [0, 1, 2]) {
      it(`p42_${site}_k${k}_a_stale_playing_after_the_release_is_not_onset_so_a_retaken_hold_still_pauses_the_element`, async () => {
        await onsetLagRun(site, k, false, site === 'pipeline');
      });
    }
  }

  it('p42_single_a_stale_playing_delivered_while_the_element_is_still_held_paused_is_not_onset_via_the_link', async () => {
    await onsetLagRun('single', 1, true, true);
  });

  it('p42_pipeline_a_stale_playing_delivered_while_the_element_is_still_held_paused_is_not_onset', async () => {
    await onsetLagRun('pipeline', 0, true, false);
  });

  it('p42b_a_hold_that_cannot_read_a_clock_retires_nothing_so_a_later_hold_still_pauses_the_element_at_zero', async () => {
    const { voice } = await pendingReply({ pipelining: false }, 'Single call.');
    const audio = createdAudios[0];
    runMedia();
    audio.currentTime = undefined;
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(audio.pause).not.toHaveBeenCalled();
    voice.setSpeechPlaybackHold(false);
    audio.currentTime = 0;
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(audio.pause).toHaveBeenCalledTimes(1);
  });

  it('p42c_a_hold_retaken_while_the_gate_owns_an_element_whose_pause_threw_does_not_pause_it_a_second_time', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const { voice } = await pendingReply({ pipelining: false }, 'Single call.');
    const audio = createdAudios[0];
    runMedia();
    pauseThrows = 1;
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(audio.pause).toHaveBeenCalledTimes(1);
    voice.setSpeechPlaybackHold(false);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    expect(audio.pause).toHaveBeenCalledTimes(1);
  });

  it('p27a_g1_a_stop_after_the_gate_passes_and_before_the_browser_fallback_speaks_drops_once', async () => {
    vi.useFakeTimers();
    const f = installServer({ pipelining: false, backend: 'browser', holdStatus: true });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Probe me.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    const stop = stopWhenTheGatePasses(voice);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(stop.landed()).toBe(true);
    expect(spoken()).toEqual([]);
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('p27b_g2_single_a_stop_after_the_gate_passes_and_before_play_drops_once_and_never_plays', async () => {
    vi.useFakeTimers();
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Single call.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    const stop = stopWhenTheGatePasses(voice);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(stop.landed()).toBe(true);
    expect(played()).toEqual([0]);
    expect(createdAudios[0].discarded).toBe(true);
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('p27c_g2_pipelined_a_stop_after_the_gate_passes_and_before_sentence_zero_plays_drops_once', async () => {
    vi.useFakeTimers();
    const f = installServer({ pipelining: true, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('One. Two. Three.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    const stop = stopWhenTheGatePasses(voice);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(stop.landed()).toBe(true);
    expect(played().every((n) => n === 0)).toBe(true);
    expect(createdAudios.every((a) => a.discarded)).toBe(true);
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('p27d_g3_a_stop_after_the_gate_passes_and_before_the_fallback_speaks_drops_once', async () => {
    vi.useFakeTimers();
    installServer({ pipelining: false });
    const voice = await freshVoice();
    const events = await capture();
    playMode = 'pendingNoPlay';
    const id = voice.speakResponse('Refused once.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    createdAudios[0].rejectPlayNow();
    await flushLong();
    const stop = stopWhenTheGatePasses(voice);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(stop.landed()).toBe(true);
    expect(spoken()).toEqual([]);
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('p27e_held_pause_re_play_a_stop_after_the_gate_passes_and_before_the_re_play_ends_it_with_one_end', async () => {
    vi.useFakeTimers();
    const { voice, events } = await pendingReply({ pipelining: false }, 'Single call.');
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    const stop = stopWhenTheGatePasses(voice);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    expect(stop.landed()).toBe(true);
    expect(createdAudios[0].play).toHaveBeenCalledTimes(1);
    expect(createdAudios[0].paused).toBe(true);
    expect(kinds(events)).toEqual(['start', 'end']);
  });

  it('p29_every_utterance_gets_one_terminal_end_if_and_only_if_a_start_was_emitted_and_no_start_follows_it', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    playMode = 'pending';
    const voice = await freshVoice();
    const events = await capture();
    const gated = voice.speakResponse('Gated A.');
    await flushLong();
    voice.setSpeechPlaybackHold(true);
    f.release();
    await flushLong();
    voice.stopSpeaking();
    await flushLong();
    const heldPaused = voice.speakResponse('Held B.');
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    runMedia();
    voice.stopSpeaking();
    await flushLong();
    voice.setSpeechPlaybackHold(false);
    const plain = voice.speakResponse('Plain C.');
    await flushLong();
    runMedia();
    createdAudios[createdAudios.length - 1].deliverData();
    runMedia();
    createdAudios[createdAudios.length - 1].end();
    await flushLong();
    expect(events.map((e) => [e.utterance_id, e.type])).toEqual([
      [gated, 'dropped'], [heldPaused, 'start'], [heldPaused, 'end'], [plain, 'start'], [plain, 'end'],
    ]);
    expectTerminalRule(events);
  });

  it('p30c_voice_does_not_re_export_the_hold_taken_hook', async () => {
    const voice = await freshVoice();
    expect(Object.keys(voice)).not.toContain('onSpeechHoldTaken');
  });

  it('p31_while_held_paused_the_join_timer_is_suspended_re_armed_in_full_and_no_first_audio_is_measured', async () => {
    vi.useFakeTimers();
    const measure = vi.fn();
    vi.stubGlobal('performance', { now: () => Date.now(), measure, getEntriesByName: () => [], clearMeasures: vi.fn() });
    const f = installServer({ pipelining: false });
    playMode = 'pending';
    const voice = await freshVoice();
    voice.speakResponse('First.');
    voice.speakResponse('Second.');
    await flushLong();
    runMedia();
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    await vi.advanceTimersByTimeAsync(46_000);
    await flushLong();
    expect(f.posted).toEqual(['First.']);
    voice.setSpeechPlaybackHold(false);
    await flushLong();
    runMedia();
    createdAudios[0].deliverData();
    runMedia();
    expect(measure).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(voice.SPEECH_JOIN_TIMEOUT_MS - 1);
    await flushLong();
    expect(f.posted).toEqual(['First.']);
    await vi.advanceTimersByTimeAsync(1);
    await flushLong();
    expect(f.posted).toEqual(['First.', 'Second.']);
  });

  it('p32_the_gate_cleanup_invariant_no_waker_or_join_control_survives_80_stop_and_reset_cycles', async () => {
    vi.useFakeTimers();
    const voice = await freshVoice();
    const counts = (): { wakers: number; joins: number } => (voice as any)._firstSoundGateCountsForTests();
    const events = await capture();
    for (let cycle = 0; cycle < 80; cycle++) {
      const f = installServer({ pipelining: false, holdTts: [1] });
      voice.speakResponse('Prepared but held.');
      await flushLong();
      voice.setSpeechPlaybackHold(true);
      f.release();
      await flushLong();
      expect(counts()).toEqual({ wakers: 1, joins: 1 });
      if (cycle % 2) voice._resetTtsStatusForTests(); else voice.stopSpeaking();
      await flushLong();
      expect(counts()).toEqual({ wakers: 0, joins: 0 });
      expect(createdAudios[0].discarded).toBe(true);
      voice.setSpeechPlaybackHold(false);
      await flushLong();
    }
    expect(ofType(events, 'dropped')).toHaveLength(80);
  });

  it('s01_a_stop_during_the_status_probe_drops_once_and_speaks_nothing', async () => {
    const f = installServer({ pipelining: false, backend: 'browser', holdStatus: true });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Probe me.');
    await flushLong();
    voice.stopSpeaking();
    f.release();
    await flushLong();
    expect(spoken()).toEqual([]);
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('s02_a_stop_during_the_tts_post_discards_the_audio_and_drops_once', async () => {
    const f = installServer({ pipelining: false, holdTts: [1] });
    const voice = await freshVoice();
    const events = await capture();
    const id = voice.speakResponse('Single call.');
    await flushLong();
    voice.stopSpeaking();
    f.release();
    await flushLong();
    expect(played()).toEqual([0]);
    expect(createdAudios[0].discarded).toBe(true);
    expect(events).toEqual([{ type: 'dropped', utterance_id: id, reason: 'cancelled-before-audio' }]);
  });

  it('s03_a_stop_after_sentence_zero_started_plays_no_later_sentence_and_discards_the_prepared_ones', async () => {
    installServer({ pipelining: true });
    const voice = await freshVoice();
    const events = await capture();
    voice.speakResponse('One. Two. Three.');
    await flushLong();
    expect(played()).toEqual([1, 0, 0]);
    voice.stopSpeaking();
    await flushLong();
    expect(played()).toEqual([1, 0, 0]);
    expect(createdAudios.slice(1).every((a) => a.discarded)).toBe(true);
    expect(events.map((e) => [e.type, e.final])).toEqual([['start', undefined], ['end', true]]);
  });

  it('s04_a_stop_between_two_sentences_ends_the_arbiters_wait_at_once', async () => {
    vi.useFakeTimers();
    const f = installServer({ pipelining: true, holdTts: [2] });
    const voice = await freshVoice();
    voice.speakResponse('One. Two.');
    await flushLong();
    createdAudios[0].end();
    await flushLong();
    voice.stopSpeaking();
    await flushLong();
    voice.speakResponse('After.');
    await flushLong();
    expect(f.posted).toEqual(['One.', 'Two.', 'After.']);
  });

  it('s06_a_hold_released_and_taken_again_in_one_turn_leaves_the_queued_entries_unstarted_and_flushable', async () => {
    const voice = await freshVoice();
    const events = await capture();
    voice.setSpeechPlaybackHold(true);
    const a = voice.speakResponse('Queued A.');
    const b = voice.speakResponse('Queued B.');
    await flushLong();
    voice.setSpeechPlaybackHold(false);
    voice.setSpeechPlaybackHold(true);
    await flushLong();
    voice.flushSpeechQueue('tidy');
    expect(ofType(events, 'dropped').map((e) => e.utterance_id)).toEqual([b, a]);
    expect(spoken()).toEqual([]);
  });
});

describe('AD-1378 UH2 r1b the hearing link tracks listen identities (finding 5)', () => {
  const agent = hearingAgent;
  const ready = readyHearing;

  it('p17_a_new_listen_identity_after_the_hold_expired_holds_again', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    listenOn('listen-1');
    await vi.advanceTimersByTimeAsync(voice.SPEECH_HOLD_MAX_MS);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    listenOn('listen-2');
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    voice.speakResponse('Not now.');
    await flush();
    expect(spoken()).toEqual([]);
    stop();
  });

  it('p18_a_new_identity_while_held_restarts_the_max', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    listenOn('listen-1');
    await vi.advanceTimersByTimeAsync(40_000);
    listenOn('listen-2');
    await vi.advanceTimersByTimeAsync(30_000);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    await vi.advanceTimersByTimeAsync(34_999);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    await vi.advanceTimersByTimeAsync(1);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    stop();
  });

  it('p19_the_same_identity_repeated_does_not_extend_the_hold', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    listenOn('listen-1');
    await vi.advanceTimersByTimeAsync(40_000);
    listenOn('listen-1');
    await vi.advanceTimersByTimeAsync(24_999);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    await vi.advanceTimersByTimeAsync(1);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    stop();
  });

  it('p20_unrelated_store_changes_neither_take_nor_release_the_hold', async () => {
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    const unrelated = (n: number): void => {
      useHearingStore.setState({ notice: { 'counselor-0': `note ${n}` } });
      useHearingStore.setState((s) => ({ agents: { ...s.agents, 'counselor-0': { ...s.agents['counselor-0'], muted: !s.agents['counselor-0'].muted } } }));
      useHearingStore.setState({ status: 'ready' });
    };
    unrelated(1);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    listenOn('listen-1');
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    unrelated(2);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    listenOff('listen-1');
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    unrelated(3);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    // A hold taken elsewhere is not the link's to end: a store change with no listens leaves it be.
    voice.setSpeechPlaybackHold(true);
    unrelated(4);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    stop();
  });

  it('p21_the_hold_releases_only_when_the_set_of_live_listens_is_empty', async () => {
    const voice = await freshVoice();
    ready('counselor-0', 'ops-0');
    const stop = startHearingLink();
    listenOn('listen-1', 'counselor-0');
    listenOn('listen-2', 'ops-0');
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    listenOff('listen-1', 'counselor-0');
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    listenOff('listen-2', 'ops-0');
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    stop();
  });

  it('p22_a_listening_entry_with_a_null_listen_id_holds_and_a_later_id_renews_without_releasing', async () => {
    vi.useFakeTimers();
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    const voice = await freshVoice();
    useHearingStore.setState({ status: 'ready', agents: { 'counselor-0': { ...agent(), listening: true, listen_id: null } } });
    const stop = startHearingLink();
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    await vi.advanceTimersByTimeAsync(40_000);
    listenOn('listen-1');
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    await vi.advanceTimersByTimeAsync(30_000);
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    await vi.advanceTimersByTimeAsync(35_000);
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    stop();
  });

  it('p23_a_stale_listening_false_for_an_older_listen_id_changes_nothing', async () => {
    const voice = await freshVoice();
    ready();
    const stop = startHearingLink();
    listenOn('listen-1');
    listenOn('listen-2');
    listenOff('listen-1');
    expect(useHearingStore.getState().agents['counselor-0'].listen_id).toBe('listen-2');
    expect(voice.isSpeechPlaybackHeld()).toBe(true);
    listenOff('listen-2');
    expect(voice.isSpeechPlaybackHeld()).toBe(false);
    stop();
  });
});
