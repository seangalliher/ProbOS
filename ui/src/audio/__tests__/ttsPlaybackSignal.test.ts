/**
 * AD-1378 (#1935) S1 item 4 = S2 section 11 item 5: the TTS playback signal. `voice.ts` is replaced by
 * a listener registry the test drives, so every event is exactly the one the case names.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import { installRoutes, uninstallRoutes, type InstalledRoutes } from '../../__tests__/helpers/ad1378Routes';
import { startTtsPlaybackSignal, TTS_PLAYBACK_URL, type TtsPlaybackSignal } from '../ttsPlaybackSignal';

const hoisted = vi.hoisted(() => ({ listeners: new Set<(event: unknown) => void>() }));

vi.mock('../voice', () => ({
  onSpeechEvent: (listener: (event: unknown) => void) => {
    hoisted.listeners.add(listener);
    return () => { hoisted.listeners.delete(listener); };
  },
}));

const ROUTE = 'POST /api/audio/tts-playback';
const utterance = {} as SpeechSynthesisUtterance;

let routes: InstalledRoutes | undefined;
let signal: TtsPlaybackSignal | undefined;

function emit(event: Record<string, unknown>): void {
  for (const listener of [...hoisted.listeners]) listener({ utterance, ...event });
}

const start = (over: Record<string, unknown> = {}) => ({
  type: 'start', agent_id: 'counselor-0', source: 'server', utterance_id: 7, expected_ms: 2500, ...over,
});
const end = (over: Record<string, unknown> = {}) => ({
  type: 'end', agent_id: 'counselor-0', source: 'server', utterance_id: 7, ...over,
});

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
  await new Promise((resolve) => setTimeout(resolve, 0));
}

function deferred(): { promise: Promise<void>; resolve(): void } {
  let resolve!: () => void;
  const promise = new Promise<void>((r) => { resolve = r; });
  return { promise, resolve };
}

function begin(answer: { status?: number } | (() => never) = { status: 204 }): InstalledRoutes {
  routes = installRoutes({ [ROUTE]: answer });
  signal = startTtsPlaybackSignal();
  return routes;
}

const bodies = (): unknown[] => routes!.callsTo(ROUTE).map((call) => call.body);

afterEach(() => {
  signal?.stop();
  signal = undefined;
  hoisted.listeners.clear();
  uninstallRoutes(routes);
  routes = undefined;
  window.history.replaceState({}, '', '/');
});

describe('startTtsPlaybackSignal', () => {
  it('posts_start_with_expected_s', async () => {
    begin();
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect(routes!.calls[0].path).toBe(TTS_PLAYBACK_URL);
    expect(TTS_PLAYBACK_URL).toBe('/api/audio/tts-playback');
    expect(bodies()).toEqual([{ agent_id: 'counselor-0', utterance_id: '7', state: 'start', expected_s: 2.5 }]);
  });

  it('posts_end_on_final_end', async () => {
    begin();
    emit(end({ final: true }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect(bodies()).toEqual([{ agent_id: 'counselor-0', utterance_id: '7', state: 'end', expected_s: null }]);
  });

  it('posts_end_when_final_is_absent', async () => {
    begin();
    emit(end());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect(bodies()).toEqual([{ agent_id: 'counselor-0', utterance_id: '7', state: 'end', expected_s: null }]);
  });

  it('no_post_on_nonfinal_end', async () => {
    begin();
    emit(end({ final: false }));
    await settle();
    expect(routes!.calls).toHaveLength(0);
  });

  it('posts_end_on_dropped', async () => {
    begin();
    emit({ type: 'dropped', agent_id: 'counselor-0', utterance_id: 9, reason: 'flush' });
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect(bodies()).toEqual([{ agent_id: 'counselor-0', utterance_id: '9', state: 'end', expected_s: null }]);
  });

  it('body_has_exactly_four_keys', async () => {
    begin();
    emit(start());
    emit(start({ agent_id: undefined, expected_ms: undefined, reason: 'x', extra: true }));
    emit(end({ final: true }));
    emit({ type: 'dropped', utterance_id: 3, reason: 'flush' });
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(4));
    for (const body of bodies()) {
      expect(Object.keys(body as object).sort()).toEqual(['agent_id', 'expected_s', 'state', 'utterance_id']);
    }
    expect(bodies()[1]).toEqual({ agent_id: null, utterance_id: '7', state: 'start', expected_s: null });
    expect(bodies()[3]).toEqual({ agent_id: null, utterance_id: '3', state: 'end', expected_s: null });
  });

  it('no_post_without_utterance_id', async () => {
    begin();
    emit(start({ utterance_id: undefined }));
    emit(end({ utterance_id: undefined, final: true }));
    emit({ type: 'dropped', agent_id: 'counselor-0', reason: 'flush' });
    emit(start({ utterance_id: '7' }));
    await settle();
    expect(routes!.calls).toHaveLength(0);
  });

  it('boundary_events_post_nothing', async () => {
    begin();
    emit({ type: 'boundary', agent_id: 'counselor-0', utterance_id: 7 });
    await settle();
    expect(routes!.calls).toHaveLength(0);
  });

  it('failed_post_is_silent', async () => {
    begin(() => { throw new Error('network down'); });
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    await settle();
    emit(end({ final: true }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(2));
    await settle();
  });

  async function stopsAfter(status: number): Promise<void> {
    begin({ status });
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    await settle();
    emit(end({ final: true }));
    emit(start({ utterance_id: 8 }));
    await settle();
    expect(routes!.calls).toHaveLength(1);
    signal!.resume();
    emit(start({ utterance_id: 9 }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(2));
    expect(bodies()[1]).toMatchObject({ utterance_id: '9', state: 'start' });
  }

  it('stops_after_503_until_resume', async () => {
    await stopsAfter(503);
  });

  it('stops_after_404_until_resume', async () => {
    await stopsAfter(404);
  });

  it('an_older_refusal_does_not_halt_a_resumed_signal', async () => {
    const answer = deferred();
    let posted = 0;
    routes = installRoutes({
      [ROUTE]: () => {
        posted += 1;
        return posted === 1 ? answer.promise.then(() => ({ status: 503 })) : { status: 204 };
      },
    });
    signal = startTtsPlaybackSignal();
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    // The stream restarts while the first post is still unanswered; then the old post is refused.
    signal.resume();
    answer.resolve();
    await settle();

    emit(end({ final: true }));
    emit(start({ utterance_id: 8 }));
    emit(end({ utterance_id: 8, final: true }));

    await vi.waitFor(() => expect(routes!.calls).toHaveLength(4));
    expect(bodies().map((body) => (body as { state: string }).state)).toEqual(['start', 'end', 'start', 'end']);
  });

  it('a_refusal_to_a_post_sent_after_the_resume_still_halts', async () => {
    routes = installRoutes({ [ROUTE]: { status: 503 } });
    signal = startTtsPlaybackSignal();
    signal.resume();
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    await settle();
    emit(end({ final: true }));
    await settle();
    expect(routes.calls).toHaveLength(1);
  });

  it.each([204, 401, 422, 500])('an answer of %i does not stop the signal', async (status) => {
    begin({ status });
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    await settle();
    emit(end({ final: true }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(2));
  });

  it('each_sentence_start_posts_with_the_reply_id', async () => {
    begin();
    emit(start({ expected_ms: 1200 }));
    emit(end({ final: false }));
    emit(start({ expected_ms: 1800 }));
    emit(end({ final: true }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(3));
    expect(bodies()).toEqual([
      { agent_id: 'counselor-0', utterance_id: '7', state: 'start', expected_s: 1.2 },
      { agent_id: 'counselor-0', utterance_id: '7', state: 'start', expected_s: 1.8 },
      { agent_id: 'counselor-0', utterance_id: '7', state: 'end', expected_s: null },
    ]);
  });

  it.each([
    [undefined, null],
    [0, null],
    [-5, null],
    [Number.NaN, null],
    [400, 0.4],
    [600_000, 600],
    [900_000, 600],
  ])('expected_ms %s gives expected_s %s', async (expectedMs, expectedS) => {
    begin();
    emit(start({ expected_ms: expectedMs }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect((bodies()[0] as { expected_s: unknown }).expected_s).toBe(expectedS);
  });

  it('a_browser_start_posts_with_no_expected_s', async () => {
    begin();
    emit(start({ source: 'browser', expected_ms: undefined }));
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect(bodies()[0]).toEqual({ agent_id: 'counselor-0', utterance_id: '7', state: 'start', expected_s: null });
  });

  it('the_post_is_a_json_post_with_the_pages_bearer', async () => {
    window.history.replaceState({}, '', '/?token=page-token-t');
    begin();
    emit(start());
    await vi.waitFor(() => expect(routes!.calls).toHaveLength(1));
    expect(routes!.calls[0].method).toBe('POST');
    expect(routes!.calls[0].headers['content-type']).toBe('application/json');
    expect(routes!.calls[0].headers.authorization).toBe('Bearer page-token-t');
  });

  it('stop_unsubscribes', async () => {
    begin();
    expect(hoisted.listeners.size).toBe(1);
    signal!.stop();
    expect(hoisted.listeners.size).toBe(0);
    emit(start());
    await settle();
    expect(routes!.calls).toHaveLength(0);
  });
});
