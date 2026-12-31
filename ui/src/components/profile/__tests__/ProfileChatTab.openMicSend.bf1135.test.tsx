/** BF-1135 (#2034 F286, F269, F282, F283, F270): in conversation mode the 1:1 chat sends each spoken turn through the
 *  composer's own send path. BF-1194 (the last describe): an answer whose `response` is not text is no reply.
 *
 *  Real ProfileChatTab, conversation controller, barge-in detector and mic arbiter. Doubles only at the edges: the
 *  network, the speech-to-text and voice-activity taps, speech output (a bus on which `stopSpeaking` ends what plays) and
 *  the meeting voice. `speakResponse` records its call and starts nothing; a case starts speech itself (`agentSpeaks`).
 */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

type SpeechEvent = { type: 'start' | 'end'; agent_id: string; utterance_id: number; final?: boolean };
type PcmHandler = { onFrame?: (frame: Float32Array, sampleRate: number, score: number) => void };

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  pcm: new Set<PcmHandler>(),
}));

const speech = vi.hoisted(() => {
  const listeners = new Set<(event: SpeechEvent) => void>();
  let playing: string | null = null;
  const emit = (event: SpeechEvent): void => {
    for (const listener of [...listeners]) listener(event);
  };
  return {
    listeners,
    start(agentId: string): void {
      playing = agentId;
      emit({ type: 'start', agent_id: agentId, utterance_id: 1 });
    },
    stop(): void {
      if (playing === null) return;
      const agentId = playing;
      playing = null;
      emit({ type: 'end', agent_id: agentId, utterance_id: 1, final: true });
    },
    reset(): void {
      listeners.clear();
      playing = null;
    },
  };
});

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  stopSpeaking: vi.fn(),
  speakMeetingReplies: vi.fn(),
  /** One function for every render, as production's `useCallback` is: the open mic's arm depends on it. */
  stopMeetingReplies: vi.fn(),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: mocks.stopSpeaking,
  stopSpeakingFor: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: (listener: (event: SpeechEvent) => void) => {
    speech.listeners.add(listener);
    return () => { speech.listeners.delete(listener); };
  },
  prewarmTts: vi.fn(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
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
  subscribePcm: (handler: PcmHandler) => {
    hardware.pcm.add(handler);
    return () => { hardware.pcm.delete(handler); };
  },
}));

vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: null,
    stopReplies: mocks.stopMeetingReplies,
  }),
}));

vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { resetSharedSpeechLedger } from '../speechLedgerStore';
import { useStore, type AD791aChatThreadView, type ComposerDraft } from '../../../store/useStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../store/useSettingsStore';
import type { Agent, ChatAttachment } from '../../../store/types';
import {
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'bf1135-host';
const PEER_ID = 'bf1135-peer';
/** The agent's default thread, a second 1:1 thread (the one a case opens), and a room of two crew members. */
const DEFAULT_THREAD = 'dm-default';
const OPEN = 'dm-second';
const ROOM = 'room';
const CHAT_URL = `/api/agent/${AGENT_ID}/chat`;
const POLICY = 'Policy refused this request (rbac). Nothing was sent.';
const CUE_TEXT = 'Open mic off. Press the mic to turn it back on.';
const NOT_SENT = 'Message not sent. Draft retained for retry.';
/** About -20 dBFS: over the detector's default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
const ATTACHMENT: ChatAttachment = {
  attachment_id: 'a'.repeat(64), url: '/a', mime: 'text/plain', sha256: 'a'.repeat(64), size_bytes: 1, filename: 'notes.txt',
};

type JsonValue = Record<string, unknown>;
/** A string body is an answer that is not JSON. */
type Answer = { status: number; body: JsonValue | string };
/** `'no answer'` is a request that fails: the vessel is stopped, or the connection breaks. */
type Reply = Answer | 'no answer';
type Deferred<T> = { promise: Promise<T>; resolve: (value: T) => void };

/** The chat route's answers, in order; when it is empty the route answers "Answer.". */
let chatAnswers: Array<Reply | Promise<Reply>>;
/** The room route's answers, in order; when it is empty the route answers `roomAnswer`. */
let roomAnswers: Array<Reply | Promise<Reply>>;
let roomAnswer: Answer;
/** The mounted tab. */
let view: ReturnType<typeof render>;
/** The voice profile the agent's profile route names; null for none. */
let voiceProfile: JsonValue | null;
let snapshotBefore: ConfigSnapshot | null;

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

function ok(body: JsonValue): Answer {
  return { status: 200, body };
}

function toResponse({ status, body }: Answer): Response {
  const serialised = typeof body === 'string' ? body : JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => JSON.parse(serialised) as unknown,
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}

async function respond(pending: Reply | Promise<Reply>): Promise<Response> {
  const reply = await pending;
  if (reply === 'no answer') throw new TypeError('Failed to fetch');
  return toResponse(reply);
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return toResponse(ok({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true }));
    }
    if (url.endsWith('/chat/history')) return toResponse(ok({ memories: [] }));
    if (url === `/api/agent/${AGENT_ID}/profile`) return toResponse(ok(voiceProfile === null ? {} : { voiceProfile }));
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return toResponse(ok({ thread_id: threadId, messages: [] }));
    }
    if (url === `/api/threads/${ROOM}/messages` && method === 'POST') return respond(roomAnswers.shift() ?? roomAnswer);
    if (url === CHAT_URL && method === 'POST') return respond(chatAnswers.shift() ?? ok({ response: 'Answer.' }));
    return toResponse(ok({}));
  }));
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

