/**
 * AD-1308 S1 (M3): the crossing test. Each opener that reaches the crew room by identity is driven through the REAL
 * component that owns it and ends at the REAL AgentProfilePanel and ProfileChatTab, so a seam between a call site,
 * navigate() and the room cannot hide behind a stub. The `room` openers (Chats, Work Board, Bridge notification) are
 * proven by their existing suites: those assert activeProfileThreadId, which navigate({ kind: 'room' }) sets.
 *
 * Stubbed, and nothing else: the three.js canvas children (jsdom has no WebGL, so the orb cases take the click handler the
 * instanced layer gives AgentNodes and call it with the event shape r3f delivers) and what AgentProfilePanel.test.tsx
 * stubs around the chat tab (the other tabs, the artifact drawer, the avatar popout, speech output and input).
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AgentRaycastLayer } from '../../components/CognitiveCanvas';
import CrewRosterPanel from '../../components/CrewRosterPanel';
import { IntentSurface } from '../../components/IntentSurface';
import { NewChatModal } from '../../components/chats/NewChatModal';
import { AgentProfilePanel } from '../../components/profile/AgentProfilePanel';
import { resetLessonsStoreForTests } from '../../store/useLessonsStore';
import type { Agent, CrewManifestEntry, WSEvent } from '../../store/types';
import { useStore } from '../../store/useStore';
import { applyCrewDeepLink } from '../destinations';

type OrbClick = (event: { instanceId?: number; stopPropagation: () => void }) => void;
const orb = vi.hoisted(() => ({ onClick: null as OrbClick | null }));

vi.mock('../../canvas/agents', () => ({
  AgentNodes: (props: { onClick?: OrbClick }) => {
    orb.onClick = props.onClick ?? null;
    return null;
  },
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../../canvas/connections', () => ({ Connections: () => null }));
vi.mock('../../canvas/clusters', () => ({ TeamClusters: () => null }));
vi.mock('../../canvas/effects', () => ({ Effects: () => null }));
vi.mock('../../canvas/animations', () => ({
  HeartbeatPulse: () => null,
  ConsensusFlash: () => null,
  SelfModBloom: () => null,
  RoutingPulse: () => null,
  BackgroundParticles: () => null,
  FeedbackPulse: () => null,
}));
vi.mock('../../canvas/scene', () => ({ modeGrading: () => ({ tint: '#000', exposure: 1 }) }));

vi.mock('../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../audio/speechInput', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../audio/speechInput')>()),
  isSpeechRecognitionSupported: () => false,
  startListening: vi.fn(),
}));
vi.mock('../../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../../components/profile/CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../../components/profile/ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../../components/profile/ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../../components/profile/ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../../components/profile/ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../../components/profile/ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../../components/profile/SelfImageTab', () => ({ SelfImageTab: () => null }));

const ALPHA = 'alpha';
const BETA = 'beta';
const GENERATION = 'a'.repeat(32);

const realOpenAgentProfile = useStore.getState().openAgentProfile;
const realFetchPresence = useStore.getState().fetchPresence;
const stops: Array<() => void> = [];

function stubFetch() {
  const fetchMock = vi.fn(async (url: string | URL | Request) => {
    const path = String(url);
    if (path === '/api/config/avatars-enabled') return new Response(JSON.stringify({ enabled: false }));
    if (path === '/api/recreation/active') return new Response(JSON.stringify({ game: null }));
    return new Response('{}', { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

let fetchMock: ReturnType<typeof stubFetch>;

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function manifestEntry(agentId: string, callsign: string): CrewManifestEntry {
  return { agentId, agentType: 'scout', callsign, department: 'ops', post: 'Scout', rank: 'ensign', trustScore: 0.7 };
}

// Alpha is the SECOND instance: an index handed on as an identity, or a first-agent shortcut, opens the wrong room.
function seedStore(crew: Agent[] = [agent(BETA, 'Beta'), agent(ALPHA, 'Alpha')]): void {
  localStorage.clear();
  resetLessonsStoreForTests();
  useStore.setState({
    agents: new Map(crew.map((a): [string, Agent] => [a.id, a])),
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    profilePanelPos: { x: 100, y: 100 },
    pinnedAgent: null,
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    voiceEnabled: false,
    chatsOpen: false,
    crewManifestOpen: false,
    crewManifest: null,
    presence: {},
    // IntentSurface derives its palette launches from these slices.
    chatHistory: [],
    activeDag: [],
    pendingRequests: 0,
    wardRoomDmChannels: [],
    missionControlTasks: [],
    wardRoomUnread: {},
    mainViewer: 'canvas',
  });
}

function rawAgent(id: string, callsign: string) {
  return {
    id, agent_type: 'scout', callsign, display_name: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true,
  };
}

/** A real state_snapshot through handleEvent: the frame shape ProfileLessonsTab.test.tsx uses. */
function deliverSnapshot(sequence: number): void {
  const event: WSEvent = {
    type: 'state_snapshot',
    data: {
      agents: [rawAgent(ALPHA, 'Alpha'), rawAgent(BETA, 'Beta')],
      connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
    },
    timestamp: 1,
    stream: { generation: GENERATION, sequence },
  };
  useStore.getState().handleEvent(event);
}

