/**
 * AD-1378 (#1935) S1-H, review finding F1: the voice-activity startup is cancellable. A stop (or a
 * hearing refusal, which calls stop) while the startup waits must release what it had acquired and
 * leave no armed loop. Every stream, track, context and session the fakes hand out is counted.
 */
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

import {
  fixtures,
  installRoutes,
  uninstallRoutes,
  type InstalledRoutes,
} from '../../__tests__/helpers/ad1378Routes';
import { resetHearingStoreForTests, useHearingStore } from '../../store/useHearingStore';
import { recheckSpeechMic } from '../hearingLink';
import * as silero from '../silero-vad';
import { speechMicGuard } from '../speechMicGuard';
import { _peekState, startVoiceActivity, stopVoiceActivity, type SpeechMicGuard } from '../voiceActivity';

const LABEL = 'Microphone (Brio)';

interface Deferred<T> { promise: Promise<T>; resolve(value: T): void; reject(reason: unknown): void }

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

interface FakeStream { stream: MediaStream; stop: Mock<() => void> }
interface FakeContext { close: Mock<() => Promise<void>>; audioWorklet: { addModule: Mock<() => Promise<void>> } }

/** Everything the startup can acquire, counted. */
const world = {
  streams: [] as FakeStream[],
  contexts: [] as FakeContext[],
  destroys: [] as Mock<() => void>[],
  gumGates: [] as Array<() => void>,
  moduleGates: [] as Array<Deferred<void>>,
  sessionGates: [] as Array<() => void>,
  labels: [] as string[],
  holdGum: false,
  holdModule: false,
  holdSession: false,
  gum: vi.fn(),
};