function mkThread(id: string, participants: string[], metadata: JsonValue = {}): AD791aChatThreadView {
  return { id, title: id, participants, created_at: 1, last_active_at: 1, metadata };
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

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

/** The profile chat in conversation mode with its open mic armed: on `openThread` as the full HXI opens one
 *  (`activeProfileThreadId`), or, for null, a chat that has no thread yet. With `call` every thread has a live call. The
 *  function it returns opens another thread the same way, or, with `prop`, through the `threadId` prop, as CompactApp and
 *  MobileShell do. */
async function mount(
  openThread: string | null, opts: { tts?: boolean; call?: boolean; prop?: boolean } = {},
): Promise<(threadId: string) => Promise<void>> {
  const live: JsonValue = opts.call ? { meeting_active: true } : {};
  const tab = (threadId: string | null) => (opts.prop && threadId !== null
    ? <ProfileChatTab agentId={AGENT_ID} threadId={threadId} /> : <ProfileChatTab agentId={AGENT_ID} />);
  localStorage.setItem(`hxi_chat_mic_mode_${AGENT_ID}`, 'conversation');
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, opts.tts ? '1' : '0');
  const threads = openThread === null ? [] : [
    mkThread(DEFAULT_THREAD, ['captain', AGENT_ID], { is_default: true, ...live }),
    mkThread(OPEN, ['captain', AGENT_ID], live),
    mkThread(ROOM, ['captain', AGENT_ID, PEER_ID], live),
  ];
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: openThread,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Host')], [PEER_ID, mkAgent(PEER_ID, 'Peer')]]),
    threadIdByAgent: openThread === null ? new Map() : new Map([[AGENT_ID, DEFAULT_THREAD]]),
    chatThreads: new Map(threads.map((thread) => [thread.id, thread])),
  });
  await act(async () => { view = render(tab(openThread)); await flush(); });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  await act(async () => { await flush(); });
  expect(getConversationState()).toBe('listening');
  expect(hardware.transcripts.size).toBe(1);
  return async (threadId) => {
    await act(async () => {
      if (opts.prop) view.rerender(tab(threadId));
      else useStore.setState({ activeProfileThreadId: threadId });
      await flush();
    });
  };
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const listener of [...hardware.transcripts]) listener(text); await flush(); });
}

function agentSpeaks(): void {
  act(() => { speech.start(AGENT_ID); });
}

/** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
function voiceFrames(count: number): void {
  act(() => {
    for (let i = 0; i < count; i += 1) {
      for (const handler of [...hardware.pcm]) handler.onFrame?.(LOUD, 16000, 0.95);
    }
  });
}

async function settle<T>(pending: Deferred<T>, answer: NoInfer<T>): Promise<void> {
  await act(async () => { pending.resolve(answer); await flush(); });
}

async function advance(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

function postsTo(url: string): JsonValue[] {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as JsonValue);
}

const chatPosts = (): JsonValue[] => postsTo(CHAT_URL).filter((body) => body.system_trigger !== true);
const said = (): unknown[] => chatPosts().map((body) => body.message);
const roomPosts = (): JsonValue[] => postsTo(`/api/threads/${ROOM}/messages`);

function rows(threadId: string): Array<{ role: string; text: string }> {
  return (useStore.getState().threadMessages.get(threadId) ?? []).map(({ role, text }) => ({ role, text }));
}

function conversation(): Array<{ role: string; text: string }> {
  return (useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? []).map(({ role, text }) => ({ role, text }));
}

const composer = (): HTMLInputElement => screen.getByPlaceholderText<HTMLInputElement>('Message...');
const draftOf = (threadId: string): ComposerDraft | undefined => useStore.getState().composerDrafts.get(`thread:${threadId}`);
const heldText = (): string | null => screen.queryByTestId('bf1088-held-utterance')?.textContent ?? null;
const noticeText = (): string | null => screen.queryByTestId('bf1102-crew-scope-notice')?.textContent ?? null;

function type(text: string): void {
  fireEvent.change(composer(), { target: { value: text } });
}

async function pressEnter(): Promise<void> {
  await act(async () => { fireEvent.keyDown(composer(), { key: 'Enter' }); await flush(); });
}

/** One turn: said into the open mic, or typed and sent with Enter. */
async function send(text: string, spoken: boolean): Promise<void> {
  if (spoken) {
    await captainSays(text);
    return;
  }
  type(text);
  await pressEnter();
}

/** The line above the composer that reads `text`, or null. */
const redLine = (text: string): string | null => screen.queryByText(text)?.textContent ?? null;

/** "one" is sent and unanswered, then "two" is said and held. */
async function holdTwo(
  openThread: string | null, opts: { call?: boolean } = {},
): Promise<{ first: Deferred<Reply>; switchTo: (threadId: string) => Promise<void> }> {
  const first = deferred<Reply>();
  chatAnswers = [first.promise];
  const switchTo = await mount(openThread, opts);
  await captainSays('one');
  await captainSays('two');
  expect(said()).toEqual(['one']);
  expect(heldText()).toBe('Held until the reply ends, then sent: "two"');
  return { first, switchTo };
}

