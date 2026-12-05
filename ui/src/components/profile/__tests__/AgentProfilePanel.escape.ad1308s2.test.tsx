/**
 * AD-1308 S2a (M3): Escape in the crew room and where focus lands when it closes. The real AgentProfilePanel and the
 * real useOverlayLifecycle (AD-1202 1a), the real ProfileChatTab, CallMenu, CrewAvatarPopout and ProfileLessonsTab,
 * with the real stores. Stubbed, and nothing else: the tabs this file does not drive, the artifact drawer, the
 * three.js and VRM parts of the avatar window, the meeting view, speech output and the speech engines.
 * Every case asserts its own premise first, so a case whose action never ran cannot pass.
 */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { clone, fixtures } from '../../../__tests__/helpers/ad1378Routes';
import { lessonFixtures as lf } from '../../../__tests__/helpers/ad1378LessonFixtures';
import { CONVERSATIONS_LAUNCHER_ID } from '../../../navigation/host';
import { navigate } from '../../../navigation/navigate';
import type { Agent } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';
import { _defaultDsl } from '../CrewAvatarEditor';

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
const COUNSELOR = 'counselor-0';
const THREAD = 'thread-alpha';

let avatarsEnabled = false;

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function roomThread(meetingActive: boolean): AD791aChatThreadView {
  return {
    id: THREAD, title: '', participants: ['captain', ALPHA], created_at: 0, last_active_at: 0,
    metadata: meetingActive ? { meeting_active: true } : {},
  };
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
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [COUNSELOR, agent(COUNSELOR, 'Ezri')]]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    chatDrafts: {},
    composerDrafts: new Map(),
    voiceEnabled: false,
  });
}

function jsonRoute(path: string, query: URLSearchParams): unknown | undefined {
  switch (path) {
    case '/api/config/avatars-enabled': return { enabled: avatarsEnabled };
    case '/api/lessons/status': return lf.lessonsStatus;
    case '/api/lessons': return lf.lessonsList;
    case '/api/lessons/recordings': return lf.lessonsRecordings;
    case '/api/hearing/state': return fixtures.hearingState;
    case `/api/agent/${ALPHA}/appearance/propose`:
      return { agent_id: ALPHA, dsl: _defaultDsl(), proposal_iteration: 1, max_iterations: 3 };
    case '/api/lessons/progress':
      return query.get('timeline') === 'all'
        ? lf.lessonsProgressAll
        : { ...clone(lf.lessonsProgressCurrent), phrase_key: query.get('phrase_key') };
    default: return undefined;
  }
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => {
    const [path, search = ''] = String(url).split('?');
    const body = jsonRoute(path, new URLSearchParams(search));
    return body === undefined ? new Response('{}', { status: 404 }) : new Response(JSON.stringify(body));
  }));
}

function Page({ opener = true, launcher = false }: { opener?: boolean; launcher?: boolean }) {
  return (
    <>
      {opener && <button>Opener</button>}
      {launcher && <button id={CONVERSATIONS_LAUNCHER_ID}>Crew</button>}
      <AgentProfilePanel />
    </>
  );
}

const opener = () => screen.getByRole('button', { name: 'Opener' });
const composer = () => screen.getByPlaceholderText('Message...');
const room = () => screen.getByRole('region', { name: 'Alpha' });
const roomHeading = () => screen.getByRole('heading', { level: 2, name: 'Alpha' });
const draftTexts = () => [...useStore.getState().composerDrafts.values()].map((draft) => draft.text);
const roomIsOpen = () => useStore.getState().activeProfileAgent === ALPHA;

function openRoom(agentId = ALPHA): void {
  act(() => { navigate({ kind: 'crew', agentId }); });
}

beforeEach(() => {
  avatarsEnabled = false;
  seedStore();
  stubFetch();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
});

