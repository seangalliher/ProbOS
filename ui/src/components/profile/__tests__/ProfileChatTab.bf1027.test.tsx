/** BF-1027 (#1961): one open HXI plays a live call. Mounted against the real component and the real store, with
 *  the harness of ProfileChatTab.bf718.test.tsx; a fake lock manager stands for one browser profile, and
 *  `otherTab` is a second coordinator over it. Each case names the section 6 mutation row it kills (or says it
 *  kills none). "Another tab plays the call" means `otherTab.join(THREAD_ID)` is settled before the mount. */
import {
  act, cleanup, fireEvent, render, screen, waitFor, type RenderResult,
} from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => {
  const speechListeners = new Set<(e: { type: string; agent_id?: string; utterance_id?: number }) => void>();
  return {
    speechListeners,
    speakResponse: vi.fn(),
    onSpeechEvent: vi.fn((fn: (e: { type: string; agent_id?: string; utterance_id?: number }) => void) => {
      speechListeners.add(fn);
      return () => { speechListeners.delete(fn); };
    }),
    startListening: vi.fn(),
    stopListening: vi.fn(),
    armConversationMode: vi.fn(() => () => {}),
    disarmConversationMode: vi.fn(),
    markAgentReplyComplete: vi.fn(),
    stopSpeakingFor: vi.fn(),
    speakMeetingReplies: vi.fn(),
    startCameraStream: vi.fn(async () => undefined),
    stopCameraStream: vi.fn(async () => undefined),
  };
});

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  stopSpeakingFor: mocks.stopSpeakingFor,
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));
vi.mock('../../../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationMode,
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));
vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: vi.fn(),
  disarmTransformersStt: vi.fn(),
  onTransformersTranscript: vi.fn(() => () => {}),
  onTransformersTranscribing: vi.fn(() => () => {}),
  onTransformersProgress: vi.fn(() => () => {}),
}));
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: null,
  }),
}));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: mocks.startCameraStream,
  stopCameraStream: mocks.stopCameraStream,
}));
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { callSpeaker, createCallSpeaker, type CallSpeaker } from '../../../audio/callSpeaker';
import { fakeLockManager, type FakeLocks } from '../../../audio/__tests__/fakeLockManager';
import { CALL_LIVE_CHANNEL_NAME, CALL_LIVE_KIND } from '../../../store/callLiveChannel';
import { startCallLiveSync } from '../../../store/callLiveSync';
import { FakeBroadcastChannel } from '../../../store/__tests__/fakeBroadcastChannel';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const AGENT_ID = 'bf1027-host';
const PEER_ID = 'bf1027-peer';
const THREAD_ID = 'bf1027-thread';
const OTHER_THREAD_ID = 'bf1027-other-thread';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
/** BF-1023 (#1956): past the 30-minute greeting recency threshold of `callGreetingRecency.ts`. */
const PAST_GREETING_RECENCY_MS = 30 * 60 * 1000 + 1_000;

/** Server-side transcript the GET /messages handler returns. Tests push onto this to simulate a message the
 *  server appended without being asked. */
let serverMessages: Array<Record<string, unknown>>;
let chatReply: Record<string, unknown>;
/** Set to have the chat POST handler append its reply to `serverMessages` before it answers, as the server does
 *  (`agents.py:3946-3963`): a transcript read after the answer then already holds the reply. */
let persistChatReply: boolean;
/** Set to hold the chat POST open, so the server's WebSocket append can be made to land FIRST. */
let releaseChat: (() => void) | null;
/** Set to hold the Start-call `PATCH /api/threads/<id>` open until the test releases it. */
let holdPatch: boolean;
let releasePatch: (() => void) | null;
/** Set to hold every `GET /api/threads/<id>` open until the test answers it (review rounds 3 and 4: M18 to M24). */
let holdThreadReads: boolean;
let heldThreadReads: Array<(answer: Response) => void>;
let groupReplies: Array<{ agent_id: string; callsign: string; text: string }>;

/** ``repairThreadMessages`` reads ``text()``, not ``json()``, and validates an EXACT DTO key set. */
function response(body: unknown): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: true,
    status: 200,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as Response;
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function mkThread(id: string, participants: string[], meetingActive = false): AD791aChatThreadView {
  return {
    id, title: id, participants, created_at: 1, last_active_at: 1,
    metadata: {
      ...(participants.length === 2 ? { is_default: true } : {}),
      ...(meetingActive ? { meeting_active: true } : {}),
    },
  };
}