/** Back to press-to-talk, in the microphone's menu. */
async function micOff(): Promise<void> {
  fireEvent.contextMenu(screen.getByRole('button', { name: 'Voice input' }));
  await act(async () => { fireEvent.click(screen.getByTestId('profile-chat-mic-mode-ptt')); await flush(); });
}

async function setCall(threadId: string, live: boolean): Promise<void> {
  await act(async () => {
    const thread = useStore.getState().chatThreads.get(threadId)!;
    useStore.getState().setChatThread({ ...thread, metadata: { meeting_active: live } });
    await flush();
  });
}

/** Shows another crew member in the same tab, as picking one in the full HXI does. */
async function showCrew(agentId: string, threadId: string | null): Promise<void> {
  await act(async () => {
    useStore.setState({ activeProfileAgent: agentId, activeProfileThreadId: threadId });
    view.rerender(<ProfileChatTab agentId={agentId} />);
    await flush();
  });
}

beforeEach(() => {
  for (const mock of Object.values(mocks)) mock.mockReset();
  mocks.stopSpeaking.mockImplementation(() => { speech.stop(); });
  hardware.transcripts.clear();
  hardware.pcm.clear();
  speech.reset();
  resetSharedSpeechLedger();
  resetMicArbiter();
  _resetConversationControllerForTests();
  chatAnswers = [];
  roomAnswers = [];
  roomAnswer = ok({ id: 'room-1', thread_id: ROOM, per_agent_replies: [] });
  voiceProfile = null;
  snapshotBefore = useSettingsStore.getState().snapshot;
  localStorage.clear();
  resetStore();
  installNetwork();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
  }
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useSettingsStore.setState({ snapshot: snapshotBefore });
  localStorage.clear();
  resetStore();
});

