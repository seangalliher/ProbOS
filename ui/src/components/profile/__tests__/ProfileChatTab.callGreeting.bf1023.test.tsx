/** BF-1023 (#1956): a call Start sends no AD-1062 greeting trigger when the transcript this view holds for the
 *  thread has a Captain or agent message less than 30 minutes from the browser clock (`callGreetingRecency.ts`).
 *  Mounted against the real component and the real store, with the harness of ProfileChatTab.bf1027.test.tsx
 *  (without its tab locks). The clock is fixed: `Date.now()` returns `clockMs`, which each case starts at
 *  `NOW_MS`, and every timestamp is written relative to `NOW_S`. */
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
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const AGENT_ID = 'bf1023-host';
const PEER_ID = 'bf1023-peer';
const THREAD_ID = 'bf1023-thread';
const GREETING = 'Hello again, Captain.';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const NOW_MS = Date.parse('2026-11-29T14:11:16-07:00');
const NOW_S = NOW_MS / 1000;

/** Server-side transcript the GET /messages handler returns. */
let serverMessages: Array<Record<string, unknown>>;
/** Set to have the chat POST handler append its reply to `serverMessages` before it answers, as the server does:
 *  a transcript read after the answer then already holds the reply. */
let persistChatReply: boolean;
/** What `Date.now()` returns during a case. */
let clockMs: number;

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

function serverMsg(
  id: string, body: string, createdAtSec: number, role: 'agent' | 'captain' | 'system' = 'agent',
) {
  const authorId = role === 'captain' ? 'captain' : (role === 'system' ? 'system' : AGENT_ID);
  return {
    id, thread_id: THREAD_ID, author_id: authorId, role, body,
    created_at: createdAtSec, metadata: {},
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
      const patchedId = url.slice('/api/threads/'.length);
      const body = JSON.parse(String(init?.body ?? '{}')) as { meeting_active?: boolean };
      const current = useStore.getState().chatThreads.get(patchedId);
      return Promise.resolve(response({
        ...current,
        metadata: { ...(current?.metadata ?? {}), meeting_active: body.meeting_active === true },
      }));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') {
      if (persistChatReply) {
        serverMessages.push(serverMsg(`persisted-${serverMessages.length}`, GREETING, Date.now() / 1000));
      }
      return Promise.resolve(response({ response: GREETING, thread_id: THREAD_ID }));
    }
    return Promise.resolve(response({}));
  }));
}

function seed(): void {
  localStorage.setItem(TTS_KEY, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([
      [AGENT_ID, mkAgent(AGENT_ID, 'Host')],
      [PEER_ID, mkAgent(PEER_ID, 'Peer')],
    ]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, THREAD_ID]]),
    chatThreads: new Map([[THREAD_ID, mkThread(THREAD_ID, ['captain', AGENT_ID])]]),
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

/** About ten microtasks: enough for the effects a store update queues. */
async function settle(): Promise<void> {
  for (let turn = 0; turn < 10; turn += 1) await Promise.resolve();
}

function greetingPosts(): number {
  const calls = (globalThis.fetch as unknown as { mock: { calls: Array<[unknown, RequestInit?]> } }).mock.calls;
  return calls.filter(([url, init]) => {
    if (String(url) !== `/api/agent/${AGENT_ID}/chat` || init?.method !== 'POST') return false;
    return (JSON.parse(String(init?.body ?? '{}')) as { system_trigger?: boolean }).system_trigger === true;
  }).length;
}

function spokenTexts(): string[] {
  return mocks.speakResponse.mock.calls.map((call) => String(call[0]));
}

function callIsLive(): boolean {
  return useStore.getState().chatThreads.get(THREAD_ID)?.metadata?.meeting_active === true;
}

/** Starts an audio call from the call menu and waits until the store shows it live. Once it does,
 *  `triggerCallGreeting` has already run up to its `fetch`, so a missing post is settled. */
async function startCall(): Promise<void> {
  const start = await screen.findByTestId('call-start');
  await act(async () => { fireEvent.click(start); await Promise.resolve(); });
  await act(async () => { fireEvent.click(screen.getByTestId('call-audio')); await Promise.resolve(); });
  await waitFor(() => { expect(callIsLive()).toBe(true); });
  await act(async () => { await settle(); });
}