function serverMsg(id: string, body: string, authorId = AGENT_ID, role = 'agent') {
  return {
    id, thread_id: THREAD_ID, author_id: authorId, role, body,
    created_at: 1_700_000_000, metadata: {},
  };
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (url.endsWith('/profile')) {
      return Promise.resolve(response({
        voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 },
      }));
    }
    const transcriptOf = /\/api\/threads\/([^/?]+)\/messages\?limit=200$/.exec(url);
    if (transcriptOf !== null && method === 'GET') {
      // Only THREAD_ID has a transcript; another thread answers an empty one under its own id.
      const requested = decodeURIComponent(transcriptOf[1]);
      return Promise.resolve(response(requested === THREAD_ID
        ? { thread_id: THREAD_ID, messages: serverMessages }
        : { thread_id: requested, messages: [] }));
    }
    if (/^\/api\/threads\/[^/?]+$/.test(url) && method === 'PATCH') {
      const patchedId = url.slice('/api/threads/'.length);
      const answer = (): Response => {
        const current = useStore.getState().chatThreads.get(patchedId);
        return response({
          ...current, metadata: { ...(current?.metadata ?? {}), meeting_active: true },
        });
      };
      if (!holdPatch) return Promise.resolve(answer());
      return new Promise<Response>((resolve) => {
        releasePatch = () => resolve(answer());
      });
    }
    if (holdThreadReads && /^\/api\/threads\/[^/?]+$/.test(url) && method === 'GET') {
      return new Promise<Response>((resolve) => { heldThreadReads.push(resolve); });
    }
    if (/^\/api\/threads\/[^/?]+\/messages$/.test(url) && method === 'POST') {
      return Promise.resolve(response({
        id: 'group-response', thread_id: THREAD_ID, per_agent_replies: groupReplies,
      }));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') {
      const answer = (): Response => {
        if (persistChatReply) {
          serverMessages.push(serverMsg(`persisted-${serverMessages.length}`, String(chatReply.response)));
        }
        return response(chatReply);
      };
      if (!releaseChat) return Promise.resolve(answer());
      return new Promise<Response>((resolve) => {
        releaseChat = () => resolve(answer());
      });
    }
    return Promise.resolve(response({}));
  }));
}

function seed(opts: { participants?: string[]; meetingActive?: boolean }): void {
  localStorage.setItem(TTS_KEY, '0');
  const thread = mkThread(THREAD_ID, opts.participants ?? ['captain', AGENT_ID], opts.meetingActive ?? false);
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([
      [AGENT_ID, mkAgent(AGENT_ID, 'Host')],
      [PEER_ID, mkAgent(PEER_ID, 'Peer')],
    ]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, THREAD_ID]]),
    chatThreads: new Map([[THREAD_ID, thread]]),
    threadMessages: new Map(),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: true,
  });
}