describe('BF-1135 the 1:1 chat\'s open mic sends through the composer\'s send path', () => {
  it('O-1 the second spoken turn posts both sides of the first under text, in the open thread', async () => {
    chatAnswers = [ok({ response: 'Two seven zero.', thread_id: OPEN }), ok({ response: 'Warp four.', thread_id: OPEN })];
    await mount(OPEN);

    await captainSays('What is our heading?');
    expect(chatPosts()).toHaveLength(1);
    expect(chatPosts()[0]).toMatchObject({ message: 'What is our heading?', thread_id: OPEN, history: [] });

    await captainSays('And our speed?');
    expect(chatPosts()).toHaveLength(2);
    expect(chatPosts()[1]).toMatchObject({
      message: 'And our speed?',
      thread_id: OPEN,
      attachment_ids: [],
      history: [
        { role: 'user', text: 'What is our heading?' },
        { role: 'agent', text: 'Two seven zero.' },
      ],
    });
    expect(rows(OPEN)).toEqual([
      { role: 'user', text: 'What is our heading?' },
      { role: 'agent', text: 'Two seven zero.' },
      { role: 'user', text: 'And our speed?' },
      { role: 'agent', text: 'Warp four.' },
    ]);
    expect(rows(DEFAULT_THREAD)).toEqual([]);
  });

  it.each([['an ordinary chat', false], ['a call', true]] as Array<[string, boolean]>)(
    'O-2 a spoken turn leaves the draft and the attachment, and the composer stays usable [%s]',
    async (_kind, call) => {
      const pending = deferred<Answer>();
      chatAnswers = [pending.promise];
      await mount(OPEN, { call });
      type('typed draft');
      act(() => {
        useStore.getState().updateComposerDraft(`thread:${OPEN}`, (draft) => ({ ...draft, attachments: [ATTACHMENT] }));
      });
      expect(draftOf(OPEN)).toMatchObject({ text: 'typed draft', attachments: [ATTACHMENT] });

      await captainSays('spoken words');
      expect(chatPosts()).toHaveLength(1);
      expect(chatPosts()[0].attachment_ids).toEqual([]);
      expect(said()).toEqual(['spoken words']);
      expect(composer().value).toBe('typed draft');
      expect(composer().disabled).toBe(false);

      type('typed draft, longer');
      await pressEnter();
      expect(said()).toEqual(['spoken words']);
      expect(composer().value).toBe('typed draft, longer');

      await settle(pending, ok({ response: 'Noted.', thread_id: OPEN }));
      expect(draftOf(OPEN)).toMatchObject({ text: 'typed draft, longer', attachments: [ATTACHMENT] });
      await pressEnter();
      expect(said()).toEqual(['spoken words', 'typed draft, longer']);
      expect(chatPosts()[1].attachment_ids).toEqual([ATTACHMENT.attachment_id]);
    },
  );

  it('O-3 in a group room without a call speech goes to the room, and the reply stays text', async () => {
    roomAnswer = ok({
      id: 'room-1', thread_id: ROOM, per_agent_replies: [{ agent_id: PEER_ID, callsign: 'Peer', text: 'All stations ready.' }],
    });
    await mount(ROOM, { tts: true });

    await captainSays('Crew report');
    expect(roomPosts().map((body) => body.body)).toEqual(['Crew report']);
    expect(chatPosts()).toEqual([]);

    await advance(20_000);
    expect(rows(ROOM)).toContainEqual({ role: 'agent', text: 'All stations ready.' });
    expect(mocks.speakResponse).not.toHaveBeenCalled();
    expect(mocks.speakMeetingReplies).not.toHaveBeenCalled();
  });

  it('O-4 a policy refusal of a spoken turn is shown above the composer and adds no agent row', async () => {
    chatAnswers = [{ status: 403, body: { error: 'intent_denied', reason: 'rbac' } }];
    await mount(OPEN);

    await captainSays('Drop the shields.');
    expect(chatPosts()).toHaveLength(1);
    expect(noticeText()).toBe(POLICY);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Drop the shields.' }]);
    expect(getConversationState()).toBe('silence_pending');
  });

  it('O-5 a vessel note that answers a spoken turn is a system row and is not spoken', async () => {
    chatAnswers = [ok({ system: true, response: 'Personality set.', thread_id: OPEN })];
    await mount(OPEN, { tts: true });

    await captainSays('/personality formal');
    expect(conversation()).toEqual([
      { role: 'user', text: '/personality formal' },
      { role: 'system', text: 'Personality set.' },
    ]);
    expect(mocks.speakResponse).not.toHaveBeenCalled();
  });

  it('O-6 speech while a turn is unanswered is held and shown, then sent as the next turn', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN);
    await captainSays('one');
    await captainSays('two');
    expect(said()).toEqual(['one']);
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');

    await settle(pending, ok({ response: 'First answer.', thread_id: OPEN }));
    expect(said()).toEqual(['one']);
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    expect(chatPosts()[1].history).toEqual([{ role: 'user', text: 'one' }, { role: 'agent', text: 'First answer.' }]);
    expect(heldText()).toBeNull();
  });

  // "two" is said in the first thread and "three" in the other: the controller joins them, so neither thread gets either.
  it.each([
    ['an ordinary chat', {}, false],
    ['an ordinary chat, back in the first thread', {}, true],
    ['a call, named by the threadId prop', { call: true, prop: true }, false],
  ] as Array<[string, { call?: boolean; prop?: boolean }, boolean]>)('O-7 held words said in two threads go to neither, and the notice repeats them [%s]', async (_kind, opts, back) => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    const switchTo = await mount(OPEN, opts);
    await captainSays('one');
    await captainSays('two');
    expect(said()).toEqual(['one']);
    await switchTo(DEFAULT_THREAD);
    await captainSays('three');
    expect(heldText()).toBe('Held until the reply ends, then sent: "two three"');
    if (back) await switchTo(OPEN);

    await settle(pending, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(heldText()).toBeNull();
    expect(noticeText()).toBe('Not sent: you opened another chat while your words waited. You said: "two three"');
    expect(getConversationState()).toBe('silence_pending');
  });

  it('O-8 in a chat with no thread yet, held words go to the thread the first answer names', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(null);
    await captainSays('one');
    await captainSays('two');
    expect(said()).toEqual(['one']);
    expect('thread_id' in chatPosts()[0]).toBe(false);

    await settle(pending, ok({ response: 'First answer.', thread_id: 'dm-new' }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    expect(chatPosts()[1].thread_id).toBe('dm-new');
    expect(noticeText()).toBeNull();
  });

  it('O-9 the reply is spoken as a live turn, and speaking over it stops it and sends his words', async () => {
    chatAnswers = [ok({ response: 'A long answer.', emotion: 'happy', thread_id: OPEN })];
    await mount(OPEN, { tts: true });
    await captainSays('Report.');
    expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
    const [text, , speaker, emotion, priority] = mocks.speakResponse.mock.calls[0] as unknown[];
    expect({ text, speaker, emotion, priority })
      .toEqual({ text: 'A long answer.', speaker: AGENT_ID, emotion: 'happy', priority: 'interactive' });

    agentSpeaks();
    voiceFrames(8);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    await captainSays('Wait.');
    expect(said()).toEqual(['Report.', 'Wait.']);
  });

  it('O-10 with barge-in off, what is heard during the reply is dropped, and what is said after it is sent', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_barge_in_enabled: false } } } as unknown as ConfigSnapshot,
    });
    await mount(OPEN, { tts: true });
    agentSpeaks();
    voiceFrames(8);
    await captainSays('The agent\'s own words.');
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    expect(chatPosts()).toEqual([]);
    expect(heldText()).toBeNull();

    act(() => { speech.stop(); });
    await captainSays('After the reply.');
    expect(said()).toEqual(['After the reply.']);
  });

  it.each([
    ['a typed draft', false, 'typed draft', `${NOT_SENT} You said: "Crew report"`, 'typed draft'],
    ['an empty composer', false, '', NOT_SENT, 'Crew report'],
    ['a typed draft, in a group call', true, 'typed draft', `${NOT_SENT} You said: "Crew report"`, 'typed draft'],
  ] as Array<[string, boolean, string, string, string]>)('O-11 a room post answered with an error does not lose his words [%s]', async (_kind, call, draft, error, left) => {
    roomAnswer = { status: 500, body: {} };
    await mount(ROOM, { call });
    if (draft) type(draft);

    await captainSays('Crew report');
    expect(roomPosts()).toHaveLength(1);
    expect(screen.getByText(error).textContent).toBe(error);
    expect(composer().value).toBe(left);
  });

  it('O-12 speech holds the release timer, and quiet after it releases the mic and says so', async () => {
    await mount(OPEN, { tts: true });
    await captainSays('Report.');
    expect(chatPosts()).toHaveLength(1);
    agentSpeaks();
    await advance(40_000);
    expect(getConversationState()).toBe('silence_pending');

    act(() => { speech.stop(); });
    await advance(25_000);
    expect(getConversationState()).toBe('silence_pending');
    expect(screen.queryByTestId('bf1025-open-mic-released')).toBeNull();
    await advance(7_000);
    expect(getConversationState()).toBe('inactive');
    expect(screen.getByTestId('bf1025-open-mic-released').textContent).toBe(CUE_TEXT);
  });

  it('O-13 a typed send still disables the composer until its answer', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN);
    type('typed');
    await pressEnter();
    expect(said()).toEqual(['typed']);
    expect(composer().disabled).toBe(true);
    await settle(pending, ok({ response: 'Noted.', thread_id: OPEN }));
    expect(composer().disabled).toBe(false);
  });

  it.each([['an ordinary chat', false], ['a call', true]] as Array<[string, boolean]>)(
    'O-14 words still held when the 180 s bound passes and the answer has not come are named, and the mic is released [%s]',
    async (_kind, call) => {
      const pending = deferred<Answer>();
      chatAnswers = [pending.promise];
      await mount(OPEN, { call });
      await captainSays('one');
      await captainSays('two');
      expect(said()).toEqual(['one']);
      await advance(170_000);
      expect(said()).toEqual(['one']);
      expect(heldText()).toBe('Held until the reply ends, then sent: "two"');
      expect(getConversationState()).toBe('silence_pending');

      await advance(20_000);
      expect(said()).toEqual(['one']);
      expect(heldText()).toBeNull();
      expect(noticeText()).toBe('Not sent: your last message has no answer yet. You said: "two"');
      expect(getConversationState()).toBe('inactive');
      expect(screen.getByTestId('bf1025-open-mic-released').textContent).toBe(CUE_TEXT);

      await settle(pending, ok({ response: 'Late answer.', thread_id: OPEN }));
      expect(rows(OPEN)).toContainEqual({ role: 'agent', text: 'Late answer.' });
      expect(said()).toEqual(['one']);
    },
  );

  it('O-15 the answer to a call turn that comes after the call ended is spoken as narration', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN, { tts: true, call: true });
    await captainSays('Report.');
    expect(said()).toEqual(['Report.']);
    await act(async () => {
      const thread = useStore.getState().chatThreads.get(OPEN)!;
      useStore.getState().setChatThread({ ...thread, metadata: { meeting_active: false } });
      await flush();
    });

    await settle(pending, ok({ response: 'Late answer.', thread_id: OPEN }));
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[4]])).toEqual([['Late answer.', 'narration']]);
  });

  it('O-16 a new voice profile during a call does not drop held words, and the next answer is spoken with it', async () => {
    const pending = deferred<Answer>();
    chatAnswers = [pending.promise];
    await mount(OPEN, { call: true });
    await captainSays('one');
    await captainSays('two');
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');

    voiceProfile = { voice_name: 'new', pitch: 1, rate: 1, volume: 1 };
    await act(async () => {
      window.dispatchEvent(new CustomEvent('voice-profile-updated', { detail: { agentId: AGENT_ID } }));
      await flush();
    });
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');

    await settle(pending, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    // The second answer carries the new profile: the premise that the tab did load it.
    expect(mocks.speakResponse.mock.calls.map((call) => [call[0], call[1]]))
      .toEqual([['First answer.', undefined], ['Answer.', voiceProfile]]);
  });
});