function newStream(): MediaStream {
  const stop = vi.fn<() => void>();
  const label = world.labels[world.streams.length] ?? LABEL;
  const track = { stop, label, getSettings: () => ({ channelCount: 1 }) };
  const stream = { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
  world.streams.push({ stream, stop });
  return stream;
}

class FakeAudioContext {
  destination = {};
  close = vi.fn(async () => {});
  audioWorklet = {
    addModule: vi.fn(() => {
      if (!world.holdModule) return Promise.resolve();
      const gate = deferred<void>();
      world.moduleGates.push(gate);
      return gate.promise;
    }),
  };
  constructor() { world.contexts.push(this); }
  createMediaStreamSource() { return { connect: vi.fn(), disconnect: vi.fn() }; }
  createGain() { return { gain: { value: 1 }, connect: vi.fn() }; }
}

class FakeWorkletNode {
  port = { onmessage: null as unknown };
  connect = vi.fn();
  disconnect = vi.fn();
}

function vadSession(): { score: () => Promise<number>; destroy: Mock<() => void> } {
  const destroy = vi.fn<() => void>();
  world.destroys.push(destroy);
  return { score: async () => 0, destroy };
}

function guardOf(): SpeechMicGuard & { check: Mock<(stream: MediaStream) => Promise<boolean>>; released: Mock<() => void> } {
  return { check: vi.fn(async (_stream: MediaStream) => true), released: vi.fn<() => void>() };
}

async function flush(): Promise<void> {
  for (let i = 0; i < 50; i += 1) await Promise.resolve();
}

function expectNothingLeaked(): void {
  expect(_peekState()).toBeNull();
  for (const { stop } of world.streams) expect(stop).toHaveBeenCalledTimes(1);
  for (const context of world.contexts) expect(context.close).toHaveBeenCalledTimes(1);
  for (const destroy of world.destroys) expect(destroy).toHaveBeenCalledTimes(1);
}

let routes: InstalledRoutes | undefined;
let savedNavigator: unknown;
let savedAudioContext: unknown;
let savedWorkletNode: unknown;

beforeEach(() => {
  stopVoiceActivity();
  resetHearingStoreForTests();
  Object.assign(world, { streams: [], contexts: [], destroys: [], gumGates: [], moduleGates: [], sessionGates: [], labels: [] });
  Object.assign(world, { holdGum: false, holdModule: false, holdSession: false });
  world.gum = vi.fn(() => {
    if (!world.holdGum) return Promise.resolve(newStream());
    const gate = deferred<MediaStream>();
    world.gumGates.push(() => gate.resolve(newStream()));
    return gate.promise;
  });
  savedNavigator = (globalThis as any).navigator;
  savedAudioContext = (globalThis as any).AudioContext;
  savedWorkletNode = (globalThis as any).AudioWorkletNode;
  (globalThis as any).navigator = { mediaDevices: { getUserMedia: world.gum } };
  (globalThis as any).AudioContext = FakeAudioContext;
  (globalThis as any).AudioWorkletNode = FakeWorkletNode;
  vi.spyOn(silero, 'createVadSession').mockImplementation(() => {
    const session = vadSession();
    if (!world.holdSession) return Promise.resolve(session);
    const gate = deferred<typeof session>();
    world.sessionGates.push(() => gate.resolve(session));
    return gate.promise;
  });
});

afterEach(() => {
  stopVoiceActivity();
  (globalThis as any).navigator = savedNavigator;
  (globalThis as any).AudioContext = savedAudioContext;
  (globalThis as any).AudioWorkletNode = savedWorkletNode;
  uninstallRoutes(routes);
  routes = undefined;
  resetHearingStoreForTests();
  vi.restoreAllMocks();
});

describe('a stop while the startup waits', () => {
  it('a_stop_during_createVadSession_releases_the_session_and_does_not_open_the_mic', async () => {
    world.holdSession = true;
    const starting = startVoiceActivity();
    await flush();
    stopVoiceActivity();
    world.sessionGates[0]();

    await expect(starting).resolves.toBe(false);

    expect(world.gum).not.toHaveBeenCalled();
    expectNothingLeaked();
  });

  it('a_stop_during_getUserMedia_releases_the_stream_and_does_not_arm', async () => {
    world.holdGum = true;
    const starting = startVoiceActivity();
    await flush();
    expect(world.gumGates).toHaveLength(1);
    stopVoiceActivity();
    world.gumGates[0]();

    await expect(starting).resolves.toBe(false);

    expect(world.streams).toHaveLength(1);
    expect(world.contexts).toHaveLength(0);
    expectNothingLeaked();
  });

  it('a_stop_during_the_guard_check_releases_everything', async () => {
    const guard = guardOf();
    const check = deferred<boolean>();
    guard.check.mockImplementation(() => check.promise);
    const starting = startVoiceActivity({ guard });
    await flush();
    expect(guard.check).toHaveBeenCalledTimes(1);
    stopVoiceActivity();
    check.resolve(true);

    await expect(starting).resolves.toBe(false);

    expect(world.streams).toHaveLength(1);
    expect(world.contexts).toHaveLength(0);
    expect(guard.released).toHaveBeenCalledTimes(1);
    expectNothingLeaked();
  });

  it('a_stop_during_the_worklet_load_releases_everything_and_marks_speech_off', async () => {
    world.holdModule = true;
    routes = installRoutes({ 'GET /api/hearing/state': { status: 503, body: fixtures.hearingUnavailable503 } });
    const starting = startVoiceActivity({ guard: speechMicGuard });
    await vi.waitFor(() => expect(world.moduleGates).toHaveLength(1));
    expect(useHearingStore.getState().speech?.armed).toBe(true);
    stopVoiceActivity();
    world.moduleGates[0].resolve();

    await expect(starting).resolves.toBe(false);

    expect(world.contexts).toHaveLength(1);
    expect(useHearingStore.getState().speech).toEqual({ label: LABEL, channelCount: 1, armed: false, refusal: null });
    expectNothingLeaked();
  });

  it('a_stop_during_the_worklet_import_releases_everything', async () => {
    // The module under test is loaded again so a held import can stand in for a slow chunk load.
    const gate = deferred<void>();
    let requested = false;
    vi.resetModules();
    vi.doMock('../pcmCaptureWorklet.js?url', async () => {
      requested = true;
      await gate.promise;
      return { default: 'worklet-url' };
    });
    try {
      const freshSilero = await import('../silero-vad');
      vi.spyOn(freshSilero, 'createVadSession').mockImplementation(async () => vadSession());
      const fresh = await import('../voiceActivity');
      const starting = fresh.startVoiceActivity();
      await vi.waitFor(() => expect(requested).toBe(true));
      fresh.stopVoiceActivity();
      gate.resolve();

      await expect(starting).resolves.toBe(false);

      expect(world.contexts).toHaveLength(1);
      expect(world.contexts[0].audioWorklet.addModule).not.toHaveBeenCalled();
      expectNothingLeaked();
    } finally {
      vi.doUnmock('../pcmCaptureWorklet.js?url');
    }
  });

  it('a_stop_during_a_worklet_load_that_then_fails_releases_everything', async () => {
    world.holdModule = true;
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const starting = startVoiceActivity();
    await vi.waitFor(() => expect(world.moduleGates).toHaveLength(1));
    stopVoiceActivity();
    world.moduleGates[0].reject(new Error('addModule failed'));

    await expect(starting).resolves.toBe(false);

    expect(warn).not.toHaveBeenCalled();
    expectNothingLeaked();
  });

  it('a_hearing_refusal_during_the_worklet_load_leaves_no_active_loop', async () => {
    world.holdModule = true;
    routes = installRoutes({ 'GET /api/hearing/state': { status: 503, body: fixtures.hearingUnavailable503 } });
    const starting = startVoiceActivity({ guard: speechMicGuard });
    await vi.waitFor(() => expect(world.moduleGates).toHaveLength(1));
    // Hearing is enabled while the worklet loads, on the device the speech path opened.
    useHearingStore.setState({ status: 'ready', input: { label: 'Line 3+4', device: LABEL, channel: 1 } });
    recheckSpeechMic(useHearingStore.getState());
    world.moduleGates[0].resolve();

    await expect(starting).resolves.toBe(false);

    expect(useHearingStore.getState().speech).toEqual({
      label: LABEL, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: LABEL },
    });
    expectNothingLeaked();
  });
});

