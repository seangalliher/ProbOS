/**
 * AD-1378 (#1935) S1-H: the speech-mic guard (S1 item 3; S-2, S-4). The tracks are stubs with a label and
 * `getSettings`; the hearing answer comes through the route helper.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone,
  fixtures,
  installRoutes,
  uninstallRoutes,
  type InstalledRoutes,
} from '../../__tests__/helpers/ad1378Routes';
import { resetHearingStoreForTests, useHearingStore } from '../../store/useHearingStore';
import { useStore } from '../../store/useStore';
import { startHearingLink } from '../hearingLink';
import {
  GUARD_LOAD_TIMEOUT_MS,
  hearingInputDevice,
  speechMicGuard,
  speechMicVerdict,
  speechRefusalText,
} from '../speechMicGuard';
import { startTtsPlaybackSignal } from '../ttsPlaybackSignal';
import { stopVoiceActivity } from '../voiceActivity';

const hoisted = vi.hoisted(() => ({ signal: { stop: vi.fn(), resume: vi.fn() } }));

vi.mock('../voiceActivity', () => ({ startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn() }));
vi.mock('../ttsPlaybackSignal', () => ({ startTtsPlaybackSignal: vi.fn(() => hoisted.signal) }));

const STATE = 'GET /api/hearing/state';
const DEVICE = 'Analog (3+4) (RME Babyface Pro)';

let routes: InstalledRoutes | undefined;
let stopLink: (() => void) | undefined;

const speech = () => useHearingStore.getState().speech;

function streamOf(label: string, channelCount?: number): MediaStream {
  const track = { label, getSettings: () => (channelCount === undefined ? {} : { channelCount }) };
  return { getAudioTracks: () => [track] } as unknown as MediaStream;
}

function mutedState() {
  const state = clone(fixtures.hearingState);
  Object.assign(state.agents[0], { hearing: 'muted', muted: true, mute_changed_at: '2026-12-01T18:00:05Z' });
  return state;
}

beforeEach(() => {
  resetHearingStoreForTests();
  vi.mocked(stopVoiceActivity).mockClear();
  vi.mocked(startTtsPlaybackSignal).mockClear();
  hoisted.signal.stop.mockClear();
  hoisted.signal.resume.mockClear();
});

afterEach(() => {
  stopLink?.();
  stopLink = undefined;
  uninstallRoutes(routes);
  routes = undefined;
  vi.useRealTimers();
  resetHearingStoreForTests();
  useStore.setState({ connected: false, liveGeneration: null, liveRepairEpoch: 0 });
});

describe('speechMicGuard.check', () => {
  it('arms_when_hearing_unavailable', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(true);
    expect(speech()).toEqual({ label: 'Microphone (Brio)', channelCount: 1, armed: true, refusal: null });
    // Hearing is not enabled, so neither rule applies: not the device's name, not its channels.
    await expect(speechMicGuard.check(streamOf(DEVICE, 2))).resolves.toBe(true);
    expect(speech()?.armed).toBe(true);
  });

  it('arms_when_the_vessel_has_no_hearing_route', async () => {
    routes = installRoutes({ [STATE]: { status: 404, body: { detail: 'Not Found' } } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 2))).resolves.toBe(true);
  });

  it('refuses_label_equal_to_input_device', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingStateLabelDiffers } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(speech()).toEqual({
      label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: DEVICE },
    });
    // The operator's label ("Line 3+4") is not the Windows device name the browser reports.
    await expect(speechMicGuard.check(streamOf('Line 3+4', 1))).resolves.toBe(true);
  });

  it('refuses_label_equal_even_when_muted', async () => {
    routes = installRoutes({ [STATE]: { body: mutedState() } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(speech()?.refusal).toEqual({ kind: 'hearing_input', label: DEVICE });
  });

  it('refuses_two_channels', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await expect(speechMicGuard.check(streamOf('Interface 1+2', 2))).resolves.toBe(false);
    expect(speech()?.refusal).toEqual({ kind: 'multichannel', label: 'Interface 1+2', channelCount: 2 });
    await expect(speechMicGuard.check(streamOf('Interface 1-6', 6))).resolves.toBe(false);
    expect(speech()?.refusal).toEqual({ kind: 'multichannel', label: 'Interface 1-6', channelCount: 6 });
    await expect(speechMicGuard.check(streamOf('Interface 1', 1))).resolves.toBe(true);
  });

  it('arms_label_differs_mono', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(true);
    expect(speech()).toEqual({ label: 'Microphone (Brio)', channelCount: 1, armed: true, refusal: null });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)'))).resolves.toBe(true);
    expect(speech()?.channelCount).toBeNull();
  });

  it('clip_input_compares_channels_only', async () => {
    const state = clone(fixtures.hearingState);
    state.input = { label: 'open A', clip: 'open-a.wav', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf('open A', 1))).resolves.toBe(true);
    await expect(speechMicGuard.check(streamOf('open A', 2))).resolves.toBe(false);
    expect(speech()?.refusal?.kind).toBe('multichannel');
  });

  it('F1-G1 a first read whose input names no source is not understood, and the guard refuses as not understood (UH-F18)', async () => {
    // F1-G1: no read has answered yet; the track is mono and named DEVICE.
    expect(useHearingStore.getState().status).toBe('unknown');
    const state = clone(fixtures.hearingState);
    state.input = { label: 'Line 3+4', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(useHearingStore.getState()).toMatchObject({ status: 'error', notUnderstood: true, input: null });
    expect(speech()).toEqual({ label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'not_understood', label: DEVICE } });
  });

  it('an_unnamed_track_is_not_the_hearing_input', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await expect(speechMicGuard.check(streamOf('', 1))).resolves.toBe(true);
    expect(speech()?.label).toBe('');
  });

  it('a_stream_with_no_audio_track_is_judged_on_an_empty_label', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    const stream = { getAudioTracks: () => [] } as unknown as MediaStream;
    await expect(speechMicGuard.check(stream)).resolves.toBe(true);
    expect(speech()).toEqual({ label: '', channelCount: null, armed: true, refusal: null });
  });

  it.each([
    ['a network failure', () => { throw new Error('network down'); }],
    ['an HTTP 500', () => ({ status: 500, body: {} })],
  ])('unchecked_when_get_fails (%s)', async (_name, handler) => {
    routes = installRoutes({ [STATE]: handler });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(false);
    expect(speech()).toEqual({
      label: 'Microphone (Brio)', channelCount: 1, armed: false, refusal: { kind: 'unchecked', label: 'Microphone (Brio)' },
    });
  });

  it("F18-G1 a first read that answers 200 with a body that is not understood refuses as not understood, in the hearing block's words", async () => {
    // F18-G1: the body the it.each above held until UH-F18; the hearing block says "The vessel's answer was not understood."
    routes = installRoutes({ [STATE]: { body: { agents: 'none' } } });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(false);
    expect(useHearingStore.getState()).toMatchObject({ status: 'error', notUnderstood: true });
    expect(speech()?.refusal).toEqual({ kind: 'not_understood', label: 'Microphone (Brio)' });
    expect(speechRefusalText(speech()!.refusal!)).toBe(
      "Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.",
    );
  });

  it('unchecked_on_3s_timeout', async () => {
    vi.useFakeTimers();
    routes = installRoutes({ [STATE]: () => new Promise(() => {}) });
    let settled = false;
    const checking = speechMicGuard.check(streamOf('Microphone (Brio)', 1)).then((armed) => {
      settled = true;
      return armed;
    });
    await vi.advanceTimersByTimeAsync(GUARD_LOAD_TIMEOUT_MS - 1);
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    await expect(checking).resolves.toBe(false);
    expect(speech()?.refusal).toEqual({ kind: 'unchecked', label: 'Microphone (Brio)' });
    expect(GUARD_LOAD_TIMEOUT_MS).toBe(3000);
  });

  it('a_valid_answer_at_1s_is_used_when_a_second_read_is_still_pending', async () => {
    vi.useFakeTimers();
    let reads = 0;
    routes = installRoutes({
      [STATE]: () => {
        reads += 1;
        if (reads > 1) return new Promise(() => {});
        return new Promise((resolve) => { setTimeout(() => resolve({ body: fixtures.hearingStateLabelDiffers }), 1000); });
      },
    });
    let settled = false;
    const checking = speechMicGuard.check(streamOf(DEVICE, 1)).then((armed) => {
      settled = true;
      return armed;
    });
    // A second call while the first read is in flight asks the store for one more read after it.
    void useHearingStore.getState().load();

    await vi.advanceTimersByTimeAsync(1000);

    expect(useHearingStore.getState().status).toBe('ready');
    expect(routes.callsTo(STATE)).toHaveLength(2);
    expect(settled).toBe(true);
    await expect(checking).resolves.toBe(false);
    expect(speech()?.refusal).toEqual({ kind: 'hearing_input', label: DEVICE });
  });

  it('a_load_that_rejects_does_not_wait_for_the_bound', async () => {
    vi.useFakeTimers();
    const original = useHearingStore.getState().load;
    useHearingStore.setState({ load: () => Promise.reject(new Error('load broke')) });
    routes = installRoutes({});
    try {
      const checking = speechMicGuard.check(streamOf('Microphone (Brio)', 1));
      await vi.advanceTimersByTimeAsync(0);

      await expect(checking).resolves.toBe(false);
      expect(speech()?.refusal).toEqual({ kind: 'unchecked', label: 'Microphone (Brio)' });
    } finally {
      useHearingStore.setState({ load: original });
    }
  });

  it('a_known_hearing_state_is_not_read_again', async () => {
    routes = installRoutes({});
    useHearingStore.setState({ status: 'ready', input: { label: 'Line 3+4', device: DEVICE, channel: 1 } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(routes.calls).toHaveLength(0);
  });

  it('the_guard_waits_for_a_read_already_in_flight', async () => {
    let release!: () => void;
    const held = new Promise<void>((resolve) => { release = resolve; });
    routes = installRoutes({
      [STATE]: async () => {
        await held;
        return { body: fixtures.hearingStateLabelDiffers };
      },
    });
    const reading = useHearingStore.getState().load();
    const checking = speechMicGuard.check(streamOf(DEVICE, 1));
    release();
    await expect(checking).resolves.toBe(false);
    await reading;
    // The guard's call shares the read in flight; the store then reads once more, as for any second call.
    expect(routes.callsTo(STATE)).toHaveLength(2);
  });

  it('released_marks_the_speech_line_off', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await speechMicGuard.check(streamOf('Microphone (Brio)', 1));
    speechMicGuard.released();
    expect(speech()).toEqual({ label: 'Microphone (Brio)', channelCount: 1, armed: false, refusal: null });
  });

  it('released_with_no_speech_state_is_harmless', () => {
    speechMicGuard.released();
    expect(speech()).toBeNull();
  });

  describe('when the startup that asked is no longer current', () => {
    const slotChanges: unknown[] = [];
    let stopWatching: () => void;

    beforeEach(async () => {
      routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
      await useHearingStore.getState().load();
      slotChanges.length = 0;
      stopWatching = useHearingStore.subscribe((state, previous) => {
        if (state.speech !== previous.speech) slotChanges.push(state.speech);
      });
    });

    afterEach(() => stopWatching());

    it.each([
      ['the_stale_check_is_asked_first', true],
      ['the_stale_check_is_asked_last', false],
    ])('a_stale_check_publishes_nothing_whichever_order_they_complete_in (%s)', async (_name, staleFirst) => {
      const stale = { current: () => false };
      const current = { current: () => true };
      const asks = [
        () => speechMicGuard.check(streamOf('Microphone A', 1), stale),
        () => speechMicGuard.check(streamOf('Microphone B', 1), current),
      ];
      const results = await Promise.all((staleFirst ? asks : [...asks].reverse()).map((ask) => ask()));

      expect([...results].sort()).toEqual([false, true]);
      expect(slotChanges).toEqual([{ label: 'Microphone B', channelCount: 1, armed: true, refusal: null }]);
    });

    it('a_check_whose_owner_goes_stale_while_it_waits_publishes_nothing', async () => {
      let live = true;
      const checking = speechMicGuard.check(streamOf('Microphone A', 1), { current: () => live });
      live = false;

      await expect(checking).resolves.toBe(false);
      expect(slotChanges).toEqual([]);
      expect(speech()).toBeNull();
    });

    it('a_release_clears_only_the_slot_its_owner_published', async () => {
      const a = { current: () => true };
      const b = { current: () => true };
      await speechMicGuard.check(streamOf('Microphone A', 1), a);
      await speechMicGuard.check(streamOf('Microphone B', 1), b);

      speechMicGuard.released(a);
      expect(speech()).toEqual({ label: 'Microphone B', channelCount: 1, armed: true, refusal: null });

      speechMicGuard.released(b);
      expect(speech()).toEqual({ label: 'Microphone B', channelCount: 1, armed: false, refusal: null });
    });

    it('a_check_without_an_owner_still_publishes_and_a_release_without_one_still_clears', async () => {
      await expect(speechMicGuard.check(streamOf('Microphone A', 1))).resolves.toBe(true);
      expect(speech()).toMatchObject({ label: 'Microphone A', armed: true });
      speechMicGuard.released();
      expect(speech()).toMatchObject({ label: 'Microphone A', armed: false });
    });
  });
});

describe('speechMicVerdict', () => {
  const ready = { status: 'ready' as const, inputDevice: DEVICE };

  it('applies_the_rules_in_order', () => {
    expect(speechMicVerdict({ label: DEVICE, channelCount: 2 }, { status: 'unavailable', inputDevice: DEVICE })).toBeNull();
    expect(speechMicVerdict({ label: DEVICE, channelCount: 2 }, { status: 'error', inputDevice: null }))
      .toEqual({ kind: 'unchecked', label: DEVICE });
    expect(speechMicVerdict({ label: DEVICE, channelCount: 2 }, ready)).toEqual({ kind: 'hearing_input', label: DEVICE });
    expect(speechMicVerdict({ label: 'Mic', channelCount: 2 }, ready)).toEqual({ kind: 'multichannel', label: 'Mic', channelCount: 2 });
    expect(speechMicVerdict({ label: 'Mic', channelCount: 1 }, ready)).toBeNull();
    expect(speechMicVerdict({ label: 'Mic', channelCount: null }, ready)).toBeNull();
  });

  it('F18-V1 a read that was not understood is refused as not understood, before the device rules', () => {
    // F18-V1: the label is the input device and the track has two channels; either device rule would refuse otherwise.
    expect(speechMicVerdict({ label: DEVICE, channelCount: 2 }, { status: 'not_understood', inputDevice: DEVICE }))
      .toEqual({ kind: 'not_understood', label: DEVICE });
  });

  it('compares_the_label_exactly', () => {
    expect(speechMicVerdict({ label: DEVICE.toLowerCase(), channelCount: 1 }, ready)).toBeNull();
    expect(speechMicVerdict({ label: `${DEVICE} `, channelCount: 1 }, ready)).toBeNull();
    expect(speechMicVerdict({ label: '', channelCount: 1 }, { status: 'ready', inputDevice: null })).toBeNull();
  });

  it('names_the_device_a_clip_does_not_have', () => {
    expect(hearingInputDevice({ label: 'open A', clip: 'open-a.wav', channel: 1 })).toBeNull();
    expect(hearingInputDevice({ label: 'x', device: '', channel: 1 })).toBeNull();
    expect(hearingInputDevice({ label: 'x', device: DEVICE, channel: 1 })).toBe(DEVICE);
    expect(hearingInputDevice(null)).toBeNull();
  });
});

describe('speechRefusalText', () => {
  it.each([
    [
      'hearing_input',
      { kind: 'hearing_input', label: DEVICE },
      "Speech capture not armed: the speech path opened Analog (3+4) (RME Babyface Pro), which is the hearing input. Choose your speech microphone in the browser's site settings, then reload.",
    ],
    [
      'multichannel, 2 channels',
      { kind: 'multichannel', label: 'Interface 1+2', channelCount: 2 },
      'Speech capture not armed: the speech path opened Interface 1+2, a 2-channel device. Route your microphone to its own Windows input device, then reload.',
    ],
    [
      'multichannel, 6 channels',
      { kind: 'multichannel', label: 'Interface 1-6', channelCount: 6 },
      'Speech capture not armed: the speech path opened Interface 1-6, a 6-channel device. Route your microphone to its own Windows input device, then reload.',
    ],
    [
      'unchecked',
      { kind: 'unchecked', label: 'Microphone (Brio)' },
      'Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.',
    ],
    [
      'not_understood',
      { kind: 'not_understood', label: 'Microphone (Brio)' },
      "Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.",
    ],
    [
      'hearing_input, an unnamed device',
      { kind: 'hearing_input', label: '' },
      "Speech capture not armed: the speech path opened an unnamed device, which is the hearing input. Choose your speech microphone in the browser's site settings, then reload.",
    ],
    [
      'multichannel, an unnamed device',
      { kind: 'multichannel', label: '', channelCount: 2 },
      'Speech capture not armed: the speech path opened an unnamed device, a 2-channel device. Route your microphone to its own Windows input device, then reload.',
    ],
    [
      'unchecked, an unnamed device',
      { kind: 'unchecked', label: '' },
      'Speech capture not armed: the speech path opened an unnamed device, and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.',
    ],
    [
      'not_understood, an unnamed device',
      { kind: 'not_understood', label: '' },
      "Speech capture not armed: the speech path opened an unnamed device, and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.",
    ],
  ] as const)('refusal_texts_exact (%s)', (_name, refusal, text) => {
    expect(speechRefusalText(refusal)).toBe(text);
  });
});

describe('the re-check after a hearing read', () => {
  async function armedWhileHearingIsDisabled(): Promise<void> {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(true);
    stopLink = startHearingLink();
  }

  it('recheck_after_load_stops_voice_activity', async () => {
    await armedWhileHearingIsDisabled();
    // Hearing was enabled by a restart while the tab stayed open: the next read says so.
    routes!.route(STATE, { body: fixtures.hearingState });
    await useHearingStore.getState().load();
    expect(stopVoiceActivity).toHaveBeenCalledTimes(1);
    expect(speech()).toEqual({
      label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: DEVICE },
    });
  });

  it('recheck_stops_a_loop_on_two_channels_too', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await speechMicGuard.check(streamOf('Interface 1+2', 2));
    stopLink = startHearingLink();
    routes.route(STATE, { body: fixtures.hearingState });
    await useHearingStore.getState().load();
    expect(stopVoiceActivity).toHaveBeenCalledTimes(1);
    expect(speech()?.refusal).toEqual({ kind: 'multichannel', label: 'Interface 1+2', channelCount: 2 });
  });

  it('recheck_leaves_a_clean_device_armed', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await speechMicGuard.check(streamOf('Microphone (Brio)', 1));
    stopLink = startHearingLink();
    routes.route(STATE, { body: fixtures.hearingState });
    await useHearingStore.getState().load();
    expect(stopVoiceActivity).not.toHaveBeenCalled();
    expect(speech()?.armed).toBe(true);
  });

  it('recheck_ignores_a_failed_load', async () => {
    await armedWhileHearingIsDisabled();
    routes!.route(STATE, () => { throw new Error('network down'); });
    await useHearingStore.getState().load();
    expect(useHearingStore.getState().status).toBe('unavailable');
    expect(stopVoiceActivity).not.toHaveBeenCalled();
    expect(speech()?.armed).toBe(true);
  });

  it('recheck_ignores_a_state_that_is_not_an_answer', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    // Hearing is not enabled, so a two-channel device arms (S1: the guard applies only while it is).
    await expect(speechMicGuard.check(streamOf('Interface 1+2', 2))).resolves.toBe(true);
    stopLink = startHearingLink();
    // Only an answer can refuse an armed loop: not an error, not a state that was never read.
    useHearingStore.setState({ status: 'error', stale: true });
    useHearingStore.setState({ status: 'unknown' });
    expect(stopVoiceActivity).not.toHaveBeenCalled();
    expect(speech()?.armed).toBe(true);
  });

  it('recheck_does_nothing_when_speech_is_not_armed', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    stopLink = startHearingLink();
    await useHearingStore.getState().load();
    expect(stopVoiceActivity).not.toHaveBeenCalled();
    expect(speech()).toBeNull();
    useHearingStore.getState().setSpeech({ label: DEVICE, channelCount: 1, armed: false, refusal: null });
    await useHearingStore.getState().load();
    expect(stopVoiceActivity).not.toHaveBeenCalled();
    expect(speech()?.refusal).toBeNull();
  });
});

describe('startHearingLink', () => {
  it('starts_the_tts_signal_and_stops_it_with_the_link', () => {
    stopLink = startHearingLink();
    expect(startTtsPlaybackSignal).toHaveBeenCalledTimes(1);
    expect(hoisted.signal.stop).not.toHaveBeenCalled();
    stopLink();
    stopLink = undefined;
    expect(hoisted.signal.stop).toHaveBeenCalledTimes(1);
  });

  it('resumes_the_signal_when_the_stream_repairs_or_restarts', () => {
    stopLink = startHearingLink();
    useStore.setState({ liveRepairEpoch: 1 });
    expect(hoisted.signal.resume).toHaveBeenCalledTimes(1);
    useStore.setState({ liveGeneration: 'c'.repeat(32) });
    expect(hoisted.signal.resume).toHaveBeenCalledTimes(2);
    useStore.setState({ connected: true });
    expect(hoisted.signal.resume).toHaveBeenCalledTimes(2);
  });

  it('stopping_the_link_unsubscribes_from_the_live_stream', () => {
    startHearingLink()();
    useStore.setState({ liveRepairEpoch: 4 });
    expect(hoisted.signal.resume).not.toHaveBeenCalled();
  });

  it('stopping_the_link_unsubscribes_from_the_hearing_store', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await speechMicGuard.check(streamOf(DEVICE, 1));
    startHearingLink()();
    routes.route(STATE, { body: fixtures.hearingState });
    await useHearingStore.getState().load();
    expect(stopVoiceActivity).not.toHaveBeenCalled();
    expect(speech()?.armed).toBe(true);
  });
});