function clickOrb(instanceId?: number): { stopPropagation: ReturnType<typeof vi.fn> } {
  const click = orb.onClick;
  if (click === null) throw new Error('the raycast layer did not give AgentNodes a click handler');
  const stopPropagation = vi.fn();
  act(() => { click({ instanceId, stopPropagation }); });
  return { stopPropagation };
}

const roomHeading = () => screen.getByRole('heading', { level: 2, name: 'Alpha' });
const composer = () => screen.getByPlaceholderText('Message...');
const closeProfile = () => screen.getByRole('button', { name: 'Close profile' });
const chatCalls = () => fetchMock.mock.calls.filter(([url]) => String(url) === '/api/chat');

/** Every path ends here: the same identity in the store and the room on screen. */
function expectAlphaRoom(): void {
  const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
  expect({ activeProfileAgent, activeProfileThreadId }).toEqual({ activeProfileAgent: ALPHA, activeProfileThreadId: null });
  expect(roomHeading()).toBeInTheDocument();
}

beforeEach(() => {
  orb.onClick = null;
  fetchMock = stubFetch();
});

afterEach(() => {
  while (stops.length > 0) stops.pop()?.();
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ openAgentProfile: realOpenAgentProfile, fetchPresence: realFetchPresence });
  resetLessonsStoreForTests();
});