async function mount(): Promise<RenderResult> {
  let view!: RenderResult;
  await act(async () => {
    view = render(<ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  // The speech owner treats everything before the transcript loads as history, so a test must reach a hydrated
  // surface before asserting about arrivals.
  await waitFor(() => {
    expect(useStore.getState().threadMessages.has(THREAD_ID)).toBe(true);
  });
  await act(async () => { await Promise.resolve(); });
  return view;
}

/** A message the SERVER appended. It lands in the transcript over the socket, never through the send round trip. */
async function serverPushes(body: string): Promise<void> {
  const id = `pushed-${serverMessages.length}`;
  serverMessages.push(serverMsg(id, body));
  await act(async () => {
    useStore.setState({ liveThreadRefresh: { threadId: THREAD_ID, requestId: id } });
    await Promise.resolve();
  });
  await waitFor(() => {
    const rendered = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
    expect(rendered.some((m) => m.text === body)).toBe(true);
  });
  await act(async () => { await Promise.resolve(); });
}

function spokenTexts(): string[] {
  return mocks.speakResponse.mock.calls.map((call) => String(call[0]));
}

function sendTyped(text = 'Captain message'): void {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

/** A cold 1:1 (review round 3): no thread in the store, no mapping, no prop. The server answers its first send
 *  with the agent's existing default thread, THREAD_ID, titled 'Ezri', which this tab does not hold. As on the
 *  server, that thread's transcript already holds the reply when the answer is produced (review round 4). */
function seedWithoutThread(): void {
  seed({});
  useStore.setState({ activeProfileThreadId: null, threadIdByAgent: new Map(), chatThreads: new Map() });
  chatReply = { response: 'Typed response.', thread_id: THREAD_ID, title: 'Ezri' };
  persistChatReply = true;
}

async function mountCold(): Promise<void> {
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  await act(async () => { await settle(); });
}

/** What `GET /api/threads/<THREAD_ID>` answers: the thread with its call live, or a server error. */
function threadReadAnswer(status: number): Response {
  if (status === 200) return response({ ...mkThread(THREAD_ID, ['captain', AGENT_ID], true), title: 'Ezri' });
  return { ok: false, status, json: () => Promise.resolve({}), text: () => Promise.resolve('{}') } as Response;
}

/** The server answers the reads this tab holds, as the network does after the effects have run. */
async function answerThreadReads(answer: Response): Promise<void> {
  await act(async () => {
    heldThreadReads.splice(0).forEach((resolve) => resolve(answer));
    await settle();
    await settle();
  });
}

/** About ten microtasks: enough for a grant, a `null` answer and the re-queue that follows it. */
async function settle(): Promise<void> {
  for (let turn = 0; turn < 10; turn += 1) await Promise.resolve();
}

function callStatus(): HTMLElement {
  return screen.getByRole('status', { name: 'Call audio status' });
}

function playHereButton(): HTMLElement {
  return screen.getByRole('button', { name: 'Play here instead' });
}

async function waitUntilPlayingElsewhere(): Promise<void> {
  await waitFor(() => {
    expect(callStatus().textContent).toBe('This call is playing in another tab.');
  });
}

function lastCallOrder(mock: { mock: { invocationCallOrder: number[] } }): number {
  const orders = mock.mock.invocationCallOrder;
  return orders.length > 0 ? orders[orders.length - 1] : 0;
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.speechListeners.clear();
  localStorage.clear();
  serverMessages = [];
  releaseChat = null;
  holdPatch = false;
  releasePatch = null;
  holdThreadReads = false;
  heldThreadReads = [];
  groupReplies = [];
  chatReply = { response: 'Typed response.', thread_id: THREAD_ID };
  persistChatReply = false;
  installNetwork();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('BF-1027 -- one open HXI plays a live call', () => {
  let fake: FakeLocks;
  let otherTab: CallSpeaker;
  let stopSync: () => void;

  beforeEach(() => {
    fake = fakeLockManager();
    Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fake.manager });
    otherTab = createCallSpeaker(fake.manager);
    vi.stubGlobal('BroadcastChannel', FakeBroadcastChannel);
    stopSync = startCallLiveSync();
  });

  afterEach(() => {
    cleanup();
    otherTab.releaseAll();
    stopSync();
    FakeBroadcastChannel.reset();
    vi.unstubAllGlobals();
    delete (window.navigator as { locks?: unknown }).locks;
  });

  /** Another tab of this browser tells this one that the thread's call started or ended. */
  async function peerAnnounces(live: boolean): Promise<void> {
    const peer = new FakeBroadcastChannel(CALL_LIVE_CHANNEL_NAME);
    await act(async () => {
      peer.postMessage({ kind: CALL_LIVE_KIND, threadId: THREAD_ID, live });
      await settle();
    });
    peer.close();
  }

  function greetingPosts(): number {
    const calls = (globalThis.fetch as unknown as { mock: { calls: Array<[unknown, RequestInit?]> } }).mock.calls;
    return calls.filter(([url, init]) => String(url) === `/api/agent/${AGENT_ID}/chat` && init?.method === 'POST')
      .length;
  }

  // Kills P-R1 (the output check ignoring the role): X must stay unspoken while another tab plays the call, and
  // taking the call must not replay it.
  it('a message pushed into a live 1:1 call is not spoken while another tab plays it, and is not replayed after taking over', async () => {
    seed({ meetingActive: true });
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    await waitUntilPlayingElsewhere();

    await serverPushes('X: said while another tab plays');
    await act(async () => { await settle(); });
    expect(spokenTexts()).toEqual([]);

    await act(async () => { fireEvent.click(playHereButton()); await settle(); });
    expect(callSpeaker().role(THREAD_ID)).toBe('speaker');
    expect(spokenTexts()).toEqual([]);

    await serverPushes('Y: said after taking the call');
    await waitFor(() => {
      expect(spokenTexts()).toEqual(['Y: said after taking the call']);
    });
  });

  // Kills no section 6 row. Fails without the call audio status region (E8), or if its control is disabled, or
  // if the region is missing while this tab plays the call.
  it('the call says it is playing in another tab, with Play here instead', async () => {
    seed({ meetingActive: true });
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    await waitUntilPlayingElsewhere();

    expect(callStatus().textContent).toBe('This call is playing in another tab.');
    expect(playHereButton()).toBeEnabled();

    cleanup();
    otherTab.releaseAll();
    await settle();
    seed({ meetingActive: true });
    await mount();
    await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });

    expect(callStatus().textContent).toBe('');
    expect(screen.queryByRole('button', { name: 'Play here instead' })).toBeNull();
  });

  // Kills P-R6 (a control that is not marked busy while the call is taken) and P-R7 (focus left on the page when
  // the control leaves).
  it('Play here instead stays focusable while the call is taken, then focus moves to the call audio control', async () => {
    seed({ meetingActive: true });
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    await waitUntilPlayingElsewhere();
    const control = playHereButton();

    fake.pauseGrants();
    act(() => { control.focus(); });
    expect(document.activeElement).toBe(control);
    await act(async () => { fireEvent.click(control); await settle(); });

    expect(callSpeaker().role(THREAD_ID)).toBe('claiming');
    expect(control).toHaveAttribute('aria-busy', 'true');
    expect(control).toHaveAttribute('aria-disabled', 'true');
    expect(control.hasAttribute('disabled')).toBe(false);
    expect(document.activeElement).toBe(control);

    await act(async () => { fake.resumeGrants(); await settle(); });

    expect(callSpeaker().role(THREAD_ID)).toBe('speaker');
    expect(screen.queryByRole('button', { name: 'Play here instead' })).toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('output-audio-toggle'));
  });

  // Kills P-R5 (an open mic armed by a tab that does not play the call). The first arm is the tab's own, before the
  // browser has answered the join; what must hold after settling is that the last call is a disarm.
  it('only the tab that plays the call keeps an open mic', async () => {
    seed({ meetingActive: true });
    localStorage.setItem(MIC_KEY, 'conversation');
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    await waitUntilPlayingElsewhere();
    await act(async () => { await settle(); });

    expect(mocks.disarmConversationMode).toHaveBeenCalled();
    expect(lastCallOrder(mocks.disarmConversationMode)).toBeGreaterThan(lastCallOrder(mocks.armConversationMode));
    const armsBefore = mocks.armConversationMode.mock.calls.length;

    await act(async () => { fireEvent.click(playHereButton()); await settle(); });

    expect(callSpeaker().role(THREAD_ID)).toBe('speaker');
    expect(mocks.armConversationMode.mock.calls.length).toBeGreaterThan(armsBefore);
    expect(lastCallOrder(mocks.armConversationMode)).toBeGreaterThan(lastCallOrder(mocks.disarmConversationMode));
  });

  // Kills P-R4 (no takeover recorded at Start call), P-R9 (the join ignoring it) and C-R11 (`takeOver` answering
  // true for a thread with no seat, so nothing is recorded). The greeting POST is held until the grant has
  // landed, as the network round trip does in a browser.
  it('starting a call in this tab takes it from another tab and greets here once', async () => {
    seed({ meetingActive: false });
    chatReply = { response: 'Welcome aboard, Captain.', thread_id: THREAD_ID };
    releaseChat = () => {};
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mount();

    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });

    expect(otherTab.role(THREAD_ID)).toBe('elsewhere');
    expect(spokenTexts()).toEqual([]);

    await act(async () => { releaseChat?.(); await settle(); });
    await waitFor(() => { expect(spokenTexts()).toEqual(['Welcome aboard, Captain.']); });
    expect(callStatus().textContent).toBe('');
  });

  // Kills P-R3 (no takeover on a send into a live call): the reply must be spoken once, here, and the call must
  // have moved.
  it('a typed send into a live call takes the call, and its reply is spoken once here', async () => {
    seed({ meetingActive: true });
    releaseChat = () => {};
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    await waitUntilPlayingElsewhere();
    expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere');

    act(() => { sendTyped(); });
    await serverPushes('Typed response.');
    await act(async () => {
      releaseChat?.();
      await Promise.resolve();
    });
    await act(async () => { await settle(); });

    expect(callSpeaker().role(THREAD_ID)).toBe('speaker');
    expect(otherTab.role(THREAD_ID)).toBe('elsewhere');
    expect(spokenTexts().filter((t) => t === 'Typed response.')).toHaveLength(1);
  });

  // Kills P-R2 (the group branch ignoring the role). Grants are held, so this tab's own takeover stays `claiming`
  // and only the role check keeps the replies from being spoken.
  it("a live group call's replies are shown, not spoken, while another tab plays it", async () => {
    seed({ meetingActive: true, participants: ['captain', AGENT_ID, PEER_ID] });
    groupReplies = [
      { agent_id: AGENT_ID, callsign: 'Host', text: 'First reply.' },
      { agent_id: PEER_ID, callsign: 'Peer', text: 'Second reply.' },
    ];
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    await waitUntilPlayingElsewhere();

    // `waitFor` cannot run on faked timers, so every wait above has finished before they are faked.
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'], shouldClearNativeTimers: true });
    fake.pauseGrants();
    act(() => { sendTyped('Crew report'); });
    await act(async () => {
      await settle();
      await vi.runAllTimersAsync();
    });

    expect(callSpeaker().role(THREAD_ID)).toBe('claiming');
    expect(mocks.speakMeetingReplies).not.toHaveBeenCalled();
    const revealed = (useStore.getState().threadMessages.get(THREAD_ID) ?? [])
      .filter((message) => message.role === 'agent')
      .map((message) => message.text);
    expect(revealed).toEqual(['First reply.', 'Second reply.']);
  });

  // The chain of the started/ended notice as the view sees it: the tab is open before the call starts and has not
  // joined the election; the notice alone makes it join, say so and stay silent, and leave again when the call
  // ends. Not a mutation killer: the case injects the notices itself (Z-R1 is C3's, T-R1 is T1's; section 6).
  it('a tab open before the call started learns it, says so and stays silent; when the call ends the notice goes', async () => {
    seed({ meetingActive: false });
    otherTab.join(THREAD_ID);
    await settle();
    await mount();
    expect(screen.queryByRole('status', { name: 'Call audio status' })).toBeNull();

    await peerAnnounces(true);
    await waitUntilPlayingElsewhere();
    expect(playHereButton()).toBeEnabled();

    await serverPushes('X: said while another tab plays');
    await act(async () => { await settle(); });
    expect(spokenTexts()).toEqual([]);

    await peerAnnounces(false);
    await waitFor(() => {
      expect(screen.queryByRole('status', { name: 'Call audio status' })).toBeNull();
    });
  });

  // Kills P-R10 (a tab that loses the call keeping the call audio it had admitted): the owner is the one this
  // view passed to `speakResponse` for X, and it must be the one stopped, with the reason, once.
  it('a tab that loses the call stops the call audio it had admitted', async () => {
    seed({ meetingActive: true });
    await mount();
    await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });

    await serverPushes('X: said while this tab plays');
    await waitFor(() => { expect(spokenTexts()).toEqual(['X: said while this tab plays']); });
    const owner = String(mocks.speakResponse.mock.calls[0][5]);
    expect(owner).not.toBe('');
    expect(mocks.stopSpeakingFor).not.toHaveBeenCalled();

    await act(async () => {
      otherTab.join(THREAD_ID);
      await settle();
      otherTab.takeOver(THREAD_ID);
      await settle();
    });
    expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere');
    expect(otherTab.role(THREAD_ID)).toBe('speaker');

    expect(mocks.stopSpeakingFor).toHaveBeenCalledTimes(1);
    expect(mocks.stopSpeakingFor).toHaveBeenCalledWith(owner, 'call-played-elsewhere');
  });

  // Kills P-R11 (the group batch ignoring a lost call): the batch's `shouldContinue` is true while this tab plays
  // the call and false once another tab has taken it.
  it('a live group batch stops at the next reply when another tab takes the call', async () => {
    seed({ meetingActive: true, participants: ['captain', AGENT_ID, PEER_ID] });
    groupReplies = [
      { agent_id: AGENT_ID, callsign: 'Host', text: 'First reply.' },
      { agent_id: PEER_ID, callsign: 'Peer', text: 'Second reply.' },
    ];
    await mount();
    await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });

    act(() => { sendTyped('Crew report'); });
    await waitFor(() => { expect(mocks.speakMeetingReplies).toHaveBeenCalledTimes(1); });
    const hooks = mocks.speakMeetingReplies.mock.calls[0][1] as { shouldContinue: () => boolean };
    expect(hooks.shouldContinue()).toBe(true);

    await act(async () => {
      otherTab.join(THREAD_ID);
      await settle();
      otherTab.takeOver(THREAD_ID);
      await settle();
    });
    expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere');

    expect(hooks.shouldContinue()).toBe(false);
  });

  // Kills P-R13 (a Start pressed for one view taking the call after the view moved to another thread). The other
  // tab plays T1; the Start's answer arrives while this view shows T2.
  it('a Start still pending when the view moves to another thread does not take the call later', async () => {
    seed({ meetingActive: false });
    useStore.setState({
      chatThreads: new Map([
        [THREAD_ID, mkThread(THREAD_ID, ['captain', AGENT_ID])],
        [OTHER_THREAD_ID, mkThread(OTHER_THREAD_ID, ['captain', AGENT_ID])],
      ]),
    });
    holdPatch = true;
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    const view = await mount();

    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(releasePatch).not.toBeNull(); });

    await act(async () => {
      view.rerender(<ProfileChatTab agentId={AGENT_ID} threadId={OTHER_THREAD_ID} />);
      await settle();
    });
    await act(async () => { releasePatch?.(); await settle(); });
    await waitFor(() => {
      expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    });

    await act(async () => {
      view.rerender(<ProfileChatTab agentId={AGENT_ID} threadId={THREAD_ID} />);
      await settle();
      await settle();
    });
    expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere');
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
  });

  // Kills P-R12 (a Start pressed in a mount that has since ended taking the call from the newer mount).
  it('a Start pressed in a view that has since unmounted does not take the call from a newer view', async () => {
    seed({ meetingActive: false });
    holdPatch = true;
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    const first = await mount();

    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(releasePatch).not.toBeNull(); });

    first.unmount();
    act(() => {
      useStore.getState().setChatThread(mkThread(THREAD_ID, ['captain', AGENT_ID], true));
    });
    await mount();
    await waitUntilPlayingElsewhere();
    expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere');

    await act(async () => { releasePatch?.(); await settle(); });
    await act(async () => { await settle(); });

    expect(callSpeaker().role(THREAD_ID)).toBe('elsewhere');
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
  });

  // Kills P-R16 (the view not passing `onCallStarted` to the group header) and G-R1 (the header not calling it):
  // starting a group call in this tab is the Captain choosing this tab to play it.
  it('a group Start takes the call from another tab', async () => {
    seed({ meetingActive: false, participants: ['captain', AGENT_ID, PEER_ID] });
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mount();

    await act(async () => { fireEvent.click(screen.getByTestId('meeting-toggle')); await settle(); });
    await waitFor(() => {
      expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    });
    await act(async () => { await settle(); await settle(); });

    expect(callSpeaker().role(THREAD_ID)).toBe('speaker');
    expect(otherTab.role(THREAD_ID)).toBe('elsewhere');
  });

  // Kills P-R15 (the camera left running). The guard's reset (P-R17) is decided at the second Start; M16 is its
  // killer.
  it('a call ended in another tab greets again on the next Start here and stops the camera', async () => {
    seed({ meetingActive: false });
    chatReply = { response: 'Welcome aboard, Captain.', thread_id: THREAD_ID };
    otherTab.join(THREAD_ID);
    await settle();
    await mount();

    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(greetingPosts()).toBe(1); });
    await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });
    expect(mocks.stopCameraStream).not.toHaveBeenCalled();

    await peerAnnounces(false);
    await waitFor(() => {
      expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(false);
    });
    expect(mocks.stopCameraStream).toHaveBeenCalledTimes(1);

    // BF-1023 (#1956): the second Start comes after the greeting recency threshold, so the new call greets.
    const realNow = Date.now.bind(Date);
    vi.spyOn(Date, 'now').mockImplementation(() => realNow() + PAST_GREETING_RECENCY_MS);
    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(greetingPosts()).toBe(2); });
  });

  // Kills P-R17 (the greeting guard not reset at a Start pressed while the view's copy of the thread is not live).
  // The call is started here, ends in another tab while this view shows another thread, and is started here again:
  // this mount never saw the end, so only the second Start can know the call is new. The camera is not asserted.
  it('a call ended in another tab while this view showed another thread greets again on the next Start', async () => {
    seed({ meetingActive: false });
    useStore.setState({
      chatThreads: new Map([
        [THREAD_ID, mkThread(THREAD_ID, ['captain', AGENT_ID])],
        [OTHER_THREAD_ID, mkThread(OTHER_THREAD_ID, ['captain', AGENT_ID])],
      ]),
    });
    chatReply = { response: 'Welcome aboard, Captain.', thread_id: THREAD_ID };
    otherTab.join(THREAD_ID);
    await settle();
    const view = await mount();

    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(greetingPosts()).toBe(1); });
    await waitFor(() => {
      const shown = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
      expect(shown.some((message) => message.text === 'Welcome aboard, Captain.')).toBe(true);
    });
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);

    await act(async () => {
      view.rerender(<ProfileChatTab agentId={AGENT_ID} threadId={OTHER_THREAD_ID} />);
      await settle();
    });
    await peerAnnounces(false);
    await waitFor(() => {
      expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(false);
    });

    await act(async () => {
      view.rerender(<ProfileChatTab agentId={AGENT_ID} threadId={THREAD_ID} />);
      await settle();
    });
    await waitFor(() => { expect(screen.queryByTestId('call-start')).not.toBeNull(); });
    // BF-1023 (#1956): the second Start comes after the greeting recency threshold, so the new call greets.
    const realNow = Date.now.bind(Date);
    vi.spyOn(Date, 'now').mockImplementation(() => realNow() + PAST_GREETING_RECENCY_MS);
    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
    await waitFor(() => { expect(greetingPosts()).toBe(2); });
  });

  // The reply was spoken once here as a turn of the call, and this tab took the call from the other one.
  async function expectCallTaken(): Promise<void> {
    expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
    expect(mocks.speakResponse.mock.calls[0][4]).toBe('interactive');
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    await waitFor(() => { expect(callSpeaker().role(THREAD_ID)).toBe('speaker'); });
    expect(otherTab.role(THREAD_ID)).toBe('elsewhere');
  }

  // Kills P-R18 (the read's answer not written) and P-R20 (no takeover recorded for the join that the live view
  // triggers). The server answers a send that names no thread with the agent's existing default, whose call is live in
  // another tab and unknown here. The read is held and the effects are flushed, as in a browser, before it is
  // answered: until then no seat exists, so the reply's speech decision sees role 'none'.
  it('a reply in a thread this tab did not hold that has a live call: the tab learns it and takes the call', async () => {
    seedWithoutThread();
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mountCold();
    holdThreadReads = true;

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });
    expect(heldThreadReads.length).toBeGreaterThan(0);
    expect(callSpeaker().role(THREAD_ID)).toBe('none');

    await answerThreadReads(threadReadAnswer(200));

    await expectCallTaken();
  });

  // Kills P-R19 (a view built without a read not filled from what this tab heard). The notice for T arrives while T
  // is not held, so it is only recorded; the read then fails, so only the record can make the view live.
  it('a reply in an unheld thread whose call this tab heard of is live even when its read fails', async () => {
    seedWithoutThread();
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mountCold();
    await peerAnnounces(true);
    expect(useStore.getState().chatThreads.has(THREAD_ID)).toBe(false);
    holdThreadReads = true;

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });
    expect(heldThreadReads.length).toBeGreaterThan(0);
    expect(callSpeaker().role(THREAD_ID)).toBe('none');

    await answerThreadReads(threadReadAnswer(500));

    await expectCallTaken();
  });

  // Fails P-R20, P-R23 and P-R24, but is the named case of no row since A5 (P-R22's is M19). A notice heard while the
  // read is out must leave no seat before the reply is decided: the thread is not held, so the notice is only
  // recorded, and the view is not pointed at the thread yet.
  it('a notice heard while an unheld thread is being read does not seat the tab before its reply is decided', async () => {
    seedWithoutThread();
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mountCold();
    holdThreadReads = true;

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });
    expect(heldThreadReads.length).toBeGreaterThan(0);
    await peerAnnounces(true);
    await act(async () => { await settle(); });
    expect(callSpeaker().role(THREAD_ID)).toBe('none');

    await answerThreadReads(threadReadAnswer(200));

    await expectCallTaken();
  });

  // Kills P-R23 (the view pointed at the thread before the read). The server has already appended the reply to the
  // transcript it serves, as in production, so a transcript load that runs during the read seeds the speech ledger
  // with it, the reply's own claim loses and the tab takes the call without speaking. Nothing may load that
  // transcript until the reply is decided; once it has loaded, it must not speak the reply a second time.
  it("a reply in an unheld thread is spoken once though the server's transcript already holds it", async () => {
    seedWithoutThread();
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mountCold();
    holdThreadReads = true;

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });
    expect(heldThreadReads.length).toBeGreaterThan(0);
    expect(serverMessages.map((message) => message.body)).toEqual(['Typed response.']);
    expect(callSpeaker().role(THREAD_ID)).toBe('none');

    await answerThreadReads(threadReadAnswer(200));

    await expectCallTaken();
    await waitFor(() => {
      const rendered = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
      expect(rendered.some((message) => message.text === 'Typed response.')).toBe(true);
    });
    await act(async () => { await settle(); });
    expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
  });

  // Kills P-R23 a second way. Another writer installs the thread, call live, while its read is out. A view already
  // pointed at it would join the call and wait behind the other tab, and this send's takeover would then leave the
  // reply unspoken; the view is pointed at the thread only when the read is answered.
  it('a copy of an unheld thread installed by another writer during its read does not seat the tab before its reply is decided', async () => {
    seedWithoutThread();
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mountCold();
    holdThreadReads = true;

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });
    expect(heldThreadReads.length).toBeGreaterThan(0);
    act(() => {
      useStore.getState().setChatThread({ ...mkThread(THREAD_ID, ['captain', AGENT_ID], true), title: 'Ezri' });
    });
    await act(async () => { await settle(); });
    await act(async () => { await settle(); });
    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    expect(callSpeaker().role(THREAD_ID)).toBe('none');

    await answerThreadReads(threadReadAnswer(200));

    await expectCallTaken();
  });

  // Kills P-R25 (the post-read write of the thread association not guarded). A navigation that moves this agent's
  // thread while the read is out wins over the send: the view is not pointed back at the reply's thread, and the
  // send does not take the call for a thread the view does not show.
  it("a send whose agent's thread is changed during an unheld read keeps the change and does not take the call", async () => {
    seedWithoutThread();
    otherTab.join(THREAD_ID);
    await settle();
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    await mountCold();
    holdThreadReads = true;

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });
    expect(heldThreadReads.length).toBeGreaterThan(0);
    act(() => {
      useStore.getState().setChatThread(mkThread(OTHER_THREAD_ID, ['captain', AGENT_ID]));
      useStore.getState().setThreadForAgent(AGENT_ID, OTHER_THREAD_ID);
    });
    await act(async () => { await settle(); });

    await answerThreadReads(threadReadAnswer(200));

    expect(useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active).toBe(true);
    expect(useStore.getState().threadIdByAgent.get(AGENT_ID)).toBe(OTHER_THREAD_ID);
    expect(otherTab.role(THREAD_ID)).toBe('speaker');
    expect(callSpeaker().role(THREAD_ID)).toBe('none');
  });
});