describe('the crew room Escape layers and focus anchor (AD-1308 S2a)', () => {
  it('6.4-1 Escape on the room heading closes the room and returns focus to the opener', async () => {
    const user = userEvent.setup();
    render(<Page />);
    opener().focus();
    openRoom();
    roomHeading().focus();
    expect(roomHeading()).toHaveAttribute('tabindex', '-1');
    expect(roomHeading()).toHaveFocus();
    expect(roomIsOpen()).toBe(true);
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByRole('region')).toBeNull();
    expect(opener()).toHaveFocus();
  });

  it('6.4-2 Escape in the composer closes the room and keeps the draft in the store', async () => {
    const user = userEvent.setup();
    render(<Page />);
    opener().focus();
    openRoom();
    expect(composer()).toHaveFocus();
    await user.type(composer(), 'half a thought');
    expect(composer()).toHaveValue('half a thought');
    expect(draftTexts()).toEqual(['half a thought']);
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByRole('region')).toBeNull();
    expect(draftTexts()).toEqual(['half a thought']);
  });

  it('6.4-3 with the mic menu open, Escape closes only the menu', async () => {
    const user = userEvent.setup();
    render(<Page />);
    openRoom();
    const mic = screen.getByRole('button', { name: 'Voice input' });
    fireEvent.contextMenu(mic);
    expect(screen.getByTestId('profile-chat-mic-mode-menu')).toBeInTheDocument();
    mic.focus();
    expect(fireEvent.keyDown(mic, { key: 'a' })).toBe(true);
    expect(screen.getByTestId('profile-chat-mic-mode-menu')).toBeInTheDocument();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    const share = screen.getByRole('button', { name: 'share screen' });
    expect(screen.queryByTestId('profile-chat-screen-share-menu')).toBeNull();
    fireEvent.contextMenu(share);
    expect(screen.getByTestId('profile-chat-screen-share-menu')).toBeInTheDocument();
    share.focus();
    expect(fireEvent.keyDown(share, { key: 'a' })).toBe(true);
    expect(screen.getByTestId('profile-chat-screen-share-menu')).toBeInTheDocument();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('profile-chat-screen-share-menu')).toBeNull();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    // The menu took one Escape; the next belongs to the room.
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
  });

  it('6.4-4 with the call menu open, Escape closes only the menu', async () => {
    const user = userEvent.setup();
    render(<Page />);
    openRoom();
    await user.click(screen.getByTestId('call-start'));
    expect(screen.getByTestId('call-menu')).toBeInTheDocument();
    expect(screen.getByTestId('call-start')).toHaveFocus();
    expect(fireEvent.keyDown(screen.getByTestId('call-start'), { key: 'a' })).toBe(true);
    expect(screen.getByTestId('call-menu')).toBeInTheDocument();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('call-menu')).toBeNull();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
  });

  it('6.4-5 Escape inside the avatar window closes only the window', async () => {
    avatarsEnabled = true;
    const user = userEvent.setup();
    render(<Page />);
    openRoom();
    await user.click(await screen.findByRole('button', { name: 'Show avatar' }));
    const popout = screen.getByRole('dialog', { name: `Avatar — ${ALPHA}` });
    const control = within(popout).getAllByRole('button')[0];
    control.focus();
    expect(control).toHaveFocus();
    // Only a window-level listener tells a stopped Escape from a delivered one: React's own listeners sit below it.
    const windowKeydown = vi.fn();
    const blockEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') event.preventDefault();
    };
    window.addEventListener('keydown', windowKeydown);
    try {
      await user.keyboard('x');
      expect(windowKeydown).toHaveBeenCalledTimes(1);
      windowKeydown.mockClear();
      opener().focus();
      await user.keyboard('x');
      expect(windowKeydown).toHaveBeenCalledTimes(1);
      windowKeydown.mockClear();
      control.focus();
      expect(control).toHaveFocus();
      popout.addEventListener('keydown', blockEscape, true);
      await user.keyboard('{Escape}');
      expect(screen.getByRole('dialog', { name: `Avatar — ${ALPHA}` })).toBeInTheDocument();
      expect(roomIsOpen()).toBe(true);
      expect(room()).toBeInTheDocument();
      popout.removeEventListener('keydown', blockEscape, true);
      windowKeydown.mockClear();
      expect(control).toHaveFocus();
      // fireEvent returns false when a handler cancelled the event: the window must take the key AND cancel it.
      expect(fireEvent.keyDown(control, { key: 'Escape' })).toBe(false);
      expect(screen.queryByRole('dialog', { name: `Avatar — ${ALPHA}` })).toBeNull();
      expect(windowKeydown).not.toHaveBeenCalled();
    } finally {
      popout.removeEventListener('keydown', blockEscape, true);
      window.removeEventListener('keydown', windowKeydown);
    }
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
  });

  it('6.4-6 Escape in the Lessons delete confirmation closes only the confirmation', async () => {
    const user = userEvent.setup();
    render(<Page />);
    openRoom(COUNSELOR);
    await user.click(await screen.findByRole('button', { name: 'Lessons' }));
    const recording = await screen.findByTestId('recording-rec-0003-a');
    await user.click(within(recording).getByRole('checkbox'));
    await user.click(screen.getByRole('button', { name: 'Delete selected (1)' }));
    const dialog = screen.getByRole('alertdialog');
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('alertdialog')).toBeNull();
    expect(useStore.getState().activeProfileAgent).toBe(COUNSELOR);
    expect(screen.getByRole('region', { name: 'Ezri' })).toBeInTheDocument();
  });

  it("6.4-7 with meeting_active on the room's thread, Escape does not close the room", async () => {
    const user = userEvent.setup();
    useStore.setState({
      threadIdByAgent: new Map([[ALPHA, THREAD]]),
      chatThreads: new Map([[THREAD, roomThread(true)]]),
    });
    render(<Page />);
    openRoom();
    roomHeading().focus();
    expect(roomHeading()).toHaveFocus();
    expect(useStore.getState().chatThreads.get(THREAD)?.metadata?.meeting_active).toBe(true);
    await user.keyboard('{Escape}');
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
    // The same room with the flag false closes: the flag is what held it open.
    act(() => { useStore.setState({ chatThreads: new Map([[THREAD, roomThread(false)]]) }); });
    roomHeading().focus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByRole('region')).toBeNull();
  });

  it('6.4-8 an opener removed before close: focus goes to #hxi-conversations when it is rendered', () => {
    const { rerender } = render(<Page launcher />);
    const removed = opener();
    removed.focus();
    openRoom();
    expect(composer()).toHaveFocus();
    rerender(<Page opener={false} launcher />);
    expect(removed.isConnected).toBe(false);
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(screen.queryByRole('region')).toBeNull();
    expect(document.getElementById(CONVERSATIONS_LAUNCHER_ID)).not.toBeNull();
    expect(document.getElementById(CONVERSATIONS_LAUNCHER_ID)).toHaveFocus();
  });

  it('6.4-9 no opener and no #hxi-conversations: focus stays on body and nothing throws', () => {
    const { rerender } = render(<Page />);
    const removed = opener();
    removed.focus();
    openRoom();
    expect(composer()).toHaveFocus();
    rerender(<Page opener={false} />);
    expect(removed.isConnected).toBe(false);
    expect(document.getElementById(CONVERSATIONS_LAUNCHER_ID)).toBeNull();
    expect(() => {
      act(() => { useStore.getState().closeAgentProfile(); });
    }).not.toThrow();
    expect(screen.queryByRole('region')).toBeNull();
    expect(document.body).toHaveFocus();
  });

  it('6.4-10 New Chat opened from Add people takes one Escape from Cancel new chat, from Start chat and from a removable chip; the room stays open', async () => {
    const user = userEvent.setup();
    render(<Page />);
    openRoom();
    const openNewChat = async () => {
      await user.click(screen.getByTestId('empty-chat-add-people'));
      expect(screen.getByTestId('new-chat-modal')).toBeInTheDocument();
    };
    const escapeFrom = (control: HTMLElement) => {
      control.focus();
      expect(control).toHaveFocus();
      expect(roomIsOpen()).toBe(true);
      // fireEvent returns false when a handler cancelled the event: the modal took the key.
      expect(fireEvent.keyDown(control, { key: 'Escape' })).toBe(false);
      expect(screen.queryByTestId('new-chat-modal')).toBeNull();
      expect(roomIsOpen()).toBe(true);
      expect(room()).toBeInTheDocument();
    };

    await openNewChat();
    escapeFrom(screen.getByTestId('new-chat-cancel'));

    await openNewChat();
    expect(screen.getByTestId('new-chat-start')).not.toBeDisabled();
    escapeFrom(screen.getByTestId('new-chat-start'));

    await openNewChat();
    await user.type(screen.getByTestId('add-participant-filter'), 'Ez');
    await user.keyboard('{Enter}');
    escapeFrom(screen.getByTestId(`new-chat-selected-${COUNSELOR}`));

    // Control: the filter input already took its own Escape before this change.
    await openNewChat();
    escapeFrom(screen.getByTestId('add-participant-filter'));
  });

  it('6.4-13 New Chat yields an Escape that an earlier claimant already cancelled: it closes on the next one', async () => {
    const user = userEvent.setup();
    render(<Page />);
    openRoom();
    await user.click(screen.getByTestId('empty-chat-add-people'));
    const cancel = screen.getByTestId('new-chat-cancel');
    cancel.focus();
    expect(cancel).toHaveFocus();
    expect(roomIsOpen()).toBe(true);
    // The way the mic, share and call menus claim the key while open.
    const claimant = vi.fn((event: KeyboardEvent) => { if (event.key === 'Escape') event.preventDefault(); });
    document.addEventListener('keydown', claimant, true);
    try {
      expect(fireEvent.keyDown(cancel, { key: 'Escape' })).toBe(false);
      expect(claimant).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('new-chat-modal')).toBeInTheDocument();
      expect(roomIsOpen()).toBe(true);
    } finally {
      document.removeEventListener('keydown', claimant, true);
    }
    expect(fireEvent.keyDown(cancel, { key: 'Escape' })).toBe(false);
    expect(claimant).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    expect(roomIsOpen()).toBe(true);
    expect(room()).toBeInTheDocument();
  });

  describe('the avatar window\'s own layers', () => {
    const avatarWindow = () => screen.queryByRole('dialog', { name: `Avatar — ${ALPHA}` });

    it('6.4-15 Escape in the avatar editor cancels only the editor; the next closes only the window', async () => {
      avatarsEnabled = true;
      const user = userEvent.setup();
      render(<Page />);
      openRoom();
      await user.click(await screen.findByRole('button', { name: 'Show avatar' }));
      const escapeFrom = async (control: () => HTMLElement) => {
        await user.click(screen.getByTestId('avatar-edit-toggle'));
        expect(screen.getByTestId('crew-avatar-editor')).toBeInTheDocument();
        const target = control();
        target.focus();
        expect(target).toHaveFocus();
        expect(avatarWindow()).toBeInTheDocument();
        expect(roomIsOpen()).toBe(true);
        expect(fireEvent.keyDown(target, { key: 'a' })).toBe(true);
        expect(screen.getByTestId('crew-avatar-editor')).toBeInTheDocument();
        expect(avatarWindow()).toBeInTheDocument();
        expect(roomIsOpen()).toBe(true);
        // fireEvent returns false when a handler cancelled the event: the editor took the key.
        expect(fireEvent.keyDown(target, { key: 'Escape' })).toBe(false);
        expect(screen.queryByTestId('crew-avatar-editor')).toBeNull();
        expect(avatarWindow()).toBeInTheDocument();
        expect(roomIsOpen()).toBe(true);
        expect(room()).toBeInTheDocument();
      };

      await escapeFrom(() => screen.getByTestId('field-hair-style'));
      await escapeFrom(() => screen.getByTestId('editor-cancel'));

      const control = within(avatarWindow()!).getAllByRole('button')[0];
      control.focus();
      expect(control).toHaveFocus();
      expect(fireEvent.keyDown(control, { key: 'Escape' })).toBe(false);
      expect(avatarWindow()).toBeNull();
      expect(roomIsOpen()).toBe(true);
      expect(room()).toBeInTheDocument();
    });

    it('6.4-16 Escape in the avatar revision note hides only the note and keeps its text', async () => {
      avatarsEnabled = true;
      const user = userEvent.setup();
      render(<Page />);
      openRoom();
      await user.click(await screen.findByTestId('design-avatar-btn'));
      await user.click(await screen.findByTestId('request-revision-btn'));
      await user.type(screen.getByTestId('revision-note'), 'rounder jaw');
      const note = screen.getByTestId('revision-note');
      expect(note).toHaveValue('rounder jaw');
      note.focus();
      expect(note).toHaveFocus();
      expect(avatarWindow()).toBeInTheDocument();
      expect(roomIsOpen()).toBe(true);
      expect(fireEvent.keyDown(note, { key: 'Escape' })).toBe(false);
      expect(screen.queryByTestId('revision-textarea-wrap')).toBeNull();
      expect(avatarWindow()).toBeInTheDocument();
      expect(roomIsOpen()).toBe(true);
      expect(room()).toBeInTheDocument();

      await user.click(screen.getByTestId('request-revision-btn'));
      expect(screen.getByTestId('revision-note')).toHaveValue('rounder jaw');
    });

    it('6.4-17 the avatar editor and revision note yield an Escape that an earlier claimant already cancelled', async () => {
      avatarsEnabled = true;
      const user = userEvent.setup();
      render(<Page />);
      openRoom();
      await user.click(await screen.findByRole('button', { name: 'Show avatar' }));
      // The way the mic, share and call menus claim the key while open.
      const claimant = vi.fn((event: KeyboardEvent) => { if (event.key === 'Escape') event.preventDefault(); });
      const claimedEscape = (control: HTMLElement) => {
        control.focus();
        expect(control).toHaveFocus();
        expect(avatarWindow()).toBeInTheDocument();
        expect(roomIsOpen()).toBe(true);
        claimant.mockClear();
        document.addEventListener('keydown', claimant, true);
        try {
          expect(fireEvent.keyDown(control, { key: 'Escape' })).toBe(false);
          expect(claimant).toHaveBeenCalledTimes(1);
        } finally {
          document.removeEventListener('keydown', claimant, true);
        }
        expect(avatarWindow()).toBeInTheDocument();
        expect(roomIsOpen()).toBe(true);
        expect(room()).toBeInTheDocument();
      };

      await user.click(screen.getByTestId('avatar-edit-toggle'));
      const field = screen.getByTestId('field-hair-style');
      claimedEscape(field);
      expect(screen.getByTestId('crew-avatar-editor')).toBeInTheDocument();
      expect(fireEvent.keyDown(field, { key: 'Escape' })).toBe(false);
      expect(screen.queryByTestId('crew-avatar-editor')).toBeNull();
      expect(avatarWindow()).toBeInTheDocument();
      expect(roomIsOpen()).toBe(true);

      await user.click(screen.getByTestId('design-avatar-btn'));
      await user.click(await screen.findByTestId('request-revision-btn'));
      await user.type(screen.getByTestId('revision-note'), 'rounder jaw');
      const note = screen.getByTestId('revision-note');
      claimedEscape(note);
      expect(screen.getByTestId('revision-textarea-wrap')).toBeInTheDocument();
      expect(note).toHaveValue('rounder jaw');
      expect(fireEvent.keyDown(note, { key: 'Escape' })).toBe(false);
      expect(screen.queryByTestId('revision-textarea-wrap')).toBeNull();
      expect(avatarWindow()).toBeInTheDocument();
      expect(roomIsOpen()).toBe(true);
    });
  });
});
