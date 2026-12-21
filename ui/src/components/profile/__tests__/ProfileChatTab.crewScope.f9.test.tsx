/** BF-1102 (#2034 F9): the HXI's direct-message posts carry the page's crew-scope token, and a refusal by the route's
 *  crew-scope check is a system note. Real ProfileChatTab, conversation controller, speech arbiter and crewScopeFetch;
 *  doubles only at the edges (the network, the speech-to-text and voice-activity taps, speech output), as in
 *  ProfileChatTab.bf1088.test.tsx. */
import { act, cleanup, render, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  pcm: new Set<{ onSpeechStart?: () => void }>(),
}));

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  startListening: vi.fn(),
  stopListening: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    hardware.transcripts.add(fn);
    return () => { hardware.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: { onSpeechStart?: () => void }) => {
    hardware.pcm.add(handler);
    return () => { hardware.pcm.delete(handler); };
  },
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

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import {
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'f9-host';
const CHAT_URL = `/api/agent/${AGENT_ID}/chat`;
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
const TOKEN = 'tok-f9';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';

type JsonValue = Record<string, unknown>;

/** What the agent's chat route answers in the current case. */
let chatAnswer: { status: number; body: JsonValue };

function answer(status: number, body: JsonValue): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(JSON.parse(serialised)),
    text: () => Promise.resolve(serialised),
  } as Response;
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function mkThread(id: string, participants: string[], meetingActive: boolean): AD791aChatThreadView {
  return {
    id,
    title: id,
    participants,
    created_at: 1,
    last_active_at: 1,
    metadata: {
      ...(participants.length === 2 ? { is_default: true } : {}),
      ...(meetingActive ? { meeting_active: true } : {}),
    },
  };
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(answer(200, {
        primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(answer(200, { memories: [] }));
    if (url.endsWith('/profile')) {
      return Promise.resolve(answer(200, { voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 } }));
    }
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(answer(200, { thread_id: threadId, messages: [] }));
    }
    if (url === CHAT_URL && method === 'POST') return Promise.resolve(answer(chatAnswer.status, chatAnswer.body));
    return Promise.resolve(answer(200, {}));
  }));
}

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    agents: new Map(),
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    threadMessages: new Map(),
    artifactsByThread: new Map(),
    selectedArtifactId: null,
    meetingChatVisible: true,
    callAudioEnabled: true,
    typingAgent: null,
    voiceEnabled: false,
    chatDrafts: {},
  });
}

function seed(thread: AD791aChatThreadView): void {
  localStorage.setItem(TTS_KEY, '0');
  localStorage.setItem(MIC_KEY, 'conversation');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Host')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, thread.id]]),
    chatThreads: new Map([[thread.id, thread]]),
    threadMessages: new Map([[thread.id, []]]),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: false,
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const cb of [...hardware.transcripts]) cb(text); await flush(); });
}

function chatPosts(): Array<{ body: JsonValue; headers: Headers }> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === CHAT_URL && init?.method === 'POST')
    .map(([, init]) => ({
      body: JSON.parse(String(init?.body ?? '{}')) as JsonValue,
      headers: new Headers(init?.headers),
    }));
}

function conversation(): Array<{ role: string; text: string }> {
  return (useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? [])
    .map((message) => ({ role: message.role, text: message.text }));
}

function systemNotes(): string[] {
  return conversation().filter((message) => message.role === 'system').map((message) => message.text);
}

/** Mounts the 1:1 chat with the open mic armed: in a live call (`meetingActive`) the chat send posts each turn;
 *  outside a call the conversation controller does. */
async function openMic(meetingActive: boolean): Promise<void> {
  const thread = mkThread('dm', ['captain', AGENT_ID], meetingActive);
  seed(thread);
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} threadId={thread.id} />);
    await Promise.resolve();
  });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  await act(async () => { await flush(); });
  expect(getConversationState()).toBe('listening');
  expect(hardware.transcripts.size).toBe(1);
  expect(systemNotes()).toEqual([]);
}

beforeEach(() => {
  for (const mock of Object.values(mocks)) mock.mockReset();
  mocks.onSpeechEvent.mockReturnValue(() => {});
  mocks.startCameraStream.mockResolvedValue(undefined);
  mocks.stopCameraStream.mockResolvedValue(undefined);
  hardware.transcripts.clear();
  hardware.pcm.clear();
  resetMicArbiter();
  _resetConversationControllerForTests();
  chatAnswer = { status: 200, body: { response: 'Answer.' } };
  localStorage.clear();
  resetStore();
  installNetwork();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', {
      configurable: true,
      value: vi.fn(),
    });
  }
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  window.history.replaceState({}, '', '/');
});

describe('BF-1102 the DM posts carry the page\'s crew-scope token; a crew-scope refusal is a system note', () => {
  // V-S1: a live 1:1 call; the Captain's spoken turn is posted by the chat send (ProfileChatTab.tsx:2291)
  it('V-S1 a call turn posts with the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    await openMic(true);

    await captainSays('one');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['one']);
    expect('attachment_ids' in posts[0].body).toBe(true);
    expect(posts[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  // V-S2: the same turn with no token in the page, refused by the route's crew-scope check
  it('V-S2 a refused call turn is a system note, not an agent "(no response)", and is not spoken', async () => {
    chatAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    await openMic(true);

    await captainSays('one');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(conversation().at(-1)).toEqual({ role: 'system', text: REQUIRED }));
    expect(conversation().some((message) => message.role === 'agent')).toBe(false);
    expect(mocks.speakResponse.mock.calls.some((call) => String(call[0]).includes('Nothing was sent'))).toBe(false);
  });

  // V-O1: the 1:1 open mic outside a call; the turn is posted by the conversation controller (conversationController.ts:660)
  it('V-O1 an open-mic turn posts with the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await openMic(false);

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    expect('attachment_ids' in posts[0].body).toBe(false);
    expect(posts[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  // V-O2: the open-mic turn refused because the vessel cannot read its token
  it('V-O2 a refused open-mic turn is a system note and the mic listens again', async () => {
    chatAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    await openMic(false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(systemNotes()).toEqual([UNAVAILABLE]));
    expect(getConversationState()).toBe('listening');
  });

  // V-O3 (guard): any other non-OK answer behaves as before
  it('V-O3 an open-mic turn answered 404 adds no note and the mic listens again', async () => {
    chatAnswer = { status: 404, body: { detail: `Agent ${AGENT_ID} not found` } };
    await openMic(false);

    await captainSays('hello');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(1);
    expect(getConversationState()).toBe('listening');
    expect(systemNotes()).toEqual([]);
  });

  // V-N0 (guard): no token in the page
  it('V-N0 with no token in the page the open-mic post has no Authorization header', async () => {
    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await openMic(false);

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts).toHaveLength(1);
    expect(posts[0].headers.has('Authorization')).toBe(false);
    expect(posts[0].headers.get('Content-Type')).toBe('application/json');
  });
});
