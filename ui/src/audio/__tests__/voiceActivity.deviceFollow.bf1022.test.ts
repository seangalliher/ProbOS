/**
 * BF-1022 (#1955): the speech stream follows a device change (section 3.5 of the build prompt).
 *
 * The fakes are an ``EventTarget`` standing in for ``navigator.mediaDevices`` (``getUserMedia`` opens a
 * track of the device the constraint names, or of the system default; ``enumerateDevices`` reads a list the
 * test changes) and tracks that fire ``ended``. Silero is scripted and frames go through ``_processFrame``
 * at the worklet's 30 ms cadence. The clock is fake, so the debounce (500 ms), the wait for the end of an
 * utterance (250 ms polls, 8 s at most) and the limit (3 reopens in 30 s) are exact.
 *
 * Each case asserts its premise before the assertion that matters: that the event reached a listener,
 * that the clock moved, how many opens ran so far and, where a case expects no reopen, that the input
 * list was read after the event, so a fake that never fires cannot make a case pass.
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
import {
  SPEECH_MIC_DEVICE_KEY,
  getSpeechMicStatus,
  loadSpeechMicChoice,
  requestSpeechMicReopen,
  saveSpeechMicChoice,
  speechMicStatusText,
} from '../speechMicDevice';
import { speechMicGuard } from '../speechMicGuard';
import {
  _peekState,
  _processFrame,
  _resetPcmSubscribers,
  startVoiceActivity,
  stopVoiceActivity,
  subscribePcm,
  type PcmTapHandler,
  type SpeechMicGuard,
} from '../voiceActivity';

const FRAME_MS = 30;
const SPEECH = 0.9;
const SILENCE = 0;
const DEBOUNCE_MS = 500;
const AEC = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };

type StartOptions = Parameters<typeof startVoiceActivity>[0];
type Constraints = { audio?: { deviceId?: { exact?: string } } };

interface FakeDevice {
  kind: 'audioinput' | 'audiooutput';
  deviceId: string;
  groupId: string;
  label: string;
}

const input = (deviceId: string, label: string): FakeDevice => ({ kind: 'audioinput', deviceId, groupId: `g-${deviceId}`, label });
const output = (deviceId: string, label: string): FakeDevice => ({ kind: 'audiooutput', deviceId, groupId: `g-${deviceId}`, label });

/** An EventTarget that also keeps the listeners added through its public methods, so a test can see what a stop removed. */
class RecordingTarget extends EventTarget {
  private readonly active = new Map<string, Set<unknown>>();

  override addEventListener(type: string, listener: EventListenerOrEventListenerObject | null, options?: boolean | AddEventListenerOptions): void {
    if (listener !== null) {
      const set = this.active.get(type) ?? new Set<unknown>();
      set.add(listener);
      this.active.set(type, set);
    }
    super.addEventListener(type, listener, options);
  }

  override removeEventListener(type: string, listener: EventListenerOrEventListenerObject | null, options?: boolean | EventListenerOptions): void {
    this.active.get(type)?.delete(listener);
    super.removeEventListener(type, listener, options);
  }

  listenerCount(type: string): number {
    return this.active.get(type)?.size ?? 0;
  }
}

class FakeTrack extends RecordingTarget {
  readonly deviceId: string;
  readonly label: string;
  readyState: 'live' | 'ended' = 'live';
  endedSeen = 0;
  stop = vi.fn(() => { this.readyState = 'ended'; });
  getSettings = (): Record<string, unknown> => ({ channelCount: 1 });

  constructor(deviceId: string, label: string) {
    super();
    this.deviceId = deviceId;
    this.label = label;
    EventTarget.prototype.addEventListener.call(this, 'ended', () => { this.endedSeen += 1; });
  }

  /** The browser ends a track when its device goes away or is taken. */
  end(): void {
    this.readyState = 'ended';
    this.dispatchEvent(new Event('ended'));
  }
}

class FakeMediaDevices extends RecordingTarget {
  devices: FakeDevice[] = [];
  defaultId = '';
  /** Chrome lists the system default as a pseudo entry that carries the default's name, so an OS default change shows in the list. */
  listsPseudoDefault = false;
  failure: string | null = null;
  log: string[] | null = null;
  tracks: FakeTrack[] = [];
  streams: MediaStream[] = [];
  devicechangeSeen = 0;
  private opens = 0;
  private openGate: Promise<void> | null = null;

  getUserMedia = vi.fn(async (constraints?: Constraints): Promise<MediaStream> => {
    this.opens += 1;
    this.log?.push(`gum${this.opens}`);
    const gate = this.openGate;
    this.openGate = null;
    if (this.failure !== null) throw new DOMException('', this.failure);
    const exact = constraints?.audio?.deviceId?.exact;
    const wanted = exact ?? this.defaultId;
    const device = this.devices.find((d) => d.kind === 'audioinput' && d.deviceId === wanted);
    if (device === undefined) throw new DOMException('', exact !== undefined ? 'OverconstrainedError' : 'NotFoundError');
    const track = new FakeTrack(device.deviceId, device.label);
    const stream = { getTracks: () => [track], getAudioTracks: () => [track] } as unknown as MediaStream;
    this.tracks.push(track);
    this.streams.push(stream);
    if (gate !== null) await gate;
    return stream;
  });

  enumerateDevices = vi.fn(async (): Promise<FakeDevice[]> => this.list());

  /** The input list as ``enumerateDevices`` answers it now. */
  list(): FakeDevice[] {
    const entries = this.devices.map((d) => ({ ...d }));
    const def = this.listsPseudoDefault ? this.devices.find((d) => d.deviceId === this.defaultId) : undefined;
    return def === undefined ? entries : [{ ...def, deviceId: 'default', label: `Default - ${def.label}` }, ...entries];
  }

  /** The next open is counted and gets its track and stream, then waits until the returned function is called. */
  holdNextOpen(): () => void {
    const gate: { release: () => void } = { release: () => undefined };
    this.openGate = new Promise<void>((resolve) => { gate.release = () => resolve(); });
    return () => gate.release();
  }

  /** The next read of the input list waits until ``release`` is called, then answers with the list as it is by then. */
  holdNextListRead(): { held: () => boolean; release: () => void } {
    const read: { resolve: ((devices: FakeDevice[]) => void) | null } = { resolve: null };
    this.enumerateDevices.mockImplementationOnce(() => new Promise<FakeDevice[]>((resolve) => { read.resolve = resolve; }));
    return {
      held: () => read.resolve !== null,
      release: () => {
        expect(read.resolve, 'the held read of the input list was started').not.toBeNull();
        read.resolve?.(this.list());
      },
    };
  }

  constructor() {
    super();
    EventTarget.prototype.addEventListener.call(this, 'devicechange', () => { this.devicechangeSeen += 1; });
  }
}

let md: FakeMediaDevices;
let routes: InstalledRoutes | undefined;
let level = SILENCE;
let clock = 1_000;
let focusSeen = 0;
let visibilitySeen = 0;
const focusProbe = (): void => { focusSeen += 1; };
const visibilityProbe = (): void => { visibilitySeen += 1; };

beforeEach(() => {
  vi.useFakeTimers();
  stopVoiceActivity();
  _resetPcmSubscribers();
  localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
  resetHearingStoreForTests();
  level = SILENCE;
  clock = 1_000;
  focusSeen = 0;
  visibilitySeen = 0;
  md = new FakeMediaDevices();
  md.devices = [input('id-a', 'Microphone A')];
  md.defaultId = 'id-a';
  window.addEventListener('focus', focusProbe);
  document.addEventListener('visibilitychange', visibilityProbe);
  vi.stubGlobal('fetch', vi.fn(async () => ({ status: 200 })));
  vi.stubGlobal('navigator', { mediaDevices: md });
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({
    score: async () => level,
    destroy: vi.fn(),
  }));
});