describe('BF-1027 -- without Web Locks', () => {
  // A compatibility pin: it passes on the base by design (without Web Locks nothing changes). Its job is P-R8 (the
  // region rendered where there is no lock manager). The same query finds the region in the cases above, so its
  // absence here is not a blind query.
  it('without Web Locks a live call shows no call audio status and speaks as before', async () => {
    expect('locks' in window.navigator).toBe(false);
    seed({ meetingActive: true });
    await mount();

    expect(screen.queryByRole('status', { name: 'Call audio status' })).toBeNull();

    await serverPushes('the report that landed mid-call');
    await waitFor(() => {
      expect(spokenTexts()).toEqual(['the report that landed mid-call']);
    });
  });

  // Kills P-R21 (the unheld-thread read made where there is no election). Green on the base by design: without Web
  // Locks a reply in a thread this tab does not hold is installed and spoken at once, as before. Every thread read is
  // held, so a reply that waited for one would not be spoken. The one read there is belongs to the progress effect,
  // which runs once the reply makes the thread this view's, on the base too; the send adds none.
  it('without Web Locks a reply in an unheld thread reads nothing and speaks as before', async () => {
    expect('locks' in window.navigator).toBe(false);
    seedWithoutThread();
    localStorage.setItem(TTS_KEY, '1');
    holdThreadReads = true;
    await mountCold();

    act(() => { sendTyped(); });
    await act(async () => { await settle(); });

    expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
    expect(mocks.speakResponse.mock.calls[0][4]).toBe('narration');
    const installed = useStore.getState().chatThreads.get(THREAD_ID);
    expect(installed?.title).toBe('Ezri');
    expect(installed?.metadata).toBeUndefined();
    expect(heldThreadReads).toHaveLength(1);
  });
});
