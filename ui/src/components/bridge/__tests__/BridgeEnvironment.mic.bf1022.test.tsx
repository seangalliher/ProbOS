/**
 * BF-1022 (#1955): the speech microphone picker in Bridge, Environment (section 3.6 of the build prompt).
 *
 * The fakes are an ``EventTarget`` standing in for ``navigator.mediaDevices`` (``enumerateDevices`` reads a list
 * the test changes; ``getUserMedia`` opens a track of the device the constraint names, or of the default) and
 * tracks that carry a label. The status store of speechMicDevice.ts is driven by hand where the state under
 * test is not what a real open gives (B1, B4, B6) and by the real voiceActivity.ts where it is (B5). The clock
 * is fake, so the input-list reads settle through ``advanceTimersByTimeAsync``.
 *
 * Each case asserts its premise before the assertion that matters: that the input list was read, that the
 * status reached the store and that an event reached its listener, so a fake that never fires cannot make a
 * case pass.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';

vi.mock('../../../audio/soundEngine', () => ({
  soundEngine: {
    initialized: true,
    init: vi.fn(),
    setMuted: vi.fn(),
    setVolume: vi.fn(),
    volume: 0.5,
  },
}));
vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  setPreferredVoiceName: vi.fn(),
  getCurrentVoiceName: vi.fn(() => 'Default'),
  speakResponse: vi.fn(),
}));

import { BridgeEnvironment } from '../BridgeEnvironment';
import * as silero from '../../../audio/silero-vad';
import {
  SPEECH_MIC_DEVICE_KEY,
  getSpeechMicStatus,
  loadSpeechMicChoice,
  publishSpeechMicStatus,
  requestSpeechMicReopen,
  saveSpeechMicChoice,
  setSpeechMicReopenHandler,
  type SpeechMicStatus,
} from '../../../audio/speechMicDevice';
import { _resetPcmSubscribers, startVoiceActivity, stopVoiceActivity } from '../../../audio/voiceActivity';

const AEC = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
const DENIED_TEXT =
  "Microphone access is blocked for this site. Allow it in the browser's site settings, then choose Reopen microphone (Bridge, Environment).";
const HIDDEN_NAMES = 'Device names appear once the microphone is allowed.';

type Constraints = { audio?: { deviceId?: { exact?: string } } };

interface FakeDevice {
  kind: 'audioinput' | 'audiooutput';
  deviceId: string;
  groupId: string;
  label: string;
}

const input = (deviceId: string, label: string): FakeDevice => ({ kind: 'audioinput', deviceId, groupId: `g-${deviceId}`, label });
const output = (deviceId: string, label: string): FakeDevice => ({ kind: 'audiooutput', deviceId, groupId: `g-${deviceId}`, label });

class FakeTrack extends EventTarget {
  readonly deviceId: string;
  readonly label: string;
  readyState: 'live' | 'ended' = 'live';
  stop = vi.fn(() => { this.readyState = 'ended'; });
  getSettings = (): Record<string, unknown> => ({ channelCount: 1 });

  constructor(deviceId: string, label: string) {
    super();
    this.deviceId = deviceId;
    this.label = label;
  }
}

class FakeMediaDevices extends EventTarget {
  devices: FakeDevice[] = [];
  defaultId = '';
  failure: string | null = null;
  devicechangeSeen = 0;
  private openGate: Promise<void> | null = null;

  constructor() {
    super();
    this.addEventListener('devicechange', () => { this.devicechangeSeen += 1; });
  }

  getUserMedia = vi.fn(async (constraints?: Constraints): Promise<MediaStream> => {
    const gate = this.openGate;
    this.openGate = null;
    if (this.failure !== null) throw new DOMException('', this.failure);
    const exact = constraints?.audio?.deviceId?.exact;
    const wanted = exact ?? this.defaultId;
    const device = this.devices.find((d) => d.kind === 'audioinput' && d.deviceId === wanted);
    if (device === undefined) throw new DOMException('', exact !== undefined ? 'OverconstrainedError' : 'NotFoundError');
    const track = new FakeTrack(device.deviceId, device.label);
    if (gate !== null) await gate;
    return { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
  });

  enumerateDevices = vi.fn(async (): Promise<FakeDevice[]> => this.devices.map((d) => ({ ...d })));

  /** The next open is counted, then waits until the returned function is called. */
  holdNextOpen(): () => void {
    const gate: { release: () => void } = { release: () => undefined };
    this.openGate = new Promise<void>((resolve) => { gate.release = () => resolve(); });
    return () => gate.release();
  }
}