const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';
const NOT_HANDLED = 'The vessel answered, but this page failed to handle the reply.';
const STOPPED = 'Not delivered: this agent is stopped by the Captain\'s order. Nothing was started.';

describe('BF-1137 a message the vessel did not answer says so', () => {
  it.each([
    ['typed, no answer', false, OPEN, 'no answer', NO_ANSWER],
    ['spoken, no answer', true, OPEN, 'no answer', NO_ANSWER],
    ['typed, no answer, in a chat with no thread yet', false, null, 'no answer', NO_ANSWER],
    ['spoken, an error that is not JSON', true, OPEN, { status: 500, body: 'Internal Server Error' },
      'The vessel answered with an error (status 500). Your message may not have been handled.'],
    ['typed, an error with a reason', false, OPEN, { status: 503, body: { detail: 'Runtime not ready' } },
      'The vessel answered with an error (status 503): Runtime not ready'],
    ['typed, a stopped crew member', false, null,
      { status: 409, body: { detail: { code: 'agent_stopped', message: STOPPED } } },
      `The vessel answered with an error (status 409): ${STOPPED}`],
  ] as Array<[string, boolean, string | null, Reply, string]>)('F-1 a 1:1 message that got no reply is named above the composer and stays his only row [%s]', async (_kind, spoken, openThread, reply, line) => {
    chatAnswers = [reply];
    await mount(openThread, { tts: true });
    await send('Report.', spoken);

    expect(said()).toEqual(['Report.']);
    expect(redLine(line)).toBe(line);
    expect(screen.getByText(line)).toHaveStyle({ maxHeight: '96px', overflowY: 'auto', overflowWrap: 'anywhere' });
    expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
    if (openThread !== null) expect(rows(openThread)).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(composer().value).toBe('');
    expect(composer().disabled).toBe(false);
    expect(noticeText()).toBeNull();
    expect(mocks.speakResponse).not.toHaveBeenCalled();
    if (spoken) expect(getConversationState()).toBe('silence_pending');
  });

  it.each([['typed', false], ['spoken', true]] as Array<[string, boolean]>)(
    'F-2 a room message with no answer is named, stays in the room and is not put back [%s]',
    async (_kind, spoken) => {
      roomAnswers = ['no answer'];
      await mount(ROOM);
      await send('Crew report', spoken);

      expect(roomPosts()).toHaveLength(1);
      expect(redLine(NO_ANSWER)).toBe(NO_ANSWER);
      expect(rows(ROOM)).toEqual([{ role: 'user', text: 'Crew report' }]);
      expect(conversation()).toEqual([]);
      expect(composer().value).toBe('');
      expect(composer().disabled).toBe(false);
    },
  );

  it.each([['a 1:1 chat', OPEN], ['a room', ROOM]] as Array<[string, string]>)(
    'F-3 an answer this page cannot read is not called silence [%s]',
    async (_kind, openThread) => {
      const unreadable: Answer = { status: 200, body: '<!doctype html>' };
      chatAnswers = [unreadable];
      roomAnswers = [unreadable];
      await mount(openThread);
      await send('Report.', false);

      expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
      expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
      expect(rows(openThread)).toEqual([{ role: 'user', text: 'Report.' }]);
    },
  );

  it.each([['a chat with a thread', OPEN, OPEN], ['a chat that had none', null, 'dm-new']] as Array<[string, string | null, string]>)(
    'F-4 a fault after the reply is shown keeps the reply and says what failed [%s]',
    async (_kind, openThread, answeredIn) => {
      mocks.speakResponse.mockImplementationOnce(() => { throw new Error('speech failed'); });
      chatAnswers = [ok({ response: 'Noted.', thread_id: answeredIn })];
      await mount(openThread, { tts: true });
      await send('Report.', false);

      expect(mocks.speakResponse).toHaveBeenCalledTimes(1);
      expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }, { role: 'agent', text: 'Noted.' }]);
      expect(draftOf(answeredIn)?.error).toBe(NOT_HANDLED);
      expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
    },
  );

  it('F-5 an answer with no text is still the agent\'s empty reply, with no line', async () => {
    chatAnswers = [ok({ response: '', thread_id: OPEN })];
    await mount(OPEN);
    await send('Report.', false);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Report.' }, { role: 'agent', text: '(no response)' }]);
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });

  it('F-6 the line waits in the chat it belongs to, and the next send there takes it down', async () => {
    const first = deferred<Reply>();
    const second = deferred<Reply>();
    chatAnswers = [first.promise, second.promise];
    await mount(OPEN);
    await send('Report.', false);
    await showCrew(PEER_ID, null);
    await settle(first, 'no answer');
    expect(redLine(NO_ANSWER)).toBeNull();

    await showCrew(AGENT_ID, OPEN);
    expect(redLine(NO_ANSWER)).toBe(NO_ANSWER);
    await send('Again.', false);
    expect(said()).toEqual(['Report.', 'Again.']);
    expect(redLine(NO_ANSWER)).toBeNull();
    await settle(second, ok({ response: 'Noted.', thread_id: OPEN }));
    expect(redLine(NO_ANSWER)).toBeNull();
  });
});

