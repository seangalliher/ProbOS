/** BF-1200 (#2034 F471): a Start that the vessel does not confirm starts no camera, asks for no greeting and says so beside the Call button.
 * BF-1213 (#2034 F500): an End that the vessel does not confirm says so beside the End call button, and still stops the camera.
 * BF-1218 (#2034 F502): a Start or an End that gets no answer by the deadline counts as not confirmed. An End stops the camera at the press.
 * The chat, the call menu, the stores and the thread requests are real. Replaced: the voice, the speech input, the meeting
 * voice, the camera, the call view, the clock and `fetch` (`ad1378Routes`; `hold` keeps one of its answers back).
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
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';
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
const NOTES = {
  start: 'The vessel did not confirm the call. Press Call to try again.',
  end: 'The vessel did not confirm the end of the call. Press End call to try again.',
} as const;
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

/** `ChatThread.to_dict` (`src/probos/threads/__init__.py:180-196`): a Start sets both call keys, an End takes both out. */
function mkThread(id: string, isLive: boolean): AD791aChatThreadView {
  return {
    id, title: id, participants: ['captain', X], project_id: null, task_id: null, pinned: false, archived: false,
    personality_override: null, workspace_root: null, created_at: 1, last_active_at: 1, preprompt: null, model: null,
    metadata: {
      ...(id === T_X ? { is_default: true } : {}),
      ...(isLive ? { meeting_active: true, meeting_started_after: 0 } : {}),
    },
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const FAILING: Record<Failure, RouteHandler> = {
  '503': REFUSED,
  null: { body: null },
  // The request fails at once, as when the vessel cannot be reached. A request that gets no answer: N-1 to N-7.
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
function expectNote(kind: keyof typeof NOTES = 'start'): void {
  const note = screen.getByTestId(`call-${kind}-note`);
  expect(note.textContent).toBe(NOTES[kind]);
  expect(note).toHaveAttribute('role', 'alert');
  expect(screen.getByTestId('chat-call-bar').firstElementChild).toBe(note);
}

function expectNoNote(): void {
  expect(screen.queryByTestId(/^call-(start|end)-note$/)).toBeNull();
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
    'GET /api/voice/health': { body: { primary_stt: 'browser', engine: 'browser', backend_available: false, healthy: true, model: null } },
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

const START = { meeting_active: true };
const END = { meeting_active: false };
const PATCH_X2 = `PATCH /api/threads/${T_X2}`;
/** What each Start or End of `T_X` sent, in order. */
const writes = (): unknown[] => callsTo(PATCH).map((call) => call.body);

const UNCONFIRMED_ENDS: ReadonlyArray<[string, RouteHandler]> = [
  ['503', FAILING['503']],
  ['null', FAILING.null],
  ['no answer', FAILING['no answer']],
  // By reading, the vessel answers this only when another press falls between its write and its read of the thread.
  ['still live', { body: mkThread(T_X, true) }],
];
const ended = (): RouteSpec => {
  live.delete(T_X);
  return { body: mkThread(T_X, false) };
};

function expectCall(isLive: boolean): void {
  expect(screen.queryAllByTestId('meeting-view-stub'), 'the call view').toHaveLength(isLive ? 1 : 0);
  expect(screen.getByTestId(isLive ? 'call-end' : 'call-start'), 'the call button').toBeEnabled();
}

/** X's chat, with its call live here and at the vessel. */
async function openLive(): Promise<void> {
  seed(true);
  otherTabSays(true);
  await open();
  expectCall(true);
}

async function pressEnd(): Promise<void> {
  fireEvent.click(screen.getByTestId('call-end'));
  await pass();
}

/** X's other thread, or with `null` the one of the call. */
async function showThread(threadId: string | null): Promise<void> {
  act(() => { useStore.setState({ activeProfileThreadId: threadId }); });
  await pass();
}

/** The next request to `key` waits; the returned function answers it, by default with a refusal. This `fetch` rejects a
 *  request at its abort, as a real one does. An answer that ignores the abort is in `threadApi.meeting.test.ts`. */
function hold(key = PATCH, spec: () => RouteSpec = () => REFUSED): () => Promise<void> {
  let answer: () => void = () => {};
  const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(spec()); }; });
  installed().route(key, () => held);
  return async () => {
    answer();
    await pass();
  };
}

describe('BF-1213: an End that the vessel does not confirm', () => {
  it.each(UNCONFIRMED_ENDS)('E-1 [%s] says so, and the camera still stops', async (_label, handler) => {
    await openLive();
    installed().route(PATCH, handler);
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);

    expect(mocks.stopCameraStream, 'the camera stops').toHaveBeenCalledTimes(1);
    expectNote('end');
    expectCall(true);
    expectNothingStarted();
  });

  it('E-2 a confirmed End says nothing', async () => {
    await openLive();
    installed().route(PATCH, ended);
    await pressEnd();
    expect(writes()).toEqual([END]);

    expect(mocks.stopCameraStream).toHaveBeenCalled();
    expectCall(false);
    expectNoNote();
  });

  it('E-3 goes at the next press and comes back if that one fails too; a Start that fails later has its own note', async () => {
    await openLive();
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectNote('end');

    const refuse = hold();
    try {
      await pressEnd();
      expect(writes(), 'premise: the second End is waiting').toEqual([END, END]);
      expect(screen.getByTestId('call-end')).toBeDisabled();
      expectNoNote();
    } finally {
      await refuse();
    }
    expectNote('end');

    installed().route(PATCH, ended);
    await pressEnd();
    expectCall(false);
    expectNoNote();

    installed().route(PATCH, REFUSED);
    await press('Audio');
    expect(writes()).toEqual([END, END, END, START]);
    expectNote('start');
  });

  it('E-4 goes when another tab ends the call, and stays away when the call starts again', async () => {
    await openLive();
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectNote('end');

    otherTabSays(false);
    await pass();
    expectCall(false);
    expectNoNote();

    otherTabSays(true);
    await pass();
    expectCall(true);
    expectNoNote();
  });

  it('E-5 says nothing when another tab has ended the call by the time the write fails', async () => {
    await openLive();
    const refuse = hold();
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      otherTabSays(false);
    } finally {
      await refuse();
    }
    expectCall(false);
    expectNoNote();
  });

  it('E-6 belongs to the chat it was pressed in, also when the write fails after he has left it, and a Start that fails elsewhere leaves it', async () => {
    await openLive();
    const refuse = hold();
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      await showThread(T_X2);
      expect(callsTo(`GET /api/threads/${T_X2}/messages`), 'premise: the other thread is open').not.toHaveLength(0);
    } finally {
      await refuse();
    }
    expectCall(false);
    expectNoNote();
    expect(mocks.stopCameraStream, 'the camera stops').toHaveBeenCalledTimes(1);

    await showThread(null);
    expectCall(true);
    expectNote('end');

    await showThread(T_X2);
    expectCall(false);
    expectNoNote();
    installed().route(PATCH_X2, REFUSED);
    await press('Audio');
    expect(callsTo(PATCH_X2), 'premise: a Start was sent there').toHaveLength(1);
    expectNote('start');
    await showThread(null);
    expectCall(true);
    expectNote('end');
  });

  it('E-7 goes for good when the call ends while another thread is on screen', async () => {
    await openLive();
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectNote('end');

    await showThread(T_X2);
    otherTabSays(false);
    await showThread(null);
    expectCall(false);
    expectNoNote();

    otherTabSays(true);
    await pass();
    expectCall(true);
    expectNoNote();
  });

  it('E-8 a confirmed End leaves the note of a Start that failed late in another chat', async () => {
    await openLive();
    await showThread(T_X2);
    expectCall(false);
    const refuse = hold(PATCH_X2);
    try {
      await press('Audio');
      expect(callsTo(PATCH_X2).map((call) => call.body), 'premise: the Start is waiting').toEqual([START]);
      await showThread(null);
    } finally {
      await refuse();
    }
    expectCall(true);
    expectNoNote();

    installed().route(PATCH, ended);
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectCall(false);
    expectNoNote();

    await showThread(T_X2);
    expectCall(false);
    expectNote('start');
  });
});