describe('startVoiceActivity while a startup is pending', () => {
  it('a_second_start_while_one_is_pending_joins_it', async () => {
    world.holdGum = true;
    const first = startVoiceActivity();
    await flush();
    const second = startVoiceActivity();
    await flush();

    expect(second).toBe(first);
    expect(world.gum).toHaveBeenCalledTimes(1);
    world.gumGates[0]();
    await expect(first).resolves.toBe(true);
    await expect(second).resolves.toBe(true);
    expect(world.streams).toHaveLength(1);
    expect(world.contexts).toHaveLength(1);
  });

  it('start_stop_start_ends_with_one_loop_and_no_leaked_track', async () => {
    world.holdModule = true;
    const first = startVoiceActivity();
    await vi.waitFor(() => expect(world.moduleGates).toHaveLength(1));
    stopVoiceActivity();
    world.holdModule = false;
    const second = startVoiceActivity();
    expect(second).not.toBe(first);
    await expect(second).resolves.toBe(true);
    world.moduleGates[0].resolve();
    await expect(first).resolves.toBe(false);

    expect(world.streams).toHaveLength(2);
    expect(world.contexts).toHaveLength(2);
    expect(_peekState()?.stream).toBe(world.streams[1].stream);
    expect(world.streams[0].stop).toHaveBeenCalledTimes(1);
    expect(world.streams[1].stop).not.toHaveBeenCalled();
    expect(world.contexts[0].close).toHaveBeenCalledTimes(1);
    expect(world.contexts[1].close).not.toHaveBeenCalled();

    stopVoiceActivity();
    expectNothingLeaked();
  });

  it('an_older_startups_end_does_not_forget_the_newer_pending_startup', async () => {
    world.holdModule = true;
    const first = startVoiceActivity();
    await vi.waitFor(() => expect(world.moduleGates).toHaveLength(1));
    stopVoiceActivity();
    world.holdGum = true;
    const second = startVoiceActivity();
    await flush();
    world.moduleGates[0].resolve();
    await expect(first).resolves.toBe(false);

    expect(startVoiceActivity()).toBe(second);
    expect(world.gum).toHaveBeenCalledTimes(2);
    world.holdModule = false;
    world.gumGates[0]();
    await expect(second).resolves.toBe(true);
    stopVoiceActivity();
    expectNothingLeaked();
  });

  it('a_stopped_loops_tick_timer_is_cleared_so_a_replacement_has_exactly_one', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    try {
      await expect(startVoiceActivity()).resolves.toBe(true);
      expect(vi.getTimerCount()).toBe(1);
      stopVoiceActivity();
      expect(vi.getTimerCount()).toBe(0);
      await expect(startVoiceActivity()).resolves.toBe(true);
      vi.advanceTimersByTime(3000);
      expect(vi.getTimerCount()).toBe(1);
    } finally {
      stopVoiceActivity();
      vi.useRealTimers();
    }
  });

  it('a_stopped_loops_worklet_handler_is_detached_so_a_replacement_never_receives_its_frames', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    const retired = _peekState()!.workletNode!;
    expect(typeof retired.port.onmessage).toBe('function');
    stopVoiceActivity();
    await expect(startVoiceActivity()).resolves.toBe(true);

    expect(retired.port.onmessage).toBeNull();
    expect(_peekState()!.workletNode!.port.onmessage).toEqual(expect.any(Function));
    stopVoiceActivity();
  });

  it('start_stop_start_with_the_real_guard_leaves_the_newer_slot_published_and_armed', async () => {
    world.labels = ['Microphone A', 'Microphone B'];
    routes = installRoutes({ 'GET /api/hearing/state': { status: 503, body: fixtures.hearingUnavailable503 } });
    const slots: Array<[string, boolean]> = [];
    const unwatch = useHearingStore.subscribe((state, previous) => {
      if (state.speech !== previous.speech && state.speech) slots.push([state.speech.label, state.speech.armed]);
    });
    try {
      world.holdModule = true;
      const first = startVoiceActivity({ guard: speechMicGuard });
      await vi.waitFor(() => expect(world.moduleGates).toHaveLength(1));
      stopVoiceActivity();
      world.holdModule = false;
      const second = startVoiceActivity({ guard: speechMicGuard });
      await expect(second).resolves.toBe(true);
      world.moduleGates[0].resolve();
      await expect(first).resolves.toBe(false);

      expect(slots).toEqual([['Microphone A', true], ['Microphone B', true]]);
      expect(useHearingStore.getState().speech).toMatchObject({ label: 'Microphone B', armed: true });
    } finally {
      unwatch();
    }
  });

  it('a_start_after_a_finished_startup_is_idempotent_and_a_stop_then_start_arms_again', async () => {
    await expect(startVoiceActivity()).resolves.toBe(true);
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(world.gum).toHaveBeenCalledTimes(1);

    stopVoiceActivity();
    await expect(startVoiceActivity()).resolves.toBe(true);
    expect(world.gum).toHaveBeenCalledTimes(2);
    expect(_peekState()?.active).toBe(true);
  });
});
