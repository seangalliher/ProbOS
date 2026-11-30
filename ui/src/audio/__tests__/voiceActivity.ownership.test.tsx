/**
 * AD-1378 (#1935) S1-H, UH1 review round 2, finding R1: a startup that is no longer current neither
 * publishes into the speech slot nor clears what a newer startup published. Every case runs the real
 * startVoiceActivity, stopVoiceActivity, speechMicGuard and hearing store, with a held hearing read
 * or a held addModule to put two startups in flight; the slot's every change is recorded.
 */
import { act, cleanup, render } from '@testing-library/react';
import { setImmediate as settle } from 'node:timers/promises';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone,
  fixtures,
  installRoutes,
  uninstallRoutes,
  type InstalledRoutes,
  type RouteSpec,
} from '../../__tests__/helpers/ad1378Routes';
import HearingStatus from '../../components/perception/HearingStatus';
import { resetHearingStoreForTests, useHearingStore } from '../../store/useHearingStore';
import { startHearingLink } from '../hearingLink';
import * as silero from '../silero-vad';
import { speechMicGuard } from '../speechMicGuard';
import { _peekState, startVoiceActivity, stopVoiceActivity, subscribePcm } from '../voiceActivity';

const STATE = 'GET /api/hearing/state';

interface Deferred<T> { promise: Promise<T>; resolve(value: T): void }

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => { resolve = res; });
  return { promise, resolve };
}

let routes: InstalledRoutes | undefined;
let starts: Array<Promise<boolean>>;
let tracks: any[];
let streams: any[];
let contexts: any[];
let gates: Array<Deferred<void>>;
let stops: Array<() => void>;
let gum: (...args: any[]) => Promise<any>;
let changes: any[];

function recordSlotChanges(): void {
  changes = [];
  stops.push(useHearingStore.subscribe((state, previous) => {
    if (state.speech !== previous.speech) changes.push(state.speech);
  }));
}

beforeEach(() => {
  stopVoiceActivity();
  resetHearingStoreForTests();
  starts = [];
  contexts = [];
  gates = [];
  stops = [];
  changes = [];
  tracks = ['Microphone A', 'Microphone B'].map((label) => {
    const track: any = { label, kind: 'audio', readyState: 'live', getSettings: () => ({ channelCount: 1 }) };
    track.stop = vi.fn(() => { track.readyState = 'ended'; });
    return track;
  });
  streams = tracks.map((track) => ({ getTracks: () => [track], getAudioTracks: () => [track] }));
  let opened = 0;
  gum = vi.fn(async () => streams[opened++]);
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: (...args: any[]) => gum(...args) } });
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({ score: async () => 0, destroy: vi.fn() }));
  vi.stubGlobal('AudioContext', class {
    destination = {};
    entered = false;
    id = contexts.length;
    connect = vi.fn();
    close = vi.fn(async () => {});
    audioWorklet = { addModule: async () => { this.entered = true; await gates[this.id].promise; } };
    constructor() { contexts.push(this); gates.push(deferred<void>()); }
    createMediaStreamSource = () => ({ connect: this.connect, disconnect: vi.fn() });
    createGain = () => ({ gain: { value: 1 }, connect: vi.fn() });
  });
  vi.stubGlobal('AudioWorkletNode', class {
    port = { onmessage: null };
    connect = vi.fn();
    disconnect = vi.fn();
  });
});

