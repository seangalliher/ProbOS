/** AD-1435 (#2260): the switch hides the two normal speech-mic lines and nothing else.
 *  BF-1193 (the last describe): a listener that throws does not keep the others from hearing of the choice. */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone, fixtures, installRoutes, installSnapshot, SNAPSHOT_ROUTES, uninstallRoutes, type InstalledRoutes,
} from '../../../__tests__/helpers/ad1378Routes';
import { startHearingLink } from '../../../audio/hearingLink';
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { getInsets } from '../../ui/indicatorInset';
import HearingStatus from '../HearingStatus';
import {
  getShowSpeechMicLabel, setShowSpeechMicLabel, SHOW_SPEECH_MIC_LABEL_KEY, subscribeShowSpeechMicLabel,
} from '../speechMicLabel';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

const ID = 'counselor-0';
const STATE = 'GET /api/hearing/state';
const ARMED = { label: 'Microphone (Brio)', channelCount: 1, armed: true, refusal: null };

let routes: InstalledRoutes | undefined;

function reset(): void {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  setShowSpeechMicLabel(true);
  localStorage.clear();
}

/** Renders with the hearing state the vessel answers, and waits until that answer is applied. */
async function renderWith(answer: { status?: number; body: unknown }, status: string): Promise<void> {
  routes = installRoutes({ [STATE]: answer, ...SNAPSHOT_ROUTES });
  installSnapshot();
  render(<HearingStatus />);
  // Testing Library's waitFor, not Vitest's: it lets React apply the awaited answer outside `act` without a warning.
  await waitFor(() => expect(useHearingStore.getState().status).toBe(status));
  expect(routes.callsTo(STATE).length, 'premise: the hearing state was read').toBeGreaterThan(0);
}

const setSpeech = (speech: Parameters<ReturnType<typeof useHearingStore.getState>['setSpeech']>[0]): void => {
  act(() => { useHearingStore.getState().setSpeech(speech); });
};
const line = (): string | null => screen.queryByTestId('speech-mic')?.textContent ?? null;

/** The value a reloaded page would start with. */
async function afterReload(): Promise<boolean> {
  vi.resetModules();
  return (await import('../speechMicLabel')).getShowSpeechMicLabel();
}

beforeEach(() => {
  reset();
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  const installed = routes;
  routes = undefined;
  reset();
  uninstallRoutes(installed);
});

