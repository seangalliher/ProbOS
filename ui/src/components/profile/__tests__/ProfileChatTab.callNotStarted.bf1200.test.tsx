/** BF-1200 (#2034 F471): a Start that the vessel does not confirm starts no camera, asks for no greeting and says so beside the Call button.
 * The chat, the call menu, the stores and the thread requests are real. The voice, the camera and the call view are replaced.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RecordedCall, type RouteHandler, type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { applyCallLiveNotice } from '../../../store/callLiveSync';
import type { Agent } from '../../../store/types';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { ProfileChatTab } from '../ProfileChatTab';

const mocks = vi.hoisted(() => ({ speakResponse: vi.fn(), startCameraStream: vi.fn(), stopCameraStream: vi.fn() }));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: () => undefined,
  onSpeechEvent: () => () => {},
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
}));
vi.mock('../../../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false }));
vi.mock('../../../audio/useMeetingVoice', () => ({ useMeetingVoice: () => ({ speakReplies: () => undefined, speakingAgentId: null }) }));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: mocks.startCameraStream, stopCameraStream: mocks.stopCameraStream,
}));
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));

const X = 'bf1200-x';
const Y = 'bf1200-y';
const T_X = 'bf1200-thread-x';
const T_X2 = 'bf1200-thread-x2';
const NOTE = 'The vessel did not confirm the call. Press Call to try again.';
const GREETING = 'Hello, Captain.';
const PATCH = `PATCH /api/threads/${T_X}`;
const MAKE_X = `POST /api/agent/${X}/thread`;
const CHAT_X = `POST /api/agent/${X}/chat`;

type Kind = 'Video' | 'Audio';
type Failure = '503' | 'null' | 'no answer' | 'no flag';

function mkAgent(id: string): Agent {
  return {
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

function mkThread(id: string, isLive: boolean): AD791aChatThreadView {
  return {
    id, title: id, participants: ['captain', X], created_at: 1, last_active_at: 1,
    metadata: { ...(id === T_X ? { is_default: true } : {}), ...(isLive ? { meeting_active: true } : {}) },
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const FAILING: Record<Failure, RouteHandler> = {
  '503': REFUSED,
  null: { body: null },
  // The request fails at once, as when the vessel cannot be reached. A request that never ends is not covered: it has no deadline.
  'no answer': () => Promise.reject(new TypeError('Failed to fetch')),
  'no flag': { body: mkThread(T_X, false) },
};

/** The threads whose call is live at the vessel. */
let live = new Set<string>();
let routes: InstalledRoutes | undefined;

const confirmed = (): RouteSpec => {
  live.add(T_X);
  return { body: mkThread(T_X, true) };
};
const installed = (): InstalledRoutes => {
  if (routes === undefined) throw new Error('no routes installed');
  return routes;
};
const callsTo = (key: string): RecordedCall[] => installed().callsTo(key);
const spoken = (): string[] => mocks.speakResponse.mock.calls.map((call) => String(call[0]));

function agentRoutes(id: string): Record<string, RouteHandler> {
  return {
    [`GET /api/agent/${id}/chat/history`]: { body: { memories: [] } },
    [`GET /api/agent/${id}/profile`]: { body: { voiceProfile: null } },
  };
}

function threadRoutes(id: string): Record<string, RouteHandler> {
  return {
    [`GET /api/threads/${id}`]: () => ({ body: mkThread(id, live.has(id)) }),
    [`GET /api/threads/${id}/messages`]: { body: { thread_id: id, messages: [] } },
  };
}

function reset(): void {
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
}

/** X and Y are crew. With `withThread`, X's chat already has its thread. */
function seed(withThread: boolean): void {
  useStore.setState({
    agents: new Map([[X, mkAgent(X)], [Y, mkAgent(Y)]]),
    chatThreads: new Map(withThread ? [[T_X, mkThread(T_X, false)], [T_X2, mkThread(T_X2, false)]] : []),
    threadIdByAgent: new Map(withThread ? [[X, T_X]] : []),
  });
}

async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 12; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function open(): Promise<(agentId: string) => Promise<void>> {
  const view = render(<ProfileChatTab agentId={X} />);
  await pass();
  expectNoNote();
  return async (agentId: string) => {
    view.rerender(<ProfileChatTab agentId={agentId} />);
    await pass();
  };
}

async function press(kind: Kind): Promise<void> {
  fireEvent.click(screen.getByTestId('call-start'));
  fireEvent.click(screen.getByTestId(kind === 'Video' ? 'call-video' : 'call-audio'));
  await pass();
}

/** What another tab of this browser says about X's call. */
function otherTabSays(isLive: boolean): void {
  if (isLive) live.add(T_X);
  else live.delete(T_X);
  act(() => { applyCallLiveNotice({ threadId: T_X, live: isLive }); });
}

/** The note stands first in the bar, before the Call button. */
function expectNote(): void {
  const note = screen.getByTestId('call-start-note');
  expect(note.textContent).toBe(NOTE);
  expect(note).toHaveAttribute('role', 'alert');
  expect(screen.getByTestId('chat-call-bar').firstElementChild).toBe(note);
}

function expectNoNote(): void {
  expect(screen.queryByTestId('call-start-note')).toBeNull();
}

function expectNothingStarted(): void {
  expect(mocks.startCameraStream, 'the camera').not.toHaveBeenCalled();
  expect(callsTo(CHAT_X), 'the greeting request').toHaveLength(0);
  expect(spoken()).toEqual([]);
}