afterEach(() => {
  stopVoiceActivity();
  localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
  _resetPcmSubscribers();
  uninstallRoutes(routes);
  routes = undefined;
  resetHearingStoreForTests();
  window.removeEventListener('focus', focusProbe);
  document.removeEventListener('visibilitychange', visibilityProbe);
  Reflect.deleteProperty(document, 'visibilityState');
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** Moves the fake clock and lets every promise it releases settle; the clock must really have moved. */
async function advance(ms: number): Promise<void> {
  const before = Date.now();
  await vi.advanceTimersByTimeAsync(ms);
  expect(Date.now() - before, `the fake clock advanced ${ms} ms`).toBe(ms);
}

async function settle(): Promise<void> {
  await vi.advanceTimersByTimeAsync(0);
}

function deviceChange(): void {
  const before = md.devicechangeSeen;
  md.dispatchEvent(new Event('devicechange'));
  expect(md.devicechangeSeen, 'the devicechange event reached a listener').toBe(before + 1);
}

function focusWindow(): void {
  const before = focusSeen;
  window.dispatchEvent(new Event('focus'));
  expect(focusSeen, 'the focus event reached a listener').toBe(before + 1);
}

/** A window focus, then the debounce; the look must have read the input list, so a case that expects no reopen cannot pass for want of a look. */
async function focusAndLook(): Promise<void> {
  const readsBefore = md.enumerateDevices.mock.calls.length;
  focusWindow();
  await advance(DEBOUNCE_MS);
  expect(md.enumerateDevices.mock.calls.length, 'the input list was read after the focus').toBeGreaterThan(readsBefore);
}

function setVisibility(state: 'visible' | 'hidden'): void {
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => state });
}

function returnToPage(): void {
  const before = visibilitySeen;
  document.dispatchEvent(new Event('visibilitychange'));
  expect(visibilitySeen, 'the visibilitychange event reached a listener').toBe(before + 1);
}

/** A microphone is plugged in; by default it also becomes the system default. */
function plugIn(deviceId: string, label: string, makeDefault = true): void {
  md.devices.push(input(deviceId, label));
  if (makeDefault) md.defaultId = deviceId;
}

/** One more input appears, then its devicechange and the debounce, then half a second of quiet. */
async function listChange(n: number): Promise<void> {
  plugIn(`extra-${n}`, `Extra microphone ${n}`, false);
  deviceChange();
  await advance(DEBOUNCE_MS);
  await advance(DEBOUNCE_MS);
}

async function begin(opts?: StartOptions): Promise<void> {
  await expect(startVoiceActivity(opts)).resolves.toBe(true);
  await settle();
  expect(md.getUserMedia, 'the first open ran once').toHaveBeenCalledTimes(1);
}

/** One frame per 30 ms of ``ms``, each scored ``score``; frames carry their own clock. */
async function pump(score: number, ms: number): Promise<void> {
  level = score;
  for (let elapsed = 0; elapsed < ms; elapsed += FRAME_MS) {
    await _processFrame(new Float32Array(480), clock);
    clock += FRAME_MS;
  }
}

interface Probe extends PcmTapHandler {
  starts: number;
  ends: number;
  unsubscribe: () => void;
}

function subscribeProbe(log?: string[]): Probe {
  const probe: Probe = {
    starts: 0,
    ends: 0,
    unsubscribe: () => undefined,
    onFrame() { /* the frames are not under test */ },
    onSpeechStart() { probe.starts += 1; log?.push('start'); },
    onSpeechEnd() { probe.ends += 1; log?.push('end'); },
  };
  probe.unsubscribe = subscribePcm(probe);
  return probe;
}

function scriptedGuard(verdicts: boolean[]): SpeechMicGuard & { check: Mock<(stream: MediaStream) => Promise<boolean>>; released: Mock<() => void> } {
  return {
    check: vi.fn(async (_stream: MediaStream) => verdicts.shift() ?? true),
    released: vi.fn<() => void>(),
  };
}

/** The next load of the speech detector waits until ``release`` is called, then gives a working session. */
function holdNextSession(): { loading: () => boolean; release: () => void } {
  const load: { resolve: ((session: silero.VadSession) => void) | null } = { resolve: null };
  vi.mocked(silero.createVadSession).mockImplementationOnce(() => new Promise<silero.VadSession>((resolve) => { load.resolve = resolve; }));
  return {
    loading: () => load.resolve !== null,
    release: () => {
      expect(load.resolve, 'the held load of the speech detector was started').not.toBeNull();
      load.resolve?.({ score: async () => level, destroy: vi.fn() });
    },
  };
}

/** A guard that arms every stream; ``holdNextCheck`` makes only the next check wait until the returned function is called. */
function holdableGuard(): SpeechMicGuard & {
  check: Mock<(stream: MediaStream) => Promise<boolean>>;
  released: Mock<() => void>;
  holdNextCheck: () => () => void;
} {
  const next: { gate: Promise<void> | null } = { gate: null };
  return {
    check: vi.fn(async (_stream: MediaStream) => {
      const gate = next.gate;
      next.gate = null;
      if (gate !== null) await gate;
      return true;
    }),
    released: vi.fn<() => void>(),
    holdNextCheck: () => {
      let release: () => void = () => undefined;
      next.gate = new Promise<void>((resolve) => { release = resolve; });
      return release;
    },
  };
}

