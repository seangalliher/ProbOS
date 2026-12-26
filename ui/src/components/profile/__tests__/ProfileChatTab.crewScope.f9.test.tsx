/** BF-1102 (#2034 F9): the HXI's direct-message posts carry the page's crew-scope token, and a refusal by the route's
 *  crew-scope check is shown above the composer. Real ProfileChatTab, conversation controller, speech arbiter and crewScopeFetch;
 *  doubles only at the edges (the network, the speech-to-text and voice-activity taps, speech output), as in
 *  ProfileChatTab.bf1088.test.tsx. */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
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
const OTHER_ID = 'f9-other';
const OTHER_CHAT_URL = `/api/agent/${OTHER_ID}/chat`;
const CHAT_URL = `/api/agent/${AGENT_ID}/chat`;
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
const TOKEN = 'tok-f9';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';
const REFUSED = "The token in this page's address was refused. Nothing was sent.";
/** BF-1111: `denialNotice` for the reason `rbac` (`chat/policyDenial.ts`), and an AD-809 `/personality` answer. */
const POLICY = 'Policy refused this request (rbac). Nothing was sent.';
const PERSONALITY = 'Personality set to `formal` for this thread.';

type JsonValue = Record<string, unknown>;

/** What the agent's chat route answers in the current case. */
let chatAnswer: { status: number; body: JsonValue };
/** The responses the chat route gave in the current case (V-O3 reads whether a body was read). */
const chatResponses: Response[] = [];

function answer(status: number, body: JsonValue): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn(() => Promise.resolve(JSON.parse(serialised))),
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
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
    if (url === CHAT_URL && method === 'POST') {
      const response = answer(chatAnswer.status, chatAnswer.body);
      chatResponses.push(response);
      return Promise.resolve(response);
    }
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
    composerDrafts: new Map(), // BF-1111: the composer's draft; since BF-1135 an open-mic turn leaves it alone (H2)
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

function threadRows(): Array<{ role: string; text: string }> {
  return (useStore.getState().threadMessages.get('dm') ?? [])
    .map((message) => ({ role: message.role, text: message.text }));
}

/** The crew-scope notice above the composer, or `null`. */
function notice(): HTMLElement | null {
  return screen.queryByTestId('bf1102-crew-scope-notice');
}

/** A 1:1 chat with no thread (a cold chat): the displayed transcript is the per-agent buffer
 *  (`selectTranscriptMessages`). `withOpenMic` stores the conversation mic mode. */
function seedCold(withOpenMic: boolean): void {
  localStorage.setItem(TTS_KEY, '0');
  if (withOpenMic) localStorage.setItem(MIC_KEY, 'conversation');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Host')], [OTHER_ID, mkAgent(OTHER_ID, 'Other')]]),
  });
}

function sendTyped(text: string): void {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

/** BF-1111: mounts the 1:1 chat on the warm thread `dm` with no open mic (P1, H3). */
async function mountWarm(): Promise<void> {
  seed(mkThread('dm', ['captain', AGENT_ID], false));
  localStorage.removeItem(MIC_KEY);
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} threadId="dm" />);
    await flush();
  });
  expect(useStore.getState().threadIdByAgent.get(AGENT_ID)).toBe('dm');
  expect(notice()).toBeNull();
}

/** Mounts the 1:1 chat with the open mic armed, in a live call (`meetingActive`) or outside one. The chat send posts each
 *  turn in both (BF-1135). `warm` mounts it on the thread `dm`; otherwise with no thread. */
