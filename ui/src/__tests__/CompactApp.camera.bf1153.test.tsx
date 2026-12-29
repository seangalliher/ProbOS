/** BF-1153 (#2034 F359): Compact shows a live camera or screen as a strip, with REVOKE. The two strips, the camera hook and the
 * stores they read are real, except the settings store: its stub has a null snapshot, so the badges that the configuration
 * turns on (SPEECH and STT) are never drawn here. The chat, the thread list and the other modules of the `vi.mock` calls below
 * are replaced, as in CompactApp.hearing.test.tsx.
 * `installRoutes` lists the routes, and `uninstallRoutes` fails a case that asked for another. */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from './helpers/ad1378Routes';
import { getInsets } from '../components/ui/indicatorInset';
import { _testReset, startCameraStream } from '../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../store/useCameraMultiplexerStore';
import { useCameraStore } from '../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../store/useHearingStore';
import { useScreenStore } from '../store/useScreenStore';
import { useStore } from '../store/useStore';

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(), getServerVoiceCatalogue: vi.fn(async () => null), setSpeechPlaybackHold: vi.fn(),
  speakResponse: vi.fn(), stripMarkdownForSpeech: (text: string) => text, onSpeechEvent: () => () => {},
}));
vi.mock('../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false, startListening: vi.fn() }));
vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../audio/voiceActivity', () => ({
  startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn(), subscribePcm: vi.fn(() => () => {}),
}));
vi.mock('../store/useSettingsStore', () => {
  const state = () => ({ snapshot: null, loadSnapshot: async () => {} });
  return { useSettingsStore: Object.assign((select: (s: ReturnType<typeof state>) => unknown) => select(state()), { getState: state }) };
});
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => null }));
vi.mock('../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));
vi.mock('../components/sidebar/ThreadSidebar', () => ({ ThreadSidebar: () => null, loadSidebarCollapsed: () => false }));
vi.mock('../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));

import CompactApp from '../CompactApp';

const stopTrack = vi.fn();
let routes: InstalledRoutes | undefined;

function reset(): void {
  resetHearingStoreForTests();
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0, agents: new Map() });
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function mount(): Promise<void> {
  render(<CompactApp />);
  await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
}

async function startCamera(): Promise<void> {
  await act(async () => { await startCameraStream(); });
  expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
}

const strip = (): HTMLElement => screen.getByTestId('camera-strip');

beforeEach(() => {
  reset();
  stopTrack.mockClear();
  const stream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => stream } });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  routes = installRoutes({
    'GET /api/hearing/state': { body: fixtures.hearingState },
    // BF-1154: a camera stream asks for the bindings at its first tick, one second after the start.
    'GET /api/perception/cameras': { body: { bindings: {} } },
  });
});

afterEach(() => {
  cleanup();
  _testReset();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  reset();
  const installed = routes;
  routes = undefined;
  uninstallRoutes(installed);
});

describe('BF-1153: Compact shows a live camera', () => {
  it('C-1 a strip between the title bar and the hearing strip, with REVOKE only', async () => {
    await mount();
    expect(screen.queryByTestId('camera-strip')).toBeNull();
    await startCamera();

    const bar = within(strip()).getByRole('status', { name: 'camera live' });
    expect(bar).toHaveTextContent('CAMERA LIVE');
    expect(within(strip()).getAllByRole('button').map((button) => button.textContent)).toEqual(['REVOKE']);
    expect([bar.style.position, bar.style.top, bar.style.right, bar.style.zIndex]).toEqual(['', '', '', '']);
    expect(bar).not.toHaveAttribute('data-corner');
    expect(strip().previousElementSibling).toContainElement(screen.getByRole('button', { name: 'FULL HXI' }));
    expect(strip().nextElementSibling).toBe(screen.getByRole('region', { name: 'Hearing' }));
  });

  it('C-2 REVOKE stops the camera', async () => {
    await mount();
    await startCamera();

    await act(async () => { fireEvent.click(within(strip()).getByRole('button', { name: 'REVOKE' })); });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('camera-strip')).toBeNull();
  });

  it('C-3 a live screen is in the strip', async () => {
    await mount();
    act(() => { useScreenStore.setState({ active: true }); });

    const bar = within(strip()).getByRole('status', { name: 'screen live' });
    expect(bar).toHaveTextContent('SCREEN LIVE');
    expect([bar.style.position, bar.style.top, bar.style.zIndex]).toEqual(['', '', '']);
  });

  it('C-4 the strip publishes no inset', async () => {
    await mount();
    await startCamera();

    expect(strip()).toBeInTheDocument();
    expect(getInsets().camera).toBeUndefined();
  });
});
