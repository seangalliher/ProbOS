/** AD-1435 (#2260), across the seam: the real switch, the real corner block, the real voice-activity loop and its
 *  guard. Fakes: the browser's microphone and the voice-activity model, as in BridgeEnvironment.mic.bf1022.test.tsx. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../../audio/soundEngine', () => ({
  soundEngine: { initialized: true, init: vi.fn(), setMuted: vi.fn(), setVolume: vi.fn(), volume: 0.5 },
}));
vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  setPreferredVoiceName: vi.fn(),
  getCurrentVoiceName: vi.fn(() => 'Default'),
  speakResponse: vi.fn(),
}));
vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn(() => () => {}) }));

import * as silero from '../../../audio/silero-vad';
import { getSpeechMicStatus } from '../../../audio/speechMicDevice';
import { speechMicGuard } from '../../../audio/speechMicGuard';
import { _resetPcmSubscribers, startVoiceActivity, stopVoiceActivity } from '../../../audio/voiceActivity';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import HearingStatus from '../../perception/HearingStatus';
import { BridgeEnvironment } from '../BridgeEnvironment';

class FakeTrack extends EventTarget {
  readonly label = 'Microphone A';
  readyState = 'live';
  stop = vi.fn(() => { this.readyState = 'ended'; });
  getSettings = (): Record<string, unknown> => ({ channelCount: 1 });
}

class FakeMediaDevices extends EventTarget {
  track = new FakeTrack();
  getUserMedia = vi.fn(async () => (
    { getTracks: () => [this.track], getAudioTracks: () => [this.track] } as unknown as MediaStream));
  enumerateDevices = vi.fn(async () => [{ kind: 'audioinput', deviceId: 'id-a', groupId: 'g', label: 'Microphone A' }]);
}

let devices: FakeMediaDevices;

async function settle(): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
}
const micSwitch = (): HTMLElement => screen.getByRole('switch', { name: 'Show speech mic status' });
const line = (): string | null => screen.queryByTestId('speech-mic')?.textContent ?? null;

async function renderBoth(): Promise<void> {
  render(<><HearingStatus /><BridgeEnvironment /></>);
  await settle();
  // useHearingLifecycle -> useHearingStore.load
  expect(vi.mocked(fetch).mock.calls.map(([url]) => String(url))).toEqual(['/api/hearing/state']);
}

beforeEach(() => {
  vi.useFakeTimers();
  stopVoiceActivity();
  _resetPcmSubscribers();
  resetHearingStoreForTests();
  localStorage.clear();
  devices = new FakeMediaDevices();
  Object.defineProperty(window.navigator, 'mediaDevices', { configurable: true, value: devices });
  vi.stubGlobal('fetch', vi.fn(async () => Response.json({ detail: 'Not Found' }, { status: 404 })));
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({ score: async () => 0, destroy: vi.fn() }));
});

afterEach(() => {
  const toggle = screen.queryByRole('switch', { name: 'Show speech mic status' });
  if (toggle?.getAttribute('aria-checked') === 'false') fireEvent.click(toggle); // the module's value outlives a case
  cleanup();
  stopVoiceActivity();
  _resetPcmSubscribers();
  resetHearingStoreForTests();
  localStorage.clear();
  Reflect.deleteProperty(window.navigator, 'mediaDevices');
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('AD-1435 the switch in Bridge, Environment', () => {
  it('B1 with the loop running, the switch hides and shows the corner line and the loop stays as it is', async () => {
    await renderBoth();
    await act(async () => {
      void startVoiceActivity({ guard: speechMicGuard }); // as App.tsx arms it
      await vi.advanceTimersByTimeAsync(0);
    });
    await settle();
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
    expect(line()).toBe('Speech mic: Microphone A');
    expect(micSwitch().getAttribute('aria-checked')).toBe('true');

    for (const [checked, text] of [['false', null], ['true', 'Speech mic: Microphone A']] as const) {
      fireEvent.click(micSwitch());
      await settle();
      expect(micSwitch().getAttribute('aria-checked')).toBe(checked);
      expect(line()).toBe(text);
      expect(devices.getUserMedia).toHaveBeenCalledTimes(1);
      expect(devices.track.stop).not.toHaveBeenCalled();
      expect(getSpeechMicStatus().state).toBe('open');
    }
  });

  it('B2 with no loop, the switch does not arm one', async () => {
    await renderBoth();
    for (const checked of ['false', 'true']) {
      fireEvent.click(micSwitch());
      await settle();
      expect(micSwitch().getAttribute('aria-checked')).toBe(checked);
    }
    expect(devices.getUserMedia).not.toHaveBeenCalled();
    expect(getSpeechMicStatus().state).toBe('off');
  });
});