afterEach(async () => {
  for (const gate of gates) gate.resolve();
  await Promise.allSettled(starts);
  cleanup();
  for (const stop of stops) stop();
  stopVoiceActivity();
  uninstallRoutes(routes);
  routes = undefined;
  resetHearingStoreForTests();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** A publishes and waits in addModule, is cancelled; B publishes and arms; A's addModule then answers. */
async function overlapUntilTheOlderStartupAnswers(): Promise<{ a: Promise<boolean>; b: Promise<boolean> }> {
  routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
  await useHearingStore.getState().load();
  recordSlotChanges();
  const a = startVoiceActivity({ guard: speechMicGuard });
  starts.push(a);
  await vi.waitFor(() => expect(contexts[0]?.entered).toBe(true));
  expect(useHearingStore.getState().speech).toMatchObject({ armed: true, label: 'Microphone A' });
  stopVoiceActivity();
  const b = startVoiceActivity({ guard: speechMicGuard });
  starts.push(b);
  await vi.waitFor(() => expect(contexts[1]?.entered).toBe(true));
  gates[1].resolve();
  await expect(b).resolves.toBe(true);
  expect(_peekState()?.stream).toBe(streams[1]);
  const before = changes.length;
  await act(async () => {
    gates[0].resolve();
    await a;
  });
  expect(changes).toHaveLength(before);
  return { a, b };
}

describe('a startup that is no longer current', () => {
  it('its_late_release_does_not_clear_the_newer_published_slot', async () => {
    const mounted = render(<HearingStatus />);
    await act(async () => { await settle(); });
    const { a } = await overlapUntilTheOlderStartupAnswers();

    await expect(a).resolves.toBe(false);
    expect(_peekState()?.stream).toBe(streams[1]);
    expect(useHearingStore.getState().speech).toMatchObject({ label: 'Microphone B', armed: true, refusal: null });
    expect(changes.map((slot) => [slot.label, slot.armed])).toEqual([['Microphone A', true], ['Microphone B', true]]);
    expect(mounted.getByTestId('speech-mic').textContent).toContain('Microphone B');
    expect(mounted.getByTestId('speech-mic').textContent).not.toMatch(/off/i);
    const frames: number[] = [];
    const unsubscribe = subscribePcm({ onFrame: (frame) => frames.push(frame.length) });
    (_peekState()!.workletNode!.port.onmessage as any)({ data: new Float32Array(480) });
    await settle();
    unsubscribe();
    expect(frames).toEqual([480]);
  });

  it('a_check_that_returns_after_it_was_cancelled_publishes_nothing', async () => {
    const reply = deferred<RouteSpec>();
    routes = installRoutes({ [STATE]: () => reply.promise });
    const bMedia = deferred<any>();
    let opened = 0;
    gum = vi.fn(() => (++opened === 1 ? Promise.resolve(streams[0]) : bMedia.promise));
    stops.push(useHearingStore.subscribe((state, previous) => {
      if (state.status === 'ready' && previous.status === 'unknown') bMedia.resolve(streams[1]);
    }));
    recordSlotChanges();
    const a = startVoiceActivity({ guard: speechMicGuard });
    starts.push(a);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(1));
    stopVoiceActivity();
    const b = startVoiceActivity({ guard: speechMicGuard });
    starts.push(b);
    await vi.waitFor(() => expect(gum).toHaveBeenCalledTimes(2));
    reply.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(contexts[0]?.entered).toBe(true));
    gates[0].resolve();

    await expect(a).resolves.toBe(false);
    await expect(b).resolves.toBe(true);
    expect(_peekState()?.stream).toBe(streams[1]);
    expect(changes.map((slot) => [slot.label, slot.armed])).toEqual([['Microphone B', true]]);
  });

  it('two_checks_sharing_the_first_snapshot_publish_only_the_current_one', async () => {
    const first = deferred<RouteSpec>();
    let reads = 0;
    routes = installRoutes({ [STATE]: () => (++reads === 1 ? first.promise : { body: fixtures.hearingState }) });
    const check = vi.spyOn(speechMicGuard, 'check');
    recordSlotChanges();
    const a = startVoiceActivity({ guard: speechMicGuard });
    starts.push(a);
    await vi.waitFor(() => expect(check).toHaveBeenCalledTimes(1));
    stopVoiceActivity();
    const b = startVoiceActivity({ guard: speechMicGuard });
    starts.push(b);
    await vi.waitFor(() => expect(check).toHaveBeenCalledTimes(2));
    expect(useHearingStore.getState().status).toBe('unknown');
    expect(routes.callsTo(STATE)).toHaveLength(1);
    first.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(contexts.length).toBeGreaterThan(0));
    for (const gate of gates) gate.resolve();

    await expect(Promise.all([a, b])).resolves.toEqual([false, true]);
    expect(_peekState()?.stream).toBe(streams[1]);
    expect(changes.map((slot) => [slot.label, slot.armed])).toEqual([['Microphone B', true]]);
  });

  it('a_hearing_snapshot_naming_the_newer_microphone_stops_the_newer_loop', async () => {
    stops.push(startHearingLink());
    await overlapUntilTheOlderStartupAnswers();
    expect(_peekState()?.active).toBe(true);

    const now = clone(fixtures.hearingState);
    now.input.device = 'Microphone B';
    now.input.label = 'Microphone B';
    routes!.route(STATE, { body: now });
    await act(async () => { await useHearingStore.getState().load(); });

    expect(_peekState()).toBeNull();
    expect(tracks[1].stop).toHaveBeenCalled();
    expect(useHearingStore.getState().speech).toMatchObject({
      label: 'Microphone B', armed: false, refusal: { kind: 'hearing_input', label: 'Microphone B' },
    });
  });

  it('a_running_loops_stop_leaves_a_slot_a_newer_check_published', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await useHearingStore.getState().load();
    const a = startVoiceActivity({ guard: speechMicGuard });
    starts.push(a);
    await vi.waitFor(() => expect(contexts[0]?.entered).toBe(true));
    gates[0].resolve();
    await expect(a).resolves.toBe(true);
    await speechMicGuard.check(streams[1], { current: () => true });
    expect(useHearingStore.getState().speech).toMatchObject({ label: 'Microphone B', armed: true });

    stopVoiceActivity();

    expect(_peekState()).toBeNull();
    expect(useHearingStore.getState().speech).toMatchObject({ label: 'Microphone B', armed: true });
  });
});

describe('a refusal', () => {
  it('releases_the_stream_locally_and_never_calls_released', async () => {
    const guard = { check: vi.fn(async () => false), released: vi.fn() };
    const starting = startVoiceActivity({ guard });
    starts.push(starting);

    await expect(starting).resolves.toBe(false);
    expect(guard.check).toHaveBeenCalledTimes(1);
    expect(tracks[0].stop).toHaveBeenCalledTimes(1);
    expect(guard.released).not.toHaveBeenCalled();
  });
});