let md: FakeMediaDevices;

beforeEach(() => {
  vi.useFakeTimers();
  stopVoiceActivity();
  _resetPcmSubscribers();
  localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
  expect(requestSpeechMicReopen(), 'no reopen handler is left from an earlier case').toBe(false);
  md = new FakeMediaDevices();
  md.devices = [input('id-a', 'Microphone A')];
  md.defaultId = 'id-a';
  Object.defineProperty(window.navigator, 'mediaDevices', { configurable: true, value: md });
  vi.stubGlobal('fetch', vi.fn(async () => ({ status: 200 })));
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
    score: async () => 0,
    destroy: vi.fn(),
  }));
});

afterEach(() => {
  cleanup();
  stopVoiceActivity();
  setSpeechMicReopenHandler(null);
  localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
  _resetPcmSubscribers();
  Reflect.deleteProperty(window.navigator, 'mediaDevices');
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** Lets the input-list reads and every promise they release settle, inside act. */
async function settle(): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
}

// The status store notifies React, so every write goes through act().
function publish(next: SpeechMicStatus): void {
  act(() => { publishSpeechMicStatus(next); });
  expect(getSpeechMicStatus(), `the ${next.state} status reached the store`).toBe(next);
}

function deviceChange(): void {
  const before = md.devicechangeSeen;
  act(() => { md.dispatchEvent(new Event('devicechange')); });
  expect(md.devicechangeSeen, 'the devicechange event reached a listener').toBe(before + 1);
}

const optionLabels = (select: HTMLElement): Array<string | null> =>
  within(select).getAllByRole('option').map((option) => option.textContent);

const speechSelect = (): HTMLElement => screen.getByRole('combobox', { name: 'Speech microphone' });

describe('BF-1022 the speech microphone picker in Bridge, Environment', () => {
  // B1 (section 4): the picker lists System default and the named inputs and is never disabled. Premise: the input list was read.
  it('the_picker_lists_system_default_and_the_named_inputs_and_is_never_disabled', async () => {
    md.devices = [
      input('default', 'Default - Microphone A'),
      input('communications', 'Communications - Microphone A'),
      input('id-a', 'Microphone A'),
      input('id-b', 'Headset B'),
      output('out-1', 'Speakers'),
    ];
    const added = vi.spyOn(md, 'addEventListener');
    const removed = vi.spyOn(md, 'removeEventListener');
    const { unmount } = render(<BridgeEnvironment />);
    await settle();
    expect(md.enumerateDevices, 'the input list was read').toHaveBeenCalled();

    expect(optionLabels(speechSelect())).toEqual(['System default', 'Microphone A', 'Headset B']);
    expect(speechSelect()).toHaveValue('');
    expect(screen.getByRole('combobox', { name: 'Voice' }), 'the voice picker is still there').toBeInTheDocument();

    const states: SpeechMicStatus[] = [
      { state: 'off' },
      { state: 'opening' },
      { state: 'open', label: 'Microphone A', missingChoice: null },
      { state: 'refused' },
      { state: 'failed', kind: 'in_use', detail: 'NotReadableError', stopped: true },
    ];
    for (const status of states) {
      publish(status);
      await settle();
      const reopen = screen.queryByRole('button', { name: 'Reopen microphone' });
      expect(speechSelect(), status.state).toBeEnabled();
      if (status.state === 'off') {
        expect(reopen, 'off: no loop is wanted, so there is nothing to reopen').toBeNull();
      } else {
        expect(reopen, status.state).not.toBeNull();
        expect(reopen, status.state).not.toBeDisabled();
      }
    }

    // A microphone plugged in while the Bridge is open joins the list, and the listener leaves on unmount.
    md.devices.push(input('id-c', 'USB Mic C'));
    deviceChange();
    await settle();
    expect(optionLabels(speechSelect())).toEqual(['System default', 'Microphone A', 'Headset B', 'USB Mic C']);

    const listenedWith = added.mock.calls.filter(([type]) => type === 'devicechange').map(([, listener]) => listener);
    expect(listenedWith.length, 'the picker listens for devicechange').toBeGreaterThan(0);
    unmount();
    const removedWith = removed.mock.calls.filter(([type]) => type === 'devicechange').map(([, listener]) => listener);
    expect(removedWith).toEqual(listenedWith);
  });

  // B2 (section 4): choosing a device saves it and asks for a reopen; System default removes the key. Premise: the options rendered and nothing was saved.
  it('choosing_a_device_saves_it_and_reopens_and_system_default_removes_the_key', async () => {
    md.devices = [input('id-a', 'Microphone A'), input('id-b', 'Headset B')];
    const saved = JSON.stringify({ deviceId: 'id-b', label: 'Headset B' });
    const keptWhenAsked: Array<string | null> = [];
    setSpeechMicReopenHandler(() => { keptWhenAsked.push(localStorage.getItem(SPEECH_MIC_DEVICE_KEY)); });
    render(<BridgeEnvironment />);
    await settle();
    expect(optionLabels(speechSelect()), 'the options rendered').toEqual(['System default', 'Microphone A', 'Headset B']);
    expect(localStorage.getItem(SPEECH_MIC_DEVICE_KEY), 'nothing is saved yet').toBeNull();
    expect(keptWhenAsked, 'no reopen was asked yet').toEqual([]);

    fireEvent.change(speechSelect(), { target: { value: 'id-b' } });

    expect(localStorage.getItem(SPEECH_MIC_DEVICE_KEY)).toBe(saved);
    expect(loadSpeechMicChoice()).toEqual({ deviceId: 'id-b', label: 'Headset B' });
    expect(speechSelect()).toHaveValue('id-b');
    expect(keptWhenAsked, 'one reopen, asked after the choice was saved').toEqual([saved]);

    fireEvent.change(speechSelect(), { target: { value: '' } });

    expect(localStorage.getItem(SPEECH_MIC_DEVICE_KEY)).toBeNull();
    expect(speechSelect()).toHaveValue('');
    expect(keptWhenAsked, 'a second reopen, asked after the key was removed').toEqual([saved, null]);
    expect(md.getUserMedia, 'the picker opens no microphone itself').not.toHaveBeenCalled();
  });

  // B3 (section 4): a saved device the list does not offer is shown as not connected. Premise: the input list was read.
  it('a_saved_device_that_is_not_listed_shows_as_not_connected', async () => {
    md.devices = [input('id-a', 'Microphone A')];
    saveSpeechMicChoice({ deviceId: 'id-gone', label: 'Podcast USB' });
    render(<BridgeEnvironment />);
    await settle();
    expect(md.enumerateDevices, 'the input list was read').toHaveBeenCalled();

    expect(optionLabels(speechSelect())).toEqual(['System default', 'Microphone A', 'Podcast USB (not connected)']);
    expect(speechSelect()).toHaveValue('id-gone');

    // The device comes back: it is listed under its own name, and the extra option goes.
    md.devices.push(input('id-gone', 'Podcast USB'));
    deviceChange();
    await settle();
    expect(optionLabels(speechSelect())).toEqual(['System default', 'Microphone A', 'Podcast USB']);
    expect(speechSelect()).toHaveValue('id-gone');
  });

  // B4 (section 4): while the microphone opens, Reopen is busy and not activatable, yet it stays focusable. Premise: the button works while it is not pending.
  it('reopen_stays_focusable_while_opening', async () => {
    const reopenAsked = vi.fn();
    setSpeechMicReopenHandler(reopenAsked);
    render(<BridgeEnvironment />);
    await settle();
    expect(screen.queryByRole('button', { name: 'Reopen microphone' }), 'no reopen button while the microphone is off').toBeNull();

    publish({ state: 'open', label: 'Microphone A', missingChoice: null });
    await settle();
    const button = screen.getByRole('button', { name: 'Reopen microphone' });
    act(() => { button.focus(); });
    expect(button).toHaveFocus();
    expect(button).not.toHaveAttribute('aria-busy');
    fireEvent.click(button);
    expect(reopenAsked, 'an idle button asks for a reopen').toHaveBeenCalledTimes(1);

    publish({ state: 'opening' });
    await settle();

    expect(screen.getByRole('button', { name: 'Reopen microphone' }), 'the same button stays').toBe(button);
    expect(button).toHaveAttribute('aria-busy', 'true');
    expect(button).toHaveAttribute('aria-disabled', 'true');
    expect(button).not.toHaveAttribute('disabled');
    expect(button).toHaveFocus();
    fireEvent.click(button);
    expect(reopenAsked, 'a pending button does not ask again').toHaveBeenCalledTimes(1);

    publish({ state: 'open', label: 'Microphone A', missingChoice: null });
    await settle();
    expect(button).not.toHaveAttribute('aria-busy');
    fireEvent.click(button);
    expect(reopenAsked).toHaveBeenCalledTimes(2);
  });

  // B5 (section 4, seam): a denied open, then a device choice, with the real voiceActivity.ts and a fake mediaDevices. Premise: the denial was published before the Bridge rendered.
  it('a_denied_open_then_a_device_choice_reopens_and_the_field_says_what_is_open', async () => {
    md.devices = [input('id-a', 'Microphone A'), input('id-b', 'Headset B')];
    md.failure = 'NotAllowedError';
    await expect(startVoiceActivity()).resolves.toBe(false);
    await settle();
    expect(md.getUserMedia, 'the first open was tried').toHaveBeenCalledTimes(1);
    expect(getSpeechMicStatus(), 'the denial was published').toEqual({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });

    render(<BridgeEnvironment />);
    await settle();
    const select = speechSelect();
    expect(optionLabels(select)).toEqual(['System default', 'Microphone A', 'Headset B']);
    expect(select).toHaveAccessibleDescription(`Not open. ${DENIED_TEXT}`);
    expect(select).toHaveAttribute('aria-invalid', 'true');

    // The microphone is allowed again and the Captain picks the headset; the new open stays in flight for a moment.
    md.failure = null;
    const release = md.holdNextOpen();
    fireEvent.change(select, { target: { value: 'id-b' } });
    await settle();

    expect(md.getUserMedia, 'the choice reopened the microphone').toHaveBeenCalledTimes(2);
    expect(md.getUserMedia).toHaveBeenLastCalledWith({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    expect(getSpeechMicStatus(), 'the new open is in flight').toEqual({ state: 'opening' });
    expect(select).toHaveAccessibleDescription('Opening the microphone\u2026');
    const reopen = screen.getByRole('button', { name: 'Reopen microphone' });
    expect(reopen).toHaveAttribute('aria-busy', 'true');

    release();
    await settle();

    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    expect(select).toHaveAccessibleDescription('Open: Headset B');
    expect(select).not.toHaveAttribute('aria-invalid');
    expect(select).toHaveValue('id-b');
    expect(reopen).not.toHaveAttribute('aria-busy');
    expect(loadSpeechMicChoice()).toEqual({ deviceId: 'id-b', label: 'Headset B' });
  });

  // B6 (section 4): while the browser hides device names the field says they appear once the microphone is allowed. Premise: the input list was read and held no names.
  it('without_names_the_field_says_names_appear_once_allowed', async () => {
    md.devices = [input('id-a', ''), input('id-b', '')];
    render(<BridgeEnvironment />);
    await settle();
    expect(md.enumerateDevices, 'the input list was read').toHaveBeenCalled();
    expect((await md.enumerateDevices()).every((d) => d.label === ''), 'the browser hides the names').toBe(true);

    expect(optionLabels(speechSelect())).toEqual(['System default']);
    expect(speechSelect()).toHaveAccessibleDescription(`Speech capture is off. ${HIDDEN_NAMES}`);

    // The microphone is allowed: the next open shows the names, and the sentence goes.
    md.devices = [input('id-a', 'Microphone A'), input('id-b', 'Headset B')];
    publish({ state: 'open', label: 'Microphone A', missingChoice: null });
    await settle();
    expect(optionLabels(speechSelect())).toEqual(['System default', 'Microphone A', 'Headset B']);
    expect(speechSelect()).toHaveAccessibleDescription('Open: Microphone A');

    // A saved device cannot be called not connected while no name is known: it keeps its saved label.
    cleanup();
    publish({ state: 'off' });
    md.devices = [input('id-a', ''), input('id-b', '')];
    saveSpeechMicChoice({ deviceId: 'id-gone', label: 'Podcast USB' });
    render(<BridgeEnvironment />);
    await settle();
    expect(optionLabels(speechSelect())).toEqual(['System default', 'Podcast USB']);
    expect(speechSelect()).toHaveAccessibleDescription(`Speech capture is off. ${HIDDEN_NAMES}`);
  });
});
