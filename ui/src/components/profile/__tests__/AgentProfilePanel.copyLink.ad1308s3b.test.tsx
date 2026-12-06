/* ProbOS HXI — Copy link, slice 3b (AD-1308 slice 3b, 6.6)
 *
 * With the entry reader on keys, every well-formed id has a link, so the room's Copy link control is hidden only
 * for an id that fails the link rule. The harness is the 2a case's (AgentProfilePanel.copyLink.ad1308s2.test.tsx):
 * the real panel and the real stores, with only the tabs the case does not drive and the heavy parts stubbed.
 */
import { act, cleanup, render, screen } from '@testing-library/react';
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
// One character past the 128 that slice 1's link rule allows.
const OVERLONG = 'a'.repeat(129);

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

let storageBefore: Array<[string, string]>;

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

function restoreStorage(entries: Array<[string, string]>): void {
  localStorage.clear();
  for (const [key, value] of entries) localStorage.setItem(key, value);
}

function seedStore(): void {
  localStorage.clear();
  resetLessonsStoreForTests();
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    profilePanelPos: { x: 100, y: 100 },
    pinnedAgent: null,
    agentConversations: new Map(),
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [OVERLONG, agent(OVERLONG, 'Overlong')]]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
  });
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => String(url) === '/api/config/avatars-enabled'
    ? new Response(JSON.stringify({ enabled: false }))
    : new Response('{}', { status: 404 })));
}

const copyLinkButton = () => screen.queryByRole('button', { name: 'Copy link to this room' });

function openRoom(ref: Parameters<typeof navigate>[0]): void {
  act(() => { navigate(ref); });
}

/** The panel's effects answer from the stubbed fetch after the open: let them land inside act. */
async function settle(): Promise<void> {
  await act(async () => { await new Promise<void>((resolve) => setTimeout(resolve, 0)); });
}

beforeEach(() => {
  storageBefore = snapshotStorage();
  seedStore();
  stubFetch();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  vi.restoreAllMocks();
  restoreStorage(storageBefore);
});

describe('Copy link after slice 3b', () => {
  it('6.6-1 an id that fails the link rule (129 characters) has no Copy link control', async () => {
    render(<AgentProfilePanel />);
    // The premise: a well-formed id has the control in the same panel, so the absence below is the id's doing.
    openRoom({ kind: 'crew', agentId: ALPHA });
    await settle();
    expect(copyLinkButton()).not.toBeNull();
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(screen.queryByRole('region')).toBeNull();

    openRoom({ kind: 'crew', agentId: OVERLONG });
    await settle();
    expect(useStore.getState().activeProfileAgent).toBe(OVERLONG);
    expect(screen.getByRole('region', { name: 'Overlong' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Close profile' })).toBeInTheDocument();
    expect(copyLinkButton()).toBeNull();
  });
});
