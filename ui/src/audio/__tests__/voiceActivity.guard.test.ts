/**
 * AD-1378 (#1935) S1-H: the injectable speech-mic guard on `startVoiceActivity`. Absent unless passed, so
 * every existing caller is unchanged (voiceActivity.test.ts passes as it is).
 */
import { afterEach, beforeEach, describe, expect, it, vi, type Mock } from 'vitest';

import {
  fixtures,
  installRoutes,
  uninstallRoutes,
  type InstalledRoutes,
} from '../../__tests__/helpers/ad1378Routes';
import { resetHearingStoreForTests, useHearingStore } from '../../store/useHearingStore';
import * as silero from '../silero-vad';
import { speechMicGuard } from '../speechMicGuard';
import { _peekState, startVoiceActivity, stopVoiceActivity, type SpeechMicGuard } from '../voiceActivity';

const DEVICE = 'Analog (3+4) (RME Babyface Pro)';
const makeAudioContext = () => vi.fn(class FakeAudioContext { close = vi.fn(); });
let routes: InstalledRoutes | undefined;
let audioContext: ReturnType<typeof makeAudioContext>;
let savedAudioContext: unknown;

interface GuardSpies extends SpeechMicGuard {
  check: Mock<(stream: MediaStream) => Promise<boolean>>;
  released: Mock<() => void>;
}