describe('every opener reaches the crew room by identity (AD-1308 S1)', () => {
  it("orb: the instanced layer's click opens alpha's room; the real composer is focused", () => {
    seedStore();
    render(<><AgentRaycastLayer /><AgentProfilePanel /></>);
    expect(document.body).toHaveFocus();
    const { stopPropagation } = clickOrb(1);
    expectAlphaRoom();
    // Focus lands in the real composer only through the composerInputRef the room hands ProfileChatTab: with the prop
    // ignored the room's target falls back to the heading, and the chat tab's own focus rule (body only) stays quiet.
    expect(composer()).toHaveFocus();
    expect(stopPropagation).toHaveBeenCalledTimes(1);
  });

  it('orb handler: a click with no instance, or one past the last, closes an open room (unchanged)', () => {
    seedStore();
    render(<><AgentRaycastLayer /><AgentProfilePanel /></>);
    // Handler level only. The real canvas reports a click that hits nothing through Canvas.onPointerMissed, which nothing in ui/src handles
    // today (pre-existing and unchanged by this slice; recorded in #2034), so this proves the miss branch of the click handler, not the canvas event.
    // No instance (undefined) and an index past the last instance both take that branch.
    for (const miss of [undefined, 2]) {
      clickOrb(1);
      expectAlphaRoom();
      const { stopPropagation } = clickOrb(miss);
      expect(useStore.getState().activeProfileAgent).toBeNull();
      expect(screen.queryByRole('region', { name: 'Alpha' })).toBeNull();
      expect(stopPropagation).toHaveBeenCalledTimes(1);
    }
  });

  it("palette: '>alpha' then Enter opens alpha's room, focus moves to the real composer, and Close profile (keyboard) returns focus to the intent input", async () => {
    seedStore();
    const user = userEvent.setup();
    render(<><IntentSurface /><AgentProfilePanel /></>);
    await user.click(screen.getByText(/Ask ProbOS/));
    const input = screen.getByPlaceholderText('Ask ProbOS...');
    // The pill's own 50 ms focus has fired once the input holds focus; typing before it would race it.
    await waitFor(() => expect(input).toHaveFocus());
    await user.type(input, '>alpha');
    const rows = screen.getAllByTestId('command-palette-row');
    expect(rows).toHaveLength(1);
    expect(rows[0]).toHaveTextContent('Alpha');
    await user.keyboard('{Enter}');
    expectAlphaRoom();
    expect(composer()).toHaveFocus();
    expect(chatCalls()).toHaveLength(0);
    closeProfile().focus();
    await user.keyboard('{Enter}');
    expect(screen.queryByRole('region', { name: 'Alpha' })).toBeNull();
    expect(input).toHaveFocus();
  });

  it("deep link: applyCrewDeepLink('#view=crew&agent=alpha') before the roster, then a real state_snapshot, opens alpha's room once", async () => {
    seedStore([]);
    const open = vi.fn(realOpenAgentProfile);
    useStore.setState({ openAgentProfile: open });
    render(<AgentProfilePanel />);
    stops.push(applyCrewDeepLink('#view=crew&agent=alpha', { store: useStore }));
    expect(useStore.getState().agents.size).toBe(0);
    expect(open).not.toHaveBeenCalled();
    await act(async () => { deliverSnapshot(0); });
    expectAlphaRoom();
    expect(open).toHaveBeenCalledTimes(1);
    expect(open).toHaveBeenCalledWith(ALPHA);
    // A later roster does not reopen a room the Captain closed.
    act(() => { useStore.getState().closeAgentProfile(); });
    await act(async () => { deliverSnapshot(1); });
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(open).toHaveBeenCalledTimes(1);
  });

  it("roster: clicking alpha's row opens the room", async () => {
    seedStore();
    useStore.setState({
      crewManifestOpen: true,
      crewManifest: [manifestEntry(BETA, 'Beta'), manifestEntry(ALPHA, 'Alpha')],
      fetchPresence: vi.fn(async () => {}),
    });
    const user = userEvent.setup();
    render(<><CrewRosterPanel /><AgentProfilePanel /></>);
    await user.click(screen.getByText('Alpha'));
    expectAlphaRoom();
  });

  it('roster: a manifest entry whose agentId is not in agents opens nothing (S1-D2)', async () => {
    seedStore();
    useStore.setState({
      crewManifestOpen: true,
      crewManifest: [manifestEntry('ghost', 'Ghost'), manifestEntry(ALPHA, 'Alpha')],
      fetchPresence: vi.fn(async () => {}),
    });
    const user = userEvent.setup();
    render(<><CrewRosterPanel /><AgentProfilePanel /></>);
    await user.click(screen.getByText('Ghost'));
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByRole('region')).toBeNull();
    // The same render opens a known entry, so the click above did reach a live handler.
    await user.click(screen.getByText('Alpha'));
    expectAlphaRoom();
  });

  it('New chat with one agent opens the room and closes Chats', async () => {
    seedStore();
    useStore.setState({ chatsOpen: true });
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<><NewChatModal onClose={onClose} /><AgentProfilePanel /></>);
    await user.click(within(screen.getByTestId('add-participant-popover')).getByText('Alpha'));
    await user.click(screen.getByTestId('new-chat-start'));
    expectAlphaRoom();
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
