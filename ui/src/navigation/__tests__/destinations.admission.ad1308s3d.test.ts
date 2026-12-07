/* ProbOS HXI — admission of a room reference (AD-1308 slice 3d, 6.4)
 *
 * F65: a room reference whose ids are outside the id domain (1 to 256 characters, no control character) is refused as
 * `invalid` and calls nothing, in both presenters. The fake store is slice 1's (destinations.ad1308.test.ts): a
 * recording store with no setState. The shell's case runs on the REAL store, which it must not write. Case 6.4-5 runs
 * the real AgentProfilePanel on the real store (createElement: this file is not a .tsx), with the heavy parts stubbed as
 * AgentProfilePanel.copyLink.ad1308s2.test.tsx stubs them.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { createElement } from 'react';
import { afterEach, beforeEach, describe, it, expect, vi } from 'vitest';

import { AgentProfilePanel } from '../../components/profile/AgentProfilePanel';
import { createShellPresenter, presentInConversationShell, type ConversationShellDeps } from '../conversationShell';
import { openDestination, type DestinationDeps, type DestinationOutcome, type DestinationRef } from '../destinations';
import { navigate } from '../navigate';
import type { Agent } from '../../store/types';
import { resetLessonsStoreForTests } from '../../store/useLessonsStore';
import { useStore } from '../../store/useStore';

vi.mock('../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../audio/voice')>()),
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
}));
vi.mock('../../audio/speechInput', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../audio/speechInput')>()),
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
}));
vi.mock('../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: vi.fn(), speakingAgentId: null }),
}));
vi.mock('../../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));
vi.mock('../../components/profile/MeetingView', async () => {
  const { createElement: element } = await import('react');
  return { MeetingView: () => element('div', { 'data-testid': 'meeting-view-stub' }) };
});
vi.mock('../../components/workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => null }));
vi.mock('@react-three/fiber', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@react-three/fiber')>()),
  Canvas: () => null,
}));
vi.mock('@react-three/drei', () => ({ OrbitControls: () => null }));
vi.mock('../../components/profile/CrewVRM', () => ({ CrewVRM: () => null }));
vi.mock('../../components/profile/ParametricAvatar', () => ({ ParametricAvatar: () => null }));
vi.mock('../../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../../components/profile/ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../../components/profile/ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../../components/profile/ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../../components/profile/ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../../components/profile/ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../../components/profile/SelfImageTab', () => ({ SelfImageTab: () => null }));

function mkAgent(id: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign: id,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
  };
}

function makeFakes() {
  const actions = { openAgentProfile: vi.fn(), openGroupChatThread: vi.fn(), openWardRoom: vi.fn() };
  const state = { agents: new Map<string, Agent>([['a1', mkAgent('a1')]]), ...actions };
  const deps = { store: { getState: () => state, subscribe: vi.fn() } } as unknown as DestinationDeps;
  return { deps, ...actions };
}

type Fakes = ReturnType<typeof makeFakes>;

function expectNothingCalled(fakes: Fakes, label?: string): void {
  expect(fakes.openGroupChatThread, label).not.toHaveBeenCalled();
  expect(fakes.openAgentProfile, label).not.toHaveBeenCalled();
  expect(fakes.openWardRoom, label).not.toHaveBeenCalled();
}

describe('openDestination admits a room only inside the id domain', () => {
  it("6.4-1 F65: a room with threadId '' is invalid and calls nothing", () => {
    const fakes = makeFakes();
    expect(openDestination({ kind: 'room', hostId: 'a1', threadId: '' }, fakes.deps)).toBe('invalid');
    expectNothingCalled(fakes);

    // The premise: the same fakes open a room with a thread id, so the silence above is the refusal.
    expect(openDestination({ kind: 'room', hostId: 'a1', threadId: 't1' }, fakes.deps)).toBe('opened');
    expect(fakes.openGroupChatThread.mock.calls).toEqual([['a1', 't1']]);
  });

  it("6.4-2 a room with hostId '' is invalid and calls nothing", () => {
    const fakes = makeFakes();
    expect(openDestination({ kind: 'room', hostId: '', threadId: 't1' }, fakes.deps)).toBe('invalid');
    expectNothingCalled(fakes);

    expect(openDestination({ kind: 'room', hostId: 'a1', threadId: 't1' }, fakes.deps)).toBe('opened');
    expect(fakes.openGroupChatThread.mock.calls).toEqual([['a1', 't1']]);
  });

  it('6.4-3 a control character or 257 characters in either id is invalid; exactly 256 opens', () => {
    const outside = ['a\u0000b', 'a\nb', 'a\tb', 'a\u001fb', 'a\u007fb', 'a'.repeat(257)];
    for (const id of outside) {
      const label = JSON.stringify(id).slice(0, 24);
      const asThread = makeFakes();
      expect(openDestination({ kind: 'room', hostId: 'a1', threadId: id }, asThread.deps), `thread ${label}`).toBe('invalid');
      expectNothingCalled(asThread, `thread ${label}`);
      const asHost = makeFakes();
      expect(openDestination({ kind: 'room', hostId: id, threadId: 't1' }, asHost.deps), `host ${label}`).toBe('invalid');
      expectNothingCalled(asHost, `host ${label}`);
    }

    // The edges of the domain open: 256 characters in either id, and the first character after the control range.
    const widest = 'w'.repeat(256);
    const edge = makeFakes();
    expect(openDestination({ kind: 'room', hostId: 'a1', threadId: widest }, edge.deps)).toBe('opened');
    expect(openDestination({ kind: 'room', hostId: widest, threadId: 't1' }, edge.deps)).toBe('opened');
    expect(openDestination({ kind: 'room', hostId: 'a b', threadId: 't 1' }, edge.deps)).toBe('opened');
    expect(edge.openGroupChatThread.mock.calls).toEqual([['a1', widest], [widest, 't1'], ['a b', 't 1']]);
  });

  it("6.4-4 every producer's ids are admitted: a 32-hex uuid, system-main-chat, a 128-character Work Board id and a 256-character notification id", () => {
    const producers: ReadonlyArray<readonly [string, string, string]> = [
      ['a server-minted uuid', 'a1', '0123456789abcdef0123456789abcdef'],
      ['the main-chat sentinel', 'a1', 'system-main-chat'],
      ['a 128-character Work Board id', 'a1', 'w'.repeat(128)],
      ['a 256-character notification id', 'a1', 'n'.repeat(256)],
      ['a 128-character agent id as the host', 'h'.repeat(128), 'g1'],
    ];
    for (const [label, hostId, threadId] of producers) {
      const fakes = makeFakes();
      expect(openDestination({ kind: 'room', hostId, threadId }, fakes.deps), label).toBe('opened');
      expect(fakes.openGroupChatThread.mock.calls, label).toEqual([[hostId, threadId]]);
      expect(fakes.openAgentProfile, label).not.toHaveBeenCalled();
      expect(fakes.openWardRoom, label).not.toHaveBeenCalled();
    }
  });
});

describe('presentInConversationShell admits a room only inside the id domain', () => {
  it("6.4-6 presentInConversationShell refuses a room with threadId '' as invalid and selects nothing", () => {
    const select = vi.fn<(threadId: string) => void>();
    const read = vi.fn<NonNullable<ConversationShellDeps['getOrCreateAgentThread']>>();
    const shell: ConversationShellDeps = { store: useStore, select, getOrCreateAgentThread: read };
    const changes = vi.fn();
    const unsubscribe = useStore.subscribe(changes);
    try {
      const refused: DestinationRef[] = [
        { kind: 'room', hostId: 'alpha', threadId: '' },
        { kind: 'room', hostId: '', threadId: 'room-ab' },
        { kind: 'room', hostId: 'alpha', threadId: 'a'.repeat(257) },
        { kind: 'room', hostId: 'a'.repeat(257), threadId: 'room-ab' },
        { kind: 'room', hostId: 'alpha', threadId: 'room\u0000ab' },
        { kind: 'room', hostId: 'al\u007fpha', threadId: 'room-ab' },
      ];
      for (const ref of refused) {
        expect(presentInConversationShell(ref, shell), JSON.stringify(ref).slice(0, 48)).toBe('invalid');
      }
      // The shell's presenter answers the same, whether it presents at once or through a deferred presenter.
      const presenter = createShellPresenter(shell);
      expect(presenter.present(refused[0])).toBe('invalid');
      expect(presenter.deferred()(refused[0])).toBe('invalid');
      expect(select).not.toHaveBeenCalled();
      expect(read).not.toHaveBeenCalled();
      expect(changes).not.toHaveBeenCalled();

      // The premise: the same shell selects a room inside the domain, up to 256 characters.
      const widest = 'r'.repeat(256);
      expect(presentInConversationShell({ kind: 'room', hostId: 'alpha', threadId: widest }, shell)).toBe('opened');
      expect(select.mock.calls).toEqual([[widest]]);
    } finally {
      unsubscribe();
    }
  });
});

// What 6.4-5 replaces, put back exactly afterwards (jsdom defines neither).
const ORIGINAL_SECURE = Object.getOwnPropertyDescriptor(window, 'isSecureContext');
const ORIGINAL_CLIPBOARD = Object.getOwnPropertyDescriptor(navigator, 'clipboard');

function restoreProperty(target: object, key: string, original: PropertyDescriptor | undefined): void {
  if (original) Object.defineProperty(target, key, original);
  else delete (target as Record<string, unknown>)[key];
}

describe('the quarters refuse a room with an empty thread id (F65)', () => {
  let storageBefore: Array<[string, string]>;

  beforeEach(() => {
    storageBefore = [];
    for (let index = 0; index < localStorage.length; index += 1) {
      const key = localStorage.key(index);
      if (key !== null) storageBefore.push([key, localStorage.getItem(key) ?? '']);
    }
    localStorage.clear();
    resetLessonsStoreForTests();
    useStore.setState({
      activeProfileAgent: null,
      activeProfileThreadId: null,
      notificationNavigation: null,
      profilePanelPos: { x: 100, y: 100 },
      pinnedAgent: null,
      agentConversations: new Map(),
      agents: new Map([['alpha', { ...mkAgent('alpha'), callsign: 'Alpha' }]]),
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
    restoreProperty(window, 'isSecureContext', ORIGINAL_SECURE);
    restoreProperty(navigator, 'clipboard', ORIGINAL_CLIPBOARD);
    vi.restoreAllMocks();
    useStore.setState(useStore.getInitialState(), true);
    localStorage.clear();
    for (const [key, value] of storageBefore) localStorage.setItem(key, value);
  });

  it("6.4-5 F65 in the quarters: with a manual Room link row in Alpha's 1:1, navigate to { room, alpha, '' } answers invalid, the store does not change, and the row and Copy link stay", async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true, writable: true });
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: vi.fn(() => Promise.reject(new DOMException('denied', 'NotAllowedError'))) },
      configurable: true,
      writable: true,
    });
    const copyLinkButton = () => screen.queryByRole('button', { name: 'Copy link to this room' });
    const roomLinkField = () => screen.queryByRole('textbox', { name: 'Room link' }) as HTMLInputElement | null;
    const link = `${window.location.origin}${window.location.pathname}#view=crew&agent=alpha`;

    render(createElement(AgentProfilePanel));
    act(() => { navigate({ kind: 'crew', agentId: 'alpha' }); });
    await act(async () => { fireEvent.click(copyLinkButton()!); });
    await act(async () => { await new Promise<void>((resolve) => setTimeout(resolve, 0)); });
    // The premise: Alpha's 1:1 is open and its manual Room link row is showing, so what follows has a row to lose.
    expect(screen.getByRole('region', { name: 'Alpha' })).toBeInTheDocument();
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    expect(roomLinkField()).not.toBeNull();
    expect(roomLinkField()!.value).toBe(link);
    expect(copyLinkButton()).not.toBeNull();

    const before = useStore.getState();
    const changes = vi.fn();
    const unsubscribe = useStore.subscribe(changes);
    let outcome: DestinationOutcome | undefined;
    try {
      act(() => { outcome = navigate({ kind: 'room', hostId: 'alpha', threadId: '' }); });
    } finally {
      unsubscribe();
    }
    expect(outcome).toBe('invalid');
    // Nothing was written: the store is the same object, and the 1:1 keeps its row and its control.
    expect(changes).not.toHaveBeenCalled();
    expect(useStore.getState()).toBe(before);
    expect(useStore.getState().activeProfileAgent).toBe('alpha');
    expect(useStore.getState().activeProfileThreadId).toBeNull();
    expect(roomLinkField()).not.toBeNull();
    expect(roomLinkField()!.value).toBe(link);
    expect(copyLinkButton()).not.toBeNull();

    // The control: the same call with a thread id opens that room, so the refusal above is admission's.
    act(() => { expect(navigate({ kind: 'room', hostId: 'alpha', threadId: 't1' })).toBe('opened'); });
    expect(useStore.getState().activeProfileThreadId).toBe('t1');
    await act(async () => { await new Promise<void>((resolve) => setTimeout(resolve, 0)); });
  });
});
