/**
 * AD-1308 S2a (M3): the inner layers of the crew room's Work and Profile tabs take their own Escape (S2-D6).
 * The real AgentProfilePanel and the real useOverlayLifecycle (AD-1202 1a), the real ProfileWorkTab, ProfileInfoTab and
 * ProfileChatTab, with the real stores. Stubbed, and nothing else: the tabs this file does not drive, the artifact
 * drawer, the three.js and VRM parts of the avatar window, the meeting view, speech output and the speech engines.
 * Every case asserts its own premise first, so a case whose action never ran cannot pass.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { validProfile } from '../../../hooks/useProfileResource';
import { navigate } from '../../../navigation/navigate';
import type { Agent, WorkItemTemplateView } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('../../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getAvailableVoices: () => [],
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
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../SelfImageTab', () => ({ SelfImageTab: () => null }));

const ALPHA = 'alpha';

const TEMPLATE: WorkItemTemplateView = {
  template_id: 'tpl-weekly', name: 'Weekly report', description: '', work_type: 'task', title_pattern: '{topic}',
  category: 'ops', estimated_tokens: 0, default_priority: 3, tags: [], default_steps: [], variables: ['topic'], ttl_seconds: 0,
};

const PROPOSAL = {
  agent_id: ALPHA,
  voice_profile: { voice_name: 'Aria', pitch: 1.05, rate: 0.92, volume: 0.85 },
  rationale: 'warm cadence',
};

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function profilePayload() {
  const payload = {
    id: ALPHA, isCrew: true, department: 'ops', displayName: 'Scout', callsign: 'Alpha', agentType: 'scout',
    rank: 'lieutenant', agencyLevel: 'autonomous', personality: {}, specialization: [], trust: 0.7,
    trustHistory: [], confidence: 0.8, state: 'active', tier: 'domain', pool: 'ops', hebbianConnections: [],
    memoryCount: 0, uptime: 120, proactiveCooldown: null,
    voiceProfile: { voice_name: '', pitch: 0.9, rate: 0.95, volume: 0.8 },
  };
  expect(validProfile(payload, ALPHA)).toBe(true);
  return payload;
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
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')]]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    chatDrafts: {},
    composerDrafts: new Map(),
    workTabForms: new Map(),
    voiceEnabled: false,
    workItems: [],
    workBookings: [],
    bookableResources: [],
    scheduledTasks: [],
    workTemplates: [TEMPLATE],
    wardRoomDmChannels: [],
    refreshWardRoomDmChannels: () => {},
  });
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => {
    const path = String(url).split('?')[0];
    if (path === '/api/config/avatars-enabled') return Response.json({ enabled: false });
    if (path === '/api/hearing/state') return Response.json({ agents: [], input: null });
    if (path === `/api/agent/${ALPHA}/profile`) return Response.json(profilePayload());
    if (path === `/api/agent/${ALPHA}/voice-profile/propose`) return Response.json(PROPOSAL);
    // BF-1208: the Work tab reads the templates on mount. The answer is the very list that the store holds, so nothing is
    // drawn again.
    if (path === '/api/templates') return { ok: true, json: async () => ({ templates: useStore.getState().workTemplates }) };
    // The Work tab reads its agent's work on mount; every list page is empty.
    return Response.json({ work_items: [], count: 0 });
  }));
}

const room = () => screen.getByRole('region', { name: 'Alpha' });
const roomIsOpen = () => useStore.getState().activeProfileAgent === ALPHA;

function openRoom(): void {
  act(() => { navigate({ kind: 'crew', agentId: ALPHA }); });
}

// fireEvent returns false when a handler cancelled the event: the layer took the key.
function escapeTakenBy(control: HTMLElement): boolean {
  control.focus();
  expect(control).toHaveFocus();
  expect(roomIsOpen()).toBe(true);
  return !fireEvent.keyDown(control, { key: 'Escape' });
}

beforeEach(() => {
  seedStore();
  stubFetch();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
});

describe('the crew room Work and Profile tab Escape layers (AD-1308 S2a)', () => {
  it("6.4-11 the Work tab's create-task form and template picker each take one Escape; the next closes the room", async () => {
    const user = userEvent.setup();
    render(<AgentProfilePanel />);
    openRoom();
    await user.click(screen.getByRole('button', { name: 'Work' }));
    const workTab = screen.getByRole('button', { name: 'Work' });
    const titleInput = () => screen.queryByPlaceholderText('Task title...');

    await user.click(screen.getByRole('button', { name: '+ Create Task' }));
    await user.type(screen.getByPlaceholderText('Task title...'), 'Draft the report');
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
    expect(escapeTakenBy(screen.getByPlaceholderText('Task title...'))).toBe(true);
    expect(titleInput()).toBeNull();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '+ Create Task' }));
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
    expect(escapeTakenBy(screen.getByRole('button', { name: 'Create' }))).toBe(true);
    expect(titleInput()).toBeNull();
    expect(roomIsOpen()).toBe(true);

    await user.click(screen.getByRole('button', { name: 'From Template' }));
    expect(screen.getByRole('button', { name: 'Weekly report' })).toBeInTheDocument();
    expect(fireEvent.keyDown(screen.getByRole('button', { name: 'Weekly report' }), { key: 'a' })).toBe(true);
    expect(screen.getByRole('button', { name: 'Weekly report' })).toBeInTheDocument();
    expect(roomIsOpen()).toBe(true);
    expect(escapeTakenBy(screen.getByRole('button', { name: 'Weekly report' }))).toBe(true);
    expect(screen.queryByRole('button', { name: 'Weekly report' })).toBeNull();
    expect(roomIsOpen()).toBe(true);

    await user.click(screen.getByRole('button', { name: 'From Template' }));
    await user.click(screen.getByRole('button', { name: 'Weekly report' }));
    expect(screen.getByPlaceholderText('topic')).toBeInTheDocument();
    expect(escapeTakenBy(screen.getByPlaceholderText('topic'))).toBe(true);
    expect(screen.queryByPlaceholderText('topic')).toBeNull();
    expect(screen.getByRole('button', { name: 'Weekly report' })).toBeInTheDocument();
    expect(roomIsOpen()).toBe(true);

    expect(escapeTakenBy(screen.getByRole('button', { name: 'Weekly report' }))).toBe(true);
    expect(screen.queryByRole('button', { name: 'Weekly report' })).toBeNull();
    expect(roomIsOpen()).toBe(true);

    // No layer is open: the next Escape belongs to the room.
    workTab.focus();
    expect(workTab).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByRole('region')).toBeNull();
  });

  it('6.4-12 Escape in the voice revision note hides only the note and keeps its text', async () => {
    const user = userEvent.setup();
    render(<AgentProfilePanel />);
    openRoom();
    await user.click(screen.getByRole('button', { name: 'Profile' }));
    await user.click(await screen.findByLabelText('Propose voice'));
    await screen.findByRole('region', { name: /voice proposal preview/i });

    await user.click(screen.getByLabelText('Request voice revisions'));
    await user.type(screen.getByLabelText('Captain revision note'), 'lower pitch');
    expect(screen.getByLabelText('Captain revision note')).toHaveValue('lower pitch');
    expect(escapeTakenBy(screen.getByLabelText('Captain revision note'))).toBe(true);
    expect(screen.queryByLabelText('Captain revision note')).toBeNull();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();

    await user.click(screen.getByLabelText('Request voice revisions'));
    expect(screen.getByLabelText('Captain revision note')).toHaveValue('lower pitch');
  });

  it('6.4-14 the create-task form, the template picker and the voice revision note yield an Escape that an earlier claimant already cancelled', async () => {
    const user = userEvent.setup();
    render(<AgentProfilePanel />);
    openRoom();
    // The way the mic, share and call menus claim the key while open.
    const claimant = vi.fn((event: KeyboardEvent) => { if (event.key === 'Escape') event.preventDefault(); });
    const claimedEscape = (control: HTMLElement) => {
      control.focus();
      expect(control).toHaveFocus();
      expect(roomIsOpen()).toBe(true);
      claimant.mockClear();
      document.addEventListener('keydown', claimant, true);
      try {
        expect(fireEvent.keyDown(control, { key: 'Escape' })).toBe(false);
        expect(claimant).toHaveBeenCalledTimes(1);
      } finally {
        document.removeEventListener('keydown', claimant, true);
      }
      expect(roomIsOpen()).toBe(true);
      expect(room()).toBeInTheDocument();
    };

    await user.click(screen.getByRole('button', { name: 'Work' }));

    await user.click(screen.getByRole('button', { name: '+ Create Task' }));
    await user.type(screen.getByPlaceholderText('Task title...'), 'Draft the report');
    const title = screen.getByPlaceholderText('Task title...');
    expect(title).toHaveValue('Draft the report');
    claimedEscape(title);
    expect(title).toBeInTheDocument();
    expect(title).toHaveValue('Draft the report');
    expect(escapeTakenBy(title)).toBe(true);
    expect(screen.queryByPlaceholderText('Task title...')).toBeNull();
    expect(roomIsOpen()).toBe(true);

    await user.click(screen.getByRole('button', { name: 'From Template' }));
    const template = screen.getByRole('button', { name: 'Weekly report' });
    claimedEscape(template);
    expect(template).toBeInTheDocument();
    expect(escapeTakenBy(template)).toBe(true);
    expect(screen.queryByRole('button', { name: 'Weekly report' })).toBeNull();
    expect(roomIsOpen()).toBe(true);

    await user.click(screen.getByRole('button', { name: 'Profile' }));
    await user.click(await screen.findByLabelText('Propose voice'));
    await screen.findByRole('region', { name: /voice proposal preview/i });
    await user.click(screen.getByLabelText('Request voice revisions'));
    await user.type(screen.getByLabelText('Captain revision note'), 'lower pitch');
    const note = screen.getByLabelText('Captain revision note');
    expect(note).toHaveValue('lower pitch');
    claimedEscape(note);
    expect(note).toBeInTheDocument();
    expect(note).toHaveValue('lower pitch');
    expect(escapeTakenBy(note)).toBe(true);
    expect(screen.queryByLabelText('Captain revision note')).toBeNull();
    expect(roomIsOpen()).toBe(true);
  });
});

describe('the crew room keeps a typed task for its own agent (BF-1120, #2034 F84)', () => {
  const titleInput = () => screen.queryByPlaceholderText('Task title...');

  async function typeTaskForAlpha(user: ReturnType<typeof userEvent.setup>): Promise<void> {
    render(<AgentProfilePanel />);
    openRoom();
    await user.click(screen.getByRole('button', { name: 'Work' }));
    await user.click(screen.getByRole('button', { name: '+ Create Task' }));
    await user.type(screen.getByPlaceholderText('Task title...'), 'Draft the report');
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
  }

  it.each([
    ['Close', 'Close profile'],
    ['Minimize', 'Minimize profile'],
    ['another tab', 'Profile'],
  ])('W-R1 a typed task is still there after leaving the tab: %s', async (_name, control) => {
    const user = userEvent.setup();
    await typeTaskForAlpha(user);
    await user.click(screen.getByRole('button', { name: control }));
    expect(titleInput()).toBeNull();

    openRoom();
    await user.click(screen.getByRole('button', { name: 'Work' }));
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
  });

  it("W-R2 another agent's room does not show the task typed for this one, which is there on return", async () => {
    const user = userEvent.setup();
    useStore.setState({ agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], ['bravo', agent('bravo', 'Bravo')]]) });
    await typeTaskForAlpha(user);

    act(() => { navigate({ kind: 'crew', agentId: 'bravo' }); });
    expect(screen.getByRole('region', { name: 'Bravo' })).toBeInTheDocument();
    expect(titleInput()).toBeNull();
    // Bravo's room is on its Work tab, so the form could have been here.
    expect(screen.getByRole('button', { name: '+ Create Task' })).toBeInTheDocument();

    openRoom();
    expect(room()).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
  });
});
