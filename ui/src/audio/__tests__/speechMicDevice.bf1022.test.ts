/**
 * BF-1022 (#1955): the speech microphone's device module (section 3.4 of the build prompt): the failure
 * classification, the saved choice, the device list, the published state and every string the HXI shows
 * for it. No loop runs here: the module is read and written directly.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  SPEECH_MIC_DEVICE_KEY,
  classifyMicError,
  getSpeechMicStatus,
  listSpeechMics,
  loadSpeechMicChoice,
  publishSpeechMicStatus,
  requestSpeechMicReopen,
  saveSpeechMicChoice,
  setSpeechMicReopenHandler,
  speechMicFieldDescription,
  speechMicStatusText,
  subscribeSpeechMicStatus,
  type SpeechMicFailureKind,
  type SpeechMicStatus,
} from '../speechMicDevice';
import { _resetPcmSubscribers, stopVoiceActivity } from '../voiceActivity';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  stopVoiceActivity();
  localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
  _resetPcmSubscribers();
});

const NAMED_ERRORS: Array<[string, SpeechMicFailureKind]> = [
  ['NotFoundError', 'no_device'],
  ['OverconstrainedError', 'no_device'],
  ['DevicesNotFoundError', 'no_device'],
  ['NotAllowedError', 'denied'],
  ['SecurityError', 'denied'],
  ['PermissionDeniedError', 'denied'],
  ['NotReadableError', 'in_use'],
  ['AbortError', 'in_use'],
  ['TrackStartError', 'in_use'],
];

// An error with no name of its own: its text (cut at 80 characters) is the detail.
const UNNAMED = { toString: () => 'x'.repeat(100) };

type ClassifyRow = [name: string, error: unknown, expected: { kind: SpeechMicFailureKind; detail: string }];
const CLASSIFY_ROWS: ClassifyRow[] = [
  ...NAMED_ERRORS.map(([name, kind]): ClassifyRow => [name, new DOMException('', name), { kind, detail: name }]),
  ['unnamed', UNNAMED, { kind: 'unknown', detail: 'x'.repeat(80) }],
];

describe('BF-1022: the speech microphone device module', () => {
  // K1 (section 4): each error name maps to its kind; an unnamed error is 'unknown' with its text, cut at 80 characters, as the detail.
  it.each(CLASSIFY_ROWS)('classify_maps_each_error_name_to_its_kind (%s)', (name, error, expected) => {
    if (name !== 'unnamed') expect((error as DOMException).name, 'the fake error carries its name').toBe(name);
    expect(classifyMicError(error)).toEqual(expected);
  });

  // K2 (section 4): the saved choice round-trips; a value this version cannot read is the system default.
  it('choice_round_trips_and_a_bad_value_reads_as_system_default', () => {
    expect(SPEECH_MIC_DEVICE_KEY).toBe('hxi_speech_mic_device');
    expect(localStorage.getItem(SPEECH_MIC_DEVICE_KEY), 'the test starts with nothing saved').toBeNull();
    expect(loadSpeechMicChoice()).toBeNull();

    saveSpeechMicChoice({ deviceId: 'id-a', label: 'Microphone A' });
    expect(JSON.parse(localStorage.getItem(SPEECH_MIC_DEVICE_KEY) ?? 'null')).toEqual({ deviceId: 'id-a', label: 'Microphone A' });
    expect(loadSpeechMicChoice()).toEqual({ deviceId: 'id-a', label: 'Microphone A' });

    saveSpeechMicChoice(null);
    expect(localStorage.getItem(SPEECH_MIC_DEVICE_KEY), 'null removes the key').toBeNull();
    expect(loadSpeechMicChoice()).toBeNull();

    const unreadable = [
      'not json', 'null', '[]', '"id-a"', '{}',
      '{"deviceId":"","label":"x"}', '{"deviceId":"id-a"}', '{"deviceId":7,"label":"x"}', '{"deviceId":"id-a","label":7}',
    ];
    for (const value of unreadable) {
      localStorage.setItem(SPEECH_MIC_DEVICE_KEY, value);
      expect(localStorage.getItem(SPEECH_MIC_DEVICE_KEY), 'the unreadable value is in place').toBe(value);
      expect(loadSpeechMicChoice(), value).toBeNull();
    }

    localStorage.setItem(SPEECH_MIC_DEVICE_KEY, '{"deviceId":"id-a","label":""}');
    expect(loadSpeechMicChoice(), 'a device with no label is still a choice').toEqual({ deviceId: 'id-a', label: '' });

    // Private mode: reading finds nothing and writing is a no-op, neither throws.
    const refuse = (): never => { throw new DOMException('', 'SecurityError'); };
    vi.stubGlobal('localStorage', { getItem: refuse, setItem: refuse, removeItem: refuse });
    expect(() => localStorage.getItem(SPEECH_MIC_DEVICE_KEY), 'the stub refuses').toThrow();
    expect(loadSpeechMicChoice()).toBeNull();
    expect(() => saveSpeechMicChoice({ deviceId: 'id-a', label: 'Microphone A' })).not.toThrow();
    expect(() => saveSpeechMicChoice(null)).not.toThrow();
  });

  // K3 (section 4): the list drops Chrome's 'default' and 'communications' entries and reports hidden names.
  it('listSpeechMics_drops_default_and_communications_and_reports_hidden_names', async () => {
    const entry = (kind: string, deviceId: string, label: string) => ({ kind, deviceId, groupId: `g-${deviceId}`, label });
    const enumerateDevices = vi.fn(async () => [
      entry('audioinput', 'default', 'Default - Microphone A'),
      entry('audioinput', 'communications', 'Communications - Microphone A'),
      entry('audioinput', 'id-a', 'Microphone A'),
      entry('audioinput', 'id-b', 'Headset B'),
      entry('audiooutput', 'out-1', 'Speakers'),
      entry('videoinput', 'cam-1', 'Camera'),
    ]);
    vi.stubGlobal('navigator', { mediaDevices: { enumerateDevices } });
    await expect(listSpeechMics()).resolves.toEqual({
      devices: [{ deviceId: 'id-a', label: 'Microphone A' }, { deviceId: 'id-b', label: 'Headset B' }],
      named: true,
    });
    expect(enumerateDevices, 'the list was read').toHaveBeenCalledTimes(1);

    // Before the microphone is allowed the browser hides the names: nothing to list, and the field says why.
    const hidden = vi.fn(async () => [entry('audioinput', 'id-a', ''), entry('audioinput', 'id-b', ''), entry('audiooutput', 'out-1', '')]);
    vi.stubGlobal('navigator', { mediaDevices: { enumerateDevices: hidden } });
    await expect(listSpeechMics()).resolves.toEqual({ devices: [], named: false });
    expect(hidden).toHaveBeenCalledTimes(1);

    // No microphone at all is not "hidden names": there is nothing to wait for.
    vi.stubGlobal('navigator', { mediaDevices: { enumerateDevices: vi.fn(async () => [entry('audiooutput', 'out-1', 'Speakers')]) } });
    await expect(listSpeechMics()).resolves.toEqual({ devices: [], named: true });

    vi.stubGlobal('navigator', { mediaDevices: { enumerateDevices: vi.fn(async () => { throw new Error('refused'); }) } });
    await expect(listSpeechMics(), 'a refusing enumeration').resolves.toEqual({ devices: [], named: false });
    vi.stubGlobal('navigator', {});
    await expect(listSpeechMics(), 'no mediaDevices').resolves.toEqual({ devices: [], named: false });
  });

  // K4 (section 4): every string of the wording table that this module owns, exact.
  it('the_wording_is_exact', () => {
    const REOPEN = 'choose Reopen microphone (Bridge, Environment).';
    const PAUSED = ' Retrying paused: 3 tries in 30 seconds.';
    const failed = (kind: SpeechMicFailureKind, stopped: boolean, detail = 'SomeError'): SpeechMicStatus => ({ state: 'failed', kind, detail, stopped });

    expect(speechMicStatusText(failed('no_device', false))).toBe('No microphone found. Voice input resumes when one is connected.');
    expect(speechMicStatusText(failed('denied', false))).toBe(`Microphone access is blocked for this site. Allow it in the browser's site settings, then ${REOPEN}`);
    expect(speechMicStatusText(failed('in_use', false))).toBe(`The microphone could not start; another app may be using it. Close that app, then ${REOPEN}`);
    expect(speechMicStatusText(failed('unsupported', false))).toBe('This page cannot open a microphone: it needs HTTPS or localhost.');
    expect(speechMicStatusText(failed('unknown', false))).toBe(`The microphone could not be opened (SomeError). To try again, ${REOPEN}`);
    expect(speechMicStatusText(failed('unknown', false, ''))).toBe(`The microphone could not be opened (no reason given). To try again, ${REOPEN}`);

    // The pause is said where a retry was in play; a denial or an unsupported page is never retried, so it says nothing.
    expect(speechMicStatusText(failed('no_device', true))).toBe(`No microphone found. Voice input resumes when one is connected.${PAUSED}`);
    expect(speechMicStatusText(failed('in_use', true))).toBe(`The microphone could not start; another app may be using it. Close that app, then ${REOPEN}${PAUSED}`);
    expect(speechMicStatusText(failed('unknown', true))).toBe(`The microphone could not be opened (SomeError). To try again, ${REOPEN}${PAUSED}`);
    expect(speechMicStatusText(failed('denied', true))).toBe(speechMicStatusText(failed('denied', false)));
    expect(speechMicStatusText(failed('unsupported', true))).toBe(speechMicStatusText(failed('unsupported', false)));

    expect(speechMicStatusText({ state: 'open', label: 'Microphone A', missingChoice: 'Headset B' }))
      .toBe('Your chosen microphone (Headset B) is not connected. Using the system default: Microphone A.');
    expect(speechMicStatusText({ state: 'open', label: '', missingChoice: 'Headset B' }))
      .toBe('Your chosen microphone (Headset B) is not connected. Using the system default: an unnamed device.');
    for (const quiet of [
      { state: 'open', label: 'Microphone A', missingChoice: null },
      { state: 'off' },
      { state: 'opening' },
      { state: 'refused' },
    ] satisfies SpeechMicStatus[]) {
      expect(speechMicStatusText(quiet), quiet.state).toBeNull();
    }

    const NAMES_HIDDEN = ' Device names appear once the microphone is allowed.';
    const descriptions: Array<[SpeechMicStatus, string]> = [
      [{ state: 'open', label: 'Microphone A', missingChoice: null }, 'Open: Microphone A'],
      [{ state: 'open', label: '', missingChoice: null }, 'Open: an unnamed device'],
      [{ state: 'opening' }, 'Opening the microphone…'],
      [{ state: 'refused' }, 'Not armed on the opened device: see the Hearing panel.'],
      [failed('denied', false), 'Not open.'],
      [{ state: 'off' }, 'Speech capture is off.'],
    ];
    for (const [status, text] of descriptions) {
      expect(speechMicFieldDescription(status, true), status.state).toBe(text);
      expect(speechMicFieldDescription(status, false), status.state).toBe(`${text}${NAMES_HIDDEN}`);
    }
  });

  // K5 (section 4): the published state reaches its readers; a failing reader does not stop the rest.
  it('status_publishes_to_subscribers_and_a_throwing_listener_does_not_stop_the_rest', () => {
    expect(getSpeechMicStatus(), 'no loop has run: the microphone is off').toEqual({ state: 'off' });
    const calls: string[] = [];
    const throwing = vi.fn(() => { calls.push('throwing'); throw new Error('a failing reader'); });
    const reader = vi.fn(() => { calls.push(`reader:${getSpeechMicStatus().state}`); });
    const other = vi.fn(() => { calls.push('other'); });
    const stops = [subscribeSpeechMicStatus(throwing), subscribeSpeechMicStatus(reader), subscribeSpeechMicStatus(other)];

    publishSpeechMicStatus({ state: 'opening' });
    expect(throwing, 'the failing reader ran').toHaveBeenCalledTimes(1);
    expect(reader).toHaveBeenCalledTimes(1);
    expect(other).toHaveBeenCalledTimes(1);
    expect(calls, 'a reader sees the new state, and the failing one does not stop the others').toEqual(['throwing', 'reader:opening', 'other']);
    expect(getSpeechMicStatus()).toEqual({ state: 'opening' });

    stops[1]();
    publishSpeechMicStatus({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });
    expect(reader, 'an unsubscribed reader is not called again').toHaveBeenCalledTimes(1);
    expect(other).toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });
    stops[0]();
    stops[2]();

    // The reopen request reaches the handler while a loop is wanted, and says so when none is.
    expect(requestSpeechMicReopen(), 'no loop is wanted').toBe(false);
    const handler = vi.fn();
    setSpeechMicReopenHandler(handler);
    expect(requestSpeechMicReopen()).toBe(true);
    expect(handler).toHaveBeenCalledTimes(1);
    setSpeechMicReopenHandler(null);
    expect(requestSpeechMicReopen()).toBe(false);
    expect(handler).toHaveBeenCalledTimes(1);
  });
});
