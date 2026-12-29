/** BF-1161 (#2034 F436): Mobile shows a live camera or screen as a strip, with REVOKE, in the chat and in the mesh. The shell, the
 * indicator, the threads list, the mesh, the two stream hooks and their stores are real. The socket, the settings (a null
 * snapshot, so no SPEECH or STT badge) and the chat are replaced. `uninstallRoutes` fails a case that asked for an unlisted
 * request. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { installRoutes, uninstallRoutes, type InstalledRoutes } from './helpers/ad1378Routes';
import { _testReset, startCameraStream } from '../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../store/useCameraMultiplexerStore';
import { useCameraStore } from '../store/useCameraStore';
import { useScreenStore } from '../store/useScreenStore';
import type { Agent } from '../store/types';
import { useStore } from '../store/useStore';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../store/useSettingsStore', () => {
  const state = () => ({ snapshot: null, loadSnapshot: async () => {} });
  return { useSettingsStore: Object.assign((select: (s: ReturnType<typeof state>) => unknown) => select(state()), { getState: state }) };
});
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => <div data-testid="chat-stub" /> }));

import CameraLiveIndicator from '../components/perception/CameraLiveIndicator';
import MobileShell from '../MobileShell';

type View = 'chat' | 'mesh';

const YEO: Agent = {
  id: 'yeo', agentType: 'crew', callsign: 'Yeo', displayName: '', pool: 'bridge', state: 'active',
  confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
};
const yeoOnline = (): void => { useStore.setState({ agents: new Map([['yeo', YEO]]) }); };

const stopTrack = vi.fn();
let routes: InstalledRoutes | undefined;

function reset(): void {
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function startCamera(): Promise<void> {
  await act(async () => { await startCameraStream(); });
  expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
}

function goTo(view: View): void {
  fireEvent.click(screen.getByTestId(`mobile-toggle-${view}`));
  expect(screen.getByTestId(`mobile-shell-${view}`), `premise: the ${view} is shown`).toBeInTheDocument();
  expect(screen.queryAllByTestId('chat-stub'), 'premise: only the chat view mounts the chat').toHaveLength(view === 'chat' ? 1 : 0);
}

const strip = (): HTMLElement => screen.getByTestId('camera-strip');
const revokes = (): HTMLElement[] => within(strip()).getAllByRole('button', { name: 'REVOKE' });

beforeEach(() => {
  reset();
  stopTrack.mockClear();
  const stream = { getTracks: () => [{ stop: stopTrack }] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => stream } });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  // A camera stream asks for the bindings at its first tick, one second after the start (BF-1154).
  // The threads list reads its two lists when it mounts.
  routes = installRoutes({
    'GET /api/perception/cameras': { body: { bindings: {} } },
    'GET /api/threads': { body: { threads: [] } },
    'GET /api/projects': { body: { projects: [] } },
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

describe('BF-1161: Mobile shows a live camera', () => {
  it('S-1 a strip between the header and the body, with REVOKE only, also before Yeo is online', async () => {
    render(<MobileShell />);
    expect(screen.getByText(/Connecting to Yeo/)).toBeInTheDocument();
    expect(screen.queryByTestId('camera-strip')).toBeNull();
    await startCamera();

    const bar = within(strip()).getByRole('status', { name: 'camera live' });
    expect(bar).toHaveTextContent('CAMERA LIVE');
    expect(within(strip()).getAllByRole('button').map((button) => button.textContent)).toEqual(['REVOKE']);
    expect(strip().parentElement).toBe(screen.getByTestId('mobile-shell'));
    expect(strip().previousElementSibling).toContainElement(screen.getByRole('button', { name: 'FULL HXI' }));
    expect(strip().nextElementSibling).toBe(screen.getByTestId('mobile-shell-body'));
  });

  it('S-2 the same strip stays through the mesh and back', async () => {
    yeoOnline();
    render(<MobileShell />);
    await startCamera();
    const before = strip();

    goTo('mesh');
    expect(strip()).toBe(before);
    expect(strip().nextElementSibling).toBe(screen.getByTestId('mobile-shell-body'));
    goTo('chat');
    expect(strip()).toBe(before);
    expect(stopTrack).not.toHaveBeenCalled();
  });

  it.each(['chat', 'mesh'] as const)('S-3 [%s] REVOKE stops the camera and leaves the view', async (view) => {
    yeoOnline();
    render(<MobileShell />);
    goTo(view);
    await startCamera();

    await act(async () => { fireEvent.click(revokes()[0]); });
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(useCameraStore.getState().active).toBe(false);
    expect(screen.queryByTestId('camera-strip')).toBeNull();
    expect(screen.getByTestId(`mobile-shell-${view}`)).toBeInTheDocument();
  });

  it('S-4 a live screen is in the strip, and its REVOKE ends it', async () => {
    render(<MobileShell />);
    act(() => { useScreenStore.setState({ active: true }); });
    expect(within(strip()).getByRole('status', { name: 'screen live' })).toHaveTextContent('SCREEN LIVE');

    await act(async () => { fireEvent.click(revokes()[0]); });
    expect(useScreenStore.getState().active).toBe(false);
    expect(screen.queryByTestId('camera-strip')).toBeNull();
  });

  it('S-5 each REVOKE is at least 24 px on Mobile, and has no minimum as Compact mounts the strip', () => {
    const minimums = (): string[][] => revokes().map((button) => [button.style.minWidth, button.style.minHeight]);
    useCameraStore.setState({ active: true });
    useScreenStore.setState({ active: true });
    render(<MobileShell />);
    expect(minimums()).toEqual([['24px', '24px'], ['24px', '24px']]);

    cleanup();
    render(<CameraLiveIndicator placement="flow" />);
    expect(minimums()).toEqual([['', ''], ['', '']]);
  });

  it('S-6 the mesh is never taller than its box', () => {
    render(<MobileShell />);
    goTo('mesh');
    expect(screen.getByTestId('mobile-mesh').style.maxHeight).toBe('100%');
  });
});