describe('AD-1435 the speech-mic line and its switch', () => {
  it('L1 on by default; off hides both normal lines at once, with the region and its inset', async () => {
    await renderWith({ status: 503, body: fixtures.hearingUnavailable503 }, 'unavailable');
    expect(getShowSpeechMicLabel()).toBe(true);
    setSpeech(ARMED);
    expect(line()).toBe('Speech mic: Microphone (Brio)');
    expect(getInsets().hearing ?? null).not.toBeNull();

    act(() => { setShowSpeechMicLabel(false); });
    expect(line()).toBeNull();
    expect(screen.queryByTestId('hearing-status')).toBeNull();
    expect(getInsets().hearing ?? null).toBeNull();
    setSpeech({ ...ARMED, armed: false });
    expect(screen.queryByTestId('hearing-status')).toBeNull();

    act(() => { setShowSpeechMicLabel(true); });
    expect(line()).toBe('Speech mic: off');
  });

  it('L2 the choice survives a reload, and only an explicit off hides', async () => {
    setShowSpeechMicLabel(false);
    expect(localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY)).toBe('0');
    expect(await afterReload()).toBe(false);
    setShowSpeechMicLabel(true);
    expect(localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY)).toBeNull();
    expect(await afterReload()).toBe(true);
    localStorage.setItem(SHOW_SPEECH_MIC_LABEL_KEY, 'garbage');
    expect(await afterReload()).toBe(true);
  });

  it('L3 a browser that refuses storage shows the line, and the choice still applies to this page', async () => {
    const refused = new Error('refused');
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw refused; });
    setShowSpeechMicLabel(false);
    expect(write).toHaveBeenCalledWith(SHOW_SPEECH_MIC_LABEL_KEY, '0');
    expect(getShowSpeechMicLabel()).toBe(false);
    expect(warn.mock.calls).toEqual([[expect.stringContaining(`${SHOW_SPEECH_MIC_LABEL_KEY} could not be saved`), refused]]);
    const read = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw refused; });
    expect(await afterReload()).toBe(true);
    expect(read).toHaveBeenCalledWith(SHOW_SPEECH_MIC_LABEL_KEY);
    expect(warn.mock.calls.slice(1)).toEqual([[expect.stringContaining(`${SHOW_SPEECH_MIC_LABEL_KEY} could not be read`), refused]]);
  });

  it('L4 a refusal still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ status: 503, body: fixtures.hearingUnavailable503 }, 'unavailable');
    setSpeech({ ...ARMED, armed: false, refusal: { kind: 'unchecked', label: 'Microphone (Brio)' } });
    expect(screen.getByRole('alert').textContent).toContain('Speech capture not armed');
  });

  it('L5 a hearing row still shows with the switch off, without the line', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ body: fixtures.hearingState }, 'ready');
    setSpeech(ARMED);
    expect(screen.getByTestId(`hearing-state-${ID}`).textContent).toContain('Ezri');
    expect(line()).toBeNull();
  });

  it('L6 the listening indicator still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], { listening: true, listen_id: 'listen-9' });
    await renderWith({ body: state }, 'ready');
    setSpeech(ARMED);
    expect(screen.getByRole('status', { name: /listening: ezri/i })).toBeTruthy();
    expect(line()).toBeNull();
  });

  it('L7 a hearing problem still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ status: 500, body: {} }, 'error');
    setSpeech(ARMED);
    expect(screen.getByTestId('hearing-problem').textContent).toBe('Could not read the hearing state from the vessel.');
    expect(line()).toBeNull();
  });

  it('L8 a hearing notice still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ body: fixtures.hearingState }, 'ready');
    setSpeech(ARMED);
    act(() => { useHearingStore.setState({ notice: { [ID]: 'Still muted: the unmute was not saved.' } }); });
    expect(screen.getByTestId(`hearing-notice-${ID}`).textContent).toBe('Still muted: the unmute was not saved.');
    expect(line()).toBeNull();
  });
});

describe('BF-1193: a listener of the choice that throws', () => {
  const failure = new Error('a failing listener');
  const stops: Array<() => void> = [];
  const listen = (listener: () => void): (() => void) => {
    const stop = subscribeShowSpeechMicLabel(listener);
    stops.push(stop);
    return stop;
  };
  const choice = (): [boolean, string | null] => [getShowSpeechMicLabel(), localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY)];

  // Runs before the file's own afterEach, whose reset calls the listeners that are left.
  afterEach(() => { for (const stop of stops.splice(0)) stop(); });

  it('N-1 a later listener still hears of the choice', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const failing = vi.fn(() => { throw failure; });
    const heard: Array<[boolean, string | null]> = [];
    listen(failing);
    listen(() => { heard.push(choice()); });
    expect(choice(), 'premise: shown, and nothing is stored').toEqual([true, null]);

    expect(() => setShowSpeechMicLabel(false)).not.toThrow();
    expect(failing, 'premise: the failing listener ran').toHaveBeenCalledTimes(1);
    expect(heard, 'told once, after the choice was made').toEqual([[false, '0']]);
    expect(choice()).toEqual([false, '0']);
    expect(warn.mock.calls).toEqual([[expect.stringContaining('the other listeners are still told'), failure]]);
  });

  it('N-2 it is asked again until it is removed, and a listener added meanwhile hears the next choice', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    let runs = 0;
    const added = vi.fn();
    const stop = listen(() => {
      runs += 1;
      if (runs === 1) listen(added);
      throw failure;
    });

    expect(() => setShowSpeechMicLabel(false)).not.toThrow();
    expect([runs, added.mock.calls.length], 'the added listener was not there when the choice was made').toEqual([1, 0]);
    setShowSpeechMicLabel(true);
    expect([runs, added.mock.calls.length]).toEqual([2, 1]);

    stop();
    setShowSpeechMicLabel(false);
    expect([runs, added.mock.calls.length], 'the failing listener was removed').toEqual([2, 2]);
    expect(choice()).toEqual([false, '0']);
    expect(warn).toHaveBeenCalledTimes(2);
  });
});
