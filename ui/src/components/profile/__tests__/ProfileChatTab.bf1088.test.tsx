/** BF-1088 (#2183): in a call, what the Captain says while the agent's reply is pending is held by the
 *  conversation controller, shown above the composer, and sent as his next turn once the reply is over.
 *
 *  Real ProfileChatTab, conversation controller and speech arbiter. Doubles only at the edges: the network, the
 *  speech-to-text and voice-activity taps, and speech output. The speech-output doubles never raise a speaking
 *  state, so the reply signal the call arm hands the controller is its send-pending flag alone: false at a
 *  case's first utterance, true at its second.
 */
import {
  act,
  cleanup,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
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
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'audio-host';
const PEER_ID = 'audio-peer';
const OTHER_AGENT_ID = 'audio-other';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;

type JsonValue = Record<string, unknown>;
type Deferred<T> = {
  promise: Promise<T>;
  resolve: (value: T) => void;
};

/** The answers to the first Captain turn of each kind; every later turn is answered at once. */
let firstChat: Deferred<JsonValue>;
let firstGroup: Deferred<JsonValue>;

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

async function renderProfileChat(
  props: { agentId: string; threadId?: string },
): Promise<void> {
  await act(async () => {
    render(<ProfileChatTab {...props} />);
    await Promise.resolve();
  });
}

function response(body: JsonValue | Promise<JsonValue>): Response {
  return {
    ok: true,
    status: 200,
    json: () => Promise.resolve(body),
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

function mkThread(
  id: string,
  participants: string[],
  meetingActive = false,
): AD791aChatThreadView {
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
  let chatTurns = 0;
  let groupTurns = 0;
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';

    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'browser',
        engine: 'browser',
        backend_available: true,
        healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (url.endsWith('/profile')) {
      return Promise.resolve(response({
        voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 },
      }));
    }
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(response({ thread_id: threadId, messages: [] }));
    }
    if (/\/api\/threads\/[^/?]+\/messages$/.test(url) && method === 'POST') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      groupTurns += 1;
      return Promise.resolve(response(
        groupTurns === 1
          ? firstGroup.promise
          : { id: `group-response-${groupTurns}`, thread_id: threadId, per_agent_replies: [] },
      ));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') {
      const body = JSON.parse(String(init?.body ?? '{}')) as { system_trigger?: boolean };
      if (body.system_trigger) return Promise.resolve(response({ response: 'Greeting response.' }));
      chatTurns += 1;
      return Promise.resolve(response(
        chatTurns === 1 ? firstChat.promise : { response: 'Second answer.' },
      ));
    }
    return Promise.resolve(response({}));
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
    composerDrafts: new Map(),
  });
}

function seed(
  thread: AD791aChatThreadView,
  opts: { tts: boolean; callAudio: boolean; conversation?: boolean },
): void {
  localStorage.setItem(TTS_KEY, opts.tts ? '1' : '0');
  if (opts.conversation) localStorage.setItem(MIC_KEY, 'conversation');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([
      [AGENT_ID, mkAgent(AGENT_ID, 'Host')],
      [PEER_ID, mkAgent(PEER_ID, 'Peer')],
      [OTHER_AGENT_ID, mkAgent(OTHER_AGENT_ID, 'Other')],
    ]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, thread.id]]),
    chatThreads: new Map([[thread.id, thread]]),
    threadMessages: new Map([[thread.id, []]]),
    callAudioEnabled: opts.callAudio,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: false,
  });
}

function setMeeting(threadId: string, active: boolean): void {
  const current = useStore.getState().chatThreads.get(threadId);
  if (!current) throw new Error(`missing thread ${threadId}`);
  useStore.getState().setChatThread({
    ...current,
    metadata: { ...(current.metadata ?? {}), meeting_active: active },
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const cb of [...hardware.transcripts]) cb(text); await flush(); });
}

async function advance(ms: number): Promise<void> {
  const before = Date.now();
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  expect(Date.now() - before).toBeGreaterThanOrEqual(ms);
}

function postsTo(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>);
}

/** The Captain's turns posted to the agent's chat endpoint (the call-open trigger is not one). */
function chatPosts(): Array<Record<string, unknown>> {
  return postsTo(`/api/agent/${AGENT_ID}/chat`).filter((body) => body.system_trigger !== true);
}

function groupPosts(threadId: string): Array<Record<string, unknown>> {
  return postsTo(`/api/threads/${threadId}/messages`);
}

function heldLine(): HTMLElement | null {
  return screen.queryByTestId('bf1088-held-utterance');
}

