/* ProbOS HXI — Copy link for every open room (AD-1308 slice 3d, 6.5)
 *
 * A 1:1 without a thread override is linked by its agent; any other room (a group, a task room, a 1:1 opened from
 * Conversations) is linked by its thread. The harness is AgentProfilePanel.copyLink.ad1308s2.test.tsx's and the 3b
 * one's: the real panel and the real stores, with only the tabs the cases do not drive and the heavy parts stubbed.
 * Each case asserts its premise first: the room the panel shows is the room the case opened.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { navigate } from '../../../navigation/navigate';
import type { Agent } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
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
// One character past the 128 that the link rule allows.
const OVERLONG = 'g'.repeat(129);

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function thread(id: string, participants: string[], extra: Partial<AD791aChatThreadView> = {}): AD791aChatThreadView {
  return { id, title: '', participants, created_at: 0, last_active_at: 0, metadata: {}, ...extra };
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

function seedStore(threads: AD791aChatThreadView[] = []): void {
  localStorage.clear();
  resetLessonsStoreForTests();
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    profilePanelPos: { x: 100, y: 100 },
    pinnedAgent: null,
    agentConversations: new Map(),
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [BETA, agent(BETA, 'Beta')]]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(threads.map((t): [string, AD791aChatThreadView] => [t.id, t])),
  });
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => String(url) === '/api/config/avatars-enabled'
    ? new Response(JSON.stringify({ enabled: false }))
    : new Response('{}', { status: 404 })));
}

const base = (): string => `${window.location.origin}${window.location.pathname}`;
const roomForm = (threadId: string): string => `${base()}#view=room&thread=${encodeURIComponent(threadId)}`;
const crewForm = (agentId: string): string => `${base()}#view=crew&agent=${encodeURIComponent(agentId)}`;
const copyLinkButton = () => screen.queryByRole('button', { name: 'Copy link to this room' });
const roomLinkField = () => screen.queryByRole('textbox', { name: 'Room link' }) as HTMLInputElement | null;

function openRoom(ref: Parameters<typeof navigate>[0]): void {
  act(() => { navigate(ref); });
}

/** A clipboard that takes the write, and the spy that sees what was written. */
function workingClipboard() {
  const writeText = vi.fn<(text: string) => Promise<void>>().mockResolvedValue(undefined);
  environment(true, { writeText });
  return writeText;
}

/** A clipboard that refuses the write, so the panel falls back to the Room link field. */
function refusingClipboard() {
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
  const writeText = vi.fn<(text: string) => Promise<void>>(() => Promise.reject(new DOMException('denied', 'NotAllowedError')));
  environment(true, { writeText });
  return writeText;
}

beforeEach(() => {
  storageBefore = snapshotStorage();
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
  useStore.setState(useStore.getInitialState(), true);
  restoreStorage(storageBefore);
});