const MOVED = 'Not sent: you opened another chat while your words waited. You said: "two"';
const micEnded = (words: string): string => `Not sent: the open mic ended while your words waited. You said: "${words}"`;

describe('BF-1138 words the open mic holds are never lost or sent to the wrong chat', () => {
  it.each([
    ['the mic mode is switched off', false, micOff],
    ['the call ends', true, () => setCall(OPEN, false)],
    ['a call starts', false, () => setCall(OPEN, true)],
    ['call audio is switched off', true, async () => {
      await act(async () => { useStore.setState({ callAudioEnabled: false }); await flush(); });
    }],
    ['he selects another crew member', false, () => showCrew(PEER_ID, null)],
    ['the tab closes', false, async () => { await act(async () => { view.unmount(); await flush(); }); }],
  ] as Array<[string, boolean, () => Promise<void>]>)('H-1 held words go into the empty composer of their chat when the arm ends, and are not sent [%s]', async (_kind, call, end) => {
    const { first } = await holdTwo(OPEN, { call });
    await end();
    expect(heldText()).toBeNull();
    expect(draftOf(OPEN)).toMatchObject({ text: 'two', error: null });

    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(draftOf(OPEN)?.text).toBe('two');
  });

  it('H-2 the words are in the first chat\'s composer when he comes back, and not in the other crew member\'s', async () => {
    await holdTwo(OPEN);
    await showCrew(PEER_ID, null);
    expect(composer().value).toBe('');
    await showCrew(AGENT_ID, OPEN);
    expect(composer().value).toBe('two');
  });

  it('H-3 beside a typed draft the line repeats them and the draft stays', async () => {
    await holdTwo(OPEN);
    type('typed draft');
    await micOff();
    expect(composer().value).toBe('typed draft');
    expect(redLine(micEnded('two'))).toBe(micEnded('two'));
  });

  it('H-4 words from two chats are named in the chat of the last of them', async () => {
    const { switchTo } = await holdTwo(OPEN);
    await switchTo(DEFAULT_THREAD);
    await captainSays('three');
    await micOff();
    expect(redLine(micEnded('two three'))).toBe(micEnded('two three'));
    expect(draftOf(DEFAULT_THREAD)?.text).toBe('');
    expect(draftOf(OPEN)?.text ?? '').toBe('');
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });

  it.each([['before', true], ['after', false]] as Array<[string, boolean]>)(
    'H-5 in a chat with no thread yet they stay in its composer when the arm ends %s the first answer names a thread',
    async (_when, endFirst) => {
      const { first } = await holdTwo(null);
      if (endFirst) {
        await micOff();
        expect(composer().value).toBe('two');
      }
      await settle(first, ok({ response: 'First answer.', thread_id: 'dm-new' }));
      if (!endFirst) await micOff();
      expect(said()).toEqual(['one']);
      expect(composer().value).toBe('two');
      expect(draftOf('dm-new')?.text).toBe('two');
    },
  );

  it('H-6 a handoff between the change of chat and the next render does not post to the new chat', async () => {
    const { first } = await holdTwo(OPEN);
    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(3000);
    expect(said()).toEqual(['one']);
    // One synchronous act: the timers run before React renders the change.
    act(() => {
      useStore.setState({ activeProfileThreadId: DEFAULT_THREAD });
      vi.advanceTimersByTime(3000);
    });
    await act(async () => { await flush(); });
    expect(heldText()).toBeNull();
    expect(said()).toEqual(['one']);
    expect(noticeText()).toBe(MOVED);
  });

  it('H-7 of two transcripts heard before one render, the second is held and sent as the next turn', async () => {
    const first = deferred<Reply>();
    chatAnswers = [first.promise];
    await mount(OPEN);
    await act(async () => {
      for (const text of ['one', 'two']) {
        for (const listener of [...hardware.transcripts]) listener(text);
      }
      await flush();
    });
    expect(said()).toEqual(['one']);
    expect(heldText()).toBe('Held until the reply ends, then sent: "two"');
    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
  });

  it('H-8 the end of a room\'s reply reveal does not end the next send', async () => {
    const second = deferred<Reply>();
    roomAnswers = [
      ok({ id: 'room-1', thread_id: ROOM, per_agent_replies: [{ agent_id: PEER_ID, callsign: 'Peer', text: 'All stations ready.' }] }),
      second.promise,
    ];
    await mount(ROOM);
    await send('one', false);
    expect(composer().disabled).toBe(false);
    await send('two', false);
    expect(roomPosts().map((body) => body.body)).toEqual(['one', 'two']);
    expect(composer().disabled).toBe(true);

    await advance(20_000);
    expect(rows(ROOM)).toContainEqual({ role: 'agent', text: 'All stations ready.' });
    expect(composer().disabled).toBe(true);
    await captainSays('three');
    expect(heldText()).toBe('Held until the reply ends, then sent: "three"');
    expect(roomPosts()).toHaveLength(2);

    await settle(second, roomAnswer);
    expect(composer().disabled).toBe(false);
  });

  it('H-9 a typed room message answered with an error is named beside held words that went back', async () => {
    const first = deferred<Reply>();
    roomAnswers = [first.promise];
    await mount(ROOM);
    await send('typed', false);
    await captainSays('one');
    await micOff();
    expect(composer().value).toBe('one');

    await settle(first, { status: 500, body: {} });
    expect(composer().value).toBe('one');
    expect(redLine(`${NOT_SENT} You wrote: "typed"`)).toBe(`${NOT_SENT} You wrote: "typed"`);
  });

  it('H-10 a room message sent before the room is rendered goes back to the room\'s own draft', async () => {
    roomAnswers = [{ status: 500, body: {} }];
    await mount(OPEN);
    await act(async () => {
      useStore.setState({ activeProfileThreadId: ROOM });
      for (const listener of [...hardware.transcripts]) listener('Crew report');
      await flush();
    });
    expect(roomPosts()).toHaveLength(1);
    expect(draftOf(ROOM)?.text).toBe('Crew report');
    expect(draftOf(OPEN)?.text ?? '').toBe('');
  });

  it('H-11 words said before the chat had a thread do not go to another chat he opens', async () => {
    const { first, switchTo } = await holdTwo(null);
    await switchTo(OPEN);
    await settle(first, ok({ response: 'First answer.', thread_id: 'dm-new' }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(noticeText()).toBe(MOVED);
  });

  it('H-12 words that were sent do not come back when the arm ends', async () => {
    const { first } = await holdTwo(OPEN);
    await settle(first, ok({ response: 'First answer.', thread_id: OPEN }));
    await advance(6000);
    expect(said()).toEqual(['one', 'two']);
    await micOff();
    expect(composer().value).toBe('');
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });

  it('H-13 a New chat that has its thread before the first answer takes the draft, and the held words are not sent to it', async () => {
    const { first } = await holdTwo(null);
    type('typed draft');
    // BF-1138 (#2034): the sidebar's New chat sets the agent's thread, then the shell gives the tab that thread.
    await act(async () => {
      useStore.getState().setChatThread(mkThread('dm-made', [AGENT_ID]));
      useStore.getState().setThreadForAgent(AGENT_ID, 'dm-made');
      view.rerender(<ProfileChatTab agentId={AGENT_ID} threadId="dm-made" />);
      await flush();
    });
    expect(composer().value).toBe('typed draft');

    await settle(first, ok({ response: 'First answer.', thread_id: 'dm-first' }));
    await advance(6000);
    expect(said()).toEqual(['one']);
    expect(noticeText()).toBe(MOVED);
    expect(composer().value).toBe('typed draft');
  });
});

describe('BF-1194 an answer whose response is not text is no reply', () => {
  /** The requests this case may make, each once. */
  let planned: string[];
  /** The case's chat answers, each naming `thread`, and its requests: the reads of a tab that opens, the two reads of the
   *  thread it shows, and one send for each answer. */
  const plan = (thread: string, ...answers: JsonValue[]): void => {
    chatAnswers = answers.map((answer) => ok({ ...answer, thread_id: thread }));
    planned = [
      'GET /api/voice/health',
      'GET /api/config',
      `GET /api/agent/${AGENT_ID}/chat/history`,
      `GET /api/agent/${AGENT_ID}/profile`,
      `GET /api/threads/${thread}`,
      `GET /api/threads/${thread}/messages?limit=200`,
      ...answers.map(() => `POST ${CHAT_URL}`),
    ];
  };
  /** Every request that is not a read. */
  const writes = (): string[] => vi.mocked(global.fetch).mock.calls
    .filter(([, init]) => (init?.method ?? 'GET') !== 'GET').map(([input]) => String(input));

  beforeEach(() => {
    planned = [];
    const double = vi.mocked(global.fetch);
    // The file's double answers any request, so one outside the plan is looked for here, in the double's own record. This
    // runs after the file's `afterEach`: the tab is gone by then, and a failure here skips none of that teardown.
    return () => {
      const left = [...planned];
      const outside = double.mock.calls
        .map(([input, init]) => `${init?.method ?? 'GET'} ${String(input)}`)
        .filter((request) => {
          const at = left.indexOf(request);
          if (at !== -1) left.splice(at, 1);
          return at === -1;
        });
      expect(outside, 'requests outside the plan').toEqual([]);
    };
  });

  it.each([
    ['a number', 42],
    ['true', true],
    ['an object', { text: 'Noted.' }],
    ['an array', ['Noted.']],
  ] as Array<[string, unknown]>)('T-1 [%s] nothing of it is stored, drawn or spoken, and the line says so', async (_kind, response) => {
    plan(OPEN, { response });
    await mount(OPEN, { tts: true });
    await expect(send('Report.', false), 'the page still draws after the answer').resolves.toBeUndefined();

    expect(writes(), 'premise: one message was sent, and nothing else').toEqual([CHAT_URL]);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(screen.getByTestId('chat-transcript').textContent).toContain('Report.');
    expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
    expect([composer().value, composer().disabled]).toEqual(['', false]);
    expect(mocks.speakResponse).not.toHaveBeenCalled();
  });

  it('T-2 in a chat that had no thread, the next message goes to the thread the answer named, with his words alone as history', async () => {
    plan('dm-new', { response: 42 }, { response: 'Noted.' });
    await mount(null);
    await send('Report.', false);
    expect(writes(), 'premise: the first message was sent').toEqual([CHAT_URL]);
    expect(conversation()).toEqual([{ role: 'user', text: 'Report.' }]);
    expect(draftOf('dm-new')?.error).toBe(NOT_HANDLED);

    await send('Again.', false);
    expect(chatPosts()).toHaveLength(2);
    expect(chatPosts()[1]).toMatchObject({
      message: 'Again.', thread_id: 'dm-new', history: [{ role: 'user', text: 'Report.' }],
    });
    expect(conversation()).toEqual([
      { role: 'user', text: 'Report.' }, { role: 'user', text: 'Again.' }, { role: 'agent', text: 'Noted.' },
    ]);
    expect(draftOf('dm-new')?.error ?? null).toBeNull();
  });

  it('T-3 a vessel note that is not text is not stored either', async () => {
    plan(OPEN, { system: true, response: 42 });
    await mount(OPEN);
    await send('/personality formal', true);
    expect(writes(), 'premise: one message was sent').toEqual([CHAT_URL]);
    expect(conversation()).toEqual([{ role: 'user', text: '/personality formal' }]);
    expect(redLine(NOT_HANDLED)).toBe(NOT_HANDLED);
  });

  it.each([
    ['missing', {}],
    ['null', { response: null }],
  ] as Array<[string, JsonValue]>)('T-4 [%s] an answer without a response is still the agent\'s empty reply, with no line', async (_kind, fields) => {
    plan(OPEN, fields);
    await mount(OPEN);
    await send('Report.', false);
    expect(rows(OPEN)).toEqual([{ role: 'user', text: 'Report.' }, { role: 'agent', text: '(no response)' }]);
    expect(draftOf(OPEN)?.error ?? null).toBeNull();
  });
});
