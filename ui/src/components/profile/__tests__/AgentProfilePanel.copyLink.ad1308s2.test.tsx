/* ProbOS HXI — Copy link tests (AD-1308 slice 2a, 6.6)
 *
 * Case 1 is the pure half: copyText (components/ui/clipboard.ts). Cases 2-7 drive the room's Copy link control
 * through the real AgentProfilePanel and the real stores; only the tabs they do not drive, the heavy avatar and
 * meeting parts and speech are stubbed. Each case asserts its premise first.
 */
import { Profiler } from 'react';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { navigate } from '../../../navigation/navigate';
import type { Agent } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { copyText } from '../../ui/clipboard';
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

// What the cases replace, put back exactly afterwards (jsdom defines neither).
const ORIGINAL_SECURE = Object.getOwnPropertyDescriptor(window, 'isSecureContext');
const ORIGINAL_CLIPBOARD = Object.getOwnPropertyDescriptor(navigator, 'clipboard');

function environment(secure: boolean, clipboard: unknown): void {
  Object.defineProperty(window, 'isSecureContext', { value: secure, configurable: true, writable: true });
  Object.defineProperty(navigator, 'clipboard', { value: clipboard, configurable: true, writable: true });
}

function restore(target: object, key: string, original: PropertyDescriptor | undefined): void {
  if (original) Object.defineProperty(target, key, original);
  else delete (target as Record<string, unknown>)[key];
}

const ALPHA = 'alpha';
const BETA = 'beta';
const DESKTOP = 'desktop-scout';

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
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
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [BETA, agent(BETA, 'Beta')], [DESKTOP, agent(DESKTOP, 'Desk')]]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
  });
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => String(url) === '/api/config/avatars-enabled'
    ? new Response(JSON.stringify({ enabled: false }))
    : new Response('{}', { status: 404 })));
}

const expectedLink = (id: string) => `${window.location.origin}${window.location.pathname}#view=crew&agent=${encodeURIComponent(id)}`;
const copyLinkButton = () => screen.queryByRole('button', { name: 'Copy link to this room' });
const roomLinkField = () => screen.queryByRole('textbox', { name: 'Room link' }) as HTMLInputElement | null;

function openRoom(ref: Parameters<typeof navigate>[0]): void {
  act(() => { navigate(ref); });
}

beforeEach(() => {
  seedStore();
  stubFetch();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
  restore(window, 'isSecureContext', ORIGINAL_SECURE);
  restore(navigator, 'clipboard', ORIGINAL_CLIPBOARD);
  vi.restoreAllMocks();
});