beforeEach(() => {
  live = new Set();
  vi.clearAllMocks();
  vi.useFakeTimers();
  reset();
  routes = installRoutes({
    'GET /api/voice/health': { body: { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true } },
    'GET /api/config': { body: { config: {}, section_count: 0, sections: [] } },
    ...agentRoutes(X),
    ...agentRoutes(Y),
    ...threadRoutes(T_X),
    ...threadRoutes(T_X2),
    [MAKE_X]: REFUSED,
    [PATCH]: REFUSED,
    [CHAT_X]: { body: { response: GREETING, thread_id: T_X } },
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  reset();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1200: a Start that the vessel does not confirm', () => {
  it.each([
    ['Video 503', 'Video', '503'],
    ['Audio 503', 'Audio', '503'],
    ['Video null', 'Video', 'null'],
    ['Audio no answer', 'Audio', 'no answer'],
    ['Video no flag', 'Video', 'no flag'],
  ] as const)('R-1 [%s] starts no camera and no greeting, and says so', async (_label, kind, failure) => {
    seed(true);
    installed().route(PATCH, FAILING[failure]);
    await open();
    await press(kind);
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);

    expectNothingStarted();
    expectNote();
    expect(screen.queryByTestId('meeting-view-stub')).toBeNull();
    expect(screen.getByTestId('call-start')).toBeEnabled();
  });

  it('T-1 says so when no thread is obtained, and when the new thread does not take the call', async () => {
    seed(false);
    await open();
    await press('Audio');
    expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
    expect(callsTo(PATCH), 'premise: no call was written').toHaveLength(0);
    expectNote();

    installed().route(MAKE_X, { body: mkThread(T_X, false) });
    await press('Video');
    expect(callsTo(MAKE_X)).toHaveLength(2);
    expect(callsTo(PATCH)).toHaveLength(1);
    expectNothingStarted();
    expectNote();

    installed().route(PATCH, confirmed);
    await press('Video');
    expect(callsTo(MAKE_X)).toHaveLength(2);
    expectNoNote();
    expect(screen.getByTestId('meeting-view-stub')).toBeInTheDocument();
    expect(mocks.startCameraStream).toHaveBeenCalledTimes(1);
    expect(callsTo(CHAT_X)).toHaveLength(1);
  });

  it('C-1 goes at the next press, and comes back if that one fails too', async () => {
    seed(true);
    await open();
    await press('Audio');
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);
    expectNote();

    let answer: () => void = () => {};
    const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(REFUSED); }; });
    installed().route(PATCH, () => held);
    try {
      await press('Audio');
      expect(callsTo(PATCH), 'premise: the second Start is waiting').toHaveLength(2);
      expect(screen.getByTestId('call-start')).toBeDisabled();
      expectNoNote();
    } finally {
      answer();
      await pass();
    }
    expectNote();
  });

  it('L-1 goes when another tab makes the call live, and stays away when that call ends', async () => {
    seed(true);
    await open();
    await press('Video');
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);
    expectNote();

    otherTabSays(true);
    await pass();
    expect(screen.getByTestId('meeting-view-stub'), 'premise: the call is live here').toBeInTheDocument();
    expectNoNote();

    otherTabSays(false);
    await pass();
    expect(screen.queryByTestId('meeting-view-stub'), 'premise: the call has ended').toBeNull();
    expectNoNote();
  });

  it('L-2 says nothing when the call is live by the time the write fails', async () => {
    seed(true);
    let answer: () => void = () => {};
    const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(REFUSED); }; });
    installed().route(PATCH, () => held);
    try {
      await open();
      await press('Video');
      expect(callsTo(PATCH), 'premise: the Start is waiting').toHaveLength(1);
      otherTabSays(true);
    } finally {
      answer();
      await pass();
    }
    expect(screen.getByTestId('meeting-view-stub'), 'premise: the call is live here').toBeInTheDocument();
    expectNothingStarted();
    expectNoNote();
  });

  it('S-1 belongs to the crew member it was pressed for', async () => {
    seed(false);
    const show = await open();
    await press('Audio');
    expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
    expectNote();

    await show(Y);
    expect(screen.getByTestId('call-start'), 'premise: Y can be called').toBeEnabled();
    expectNoNote();

    await show(X);
    expectNote();
  });

  it('S-2 belongs to the thread it was pressed in', async () => {
    seed(true);
    await open();
    await press('Audio');
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);
    expectNote();

    act(() => { useStore.setState({ activeProfileThreadId: T_X2 }); });
    await pass();
    expect(callsTo(`GET /api/threads/${T_X2}/messages`), 'premise: the other thread is open').not.toHaveLength(0);
    expect(screen.getByTestId('call-start'), 'premise: it can be called').toBeEnabled();
    expectNoNote();

    act(() => { useStore.setState({ activeProfileThreadId: null }); });
    await pass();
    expectNote();
  });

  it.each(['Video', 'Audio'] as const)('K-1 [%s] a confirmed Start runs as before', async (kind) => {
    seed(true);
    installed().route(PATCH, confirmed);
    await open();
    await press(kind);
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);

    expect(screen.getByTestId('meeting-view-stub')).toBeInTheDocument();
    expect(mocks.startCameraStream).toHaveBeenCalledTimes(kind === 'Video' ? 1 : 0);
    expect(callsTo(CHAT_X).map((call) => call.body)).toEqual([
      { message: expect.any(String), system_trigger: true, thread_id: T_X },
    ]);
    expect(spoken()).toContain(GREETING);
    expectNoNote();
  });
});