function expectHeldLine(text: string): void {
  const line = screen.getByTestId('bf1088-held-utterance');
  expect(line.getAttribute('role')).toBe('status');
  expect(line.textContent).toBe(`Held until the reply ends, then sent: "${text}"`);
}

function agentMessages(): string[] {
  return (useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? [])
    .filter((message) => message.role === 'agent')
    .map((message) => message.text);
}

async function answerFirstChat(): Promise<void> {
  await act(async () => { firstChat.resolve({ response: 'First answer.' }); await flush(); });
  expect(agentMessages()).toContain('First answer.');
}

async function startCall(thread: AD791aChatThreadView): Promise<void> {
  seed(thread, { tts: false, callAudio: true, conversation: true });
  await renderProfileChat({ agentId: AGENT_ID, threadId: thread.id });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  await act(async () => { await flush(); });
  expect(getConversationState()).toBe('listening');
  expect(hardware.transcripts.size).toBe(1);
}

/** A live 1:1 call whose first utterance is sent and unanswered, then a second utterance: held and shown. */
async function holdSecondUtterance(): Promise<AD791aChatThreadView> {
  const thread = mkThread('dm', ['captain', AGENT_ID], true);
  await startCall(thread);
  await captainSays('one');
  expect(chatPosts().map((body) => body.message)).toEqual(['one']);
  await captainSays('two');
  expect(chatPosts().map((body) => body.message)).toEqual(['one']);
  expectHeldLine('two');
  return thread;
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
  firstChat = deferred<JsonValue>();
  firstGroup = deferred<JsonValue>();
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
});

describe('BF-1088 call speech held while the agent\'s reply is pending', () => {
  // X1 (section 4): in a 1:1 call, speech while the first reply is pending is held and shown, then sent as the next turn.
  it('one_to_one_call_speech_during_a_pending_reply_is_held_shown_and_sent_next', async () => {
    await holdSecondUtterance();

    await answerFirstChat();
    expect(chatPosts()).toHaveLength(1);
    await advance(6000);

    const posts = chatPosts();
    expect(posts.map((body) => body.message)).toEqual(['one', 'two']);
    expect(posts[1].history).toContainEqual({ role: 'agent', text: 'First answer.' });
    expect(heldLine()).toBeNull();
  });

  // X2 (section 4): in a group call, speech while the crew's reply is pending is held and shown, then sent as the next turn.
  it('group_call_speech_during_a_pending_reply_is_held_and_sent_next', async () => {
    const thread = mkThread('group', ['captain', AGENT_ID, PEER_ID], true);
    await startCall(thread);
    await captainSays('one');
    expect(groupPosts(thread.id).map((body) => body.body)).toEqual(['one']);
    await captainSays('two');
    expect(groupPosts(thread.id).map((body) => body.body)).toEqual(['one']);
    expectHeldLine('two');

    await act(async () => {
      firstGroup.resolve({
        id: 'group-response-1',
        thread_id: thread.id,
        per_agent_replies: [{ agent_id: AGENT_ID, callsign: 'Host', text: 'Group answer.' }],
      });
      await flush();
    });
    expect(groupPosts(thread.id)).toHaveLength(1);
    await advance(6000);

    expect(groupPosts(thread.id).map((body) => body.body)).toEqual(['one', 'two']);
    expect(chatPosts()).toHaveLength(0);
    expect(heldLine()).toBeNull();
  });

  // X3 (section 4): ending the call ends the wait: the line goes, the words go back to the composer (BF-1138), and they are never sent.
  it('ending_the_call_gives_held_speech_back', async () => {
    const thread = await holdSecondUtterance();

    act(() => { setMeeting(thread.id, false); });
    expect(heldLine()).toBeNull();
    expect(useStore.getState().composerDrafts.get(`thread:${thread.id}`)?.text).toBe('two');
    await answerFirstChat();
    await advance(10000);

    expect(chatPosts().map((body) => body.message)).toEqual(['one']);
  });

  // X4 (section 4): a newer arm of the controller takes the call's place: the held speech's line goes, the words go back to the composer (BF-1138), and they are never sent.
  it('a_newer_arm_clears_the_held_line', async () => {
    await holdSecondUtterance();

    act(() => { armConversationMode({ agentId: 'other-arm' }); });
    expect(getConversationState()).toBe('listening');
    expect(heldLine()).toBeNull();
    expect(useStore.getState().composerDrafts.get('thread:dm')?.text).toBe('two');
    await answerFirstChat();
    await advance(10000);

    expect(chatPosts().map((body) => body.message)).toEqual(['one']);
  });
});