/** Lets `ms` pass, and then what that set off. */
async function wait(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  await pass();
}

/** He types a message and sends it. */
async function send(text: string): Promise<void> {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
  await pass();
}

/** The press still waits: its button is disabled and the page says nothing. */
function expectWaiting(button: 'call-start' | 'call-end'): void {
  expect(screen.getByTestId(button), 'the button waits').toBeDisabled();
  expectNoNote();
}

describe('BF-1218: a Start or an End that gets no answer', () => {
  it('N-1 a Start says so at the deadline; he can start and end a call then, and a late answer to the first changes nothing', async () => {
    seed(true);
    await open();
    const late = hold(PATCH, confirmed);
    try {
      await press('Video');
      expect(writes(), 'premise: the Start is waiting').toEqual([START]);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');

      await wait(1);
      expectNote('start');
      expectCall(false);
      expectNothingStarted();

      installed().route(PATCH, confirmed);
      await press('Video');
      expectCall(true);
      expectNoNote();
      installed().route(PATCH, ended);
      await pressEnd();
      expectCall(false);
    } finally {
      await late();
    }
    expect(writes()).toEqual([START, START, END]);
    expectCall(false);
    expectNoNote();
    expect(mocks.startCameraStream, 'the camera of the second Start').toHaveBeenCalledTimes(1);
    expect(callsTo(CHAT_X), 'the greeting of the second Start').toHaveLength(1);
  });

  it('N-2 an End stops the camera at the press and says so at the deadline; the next End ends the call', async () => {
    await openLive();
    const late = hold(PATCH, ended);
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      expectWaiting('call-end');
      expect(mocks.stopCameraStream, 'the camera stops at the press').toHaveBeenCalledTimes(1);
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-end');

      await wait(1);
      expectNote('end');
      expectCall(true);
      expect(mocks.stopCameraStream, 'and not again at the deadline').toHaveBeenCalledTimes(1);
    } finally {
      await late();
    }
    expectNote('end');
    expectCall(true);

    installed().route(PATCH, ended);
    await pressEnd();
    expect(writes()).toEqual([END, END]);
    expectCall(false);
    expectNoNote();
  });

  it.each([['Start', false], ['End', true]] as const)('N-3 [%s] says nothing at the deadline when another tab has done it by then', async (_label, isLive) => {
    if (isLive) {
      await openLive();
    } else {
      seed(true);
      await open();
    }
    const late = hold();
    try {
      await (isLive ? pressEnd() : press('Video'));
      expect(writes(), 'premise: the write is waiting').toEqual([isLive ? END : START]);
      expectWaiting(isLive ? 'call-end' : 'call-start');
      otherTabSays(!isLive);
      await pass();
      expectWaiting(isLive ? 'call-start' : 'call-end');

      await wait(RESOURCE_TIMEOUT_MS);
      expectCall(!isLive);
      expectNoNote();
      expectNothingStarted();
    } finally {
      await late();
    }
    expect(writes()).toEqual([isLive ? END : START]);
  });

  it('N-4 a Start from a chat without a thread says so when the thread does not come, and a late thread is not adopted', async () => {
    seed(false);
    await open();
    const late = hold(MAKE_X, () => ({ body: mkThread(T_X, false) }));
    try {
      await press('Audio');
      expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');

      await wait(1);
      expectNote('start');
      expectCall(false);
    } finally {
      await late();
    }
    expect(useStore.getState().threadIdByAgent.has(X), 'no thread was adopted').toBe(false);
    expect(writes(), 'no call was written').toEqual([]);
    expect(callsTo(MAKE_X)).toHaveLength(1);
    expectNote('start');
    expectNothingStarted();
  });

  it('N-5 the two requests of a Start from a chat without a thread each have the whole deadline', async () => {
    seed(false);
    await open();
    const thread = hold(MAKE_X, () => ({ body: mkThread(T_X, false) }));
    const call = hold(PATCH);
    try {
      await press('Audio');
      expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');
      await thread();
      expect(writes(), 'premise: the Start is waiting').toEqual([START]);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');

      await wait(1);
      expectNote('start');
      expectCall(false);
      expectNothingStarted();
    } finally {
      await thread();
      await call();
    }
    expect(callsTo(MAKE_X)).toHaveLength(1);
    expect(writes()).toEqual([START]);
  });

  it('N-6 an End that gets no answer leaves the camera of a later call in another chat alone', async () => {
    await openLive();
    const late = hold(PATCH, ended);
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      expectWaiting('call-end');

      cleanup(); // he leaves the Chat tab, comes back to another chat and starts a call there
      useStore.setState({ activeProfileThreadId: T_X2 });
      installed().route(PATCH_X2, () => {
        live.add(T_X2);
        return { body: mkThread(T_X2, true) };
      });
      installed().route(CHAT_X, { body: { response: GREETING, thread_id: T_X2, title: T_X2 } });
      await open();
      expectCall(false);
      await press('Video');
      expectCall(true);
      expect(mocks.startCameraStream, 'premise: the later call has its camera').toHaveBeenCalledTimes(1);
      mocks.stopCameraStream.mockClear();

      await wait(RESOURCE_TIMEOUT_MS);
      expect(mocks.stopCameraStream, 'at the deadline of the End').not.toHaveBeenCalled();
      expectCall(true);
      expectNoNote();
    } finally {
      await late();
    }
    expect(mocks.stopCameraStream, 'after its late answer').not.toHaveBeenCalled();
    expect(writes()).toEqual([END]);
    expect(callsTo(PATCH_X2).map((call) => call.body)).toEqual([START]);
  });

  it.each([['not live', false], ['live by then', true]] as const)('N-7 [%s] a Start that waits for its thread keeps its note when a message gives the chat the thread', async (_label, isLive) => {
    seed(false);
    installed().route(CHAT_X, { body: { response: GREETING, thread_id: T_X, title: 'X' } });
    await open();
    const late = hold(MAKE_X, () => ({ body: mkThread(T_X, isLive) }));
    try {
      await press('Audio');
      expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
      expectWaiting('call-start');

      await send('Hello.');
      expect(callsTo(CHAT_X), 'premise: the message was sent').toHaveLength(1);
      expect(useStore.getState().threadIdByAgent.get(X), 'premise: the chat has its thread now').toBe(T_X);
      expectWaiting('call-start');
      if (isLive) {
        otherTabSays(true);
        await pass();
        expectWaiting('call-end');
      }

      await wait(RESOURCE_TIMEOUT_MS);
      expectCall(isLive);
      if (isLive) expectNoNote();
      else expectNote('start');
    } finally {
      await late();
    }
    expectCall(isLive);
    expect(callsTo(MAKE_X)).toHaveLength(1);
    expect(callsTo(CHAT_X), 'no greeting was asked for').toHaveLength(1);
    expect(writes(), 'no call was written').toEqual([]);
    expect(mocks.startCameraStream).not.toHaveBeenCalled();
  });
});