describe('Copy link', () => {
  it('6.6-1 copyText returns false outside a secure context and when clipboard is missing, true when writeText resolves, false when it rejects', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined);

    // Outside a secure context the write is not even attempted.
    environment(false, { writeText });
    expect(await copyText('x')).toBe(false);
    expect(writeText).not.toHaveBeenCalled();

    // A secure context with no clipboard, or a clipboard without writeText.
    environment(true, undefined);
    expect(await copyText('x')).toBe(false);
    environment(true, {});
    expect(await copyText('x')).toBe(false);

    // It answers true only after the write has resolved.
    let confirm: () => void = () => undefined;
    const confirmed = new Promise<void>((resolve) => { confirm = resolve; });
    const slowWrite = vi.fn((_text: string) => confirmed);
    environment(true, { writeText: slowWrite });
    let answered = false;
    const answer = copyText('https://probos.example/#view=crew&agent=a1').then((value) => {
      answered = true;
      return value;
    });
    await new Promise<void>((resolve) => setTimeout(resolve, 0));
    expect(slowWrite).toHaveBeenCalledWith('https://probos.example/#view=crew&agent=a1');
    expect(answered).toBe(false);
    confirm();
    expect(await answer).toBe(true);

    // A write that resolves at once is true; a refused one (rejected, or thrown at the call) is false, logged and never thrown.
    environment(true, { writeText });
    expect(await copyText('x')).toBe(true);
    expect(writeText).toHaveBeenCalledWith('x');
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    environment(true, { writeText: () => Promise.reject(new DOMException('denied', 'NotAllowedError')) });
    expect(await copyText('x')).toBe(false);
    environment(true, { writeText: () => { throw new Error('blocked by policy'); } });
    expect(await copyText('x')).toBe(false);
    expect(warn).toHaveBeenCalledTimes(2);
  });

  it('6.6-2 Copy link writes origin + pathname + #view=crew&agent=<id> and shows Link copied only after the write resolves', async () => {
    let confirm: () => void = () => undefined;
    const confirmed = new Promise<void>((resolve) => { confirm = resolve; });
    const writeText = vi.fn((_text: string) => confirmed);
    environment(true, { writeText });
    render(<AgentProfilePanel />);
    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    const control = copyLinkButton();
    expect(control).not.toBeNull();
    expect(control).toHaveAttribute('title', 'Copy link');
    // The control comes first in the title bar's control group.
    expect(control!.parentElement!.firstElementChild).toBe(control);
    vi.useFakeTimers();

    await act(async () => { fireEvent.click(control!); });
    expect(writeText).toHaveBeenCalledTimes(1);
    expect(writeText.mock.calls[0][0]).toBe(`${window.location.origin}${window.location.pathname}#view=crew&agent=alpha`);
    // The write is still pending: nothing is shown yet.
    expect(screen.queryByText('Link copied')).toBeNull();

    await act(async () => { confirm(); });
    expect(screen.getByText('Link copied')).toHaveAttribute('role', 'status');
    expect(roomLinkField()).toBeNull();

    act(() => { vi.advanceTimersByTime(1499); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.queryByText('Link copied')).toBeNull();

    // A second click restarts the 1.5 s: the first click's timer must not clear the second click's status.
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1000); });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(writeText).toHaveBeenCalledTimes(3);
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1000); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(499); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.queryByText('Link copied')).toBeNull();

    // Leaving the room discards the status: coming back before the 1.5 s are up does not show it again.
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    openRoom({ kind: 'crew', agentId: BETA });
    expect(screen.getByRole('region', { name: 'Beta' })).toBeInTheDocument();
    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(screen.queryByText('Link copied')).toBeNull();

    // The first room's timer ends with the first room: it must not clear the status of a copy made in the next room.
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    openRoom({ kind: 'crew', agentId: BETA });
    expect(screen.getByRole('region', { name: 'Beta' })).toBeInTheDocument();
    expect(screen.queryByText('Link copied')).toBeNull();
    act(() => { vi.advanceTimersByTime(500); });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1000); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(499); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.queryByText('Link copied')).toBeNull();
  });

  it('6.6-3 a rejected write shows the read-only Room link field, focused and selected, and no Link copied', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const writeText = vi.fn(() => Promise.reject(new DOMException('denied', 'NotAllowedError')));
    environment(true, { writeText });
    render(<AgentProfilePanel />);
    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(roomLinkField()).toBeNull();

    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(writeText).toHaveBeenCalledTimes(1);
    expect(warn).toHaveBeenCalledTimes(1);
    const field = roomLinkField();
    expect(field).not.toBeNull();
    expect(field).toHaveAttribute('readonly');
    expect(field!.value).toBe(expectedLink(ALPHA));
    expect(document.activeElement).toBe(field);
    expect(field!.selectionStart).toBe(0);
    expect(field!.selectionEnd).toBe(field!.value.length);
    expect(screen.getByText('Press Ctrl+C to copy')).toBeInTheDocument();
    expect(screen.queryByText('Link copied')).toBeNull();

    // The link row goes with the room: after leaving it and coming back, neither the field nor its focus returns.
    act(() => { useStore.getState().closeAgentProfile(); });
    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(roomLinkField()).toBeNull();
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(roomLinkField()).not.toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Dismiss room link' }));
    expect(roomLinkField()).toBeNull();
    expect(screen.queryByText('Press Ctrl+C to copy')).toBeNull();
  });

  // AD-1308 S3d (P1, S3d-D6, F63): every open room has a link, so a group room has the control too; 6.5-1 of AgentProfilePanel.roomLink.ad1308s3d.test.tsx pins the link itself.
  it('6.6-4 a group room has a Copy link control (S3d)', () => {
    const thread: AD791aChatThreadView = {
      id: 'g1', title: '', participants: ['captain', ALPHA, BETA], created_at: 0, last_active_at: 0, metadata: {},
    };
    useStore.setState({ chatThreads: new Map([['g1', thread]]) });
    render(<AgentProfilePanel />);
    // The same host as a 1:1 room has the control; the group room has one of its own.
    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(copyLinkButton()).not.toBeNull();
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(screen.queryByRole('region')).toBeNull();

    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    expect(copyLinkButton()).not.toBeNull();
    expect(screen.getByRole('button', { name: 'Close profile' })).toBeInTheDocument();
  });

  // AD-1308 S3b (F61): the id is linkable; 6.6 (3b) keeps the hidden-control case with an id that fails the link rule.
  it('6.6-5 an agent id containing desktop has a Copy link control (F61)', () => {
    render(<AgentProfilePanel />);
    openRoom({ kind: 'crew', agentId: DESKTOP });
    expect(useStore.getState().activeProfileAgent).toBe(DESKTOP);
    expect(screen.getByRole('region', { name: 'Desk' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Close profile' })).toBeInTheDocument();
    expect(copyLinkButton()).not.toBeNull();
  });

  it('6.6-6 a Room link field does not survive a move to a group on the same host (another thread, no close in between)', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    environment(true, { writeText: vi.fn(() => Promise.reject(new DOMException('denied', 'NotAllowedError'))) });
    const group: AD791aChatThreadView = {
      id: 'g1', title: '', participants: ['captain', ALPHA, BETA], created_at: 0, last_active_at: 0, metadata: {},
    };
    useStore.setState({ chatThreads: new Map([['g1', group]]) });
    render(<AgentProfilePanel />);

    // The same host, with no close in between (what NewChatModal.onStart does).
    openRoom({ kind: 'crew', agentId: ALPHA });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(roomLinkField()).not.toBeNull();
    expect(document.activeElement).toBe(roomLinkField());
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    // AD-1308 S3d (P2, S3d-D6): the field belongs to the 1:1 and goes with it; the group room has its own Copy link control now.
    expect(copyLinkButton()).not.toBeNull();
    expect(roomLinkField()).toBeNull();
    // The field was the focused element; with its row gone in the same commit, the group room's composer takes the focus.
    expect(screen.getByPlaceholderText('Message...')).toHaveFocus();
  });

  // AD-1308 S3d (P3, S3d-D6): every open room has a link, so a task room has the control too; 6.5-2 of AgentProfilePanel.roomLink.ad1308s3d.test.tsx pins its form.
  it('6.6-8 a task room (one crew participant, task_id set) opened through navigate({ kind: \'room\', hostId, threadId }) has a Copy link to its thread; the same agent opened without an override has one', () => {
    const task: AD791aChatThreadView = {
      id: 'task1', title: '', participants: ['captain', ALPHA], created_at: 0, last_active_at: 0, metadata: {}, task_id: 'job-1',
    };
    useStore.setState({ chatThreads: new Map([['task1', task]]) });
    render(<AgentProfilePanel />);

    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'task1' });
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().activeProfileThreadId).toBe('task1');
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(screen.queryByTestId('group-surface-title')).toBeNull();
    expect(copyLinkButton()).not.toBeNull();

    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    expect(copyLinkButton()).not.toBeNull();
  });

  it('6.6-7 a write from an earlier room, an earlier click, or a closed room that settles late changes nothing and arms no timer', async () => {
    const settles: Array<() => void> = [];
    const writeText = vi.fn((_text: string) => new Promise<void>((resolve) => { settles.push(resolve); }));
    environment(true, { writeText });
    render(<AgentProfilePanel />);
    openRoom({ kind: 'crew', agentId: ALPHA });
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    vi.useFakeTimers();

    // An earlier room: Alpha's write is still pending when Beta's own copy resolves and shows its status.
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    openRoom({ kind: 'crew', agentId: BETA });
    expect(screen.getByRole('region', { name: 'Beta' })).toBeInTheDocument();
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(writeText).toHaveBeenCalledTimes(2);
    await act(async () => { settles[1](); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    const armed = vi.getTimerCount();
    expect(armed).toBeGreaterThan(0);
    await act(async () => { settles[0](); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    expect(vi.getTimerCount()).toBe(armed);
    act(() => { vi.advanceTimersByTime(1499); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.queryByText('Link copied')).toBeNull();
    expect(vi.getTimerCount()).toBe(0);

    // An earlier click: the first click's write settles after the second's.
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(writeText).toHaveBeenCalledTimes(4);
    await act(async () => { settles[3](); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1000); });
    await act(async () => { settles[2](); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(499); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    act(() => { vi.advanceTimersByTime(1); });
    expect(screen.queryByText('Link copied')).toBeNull();
    expect(vi.getTimerCount()).toBe(0);

    // A closed room: the write settles after the room is gone.
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(writeText).toHaveBeenCalledTimes(5);
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(screen.queryByRole('region')).toBeNull();
    expect(vi.getTimerCount()).toBe(0);
    await act(async () => { settles[4](); });
    expect(screen.queryByText('Link copied')).toBeNull();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("6.6-9 no commit shows another room's status", async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const group: AD791aChatThreadView = {
      id: 'g1', title: '', participants: ['captain', ALPHA, BETA], created_at: 0, last_active_at: 0, metadata: {},
    };
    useStore.setState({ chatThreads: new Map([['g1', group]]) });
    const commits: Array<{ room: string; status: boolean }> = [];
    let recording = false;
    // onRender runs after each commit with that commit's DOM in place.
    const onRender = (): void => {
      if (!recording) return;
      const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
      commits.push({
        room: `${activeProfileAgent}:${activeProfileThreadId ?? ''}`,
        status: document.body.textContent!.includes('Link copied') || roomLinkField() !== null,
      });
    };
    // Every commit of the move that is in a room other than the one the status was made in.
    const commitsElsewhere = (madeIn: string, move: () => void): Array<{ room: string; status: boolean }> => {
      commits.length = 0;
      recording = true;
      act(move);
      recording = false;
      return commits.filter((commit) => commit.room !== madeIn);
    };
    const close = (): void => { act(() => { useStore.getState().closeAgentProfile(); }); };
    render(<Profiler id="panel" onRender={onRender}><AgentProfilePanel /></Profiler>);

    // Another host.
    environment(true, { writeText: vi.fn(async () => undefined) });
    openRoom({ kind: 'crew', agentId: ALPHA });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    let elsewhere = commitsElsewhere(`${ALPHA}:`, () => { navigate({ kind: 'crew', agentId: BETA }); });
    expect(elsewhere.length).toBeGreaterThan(0);
    expect(elsewhere.some((commit) => commit.status)).toBe(false);
    close();

    // The same host, another thread, with no close in between.
    environment(true, { writeText: vi.fn(() => Promise.reject(new DOMException('denied', 'NotAllowedError'))) });
    openRoom({ kind: 'crew', agentId: ALPHA });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(roomLinkField()).not.toBeNull();
    elsewhere = commitsElsewhere(`${ALPHA}:`, () => { navigate({ kind: 'room', hostId: ALPHA, threadId: 'g1' }); });
    expect(elsewhere.length).toBeGreaterThan(0);
    expect(elsewhere.some((commit) => commit.status)).toBe(false);
    close();

    // The room closes.
    environment(true, { writeText: vi.fn(async () => undefined) });
    openRoom({ kind: 'crew', agentId: ALPHA });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    expect(screen.getByText('Link copied')).toBeInTheDocument();
    elsewhere = commitsElsewhere(`${ALPHA}:`, () => { useStore.getState().closeAgentProfile(); });
    expect(elsewhere.length).toBeGreaterThan(0);
    expect(elsewhere.some((commit) => commit.status)).toBe(false);
  });

  it('6.6-10 a pending status timer ends with the room', async () => {
    environment(true, { writeText: vi.fn(async () => undefined) });
    render(<AgentProfilePanel />);
    vi.useFakeTimers();
    // The panel arms other timers of its own, so the status timer is told apart by its 1.5 s delay.
    const armed = vi.spyOn(globalThis, 'setTimeout');
    const cleared = vi.spyOn(globalThis, 'clearTimeout');
    const statusTimers = (): unknown[] => armed.mock.calls.flatMap((call, index) => (call[1] === 1500 ? [armed.mock.results[index].value] : []));
    // Copies in the open room and returns the id of the status timer that copy armed, still pending.
    const copyArmingTimer = async (): Promise<unknown> => {
      const before = statusTimers().length;
      await act(async () => { fireEvent.click(copyLinkButton()!); });
      expect(screen.getByText('Link copied')).toBeInTheDocument();
      const added = statusTimers().slice(before);
      expect(added).toHaveLength(1);
      expect(cleared).not.toHaveBeenCalledWith(added[0]);
      return added[0];
    };
    try {
      // Moving to another room.
      openRoom({ kind: 'crew', agentId: ALPHA });
      expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
      const alphaTimer = await copyArmingTimer();
      openRoom({ kind: 'crew', agentId: BETA });
      expect(screen.getByRole('region', { name: 'Beta' })).toBeInTheDocument();
      expect(cleared).toHaveBeenCalledWith(alphaTimer);

      // Closing the room.
      const betaTimer = await copyArmingTimer();
      act(() => { useStore.getState().closeAgentProfile(); });
      expect(screen.queryByRole('region')).toBeNull();
      expect(cleared).toHaveBeenCalledWith(betaTimer);
    } finally {
      armed.mockRestore();
      cleared.mockRestore();
    }
  });
});