async function endCall(): Promise<void> {
  await act(async () => { fireEvent.click(screen.getByTestId('call-end')); await Promise.resolve(); });
  await waitFor(() => { expect(callIsLive()).toBe(false); });
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.speechListeners.clear();
  localStorage.clear();
  serverMessages = [];
  persistChatReply = false;
  installNetwork();
  clockMs = NOW_MS;
  vi.spyOn(Date, 'now').mockImplementation(() => clockMs);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('BF-1023 -- a call Start greets only when the thread has no recent exchange', () => {
  // G1: the thread's last Captain and agent messages are about two to four minutes old
  it('G1 a call reopened two minutes after the last reply sends no greeting and speaks none', async () => {
    serverMessages.push(
      serverMsg('captain-earlier', 'Captain message', NOW_S - 245, 'captain'),
      serverMsg('agent-reply', 'Agent reply', NOW_S - 125),
    );
    seed();
    await mount();
    const held = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
    expect(held.map((message) => message.role)).toEqual(['user', 'agent']);
    expect(held.map((message) => message.timestamp)).toEqual([NOW_S - 245, NOW_S - 125]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(0);
    expect(spokenTexts()).not.toContain(GREETING);
  });

  // G2: the thread's last Captain and agent messages are older than 30 minutes
  it('G2 a call opened when the last exchange is over 30 minutes old sends one greeting', async () => {
    serverMessages.push(
      serverMsg('captain-earlier', 'Captain message', NOW_S - 3600, 'captain'),
      serverMsg('agent-reply', 'Agent reply', NOW_S - 1801),
    );
    seed();
    await mount();
    const held = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
    expect(held.map((message) => message.timestamp)).toEqual([NOW_S - 3600, NOW_S - 1801]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(1);
    await waitFor(() => {
      const after = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
      expect(after.some((message) => message.text === GREETING)).toBe(true);
    });
    await waitFor(() => { expect(spokenTexts()).toContain(GREETING); });
  });

  // G3: the transcript is loaded and empty
  it('G3 a call opened on an empty thread sends one greeting', async () => {
    seed();
    await mount();
    expect(useStore.getState().threadMessages.get(THREAD_ID)).toEqual([]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(1);
  });

  // G4: the only row is the previous call's greeting
  it('G4 a call reopened after a call that only greeted sends no greeting', async () => {
    serverMessages.push(serverMsg('previous-greeting', 'Welcome aboard, Captain.', NOW_S - 300));
    seed();
    await mount();
    const held = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
    expect(held.map((message) => [message.role, message.timestamp])).toEqual([['agent', NOW_S - 300]]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(0);
  });

  // G5: the server persists the greeting of each call that greets, and the clock then moves past 30 minutes
  it('G5 a call reopened right after its own greeting sends none, and one 1801 seconds later sends one', async () => {
    serverMessages.push(serverMsg('captain-earlier', 'Captain message', NOW_S - 3600, 'captain'));
    persistChatReply = true;
    seed();
    await mount();

    await startCall();
    expect(greetingPosts()).toBe(1);
    await waitFor(() => {
      const greeting = (useStore.getState().threadMessages.get(THREAD_ID) ?? [])
        .find((message) => message.text === GREETING);
      expect(greeting).toBeDefined();
      expect(greeting?.timestamp).toBe(NOW_S);
    });

    await endCall();
    await startCall();
    expect(greetingPosts()).toBe(1);

    clockMs += 1_801_000;
    await endCall();
    await startCall();
    expect(greetingPosts()).toBe(2);
  });

  // G6: the latest row is a system row
  it('G6 a recent system row does not stop the greeting', async () => {
    serverMessages.push(
      serverMsg('captain-earlier', 'Captain message', NOW_S - 7200, 'captain'),
      serverMsg('system-note', 'System note', NOW_S - 60, 'system'),
    );
    seed();
    await mount();
    const held = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
    expect(held.map((message) => message.role)).toEqual(['user', 'system']);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(1);
  });

  // G7: the Captain spoke about ninety seconds ago and the agent's last reply is an hour old
  it('G7 a call opened soon after a Captain message the agent has not answered sends no greeting', async () => {
    serverMessages.push(
      serverMsg('agent-reply', 'Agent reply', NOW_S - 3600),
      serverMsg('captain-unanswered', 'Captain message', NOW_S - 90, 'captain'),
    );
    seed();
    await mount();
    const held = useStore.getState().threadMessages.get(THREAD_ID) ?? [];
    expect(held.map((message) => [message.role, message.timestamp]))
      .toEqual([['agent', NOW_S - 3600], ['user', NOW_S - 90]]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(0);
  });
});

describe('BF-1102 (#2034 F9) -- the call greeting carries the page\'s crew-scope token', () => {
  afterEach(() => { window.history.replaceState({}, '', '/'); });

  // G-B1: the page was opened with ?token=
  it('G-B1 the greeting post carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', '/?token=tok-f9');
    seed();
    await mount();
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(1);
    const calls = (globalThis.fetch as unknown as { mock: { calls: Array<[unknown, RequestInit?]> } }).mock.calls;
    const greeting = calls.find(([url, init]) => String(url) === `/api/agent/${AGENT_ID}/chat` && init?.method === 'POST');
    expect(new Headers(greeting?.[1]?.headers).get('Authorization')).toBe('Bearer tok-f9');
  });
});