async function openMic(meetingActive: boolean, warm = true): Promise<void> {
  const thread = mkThread('dm', ['captain', AGENT_ID], meetingActive);
  if (warm) seed(thread);
  else seedCold(true);
  await act(async () => {
    render(warm ? <ProfileChatTab agentId={AGENT_ID} threadId={thread.id} /> : <ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  await act(async () => { await flush(); });
  expect(getConversationState()).toBe('listening');
  expect(hardware.transcripts.size).toBe(1);
  expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(warm);
  expect(notice()).toBeNull();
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
  chatResponses.length = 0;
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

describe('BF-1102 the DM posts carry the page\'s crew-scope token; a crew-scope refusal is shown above the composer', () => {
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

  // V-S2: the same turn with no token in the page, refused by the route's crew-scope check, in the warm thread `dm`
  it('V-S2 a refused call turn in a warm thread is shown above the composer and adds no agent or system row', async () => {
    chatAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    await openMic(true);

    await captainSays('one');

    const posts = chatPosts();
    expect(posts).toHaveLength(1);
    expect(posts[0].body.thread_id).toBe('dm');
    await waitFor(() => expect(notice()?.textContent).toBe(REQUIRED));
    expect(threadRows().some((message) => message.role !== 'user')).toBe(false);
    expect(conversation().some((message) => message.role !== 'user')).toBe(false);
  });

  // V-S3: a typed send in a 1:1 chat with no thread (a cold chat), refused by the route's crew-scope check
  it('V-S3 a refused typed send in a cold chat is shown above the composer, for its agent, until the next send', async () => {
    chatAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedCold(false);
    const view = render(<ProfileChatTab agentId={AGENT_ID} />);
    await act(async () => { await flush(); });
    expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(false);
    expect(notice()).toBeNull();

    sendTyped('typed');
    await act(async () => { await flush(); });

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['typed']);
    expect('thread_id' in posts[0].body).toBe(false);
    await waitFor(() => expect(notice()?.textContent).toBe(REQUIRED));
    expect(conversation()).toEqual([{ role: 'user', text: 'typed' }]);

    await act(async () => { view.rerender(<ProfileChatTab agentId={OTHER_ID} />); await flush(); });
    expect(notice()).toBeNull();
    await act(async () => { view.rerender(<ProfileChatTab agentId={AGENT_ID} />); await flush(); });
    expect(notice()?.textContent).toBe(REQUIRED);

    chatAnswer = { status: 200, body: { response: 'Answer.' } };
    sendTyped('again');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(2);
    expect(notice()).toBeNull();
  });

  // V-O1: the 1:1 open mic outside a call; since BF-1135 the chat send posts the turn, so its body names the attachments
  it('V-O1 an open-mic turn posts with the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await openMic(false);

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    expect(posts[0].body.attachment_ids).toEqual([]);
    expect(posts[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  // V-O2: the open-mic turn refused because the vessel cannot read its token, in the warm thread `dm`
  it('V-O2 a refused open-mic turn in a warm thread is shown above the composer, the mic keeps hearing and the next turn clears it', async () => {
    chatAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    await openMic(false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(UNAVAILABLE));
    expect(getConversationState()).toBe('silence_pending');
    expect(conversation().some((message) => message.role === 'system')).toBe(false);

    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await captainSays('again');

    expect(chatPosts()).toHaveLength(2);
    expect(notice()).toBeNull();
  });

  // V-O3: any other non-OK answer is the vessel's error, named above the composer as for a typed send (BF-1137)
  it('V-O3 an open-mic turn answered 404 adds no notice and no agent row, names the error and the mic keeps hearing', async () => {
    chatAnswer = { status: 404, body: { detail: `Agent ${AGENT_ID} not found` } };
    await openMic(false);

    await captainSays('hello');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(1);
    expect(chatResponses).toHaveLength(1);
    expect(getConversationState()).toBe('silence_pending');
    expect(notice()).toBeNull();
    expect(screen.queryByText(`The vessel answered with an error (status 404): Agent ${AGENT_ID} not found`)).not.toBeNull();
    expect(conversation()).toEqual([{ role: 'user', text: 'hello' }]);
  });

  // V-O4: the open mic in a 1:1 chat with no thread (a cold chat); the page's token is refused
  it('V-O4 a refused open-mic turn in a cold chat is shown above the composer and the mic keeps hearing', async () => {
    window.history.replaceState({}, '', '/?token=stale');
    chatAnswer = { status: 401, body: { detail: 'invalid_token' } };
    await openMic(false, false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(REFUSED));
    expect(getConversationState()).toBe('silence_pending');
    expect(conversation().some((message) => message.role === 'system')).toBe(false);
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

  // V-F1: the Captain's typed message to f9-host is unanswered when he switches to f9-other and speaks; the route
  // refuses both. Since BF-1135 his words to f9-other wait for the first answer, so f9-host's refusal comes first.
  it('V-F1 words to another agent wait for the typed turn, and each refusal is shown for its own agent', async () => {
    localStorage.setItem(`hxi_chat_mic_mode_${OTHER_ID}`, 'conversation');
    localStorage.setItem(`hxi_chat_tts_${OTHER_ID}`, '0');
    seedCold(false);
    const route = vi.mocked(global.fetch).getMockImplementation();
    const held: Array<() => void> = [];
    vi.mocked(global.fetch).mockImplementation((input, init) => {
      if (String(input) === CHAT_URL && init?.method === 'POST') {
        const late = answer(401, { detail: 'missing_or_malformed_authorization' });
        chatResponses.push(late);
        return new Promise<Response>((resolve) => { held.push(() => resolve(late)); });
      }
      if (String(input) === OTHER_CHAT_URL && init?.method === 'POST') {
        const refused = answer(401, { detail: 'missing_or_malformed_authorization' });
        chatResponses.push(refused);
        return Promise.resolve(refused);
      }
      return route!(input, init);
    });
    try {
      const view = render(<ProfileChatTab agentId={AGENT_ID} />);
      await act(async () => { await flush(); });
      expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(false);
      expect(notice()).toBeNull();

      sendTyped('to host');
      await act(async () => { await flush(); });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['to host']);
      expect(held).toHaveLength(1);

      await act(async () => { view.rerender(<ProfileChatTab agentId={OTHER_ID} />); await flush(); });
      await waitFor(() => expect(getConversationState()).toBe('listening'));
      await act(async () => { await flush(); });
      expect(getConversationState()).toBe('listening');
      expect(hardware.transcripts.size).toBe(1);
      expect(notice()).toBeNull();

      await captainSays('to other');
      expect(screen.getByTestId('bf1088-held-utterance').textContent)
        .toBe('Held until the reply ends, then sent: "to other"');
      expect(chatResponses).toHaveLength(1);

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(notice()).toBeNull();

      await act(async () => { await vi.advanceTimersByTimeAsync(6000); });
      await act(async () => { await flush(); });
      expect(chatResponses).toHaveLength(2);
      expect(notice()?.textContent).toBe(REQUIRED);

      await act(async () => { view.rerender(<ProfileChatTab agentId={AGENT_ID} />); await flush(); });
      expect(notice()).toBeNull();
      expect(conversation()).toEqual([{ role: 'user', text: 'to host' }]);
    } finally {
      for (const release of held.splice(0)) release();
    }
  });

  // V-F2: the page's token cannot be read on the vessel yet (BF-908's lock); the Captain's spoken turn to f9-host is
  // unanswered when he types to the same agent. Since BF-1135 a typed send waits for the spoken turn, so the spoken
  // turn's 403 comes first and is shown; the typed send is then answered (the lock has cleared) and clears it.
  it('V-F2 a message typed while a spoken turn is unanswered waits in the composer, and sending it clears the refusal', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    await openMic(false, false);
    const route = vi.mocked(global.fetch).getMockImplementation();
    const held: Array<() => void> = [];
    let chatCalls = 0;
    vi.mocked(global.fetch).mockImplementation((input, init) => {
      if (String(input) === CHAT_URL && init?.method === 'POST') {
        chatCalls += 1;
        if (chatCalls === 1) {
          const late = answer(403, { detail: 'crew_scope_token_unavailable' });
          chatResponses.push(late);
          return new Promise<Response>((resolve) => { held.push(() => resolve(late)); });
        }
      }
      return route!(input, init);
    });
    try {
      await captainSays('spoken');
      const spoken = chatPosts();
      expect(spoken.map((post) => post.body.message)).toEqual(['spoken']);
      expect(spoken[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
      expect(held).toHaveLength(1);
      expect(getConversationState()).toBe('silence_pending');

      sendTyped('typed');
      await act(async () => { await flush(); });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['spoken']);
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('value', 'typed');
      expect(notice()).toBeNull();

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(notice()?.textContent).toBe(UNAVAILABLE);

      await act(async () => {
        fireEvent.keyDown(screen.getByPlaceholderText('Message...'), { key: 'Enter' });
        await flush();
      });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['spoken', 'typed']);
      expect(notice()).toBeNull();
    } finally {
      for (const release of held.splice(0)) release();
    }
  });
});

describe('BF-1111 a policy refusal is shown above the composer, and no system row is posted back as a turn', () => {
  // P1: a typed send in the warm thread `dm`, refused by policy (the vessel's 403, api.py's intent_denied body)
  it('P1 a policy refusal in a warm thread is shown above the composer and adds no system or agent row', async () => {
    chatAnswer = { status: 403, body: { error: 'intent_denied', reason: 'rbac' } };
    await mountWarm();

    sendTyped('typed');
    await act(async () => { await flush(); });

    expect(chatPosts().map((post) => post.body.thread_id)).toEqual(['dm']);
    await waitFor(() => expect(notice()?.textContent).toBe(POLICY));
    expect(conversation()).toEqual([{ role: 'user', text: 'typed' }]);
    expect(threadRows().some((message) => message.role !== 'user')).toBe(false);
  });

  // P2: a typed send in a 1:1 chat with no thread (a cold chat), refused by policy; the 403 body names no thread
  it('P2 a policy refusal in a cold chat is shown above the composer, not in the transcript, until the next send', async () => {
    chatAnswer = { status: 403, body: { error: 'intent_denied', reason: 'rbac' } };
    seedCold(false);
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await act(async () => { await flush(); });
    expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(false);

    sendTyped('typed');
    await act(async () => { await flush(); });

    expect(chatPosts().map((post) => 'thread_id' in post.body)).toEqual([false]);
    await waitFor(() => expect(notice()?.textContent).toBe(POLICY));
    expect(screen.getAllByText(POLICY)).toHaveLength(1);
    expect(conversation()).toEqual([{ role: 'user', text: 'typed' }]);

    chatAnswer = { status: 200, body: { response: 'Answer.' } };
    sendTyped('again');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(2);
    expect(notice()).toBeNull();
  });

  // H1: a cold chat whose buffer holds 20 turns, then a system row (AD-809's /personality answer is one)
  it('H1 a typed send posts as history the last 20 turns of the buffer and no system row', async () => {
    seedCold(false);
    const turns: Array<{ role: 'user' | 'agent'; text: string }> = Array.from({ length: 20 }, (_, index) => ({
      role: index % 2 === 0 ? 'user' : 'agent',
      text: `turn ${index}`,
    }));
    for (const turn of turns) useStore.getState().addAgentMessage(AGENT_ID, turn.role, turn.text);
    useStore.getState().addAgentMessage(AGENT_ID, 'system', PERSONALITY);
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await act(async () => { await flush(); });

    sendTyped('next');
    await act(async () => { await flush(); });

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['next']);
    expect(posts[0].body.history).toEqual(turns);
  });

  // H2: the 1:1 open mic outside a call, in the warm thread `dm`. BF-1135 (#2034 F286): the rows carry their text under
  // `text`, the key the vessel reads; before, the controller posted it under `content` and this case did not say so.
  it('H2 an open-mic turn posts as history the buffer turns and no system row', async () => {
    await openMic(false);
    await act(async () => {
      useStore.getState().addAgentMessage(AGENT_ID, 'user', 'before');
      useStore.getState().addAgentMessage(AGENT_ID, 'system', PERSONALITY);
      useStore.getState().addAgentMessage(AGENT_ID, 'agent', 'reply');
      await flush();
    });

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    expect(posts[0].body.history).toEqual([{ role: 'user', text: 'before' }, { role: 'agent', text: 'reply' }]);
  });

  // H3: AD-809's /personality answer in the warm thread `dm`, then the Captain's next message
  it('H3 the next send after a /personality answer does not post that answer as the agent\'s turn', async () => {
    chatAnswer = { status: 200, body: { system: true, response: PERSONALITY, thread_id: 'dm', applied: 'formal' } };
    await mountWarm();

    sendTyped('/personality formal');
    await act(async () => { await flush(); });
    expect(conversation()).toEqual([
      { role: 'user', text: '/personality formal' },
      { role: 'system', text: PERSONALITY },
    ]);
    expect(notice()).toBeNull();

    chatAnswer = { status: 200, body: { response: 'Answer.' } };
    sendTyped('next');
    await act(async () => { await flush(); });

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['/personality formal', 'next']);
    expect(posts[1].body.history).toEqual([{ role: 'user', text: '/personality formal' }]);
  });
});