describe('BF-1022: the speech stream follows a device change', () => {
  // D1 (section 4): a devicechange with a changed input list reopens on the default with the first open's constraints.
  it('a_devicechange_that_changes_the_input_list_reopens_on_the_default_with_the_same_constraints', async () => {
    await begin();
    expect(md.getUserMedia.mock.calls[0][0], 'the first open asks for echo cancellation, noise suppression and AGC').toEqual({ audio: AEC });
    const first = md.tracks[0];

    plugIn('id-b', 'Headset B');
    deviceChange();
    expect(md.getUserMedia, 'nothing reopens before the debounce is over').toHaveBeenCalledTimes(1);
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(md.getUserMedia.mock.calls[1][0]).toEqual(md.getUserMedia.mock.calls[0][0]);
    expect(first.stop).toHaveBeenCalledTimes(1);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D2 (section 4): a devicechange that leaves the input list as it was reopens nothing.
  it('a_devicechange_that_leaves_the_input_list_unchanged_does_not_reopen', async () => {
    await begin();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    md.devices.push(output('out-1', 'Speakers'));

    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length, 'the input list was read after the event').toBeGreaterThan(readsBefore);
    await advance(5_000);

    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    expect(md.tracks[0].stop).not.toHaveBeenCalled();
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D3 (section 4): five devicechange events 100 ms apart reopen once, 500 ms after the last.
  it('a_burst_of_devicechange_events_reopens_once', async () => {
    await begin();
    plugIn('extra-1', 'Extra microphone 1', false);
    deviceChange();
    await advance(100);
    expect(md.getUserMedia, 'the first event of a burst does not reopen by itself').toHaveBeenCalledTimes(1);
    for (let n = 2; n <= 5; n += 1) {
      plugIn(`extra-${n}`, `Extra microphone ${n}`, false);
      deviceChange();
      await advance(100);
    }
    await advance(399);
    expect(md.getUserMedia, '499 ms after the last event').toHaveBeenCalledTimes(1);

    await advance(1);
    expect(md.getUserMedia, '500 ms after the last event').toHaveBeenCalledTimes(2);
    await advance(5_000);
    expect(md.getUserMedia, 'one reopen for the whole burst').toHaveBeenCalledTimes(2);
  });

  // D4 (section 4): the input list does not change here: only the track's end can reopen.
  it('an_ended_track_reopens_without_a_devicechange', async () => {
    await begin();
    const track = md.tracks[0];

    track.end();
    expect(track.endedSeen, 'the ended event reached a listener').toBe(1);
    expect(md.devicechangeSeen, 'no devicechange was involved').toBe(0);
    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(md.tracks, 'a new track was opened').toHaveLength(2);
    expect(md.tracks[1].readyState).toBe('live');
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D5 (section 4): an utterance in flight is closed as captured before the reopen.
  it('an_ended_track_mid_utterance_closes_the_utterance_before_reopening', async () => {
    const log: string[] = [];
    md.log = log;
    const probe = subscribeProbe(log);
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);
    expect(probe.ends).toBe(0);

    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(log).toEqual(['gum1', 'start', 'end', 'gum2']);
  });

  // D6 (section 4): a devicechange mid-utterance waits for the end of speech, 8 s at most.
  it('a_devicechange_mid_utterance_waits_for_the_end_of_speech_then_reopens', async () => {
    const log: string[] = [];
    md.log = log;
    const probe = subscribeProbe(log);
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);
    await advance(2_000);
    expect(md.getUserMedia, 'the reopen waits while the utterance runs').toHaveBeenCalledTimes(1);
    expect(probe.ends, 'the utterance was not cut').toBe(0);

    await pump(SILENCE, 750);
    expect(probe.ends, 'the pause closed the utterance on its own').toBe(1);
    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    await advance(250);
    expect(md.getUserMedia, 'the reopen follows the end of speech').toHaveBeenCalledTimes(2);
    expect(probe.ends, 'the end of speech was not sent twice').toBe(1);
    expect(log).toEqual(['gum1', 'start', 'end', 'gum2']);

    // The wait is bounded: an utterance that never ends is closed as captured 8 s after the wait began.
    await pump(SPEECH, 300);
    expect(probe.starts, 'a second utterance is in flight').toBe(2);
    plugIn('id-c', 'Dock microphone C');
    deviceChange();
    await advance(DEBOUNCE_MS);
    await advance(7_500);
    expect(md.getUserMedia, '7.5 s into the wait').toHaveBeenCalledTimes(2);
    expect(probe.ends).toBe(1);
    await advance(500);
    expect(md.getUserMedia, '8 s into the wait').toHaveBeenCalledTimes(3);
    expect(probe.ends, 'the utterance in flight was closed as captured').toBe(2);
    expect(log.slice(-3)).toEqual(['start', 'end', 'gum3']);
  });

  // D7 (section 4): a rejected getUserMedia publishes its kind; one it over the five, each assertion's message names its error.
  it('a_rejected_getUserMedia_publishes_its_kind_and_start_resolves_false', async () => {
    const situations = [
      { failure: 'NotAllowedError', kind: 'denied', detail: 'NotAllowedError' },
      { failure: 'NotFoundError', kind: 'no_device', detail: 'NotFoundError' },
      { failure: 'NotReadableError', kind: 'in_use', detail: 'NotReadableError' },
      { failure: '', kind: 'unknown', detail: '' },
    ] as const;
    for (const { failure, kind, detail } of situations) {
      const label = failure === '' ? 'an unnamed error' : failure;
      const opens = md.getUserMedia.mock.calls.length;
      expect(getSpeechMicStatus(), `${label}: nothing is published yet`).toEqual({ state: 'off' });
      md.failure = failure;

      await expect(startVoiceActivity(), label).resolves.toBe(false);
      await settle();

      expect(md.getUserMedia.mock.calls.length - opens, `${label}: one open was tried`).toBe(1);
      expect(getSpeechMicStatus(), label).toEqual({ state: 'failed', kind, detail, stopped: false });
      expect(_peekState(), `${label}: the loop is not armed`).toBeNull();
      stopVoiceActivity();
    }

    expect(getSpeechMicStatus()).toEqual({ state: 'off' });
    vi.stubGlobal('navigator', {});
    await expect(startVoiceActivity(), 'no mediaDevices').resolves.toBe(false);
    expect(getSpeechMicStatus(), 'no mediaDevices').toEqual({ state: 'failed', kind: 'unsupported', detail: '', stopped: false });
    expect(_peekState()).toBeNull();
  });

  // D8 (section 4): the first open plus at most 3 automatic reopens in 30 s (4 getUserMedia calls); a change after the window is tried.
  it('a_failing_device_is_tried_at_most_three_times_in_30_s', async () => {
    md.failure = 'NotReadableError';
    await expect(startVoiceActivity()).resolves.toBe(false);
    await settle();
    expect(md.getUserMedia, 'the first open').toHaveBeenCalledTimes(1);

    for (let n = 1; n <= 3; n += 1) {
      await listChange(n);
      expect(md.getUserMedia, `automatic reopen ${n}`).toHaveBeenCalledTimes(1 + n);
    }
    await listChange(4);
    expect(md.getUserMedia, 'a fourth reopen within 30 s is not tried').toHaveBeenCalledTimes(4);
    const paused = getSpeechMicStatus();
    expect(paused).toEqual({ state: 'failed', kind: 'in_use', detail: 'it keeps disconnecting', stopped: true });
    expect(speechMicStatusText(paused)).toBe(
      'The microphone could not start; another app may be using it. Close that app, then choose Reopen microphone (Bridge, Environment). Retrying paused: 3 tries in 30 seconds.',
    );
    await listChange(5);
    expect(md.getUserMedia).toHaveBeenCalledTimes(4);

    // 30 s after the first reopen the window has moved on: the next change is tried again.
    await advance(26_000);
    await listChange(6);
    expect(md.getUserMedia, 'a reopen after the window passed').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'in_use', detail: 'NotReadableError', stopped: false });
  });

  // D8b (section 4): the Captain's reopen resets the limit.
  it('the_captain_reopen_resets_the_limit', async () => {
    md.failure = 'NotReadableError';
    await expect(startVoiceActivity()).resolves.toBe(false);
    await settle();
    for (let n = 1; n <= 4; n += 1) await listChange(n);
    expect(md.getUserMedia, 'three automatic reopens ran, the fourth was refused').toHaveBeenCalledTimes(4);
    expect(getSpeechMicStatus()).toMatchObject({ state: 'failed', stopped: true });

    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s reopen tries at once').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'in_use', detail: 'NotReadableError', stopped: false });

    await listChange(5);
    expect(md.getUserMedia, 'the automatic reopens count from zero again').toHaveBeenCalledTimes(6);
  });

  // D9 (section 4): a denial is not retried on a devicechange; the Captain's reopen still works.
  it('a_denied_microphone_is_not_retried_on_devicechange', async () => {
    md.failure = 'NotAllowedError';
    await expect(startVoiceActivity()).resolves.toBe(false);
    await settle();
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });
    const readsBefore = md.enumerateDevices.mock.calls.length;

    plugIn('id-b', 'Headset B', false);
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length, 'the changed list was read after the event').toBeGreaterThan(readsBefore);
    await advance(5_000);

    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });

    // The Captain's reopen is never blocked: once the browser allows the microphone it opens.
    md.failure = null;
    expect(requestSpeechMicReopen()).toBe(true);
    await settle();
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D10 (section 4): the stop removes every listener and cancels a pending reopen.
  it('stop_removes_the_listeners_and_cancels_a_pending_reopen', async () => {
    const addWindow = vi.spyOn(window, 'addEventListener');
    const removeWindow = vi.spyOn(window, 'removeEventListener');
    const addDocument = vi.spyOn(document, 'addEventListener');
    const removeDocument = vi.spyOn(document, 'removeEventListener');
    await begin();
    const track = md.tracks[0];
    const onFocus = addWindow.mock.calls.filter(([type]) => type === 'focus').map(([, handler]) => handler);
    const onVisibility = addDocument.mock.calls.filter(([type]) => type === 'visibilitychange').map(([, handler]) => handler);
    expect(onFocus, 'the start added one window focus listener').toHaveLength(1);
    expect(onVisibility, 'the start added one visibilitychange listener').toHaveLength(1);
    expect(md.listenerCount('devicechange'), 'the start added one devicechange listener').toBe(1);
    expect(track.listenerCount('ended'), 'the start added one ended listener').toBe(1);

    plugIn('id-b', 'Headset B');
    deviceChange();
    expect(vi.getTimerCount(), 'a reopen is pending').toBeGreaterThan(0);
    stopVoiceActivity();

    expect(md.listenerCount('devicechange')).toBe(0);
    expect(track.listenerCount('ended')).toBe(0);
    expect(removeWindow.mock.calls).toContainEqual(['focus', onFocus[0]]);
    expect(removeDocument.mock.calls).toContainEqual(['visibilitychange', onVisibility[0]]);
    expect(vi.getTimerCount(), 'the pending reopen was cancelled').toBe(0);
    expect(getSpeechMicStatus()).toEqual({ state: 'off' });
    expect(requestSpeechMicReopen(), 'no loop is wanted after the stop').toBe(false);

    await advance(5_000);
    deviceChange();
    focusWindow();
    await advance(5_000);
    expect(md.getUserMedia, 'nothing reopened after the stop').toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  // D11 (section 4): a saved device opens with its exact deviceId.
  it('a_saved_device_opens_with_its_exact_deviceId', async () => {
    md.devices.push(input('id-b', 'Headset B'));
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    expect(loadSpeechMicChoice(), 'the choice is saved').toEqual({ deviceId: 'id-b', label: 'Headset B' });

    await expect(startVoiceActivity()).resolves.toBe(true);
    await settle();

    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    expect(md.getUserMedia).toHaveBeenCalledWith({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D12 (section 4): a saved device that is not connected falls back to the default and says so.
  it('a_missing_saved_device_falls_back_to_the_default_and_says_so', async () => {
    saveSpeechMicChoice({ deviceId: 'id-gone', label: 'Podcast USB' });
    expect(md.devices.some((d) => d.deviceId === 'id-gone'), 'the saved device is not connected').toBe(false);

    await expect(startVoiceActivity()).resolves.toBe(true);
    await settle();

    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(md.getUserMedia.mock.calls[0][0]).toEqual({ audio: { ...AEC, deviceId: { exact: 'id-gone' } } });
    expect(md.getUserMedia.mock.calls[1][0], 'the fallback asks for the default').toEqual({ audio: AEC });
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: 'Podcast USB' });
    expect(speechMicStatusText(getSpeechMicStatus())).toBe('Your chosen microphone (Podcast USB) is not connected. Using the system default: Microphone A.');
    expect(loadSpeechMicChoice(), 'the choice is kept for when the device returns').toEqual({ deviceId: 'id-gone', label: 'Podcast USB' });
  });

  // D13 (section 4): on the chosen device a list change reopens nothing; its own track's end reopens on the exact id.
  it('on_the_chosen_device_an_input_list_change_does_not_reopen', async () => {
    md.devices.push(input('id-b', 'Headset B'));
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    await begin();
    expect(md.getUserMedia.mock.calls[0][0], 'the chosen device is open').toEqual({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    const readsBefore = md.enumerateDevices.mock.calls.length;

    plugIn('id-c', 'Dock microphone C', false);
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length, 'the changed list was read after the event').toBeGreaterThan(readsBefore);
    await advance(5_000);
    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    expect(md.tracks[0].stop).not.toHaveBeenCalled();

    // Only the end of its own track reopens it, on the same device.
    md.tracks[0].end();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(md.getUserMedia.mock.calls[1][0]).toEqual({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
  });

  // D14 (section 4): a saved device that was missing at the open reopens on it when it returns.
  it('the_saved_device_returning_reopens_on_it', async () => {
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    await expect(startVoiceActivity()).resolves.toBe(true);
    await settle();
    expect(md.getUserMedia, 'the exact id failed and the default was opened').toHaveBeenCalledTimes(2);

    md.devices.push(input('id-b', 'Headset B'));
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia).toHaveBeenCalledTimes(3);
    expect(md.getUserMedia.mock.calls[2][0]).toEqual({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D15 (section 4): a reopen runs the guard on the new stream; a refusal leaves the loop unarmed.
  it('a_reopen_runs_the_guard_on_the_new_stream', async () => {
    const guard = scriptedGuard([true, false]);
    await begin({ guard });
    expect(guard.check, 'the guard ran on the first stream').toHaveBeenCalledTimes(1);
    expect(guard.check.mock.calls[0][0]).toBe(md.streams[0]);

    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(guard.check, 'the guard ran again, on the new stream').toHaveBeenCalledTimes(2);
    expect(guard.check.mock.calls[1][0]).toBe(md.streams[1]);
    expect(getSpeechMicStatus()).toEqual({ state: 'refused' });
    expect(_peekState(), 'the loop is not armed on the refused stream').toBeNull();
    expect(md.tracks[1].stop, 'the refused stream was released').toHaveBeenCalledTimes(1);
    expect(guard.released, 'the old loop was released once').toHaveBeenCalledTimes(1);
  });

  // D16 (section 4): a window focus with a changed list reopens; a visibility return looks only when the page is visible.
  it('a_window_focus_with_a_changed_input_list_reopens', async () => {
    await begin();

    plugIn('id-b', 'Headset B');
    focusWindow();
    expect(md.devicechangeSeen, 'the browser fired no devicechange').toBe(0);
    expect(md.getUserMedia).toHaveBeenCalledTimes(1);
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });

    // A focus with the list as it was reads it and leaves the stream alone.
    const readsBefore = md.enumerateDevices.mock.calls.length;
    focusWindow();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length, 'the list was read after the focus').toBeGreaterThan(readsBefore);
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);

    // Coming back to the page counts as a look only when the page is visible.
    plugIn('id-c', 'Dock microphone C');
    setVisibility('hidden');
    returnToPage();
    await advance(1_000);
    expect(md.getUserMedia, 'a hidden page does not look').toHaveBeenCalledTimes(2);
    setVisibility('visible');
    returnToPage();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia).toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Dock microphone C', missingChoice: null });
  });

  // D17 (section 4): the Hearing panel's speech line is the guard's, and follows the reopen.
  it('the_speech_line_follows_the_reopen', async () => {
    routes = installRoutes({ 'GET /api/hearing/state': { status: 503, body: fixtures.hearingUnavailable503 } });
    await begin({ guard: speechMicGuard });
    expect(useHearingStore.getState().speech).toEqual({ label: 'Microphone A', channelCount: 1, armed: true, refusal: null });

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(useHearingStore.getState().speech?.label).toBe('Headset B');
    expect(useHearingStore.getState().speech).toEqual({ label: 'Headset B', channelCount: 1, armed: true, refusal: null });
  });

  // D18 (section 4): at the limit a working stream is kept; a dead one is released and failed (stopped) is published; once the window has passed a look retries it.
  it('at_the_limit_a_working_stream_is_kept', async () => {
    await begin();
    for (let n = 1; n <= 3; n += 1) {
      plugIn(`id-${n}`, `Microphone ${n}`);
      deviceChange();
      await advance(DEBOUNCE_MS);
      expect(md.getUserMedia, `automatic reopen ${n}`).toHaveBeenCalledTimes(1 + n);
      await advance(DEBOUNCE_MS);
    }
    const working = md.tracks[3];
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 3', missingChoice: null });

    plugIn('id-4', 'Microphone 4');
    deviceChange();
    await advance(DEBOUNCE_MS);
    await advance(5_000);

    expect(md.getUserMedia, 'a fourth reopen within 30 s is not tried').toHaveBeenCalledTimes(4);
    expect(working.stop, 'the working stream was kept').not.toHaveBeenCalled();
    expect(_peekState()?.active).toBe(true);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 3', missingChoice: null });

    // At the same limit a stream that has died is given up, and the pause is said.
    working.end();
    expect(working.endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia).toHaveBeenCalledTimes(4);
    expect(_peekState(), 'the dead stream was released').toBeNull();
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'unknown', detail: 'it keeps disconnecting', stopped: true });

    // The window passes and a focus looks: the list that the limit declined was never answered, so the dead stream is retried.
    await advance(30_000);
    focusWindow();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'after the window a look retries the stream it gave up, because id-4 was never answered').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 4', missingChoice: null });
  });

  // D19 (section 4): with speech in flight, a devicechange lands while a look reads the input list; one reopen follows.
  it('a_devicechange_during_the_input_list_read_starts_no_second_reopen', async () => {
    const log: string[] = [];
    md.log = log;
    const probe = subscribeProbe(log);
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);

    plugIn('id-b', 'Headset B');
    const read = md.holdNextListRead();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'the first look read the input list once').toBe(1);
    expect(read.held(), 'that read is held').toBe(true);

    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'the second look read the input list too').toBe(2);
    read.release();
    await settle();
    expect(md.getUserMedia, 'the reopen waits while the utterance runs').toHaveBeenCalledTimes(1);

    await pump(SILENCE, 750);
    expect(probe.ends, 'the pause closed the utterance on its own').toBe(1);
    await advance(250);
    expect(log.join(','), 'one reopen for the two events, after the end of speech').toBe('gum1,start,end,gum2');
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    await advance(3_000);
    expect(md.getUserMedia, 'no second reopen follows').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D20 (section 4): the Captain's reopen starts while a look reads the input list; the look does not replace it.
  it('a_captain_reopen_during_the_input_list_read_is_not_replaced', async () => {
    await begin();
    const track = md.tracks[0];

    track.end();
    expect(track.endedSeen, 'the ended event reached a listener').toBe(1);
    const read = md.holdNextListRead();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'the look read the input list once').toBe(1);
    expect(read.held(), 'that read is held').toBe(true);

    const finishOpen = md.holdNextOpen();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open is under way').toHaveBeenCalledTimes(2);

    read.release();
    await settle();
    finishOpen();
    await advance(2_000);

    expect(md.getUserMedia, 'the look added no open of its own').toHaveBeenCalledTimes(2);
    expect(_peekState()?.stream, 'the Captain\'s stream is the open one').toBe(md.streams[1]);
    expect(md.tracks[1].stop, 'the Captain\'s stream was not cancelled').not.toHaveBeenCalled();
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D21 (section 4): a Captain reopen inside the debounce of an ended track answers it; a later focus finds nothing to reopen for.
  it('a_captain_reopen_inside_the_ended_debounce_is_not_followed_by_another', async () => {
    await begin();
    const track = md.tracks[0];

    track.end();
    expect(track.endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(100);
    expect(md.getUserMedia, 'the debounce is not over: nothing reopened yet').toHaveBeenCalledTimes(1);
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s reopen ran').toHaveBeenCalledTimes(2);
    expect(_peekState()?.stream, 'its stream is open').toBe(md.streams[1]);

    const readsBefore = md.enumerateDevices.mock.calls.length;
    focusWindow();
    await advance(1_000);
    expect(md.enumerateDevices.mock.calls.length, 'the input list was read after the focus').toBeGreaterThan(readsBefore);
    expect(md.getUserMedia, 'the healthy stream was not reopened').toHaveBeenCalledTimes(2);
    expect(_peekState()?.stream).toBe(md.streams[1]);
    expect(md.tracks[1].stop).not.toHaveBeenCalled();
  });

  // D22 (section 4): from the release of the old stream to the open of the new one, the status says opening.
  it('a_reopen_says_opening_once_the_old_stream_is_released', async () => {
    await begin();
    const old = md.tracks[0];
    expect(getSpeechMicStatus(), 'the first stream is open').toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
    const load = holdNextSession();

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(load.loading(), 'the reopen is loading the speech detector').toBe(true);
    expect(old.stop, 'the old stream is released').toHaveBeenCalledTimes(1);
    expect(_peekState(), 'no loop is armed while the reopen is pending').toBeNull();
    expect(md.getUserMedia, 'the reopen has not reached the microphone').toHaveBeenCalledTimes(1);

    expect(getSpeechMicStatus()).toEqual({ state: 'opening' });

    load.release();
    await settle();
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D23 (section 4): a reopen whose speech detector does not load says so; a first start without it stays silent; with the detector back, a list change retries.
  it('a_reopen_whose_speech_detector_does_not_load_says_so_and_a_first_start_stays_silent', async () => {
    const loadSession = vi.mocked(silero.createVadSession);

    loadSession.mockImplementationOnce(async () => null);
    expect(getSpeechMicStatus(), 'nothing is published yet').toEqual({ state: 'off' });
    await expect(startVoiceActivity()).resolves.toBe(false);
    await settle();
    expect(loadSession, 'the first start asked for the detector once').toHaveBeenCalledTimes(1);
    expect(md.getUserMedia, 'no microphone was opened').not.toHaveBeenCalled();
    expect(getSpeechMicStatus(), 'a first start without the detector publishes nothing').toEqual({ state: 'off' });
    stopVoiceActivity();

    await begin();
    expect(loadSession, 'the working start asked for the detector').toHaveBeenCalledTimes(2);
    const first = md.tracks[0];
    loadSession.mockImplementationOnce(async () => null);
    first.end();
    expect(first.endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(DEBOUNCE_MS);

    expect(loadSession, 'the reopen asked for the detector').toHaveBeenCalledTimes(3);
    expect(md.getUserMedia, 'the reopen did not reach the microphone').toHaveBeenCalledTimes(1);
    expect(first.stop, 'the old stream was released').toHaveBeenCalledTimes(1);
    expect(_peekState(), 'no loop is armed once the old stream is released').toBeNull();
    const failed = getSpeechMicStatus();
    expect(failed).toEqual({ state: 'failed', kind: 'unknown', detail: 'the speech detector did not load', stopped: false });
    expect(speechMicStatusText(failed)).toBe(
      'The microphone could not be opened (the speech detector did not load). To try again, choose Reopen microphone (Bridge, Environment).',
    );

    // The detector is back. The reopen that failed made no open attempt, so the list that returns with a devicechange is a change from it.
    md.devices = [];
    deviceChange();
    md.devices = [input('id-a', 'Microphone A')];
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'the list change after the failed reopen is followed').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
    expect(_peekState()?.stream).toBe(md.streams[1]);
  });

  // D24 (section 4): the Captain's reopen starts and completes while a look reads the input list; the look does not replace it.
  it('a_captain_reopen_that_completes_during_the_input_list_read_is_not_replaced', async () => {
    const log: string[] = [];
    md.log = log;
    await begin();
    expect(log, 'the first stream opened').toEqual(['gum1']);
    const track = md.tracks[0];

    track.end();
    expect(track.endedSeen, 'the ended event reached a listener').toBe(1);
    const read = md.holdNextListRead();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'the look read the input list once').toBe(1);
    expect(read.held(), 'that read is held').toBe(true);

    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open ran').toHaveBeenCalledTimes(2);
    expect(_peekState()?.stream, 'the Captain\'s stream is the open one before the read is released').toBe(md.streams[1]);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });

    read.release();
    await settle();
    await advance(5_000);

    expect(md.getUserMedia, 'the look added no open of its own').toHaveBeenCalledTimes(2);
    expect(log, 'no third start').toEqual(['gum1', 'gum2']);
    expect(md.tracks[1].stop, 'the Captain\'s stream was not stopped').not.toHaveBeenCalled();
    expect(_peekState()?.stream, 'the Captain\'s stream is still the open one').toBe(md.streams[1]);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D25 (section 4): the Captain's reopen starts and ends as denied while a look reads the input list; the look does not retry it.
  it('a_captain_reopen_that_completes_as_denied_during_the_input_list_read_is_not_retried', async () => {
    await begin();
    const track = md.tracks[0];

    track.end();
    expect(track.endedSeen, 'the ended event reached a listener').toBe(1);
    const read = md.holdNextListRead();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'the look read the input list once').toBe(1);
    expect(read.held(), 'that read is held').toBe(true);

    md.failure = 'NotAllowedError';
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open was tried').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus(), 'the Captain\'s open was denied before the read is released').toEqual({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });
    expect(_peekState(), 'no loop is armed').toBeNull();

    read.release();
    await settle();
    await advance(5_000);

    expect(md.getUserMedia, 'the denial was not retried').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false });
  });

  // D26 (section 4): notifications keep arriving while a reopen waits for the end of speech; the wait still ends 8 s after it began.
  it('device_notifications_during_a_deferral_do_not_postpone_the_eight_second_limit', async () => {
    const log: string[] = [];
    md.log = log;
    const openedAt: number[] = [];
    const realOpen = md.getUserMedia.getMockImplementation()!;
    md.getUserMedia.mockImplementation(async (constraints?: Constraints) => {
      openedAt.push(Date.now());
      return realOpen(constraints);
    });
    const probe = subscribeProbe(log);
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);
    const old = md.tracks[0];
    const realStop = old.stop.getMockImplementation()!;
    old.stop.mockImplementation(() => { log.push('stop1'); realStop(); });
    const timersBefore = vi.getTimerCount();

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);
    const firstLook = Date.now();
    expect(vi.getTimerCount() - timersBefore, 'the look deferred the reopen: its poll is the one timer more').toBe(1);
    expect(md.getUserMedia, 'the reopen waits while the utterance runs').toHaveBeenCalledTimes(1);
    expect(probe.ends, 'the utterance was not cut').toBe(0);

    let sent = 0;
    while (Date.now() - firstLook < 9_000) {
      focusWindow();
      sent += 1;
      await advance(400);
    }
    await advance(2_000);
    expect(sent, 'the focus notifications were dispatched').toBeGreaterThan(20);
    expect(focusSeen, 'every one of them reached a listener').toBe(sent);

    expect(openedAt, 'the reopen was made').toHaveLength(2);
    expect(openedAt[1] - firstLook, 'the second open came within 8 s and one poll of the first look').toBeLessThanOrEqual(8_250);
    expect(probe.ends, 'the utterance in flight was closed as captured, once').toBe(1);
    expect(log, 'the utterance was closed before the old stream was released').toEqual(['gum1', 'start', 'end', 'stop1', 'gum2']);
    expect(md.getUserMedia, 'no third open').toHaveBeenCalledTimes(2);
  });

  // D27 (section 4): the saved device returns while the reopen that fell back to the default is held at the guard; it is reopened on it.
  it('a_saved_device_returning_while_its_fallback_reopen_is_held_reopens_on_it', async () => {
    const guard = holdableGuard();
    md.devices.push(input('id-b', 'Headset B'));
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    await begin({ guard });
    expect(md.getUserMedia.mock.calls[0][0], 'the saved device is open').toEqual({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    expect(guard.check, 'the guard ran on the first stream').toHaveBeenCalledTimes(1);

    // The saved device goes away and its track ends: the reopen falls back to the default and waits at the guard.
    const release = guard.holdNextCheck();
    md.devices = md.devices.filter((d) => d.deviceId !== 'id-b');
    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'the exact id failed and the default was opened').toHaveBeenCalledTimes(3);
    expect(md.getUserMedia.mock.calls[1][0]).toEqual({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    expect(md.getUserMedia.mock.calls[2][0], 'the fallback asks for the default').toEqual({ audio: AEC });
    expect(guard.check, 'the held check began').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus(), 'the reopen is held at the guard').toEqual({ state: 'opening' });
    expect(_peekState(), 'no loop is armed while the guard holds').toBeNull();

    // The saved device returns while the reopen is held.
    md.devices.push(input('id-b', 'Headset B'));
    const readsHeld = md.enumerateDevices.mock.calls.length;
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length, 'the look met the pending startup and read nothing').toBe(readsHeld);
    expect(md.getUserMedia, 'the reopen is still held').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'opening' });

    release();
    await settle();
    expect(md.getUserMedia).toHaveBeenCalledTimes(3);
    expect(_peekState()?.stream, 'the held reopen is armed on the fallback stream').toBe(md.streams[1]);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: 'Headset B' });

    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the saved device that returned is reopened').toHaveBeenCalledTimes(4);
    expect(md.getUserMedia.mock.calls[3][0]).toEqual({ audio: { ...AEC, deviceId: { exact: 'id-b' } } });
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    expect(md.tracks[1].stop, 'the fallback stream was released').toHaveBeenCalledTimes(1);
  });

  // D28 (section 4): a startup the Captain's reopen superseded ends after it; it neither clears nor sets the baseline of the input list.
  it('a_stale_startup_neither_clears_nor_sets_the_baseline', async () => {
    const read = md.holdNextListRead();
    await begin();
    expect(read.held(), 'the first open started a read of the input list, and it is held').toBe(true);

    const finishOpen = md.holdNextOpen();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open is under way').toHaveBeenCalledTimes(2);
    expect(_peekState(), 'its startup is not over').toBeNull();

    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the second Captain\'s open ran').toHaveBeenCalledTimes(3);
    expect(_peekState()?.stream, 'the second Captain\'s stream is the open one').toBe(md.streams[2]);

    plugIn('id-b', 'Headset B');
    expect(md.devicechangeSeen, 'the browser fired no devicechange').toBe(0);
    finishOpen();
    await settle();
    expect(md.tracks[1].stop, 'the superseded open released its stream').toHaveBeenCalledTimes(1);
    expect(_peekState()?.stream, 'the second Captain\'s stream is still the open one').toBe(md.streams[2]);
    read.release();
    await settle();

    focusWindow();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the changed input list is answered').toHaveBeenCalledTimes(4);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D29 (section 4): a devicechange lands while the baseline read is in flight; the baseline stays unknown.
  it('a_devicechange_during_the_baseline_read_leaves_the_baseline_unknown', async () => {
    await begin();
    const read = md.holdNextListRead();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open ran').toHaveBeenCalledTimes(2);
    expect(_peekState()?.stream, 'its startup is over: its stream is the open one').toBe(md.streams[1]);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'its open started a read of the input list').toBe(1);
    expect(read.held(), 'that read is held').toBe(true);

    plugIn('id-b', 'Headset B');
    deviceChange();
    read.release();
    await settle();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the list that changed during the read is answered').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D30 (section 4): the new track ends while its startup is still opening; the dead stream is reopened once the startup is over.
  it('a_track_that_ends_during_the_startup_reopens', async () => {
    await begin();
    const finishOpen = md.holdNextOpen();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open is under way').toHaveBeenCalledTimes(2);
    expect(md.tracks, 'its track exists').toHaveLength(2);
    expect(_peekState(), 'its startup is not over').toBeNull();

    md.tracks[1].end();
    expect(md.tracks[1].endedSeen, 'the track ended').toBe(1);
    expect(md.devicechangeSeen, 'no devicechange was involved').toBe(0);
    finishOpen();
    await settle();
    expect(_peekState()?.stream, 'the startup ended on the dead stream').toBe(md.streams[1]);
    expect(md.tracks[1].readyState).toBe('ended');
    expect(md.getUserMedia).toHaveBeenCalledTimes(2);

    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the dead stream is reopened').toHaveBeenCalledTimes(3);
    expect(md.tracks[2].readyState, 'the new track is live').toBe('live');
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D31 (section 4): the saved device is unplugged and plugged back while the read after the Captain's reopen is held; the loop follows it back.
  it('a_flip_back_while_the_baseline_read_is_held_is_followed', async () => {
    md.devices.push(input('id-b', 'Headset B'));
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    await begin();
    expect(getSpeechMicStatus(), 'the saved device is open').toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    const read = md.holdNextListRead();

    md.devices = md.devices.filter((d) => d.deviceId !== 'id-b');
    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    deviceChange();
    expect(requestSpeechMicReopen(), 'the Captain reopens at once, before the debounce').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the exact id failed and the default was opened').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus(), 'the fallback is open, B is missing').toEqual({ state: 'open', label: 'Microphone A', missingChoice: 'Headset B' });
    expect(read.held(), 'the read of the input list after the open is held').toBe(true);

    md.devices.push(input('id-b', 'Headset B'));
    deviceChange();
    read.release();
    await settle();
    await advance(DEBOUNCE_MS);
    await advance(DEBOUNCE_MS);

    expect(getSpeechMicStatus(), 'B is back and the loop follows it').toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    expect(md.getUserMedia, 'the saved device is reopened').toHaveBeenCalledTimes(4);
  });

  // D32 (section 4): as D31, but the held read answers the list as it was when the read began.
  it('a_flip_back_answered_by_a_read_as_of_its_call_is_followed', async () => {
    md.devices.push(input('id-b', 'Headset B'));
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    await begin();
    expect(getSpeechMicStatus(), 'the saved device is open').toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    const held: { answer: ((devices: FakeDevice[]) => void) | null; snapshot: FakeDevice[] } = { answer: null, snapshot: [] };
    md.enumerateDevices.mockImplementationOnce(() => {
      held.snapshot = md.devices.map((d) => ({ ...d }));
      return new Promise<FakeDevice[]>((resolve) => { held.answer = resolve; });
    });

    md.devices = md.devices.filter((d) => d.deviceId !== 'id-b');
    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    deviceChange();
    expect(requestSpeechMicReopen(), 'the Captain reopens at once, before the debounce').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the exact id failed and the default was opened').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus(), 'the fallback is open, B is missing').toEqual({ state: 'open', label: 'Microphone A', missingChoice: 'Headset B' });
    expect(held.answer, 'the read of the input list after the open is held').not.toBeNull();
    expect(held.snapshot.map((d) => d.deviceId), 'it took the list while B was away').toEqual(['id-a']);

    md.devices.push(input('id-b', 'Headset B'));
    deviceChange();
    held.answer?.(held.snapshot);
    await settle();
    await advance(DEBOUNCE_MS);
    await advance(DEBOUNCE_MS);

    expect(getSpeechMicStatus(), 'B is back and the loop follows it').toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    expect(md.getUserMedia, 'the saved device is reopened').toHaveBeenCalledTimes(4);
  });

  // D33 (section 4): the saved device is unplugged while a reopen waits for the speech detector; the open answers that list, and the device's return is followed.
  it('an_unplug_during_the_detector_load_is_part_of_the_open_and_its_return_is_followed', async () => {
    md.devices.push(input('id-b', 'Headset B'));
    saveSpeechMicChoice({ deviceId: 'id-b', label: 'Headset B' });
    await begin();
    const load = holdNextSession();
    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(DEBOUNCE_MS);
    expect(load.loading(), 'the reopen waits for the speech detector').toBe(true);

    md.devices = md.devices.filter((d) => d.deviceId !== 'id-b');
    deviceChange();
    load.release();
    await settle();
    expect(md.getUserMedia, 'the exact id failed and the default was opened').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus(), 'the fallback is open, B is missing').toEqual({ state: 'open', label: 'Microphone A', missingChoice: 'Headset B' });

    const readsBefore = md.enumerateDevices.mock.calls.length;
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length, 'the input list was read after the unplug').toBeGreaterThan(readsBefore);
    expect(md.getUserMedia, 'the unplug the open already answered reopens nothing').toHaveBeenCalledTimes(3);

    md.devices.push(input('id-b', 'Headset B'));
    deviceChange();
    await advance(DEBOUNCE_MS);
    await advance(DEBOUNCE_MS);

    expect(getSpeechMicStatus(), 'B is back and the loop follows it').toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
    expect(md.getUserMedia, 'the saved device is reopened').toHaveBeenCalledTimes(4);
  });

  // D34 (section 4): the input list changes while the open is held, after its call chose a device; the open did not answer that change, and the look follows it.
  it('a_list_change_while_the_open_is_held_is_answered', async () => {
    await begin();
    const go = md.holdNextOpen();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open is under way').toHaveBeenCalledTimes(2);
    expect(_peekState(), 'its startup is not over').toBeNull();

    plugIn('id-b', 'Headset B');
    deviceChange();
    go();
    await settle();
    expect(getSpeechMicStatus(), 'the open kept the device its call chose').toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });

    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the change that came after the call is answered').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D35 (section 4): a reopen that fails still reads the input list at its open: a focus with that list retries nothing, and a device plugged in after that is a change from it.
  it('a_failed_reopens_list_is_the_baseline', async () => {
    await begin();
    md.devices = [];
    md.tracks[0].end();
    expect(md.tracks[0].endedSeen, 'the ended event reached a listener').toBe(1);
    deviceChange();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open was tried').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus(), 'no microphone is connected').toEqual({ state: 'failed', kind: 'no_device', detail: 'NotFoundError', stopped: false });

    await focusAndLook();
    expect(md.getUserMedia, 'the failed open\'s list is the baseline: a focus with that list retries nothing').toHaveBeenCalledTimes(2);

    plugIn('id-a', 'Microphone A');
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the microphone that came back is opened').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D36 (section 4): the OS default changes with no event, a reopen answers that list, and the default flips back; the loop follows it back.
  it('a_silent_default_change_answered_by_a_startup_then_flipped_back_is_followed', async () => {
    // Chrome lists the system default as a pseudo entry that carries the default's name; the fake has none of its own.
    md.enumerateDevices.mockImplementation(async () => {
      const def = md.devices.find((d) => d.deviceId === md.defaultId);
      const entries = md.devices.map((d) => ({ ...d }));
      return def === undefined ? entries : [{ ...def, deviceId: 'default', label: `Default - ${def.label}` }, ...entries];
    });
    const guard = holdableGuard();
    md.devices.push(input('id-d', 'Webcam D'));
    await begin({ guard });
    expect(getSpeechMicStatus(), 'the default microphone is open').toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });

    md.defaultId = 'id-d';
    expect(md.devicechangeSeen, 'the OS default changed without an event').toBe(0);
    const release = guard.holdNextCheck();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open ran on the new default').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus(), 'the open is held at the guard').toEqual({ state: 'opening' });

    md.defaultId = 'id-a';
    deviceChange();
    release();
    await settle();
    expect(getSpeechMicStatus(), 'the open kept the default it found').toEqual({ state: 'open', label: 'Webcam D', missingChoice: null });

    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the default that flipped back is followed').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
  });

  // D38 (section 4): a devicechange arrives during a look's read while the baseline read is still held; the look does not absorb it.
  it('an_announced_change_during_a_look_while_the_baseline_is_read_is_followed', async () => {
    await begin();
    const baseline = md.holdNextListRead();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open ran').toHaveBeenCalledTimes(2);
    expect(_peekState()?.stream, 'its startup is over: its stream is the open one').toBe(md.streams[1]);
    expect(baseline.held(), 'its open started a read of the input list, and it is held').toBe(true);

    const look = md.holdNextListRead();
    const readsBefore = md.enumerateDevices.mock.calls.length;
    focusWindow();
    await advance(DEBOUNCE_MS);
    expect(md.enumerateDevices.mock.calls.length - readsBefore, 'the focus started one look, which read the input list').toBe(1);
    expect(look.held(), 'the look\'s read is held').toBe(true);

    plugIn('id-b', 'Headset B');
    deviceChange();
    look.release();
    await settle();
    expect(md.getUserMedia, 'the look went by what was announced before its read: nothing').toHaveBeenCalledTimes(2);

    baseline.release();
    await settle();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the change announced during the look is followed').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D39 (section 4): a focus arrives while the first start's baseline read is held; the OS default then changes with no event, and the look follows it.
  it('a_silent_default_change_after_a_focus_during_the_baseline_read_is_followed', async () => {
    md.listsPseudoDefault = true;
    md.devices.push(input('id-d', 'Webcam D'));
    const read = md.holdNextListRead();
    await begin();
    expect(read.held(), 'the first open started a read of the input list, and it is held').toBe(true);

    focusWindow();
    read.release();
    await settle();

    md.defaultId = 'id-d';
    expect(md.devicechangeSeen, 'the OS default changed without an event').toBe(0);
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the default that changed after the focus is followed').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Webcam D', missingChoice: null });
  });

  // D40 (section 4): a focus while the baseline is read reopens nothing and leaves the baseline known; a later silent default change is followed.
  it('a_focus_while_the_baseline_is_read_reopens_nothing_and_keeps_the_baseline', async () => {
    md.listsPseudoDefault = true;
    md.devices.push(input('id-d', 'Webcam D'));
    await begin();
    const read = md.holdNextListRead();
    expect(requestSpeechMicReopen(), 'a loop is wanted').toBe(true);
    await settle();
    expect(md.getUserMedia, 'the Captain\'s open ran').toHaveBeenCalledTimes(2);
    expect(read.held(), 'its open started a read of the input list, and it is held').toBe(true);

    await focusAndLook();
    expect(md.getUserMedia, 'while the baseline is read a focus goes by the flag: nothing').toHaveBeenCalledTimes(2);

    read.release();
    await settle();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'the answered baseline reopens nothing').toHaveBeenCalledTimes(2);

    await focusAndLook();
    expect(md.getUserMedia, 'the focus left the baseline known').toHaveBeenCalledTimes(2);

    md.defaultId = 'id-d';
    expect(md.devicechangeSeen, 'the OS default changed without an event').toBe(0);
    await focusAndLook();

    expect(md.getUserMedia, 'the default that changed is followed').toHaveBeenCalledTimes(3);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Webcam D', missingChoice: null });
  });

  // D41 (section 4): the first start's baseline read rejects, so the baseline is unknown; the OS default then changes with no event, and one reopen reconciles it.
  it('an_unknown_baseline_after_a_failed_read_is_reconciled_by_one_reopen', async () => {
    md.listsPseudoDefault = true;
    md.devices.push(input('id-d', 'Webcam D'));
    md.enumerateDevices.mockImplementationOnce(async () => { throw new DOMException('', 'AbortError'); });
    await begin();
    expect(md.enumerateDevices, 'the first open tried to read the input list, and the read rejected').toHaveBeenCalledTimes(1);

    md.defaultId = 'id-d';
    expect(md.devicechangeSeen, 'the OS default changed without an event').toBe(0);
    await focusAndLook();
    expect(md.getUserMedia, 'the unknown baseline is reconciled by one reopen').toHaveBeenCalledTimes(2);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Webcam D', missingChoice: null });

    await focusAndLook();
    expect(md.getUserMedia, 'the reopen\'s read made the baseline known: nothing more').toHaveBeenCalledTimes(2);
  });

  // D42 (section 4): the limit releases a dead stream while the read of the input list at its last open is held; the baseline then reads unknown, and the first look after the window retries the stream.
  it('the_limit_releasing_a_stream_whose_baseline_read_is_held_leaves_the_baseline_unknown', async () => {
    md.failure = 'NotReadableError';
    await expect(startVoiceActivity()).resolves.toBe(false);
    await settle();
    for (let n = 1; n <= 2; n += 1) {
      await listChange(n);
      expect(md.getUserMedia, `automatic reopen ${n}`).toHaveBeenCalledTimes(1 + n);
    }

    md.enumerateDevices.mockImplementationOnce(async () => md.list()); // the look of the third reopen reads at once
    const read = md.holdNextListRead();
    await listChange(3);
    expect(md.getUserMedia, 'automatic reopen 3').toHaveBeenCalledTimes(4);
    expect(getSpeechMicStatus(), 'the third reopen\'s open failed').toEqual({ state: 'failed', kind: 'in_use', detail: 'NotReadableError', stopped: false });
    expect(read.held(), 'the third reopen\'s open failed and its read of the input list is held').toBe(true);

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'a fourth reopen within 30 s is not tried').toHaveBeenCalledTimes(4);
    expect(getSpeechMicStatus(), 'the limit released the loop while the read was held').toEqual({ state: 'failed', kind: 'in_use', detail: 'it keeps disconnecting', stopped: true });

    read.release();
    await settle();
    await advance(30_000);
    md.failure = null;
    await focusAndLook();

    expect(md.getUserMedia, 'after the window the look retries the stream the limit gave up: the read its startup could no longer answer left the baseline unknown').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Headset B', missingChoice: null });
  });

  // D43 (section 4): the limit releases a dead stream after the read of the input list at its open answered; that list stays the baseline, so a focus retries nothing and a device plugged in after it is a change.
  it('a_dead_stream_released_at_the_limit_keeps_its_opens_list_as_the_baseline', async () => {
    await begin();
    for (let n = 1; n <= 3; n += 1) {
      plugIn(`id-${n}`, `Microphone ${n}`);
      deviceChange();
      await advance(DEBOUNCE_MS);
      expect(md.getUserMedia, `automatic reopen ${n}`).toHaveBeenCalledTimes(1 + n);
      await advance(DEBOUNCE_MS);
    }
    const third = md.tracks[3];
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 3', missingChoice: null });

    third.end();
    expect(third.endedSeen, 'the ended event reached a listener').toBe(1);
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'a fourth open within 30 s is not tried').toHaveBeenCalledTimes(4);
    expect(_peekState(), 'the dead stream was released').toBeNull();
    expect(getSpeechMicStatus()).toEqual({ state: 'failed', kind: 'unknown', detail: 'it keeps disconnecting', stopped: true });

    await advance(30_000);
    await focusAndLook();
    expect(md.getUserMedia, 'the list has not changed since the dead stream opened: a focus retries nothing').toHaveBeenCalledTimes(4);

    plugIn('id-4', 'Microphone 4');
    deviceChange();
    await advance(DEBOUNCE_MS);
    expect(md.getUserMedia, 'a device plugged in after that is a change from the list of that open').toHaveBeenCalledTimes(5);
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone 4', missingChoice: null });
  });
});

describe('BF-1032: a stop leaves no utterance for a reopen to wait on', () => {
  // F1: premise: the stop came inside an utterance, and the next loop has heard no speech.
  it('a_stop_mid_utterance_then_a_start_leaves_no_reopen_waiting', async () => {
    const probe = subscribeProbe();
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);
    expect(probe.ends).toBe(0);

    stopVoiceActivity();
    await expect(startVoiceActivity()).resolves.toBe(true);
    await settle();
    expect(md.getUserMedia, 'the new start opened once').toHaveBeenCalledTimes(2);

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'the reopen did not wait on the utterance the stop ended').toHaveBeenCalledTimes(3);
  });

  // F2: premise: the last subscriber leaves inside an utterance, on the same loop.
  it('with_the_last_subscriber_gone_mid_utterance_a_reopen_does_not_wait', async () => {
    const probe = subscribeProbe();
    await begin();
    await pump(SPEECH, 300);
    expect(probe.starts, 'an utterance is in flight').toBe(1);
    probe.unsubscribe();

    plugIn('id-b', 'Headset B');
    deviceChange();
    await advance(DEBOUNCE_MS);

    expect(md.getUserMedia, 'nobody listens, so the reopen does not wait').toHaveBeenCalledTimes(2);
  });
});