describe('Copy link for every open room (AD-1308 S3d)', () => {
  it('6.5-1 a group room has Copy link, and it writes origin + pathname + #view=room&thread=g1 and shows Link copied', async () => {
    const writeText = workingClipboard();
    seedStore([thread('g1', ['captain', ALPHA, BETA])]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    // The premise: the panel shows the group room, with its own title bar control.
    expect(useStore.getState().activeProfileThreadId).toBe('g1');
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    const control = copyLinkButton();
    expect(control).not.toBeNull();

    await act(async () => { fireEvent.click(control!); });
    expect(writeText).toHaveBeenCalledTimes(1);
    expect(writeText.mock.calls[0][0]).toBe(`${window.location.origin}${window.location.pathname}#view=room&thread=g1`);
    expect(screen.getByText('Link copied')).toHaveAttribute('role', 'status');
    expect(roomLinkField()).toBeNull();
  });

  it('6.5-2 a task room (one crew participant, task_id) has Copy link to its thread', async () => {
    const writeText = workingClipboard();
    seedStore([thread('task1', ['captain', ALPHA], { task_id: 'job-1' })]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'task1' });
    // The premise: the host's own room opened on the task's thread, not a group surface.
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().activeProfileThreadId).toBe('task1');
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(screen.queryByTestId('group-surface-title')).toBeNull();
    const control = copyLinkButton();
    expect(control).not.toBeNull();

    await act(async () => { fireEvent.click(control!); });
    expect(writeText.mock.calls).toEqual([[roomForm('task1')]]);
    expect(screen.getByText('Link copied')).toBeInTheDocument();
  });

  it('6.5-3 F63: a 1:1 opened with its own thread as the override has the room form, naming that thread', async () => {
    const writeText = workingClipboard();
    seedStore([thread('alpha-dm', [ALPHA])]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'alpha-dm' });
    // The premise: Alpha's 1:1 is open with a thread override, as Conversations opens it.
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().activeProfileThreadId).toBe('alpha-dm');
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(screen.queryByTestId('group-surface-title')).toBeNull();
    const control = copyLinkButton();
    expect(control).not.toBeNull();

    await act(async () => { fireEvent.click(control!); });
    expect(writeText.mock.calls).toEqual([[roomForm('alpha-dm')]]);
    const written = writeText.mock.calls[0][0];
    expect(written).not.toContain('view=crew');
    expect(written).not.toContain('agent=');
  });

  it('6.5-4 a 1:1 without an override keeps the crew form', async () => {
    const writeText = workingClipboard();
    seedStore([thread('g1', ['captain', ALPHA, BETA])]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'crew', agentId: ALPHA });
    // The premise: the same host's room is open with no thread override.
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    const control = copyLinkButton();
    expect(control).not.toBeNull();

    await act(async () => { fireEvent.click(control!); });
    expect(writeText.mock.calls).toEqual([[crewForm(ALPHA)]]);
    expect(writeText.mock.calls[0][0]).not.toContain('view=room');
    expect(writeText.mock.calls[0][0]).not.toContain('thread=');
  });

  it('6.5-5 a room whose thread id has 129 characters has no Copy link', () => {
    seedStore([thread('g1', ['captain', ALPHA, BETA]), thread(OVERLONG, ['captain', ALPHA, BETA])]);
    render(<AgentProfilePanel />);
    // The premise: a group room with a well-formed id has the control in the same panel, so the absence below is the id's doing.
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    expect(copyLinkButton()).not.toBeNull();
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(screen.queryByRole('region')).toBeNull();

    // The room opens (the id is inside the admission domain), but the address cannot carry its id.
    openRoom({ kind: 'room', hostId: ALPHA, threadId: OVERLONG });
    expect(useStore.getState().activeProfileThreadId).toBe(OVERLONG);
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    expect(screen.getByRole('button', { name: 'Close profile' })).toBeInTheDocument();
    expect(copyLinkButton()).toBeNull();
    expect(roomLinkField()).toBeNull();
  });

  it("6.5-6 moving from Alpha's 1:1 with a manual Room link row to a group on the same host removes the row and shows the group's control", async () => {
    refusingClipboard();
    seedStore([thread('g1', ['captain', ALPHA, BETA])]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'crew', agentId: ALPHA });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    // The premise: the 1:1 shows the manual row, holding its own link.
    expect(roomLinkField()).not.toBeNull();
    expect(roomLinkField()!.value).toBe(crewForm(ALPHA));
    expect(screen.getByText('Press Ctrl+C to copy')).toBeInTheDocument();

    // The same host, with no close in between (what NewChatModal.onStart does).
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
    expect(useStore.getState().activeProfileThreadId).toBe('g1');
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    expect(roomLinkField()).toBeNull();
    expect(screen.queryByText('Press Ctrl+C to copy')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Dismiss room link' })).toBeNull();
    expect(screen.queryByText('Link copied')).toBeNull();
    expect(copyLinkButton()).not.toBeNull();
  });

  it('6.5-7 a refused write in a group room shows the Room link field holding the room form', async () => {
    const writeText = refusingClipboard();
    seedStore([thread('g1', ['captain', ALPHA, BETA])]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    // The premise: the group room is open, and no field is showing yet.
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    expect(roomLinkField()).toBeNull();
    const control = copyLinkButton();
    expect(control).not.toBeNull();

    await act(async () => { fireEvent.click(control!); });
    expect(writeText).toHaveBeenCalledTimes(1);
    const field = roomLinkField();
    expect(field).not.toBeNull();
    expect(field).toHaveAttribute('readonly');
    expect(field!.value).toBe(roomForm('g1'));
    expect(document.activeElement).toBe(field);
    expect(field!.selectionStart).toBe(0);
    expect(field!.selectionEnd).toBe(field!.value.length);
    expect(screen.getByText('Press Ctrl+C to copy')).toBeInTheDocument();
    expect(screen.queryByText('Link copied')).toBeNull();
  });

  it("6.5-8 in a group room the control is first in the title bar's control group and is named Copy link to this room", () => {
    seedStore([thread('g1', ['captain', ALPHA, BETA])]);
    render(<AgentProfilePanel />);
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    // The premise: the group room's title bar is on screen, with its Close control.
    expect(screen.getByTestId('group-surface-title')).toHaveTextContent('Alpha, Beta');
    const close = screen.getByRole('button', { name: 'Close profile' });

    const control = screen.getByRole('button', { name: 'Copy link to this room' });
    expect(control).toHaveAttribute('title', 'Copy link');
    expect(control.parentElement!.firstElementChild).toBe(control);
    expect(control.parentElement).toContainElement(close);
  });
});
