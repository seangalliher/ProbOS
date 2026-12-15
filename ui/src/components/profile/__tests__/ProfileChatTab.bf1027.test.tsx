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
    speakMeetingReplies: vi.fn(),
    startCameraStream: vi.fn(async () => undefined),
    stopCameraStream: vi.fn(async () => undefined),
  };
});

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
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
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const AGENT_ID = 'bf1027-host';
const PEER_ID = 'bf1027-peer';
const THREAD_ID = 'bf1027-thread';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;

/** Server-side transcript the GET /messages handler returns. Tests push onto this to simulate a message the
 *  server appended without being asked. */
let serverMessages: Array<Record<string, unknown>>;
let chatReply: Record<string, unknown>;
/** Set to hold the chat POST open, so the server's WebSocket append can be made to land FIRST. */
let releaseChat: (() => void) | null;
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
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      return Promise.resolve(response({ thread_id: THREAD_ID, messages: serverMessages }));
    }
    if (/^\/api\/threads\/[^/?]+$/.test(url) && method === 'PATCH') {
      const current = useStore.getState().chatThreads.get(THREAD_ID);
      return Promise.resolve(response({
        ...current, metadata: { ...(current?.metadata ?? {}), meeting_active: true },
      }));
    }
    if (/^\/api\/threads\/[^/?]+\/messages$/.test(url) && method === 'POST') {
      return Promise.resolve(response({
        id: 'group-response', thread_id: THREAD_ID, per_agent_replies: groupReplies,
      }));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') {
      if (!releaseChat) return Promise.resolve(response(chatReply));
      return new Promise<Response>((resolve) => {
        releaseChat = () => resolve(response(chatReply));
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
  groupReplies = [];
  chatReply = { response: 'Typed response.', thread_id: THREAD_ID };
  installNetwork();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('BF-1027 -- one open HXI plays a live call', () => {
  let fake: FakeLocks;
  let otherTab: CallSpeaker;

  beforeEach(() => {
    fake = fakeLockManager();
    Object.defineProperty(window.navigator, 'locks', { configurable: true, value: fake.manager });
    otherTab = createCallSpeaker(fake.manager);
  });

  afterEach(() => {
    cleanup();
    otherTab.releaseAll();
    delete (window.navigator as { locks?: unknown }).locks;
  });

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
});

describe('BF-1027 -- without Web Locks', () => {
  // Kills P-R8 (the region rendered where there is no lock manager). The same query finds the region in the cases
  // above, so its absence here is not a blind query.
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
});