function installMic(label = 'Microphone (Brio)', channelCount = 1) {
  const stop = vi.fn();
  // Only a guard reads the track's settings (speechMicGuard.ts); BF-1022 reads the audio track itself.
  const getSettings = vi.fn(() => ({ channelCount }));
  const track = { stop, label, getSettings };
  const stream = { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
  (globalThis as any).navigator = {
    mediaDevices: { getUserMedia: vi.fn().mockResolvedValue(stream) },
  };
  return { stream, stop, getSettings };
}

function stubVadSession(): Mock<() => void> {
  const destroy = vi.fn<() => void>();
  vi.spyOn(silero, 'createVadSession').mockResolvedValue({ score: async () => 0, destroy });
  return destroy;
}

function guardOf(armed: boolean | 'throws'): GuardSpies {
  return {
    check: vi.fn(async (_stream: MediaStream) => {
      if (armed === 'throws') throw new Error('guard broke');
      return armed;
    }),
    released: vi.fn<() => void>(),
  };
}

beforeEach(() => {
  stopVoiceActivity();
  resetHearingStoreForTests();
  savedAudioContext = (globalThis as any).AudioContext;
  audioContext = makeAudioContext();
  (globalThis as any).AudioContext = audioContext;
});

afterEach(() => {
  stopVoiceActivity();
  (globalThis as any).AudioContext = savedAudioContext;
  uninstallRoutes(routes);
  routes = undefined;
  resetHearingStoreForTests();
  vi.restoreAllMocks();
});

describe('startVoiceActivity with a guard', () => {
  it('guard_refusal_stops_tracks_and_does_not_arm', async () => {
    const destroy = stubVadSession();
    const { stream, stop } = installMic();
    const guard = guardOf(false);

    await expect(startVoiceActivity({ guard })).resolves.toBe(false);

    expect(guard.check).toHaveBeenCalledTimes(1);
    expect(guard.check).toHaveBeenCalledWith(stream, { current: expect.any(Function) });
    expect(stop).toHaveBeenCalledTimes(1);
    expect(destroy).toHaveBeenCalledTimes(1);
    expect(_peekState()).toBeNull();
    expect(audioContext).not.toHaveBeenCalled();
    expect(guard.released).not.toHaveBeenCalled();
  });

  it('guard_refusal_with_the_real_guard_names_the_device', async () => {
    stubVadSession();
    const { stop } = installMic(DEVICE, 1);
    routes = installRoutes({ 'GET /api/hearing/state': { body: fixtures.hearingStateLabelDiffers } });

    await expect(startVoiceActivity({ guard: speechMicGuard })).resolves.toBe(false);

    expect(stop).toHaveBeenCalledTimes(1);
    expect(_peekState()).toBeNull();
    expect(useHearingStore.getState().speech).toEqual({
      label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: DEVICE },
    });
  });

  it('a_guard_that_arms_leaves_the_loop_armed_and_is_told_when_it_stops', async () => {
    stubVadSession();
    const { stop } = installMic();
    routes = installRoutes({ 'GET /api/hearing/state': { body: fixtures.hearingState } });

    await expect(startVoiceActivity({ guard: speechMicGuard })).resolves.toBe(true);
    expect(useHearingStore.getState().speech?.armed).toBe(true);
    expect(stop).not.toHaveBeenCalled();

    stopVoiceActivity();
    expect(stop).toHaveBeenCalledTimes(1);
    expect(useHearingStore.getState().speech).toEqual({
      label: 'Microphone (Brio)', channelCount: 1, armed: false, refusal: null,
    });
  });

  it('the_guard_runs_after_getUserMedia_and_before_the_audio_graph_is_built', async () => {
    stubVadSession();
    installMic();
    const guard = guardOf(true);
    guard.check.mockImplementation(async () => {
      expect(audioContext).not.toHaveBeenCalled();
      return true;
    });

    await expect(startVoiceActivity({ guard })).resolves.toBe(true);

    expect(guard.check).toHaveBeenCalledTimes(1);
    expect(audioContext).toHaveBeenCalledTimes(1);
  });

  it('released_called_on_stop', async () => {
    stubVadSession();
    installMic();
    const guard = guardOf(true);

    await expect(startVoiceActivity({ guard })).resolves.toBe(true);
    expect(_peekState()?.guard).toBe(guard);
    expect(guard.released).not.toHaveBeenCalled();

    stopVoiceActivity();
    expect(guard.released).toHaveBeenCalledTimes(1);
    stopVoiceActivity();
    expect(guard.released).toHaveBeenCalledTimes(1);
  });

  it('a_guard_that_throws_in_released_does_not_keep_the_loop_from_stopping', async () => {
    stubVadSession();
    const { stop } = installMic();
    const guard = guardOf(true);
    guard.released.mockImplementation(() => { throw new Error('released broke'); });

    await startVoiceActivity({ guard });
    expect(() => stopVoiceActivity()).not.toThrow();

    expect(stop).toHaveBeenCalledTimes(1);
    expect(_peekState()).toBeNull();
  });

  it('a_guard_that_throws_refuses', async () => {
    const destroy = stubVadSession();
    const { stop } = installMic();

    await expect(startVoiceActivity({ guard: guardOf('throws') })).resolves.toBe(false);

    expect(stop).toHaveBeenCalledTimes(1);
    expect(destroy).toHaveBeenCalledTimes(1);
    expect(_peekState()).toBeNull();
  });
});

describe('startVoiceActivity without a guard', () => {
  it('guard_absent_unchanged', async () => {
    stubVadSession();
    const { stop, getSettings } = installMic();

    await expect(startVoiceActivity()).resolves.toBe(true);
    // No guard was consulted: a guard reads the settings and fills the speech line whatever its verdict.
    expect(getSettings).not.toHaveBeenCalled();
    expect(useHearingStore.getState().speech).toBeNull();
    expect(_peekState()?.guard).toBeNull();
    expect(audioContext).toHaveBeenCalledTimes(1);
    expect(stop).not.toHaveBeenCalled();

    stopVoiceActivity();
    expect(stop).toHaveBeenCalledTimes(1);
    expect(_peekState()).toBeNull();
  });

  it('options_without_a_guard_are_unchanged_too', async () => {
    stubVadSession();
    const { getSettings } = installMic();
    await expect(startVoiceActivity({ minSpeechMs: 100 })).resolves.toBe(true);
    // No guard was consulted: a guard reads the settings and fills the speech line whatever its verdict.
    expect(getSettings).not.toHaveBeenCalled();
    expect(useHearingStore.getState().speech).toBeNull();
    expect(_peekState()?.guard).toBeNull();
  });
});
