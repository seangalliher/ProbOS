/* ProbOS HXI — the quarters' chrome (AD-1308 slice 2b, 6.7)
 *
 * Minimize, Close and the tabs sit on the shared 24 px controls (S2b-D11). The real AgentProfilePanel, the real stores
 * and the real children not named here. Module doubles (17 `vi.mock`s): speech output (some `audio/voice` functions
 * replaced, the rest real), speech input (two `audio/speechInput` functions replaced, the rest real), meeting voice,
 * camera streaming, the meeting view, the workspace files rail, the artifact drawer, the 3D canvas (`@react-three/fiber`
 * `Canvas` replaced, the rest real; `@react-three/drei` replaced whole), the VRM and parametric avatars, and the
 * Work, Info, Service, Health, Memory and Self-image tabs. Global double: `fetch` (`vi.stubGlobal`; the avatars-enabled
 * flag answers, everything else is a 404). Store doubles: 6.7-4 wraps the real `closeAgentProfile` and
 * `minimizeAgentProfile` in delegating spies that call through to them. There are no `vi.spyOn`s; the other store
 * writes set data, not functions. Each case asserts its premise (the room is open) before it acts. The stores and
 * localStorage are put back after each case.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { navigate } from '../../../navigation/navigate';
import type { Agent } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('../../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../../audio/speechInput', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/speechInput')>()),
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
}));
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: vi.fn(), speakingAgentId: null }),
}));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => null }));
vi.mock('@react-three/fiber', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@react-three/fiber')>()),
  Canvas: () => null,
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../CrewVRM', () => ({ CrewVRM: () => null }));
vi.mock('../ParametricAvatar', () => ({ ParametricAvatar: () => null }));
vi.mock('../../artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../SelfImageTab', () => ({ SelfImageTab: () => null }));

const ALPHA = 'alpha';

function alpha(): Agent {
  return {
    id: ALPHA, agentType: 'scout', callsign: 'Alpha', displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

const ORIGINAL_ACTIONS = {
  closeAgentProfile: useStore.getState().closeAgentProfile,
  minimizeAgentProfile: useStore.getState().minimizeAgentProfile,
};

let storageBefore: Array<[string, string]> = [];

beforeEach(() => {
  storageBefore = Object.keys(localStorage).map((key): [string, string] => [key, localStorage.getItem(key) ?? '']);
  localStorage.clear();
  resetLessonsStoreForTests();
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    profilePanelPos: { x: 100, y: 100 },
    pinnedAgent: null,
    agentConversations: new Map(),
    agents: new Map([[ALPHA, alpha()]]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => String(url) === '/api/config/avatars-enabled'
    ? new Response(JSON.stringify({ enabled: false }))
    : new Response('{}', { status: 404 })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

function openRoom(): void {
  render(<AgentProfilePanel />);
  act(() => { navigate({ kind: 'crew', agentId: ALPHA }); });
  expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
}

const minimize = () => screen.getByRole('button', { name: 'Minimize profile' });
const close = () => screen.getByRole('button', { name: 'Close profile' });

describe('the quarters chrome', () => {
  it('6.7-1 Minimize and Close are buttons named Minimize profile and Close profile, titled Minimize and Close, with data-hxi-focus', () => {
    openRoom();
    for (const [control, title] of [[minimize(), 'Minimize'], [close(), 'Close']] as const) {
      expect(control.tagName).toBe('BUTTON');
      expect(control).toHaveAttribute('title', title);
      expect(control).toHaveAttribute('data-hxi-focus');
    }
    expect(screen.getByTitle('Close', { exact: true })).toBe(close());
    expect(screen.getByTitle('Minimize', { exact: true })).toBe(minimize());
  });

  it('6.7-2 their inline min width and height are 24px', () => {
    openRoom();
    for (const control of [minimize(), close()]) {
      expect(control.style.minWidth).toBe('24px');
      expect(control.style.minHeight).toBe('24px');
    }
  });

  it('6.7-3 tab buttons carry data-hxi-focus and keep their font size and padding', () => {
    openRoom();
    const tabs = ['Chat', 'Work', 'Memory', 'Profile'].map((name) => screen.getByRole('button', { name }));
    expect(tabs).toHaveLength(4);
    for (const tab of tabs) {
      expect(tab.tagName).toBe('BUTTON');
      expect(tab).toHaveAttribute('data-hxi-focus');
      expect(tab.style.fontSize).toBe('12px');
      expect(tab.style.padding).toBe('8px 0px');
      expect(tab.style.minHeight).toBe('24px');
    }
  });

  it('6.7-4 Close still calls closeAgentProfile and Minimize minimizeAgentProfile', () => {
    const closeSpy = vi.fn(ORIGINAL_ACTIONS.closeAgentProfile);
    const minimizeSpy = vi.fn(ORIGINAL_ACTIONS.minimizeAgentProfile);
    useStore.setState({ closeAgentProfile: closeSpy, minimizeAgentProfile: minimizeSpy });
    openRoom();
    expect(closeSpy).not.toHaveBeenCalled();
    expect(minimizeSpy).not.toHaveBeenCalled();

    fireEvent.click(minimize());
    expect(minimizeSpy).toHaveBeenCalledTimes(1);
    expect(closeSpy).not.toHaveBeenCalled();
    expect(useStore.getState().activeProfileAgent).toBeNull();

    // Minimize ends the room; open it again before Close is acted on.
    act(() => { navigate({ kind: 'crew', agentId: ALPHA }); });
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    fireEvent.click(close());
    expect(closeSpy).toHaveBeenCalledTimes(1);
    expect(minimizeSpy).toHaveBeenCalledTimes(1);
    expect(useStore.getState().activeProfileAgent).toBeNull();
  });
});
