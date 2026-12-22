/** BF-1108 (#2034 F264, F266): the profile chat's history read and its group-thread send carry the page's crew-scope
 *  token; a crew-scope refusal of the group send is named in the draft's error line; a history read seeds only the
 *  agent it was made for. Real ProfileChatTab and crewScopeFetch; doubles at the network, speech, the speech-to-text
 *  hub, the voice-activity tap, the conversation controller, the meeting voice, the camera, the meeting view and the
 *  workspace rail, as in ProfileChatTab.bf718.test.tsx. */
import { act, cleanup, fireEvent, render, screen, waitFor, type RenderResult } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  startListening: vi.fn(),
  stopListening: vi.fn(),
  armConversationMode: vi.fn(() => () => {}),
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: vi.fn(),
  stopSpeakingFor: vi.fn(),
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
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: () => () => {},
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: () => () => {},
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

const HOST = 'f264-host';
const PEER = 'f264-peer';
const GROUP = 'f264-group';
const GROUP_URL = `/api/threads/${GROUP}/messages`;
const TOKEN = 'tok-f264';
const TEXT = 'All hands, report.';
const RECALL = 'Earlier: the host recalled the reactor drill.';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';
const NOT_SENT = 'Message not sent. Draft retained for retry.';

type JsonValue = Record<string, unknown>;
type Memory = { role: string; text: string };

/** Each agent's history read in the current case; an agent with none answers `{ memories: [] }` at once. */
let historyFor: Map<string, () => Promise<Response>>;
/** What the group thread's POST answers in the current case. */
let groupAnswer: { status: number; body: JsonValue };
/** The group POST's responses in the current case, in order (G5 reads whether a body was read). */
const groupResponses: Response[] = [];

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

function groupThread(): AD791aChatThreadView {
  return {
    id: GROUP,
    title: GROUP,
    participants: ['captain', HOST, PEER],
    created_at: 1,
    last_active_at: 1,
    metadata: {},
  };
}

/** The requests made to `path` with `method`, in order, with their headers read through `Headers`. */
function requests(path: string, method: string): Array<{ init: RequestInit | undefined; headers: Headers }> {
  return vi.mocked(globalThis.fetch).mock.calls
    .filter(([input, init]) => String(input) === path && (init?.method ?? 'GET') === method)
    .map(([, init]) => ({ init, headers: new Headers(init?.headers) }));
}

function historyReads(agentId: string): Array<{ init: RequestInit | undefined; headers: Headers }> {
  return requests(`/api/agent/${agentId}/chat/history`, 'GET');
}

/** The `history` of each chat POST to `agentId`, serialised. */
function sentHistories(agentId: string): string[] {
  return requests(`/api/agent/${agentId}/chat`, 'POST')
    .map(({ init }) => JSON.stringify((JSON.parse(String(init?.body ?? '{}')) as { history?: unknown }).history ?? null));
}

/** Holds `agentId`'s history read until `release` answers it with `memories`. */
function holdHistory(agentId: string): {
  held: () => boolean;
  release: (memories: Memory[]) => void;
  answered: () => Response | null;
} {
  let pending: ((response: Response) => void) | null = null;
  let given: Response | null = null;
  historyFor.set(agentId, () => new Promise<Response>((resolve) => { pending = resolve; }));
  return {
    held: () => pending !== null,
    release: (memories) => {
      const resolve = pending;
      if (resolve === null) return;
      pending = null;
      given = answer(200, { memories });
      resolve(given);
    },
    answered: () => given,
  };
}

/** Answers `agentId`'s history read at once with `memories`; returns that response. */
function answerHistory(agentId: string, memories: Memory[]): Response {
  const response = answer(200, { memories });
  historyFor.set(agentId, () => Promise.resolve(response));
  return response;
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
    callAudioEnabled: false,
    typingAgent: null,
    voiceEnabled: false,
    chatDrafts: {},
    composerDrafts: new Map(),
  });
}

/** Two crew members with no thread: a 1:1 chat with either is cold. */
function seedAgents(): void {
  localStorage.setItem(`hxi_chat_tts_${HOST}`, '0');
  localStorage.setItem(`hxi_chat_tts_${PEER}`, '0');
  useStore.setState({
    activeProfileAgent: HOST,
    agents: new Map([[HOST, mkAgent(HOST, 'Host')], [PEER, mkAgent(PEER, 'Peer')]]),
  });
}

/** A group thread of the Captain and both crew members. */
function seedGroup(): void {
  seedAgents();
  useStore.setState({
    activeProfileThreadId: GROUP,
    chatThreads: new Map([[GROUP, groupThread()]]),
    threadMessages: new Map([[GROUP, []]]),
  });
}

async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); });
}

async function mountCold(agentId: string): Promise<RenderResult> {
  let view!: RenderResult;
  await act(async () => {
    view = render(<ProfileChatTab agentId={agentId} />);
    await Promise.resolve();
  });
  return view;
}

async function switchTo(view: RenderResult, agentId: string): Promise<void> {
  await act(async () => {
    view.rerender(<ProfileChatTab agentId={agentId} />);
    await Promise.resolve();
  });
}

async function mountGroup(): Promise<void> {
  await act(async () => {
    render(<ProfileChatTab agentId={HOST} threadId={GROUP} />);
    await Promise.resolve();
  });
}

function composer(): HTMLInputElement {
  return screen.getByPlaceholderText('Message...') as HTMLInputElement;
}

function sendTyped(text: string): void {
  fireEvent.change(composer(), { target: { value: text } });
  fireEvent.keyDown(composer(), { key: 'Enter' });
}

beforeEach(() => {
  vi.clearAllMocks();
  historyFor = new Map();
  groupAnswer = {
    status: 200,
    body: {
      id: 'srv-captain', thread_id: GROUP, author_id: 'captain', role: 'captain', body: TEXT,
      created_at: 2, metadata: {}, per_agent_replies: [],
    },
  };
  groupResponses.length = 0;
  localStorage.clear();
  resetStore();
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(answer(200, {
        primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true,
      }));
    }
    const history = /^\/api\/agent\/([^/]+)\/chat\/history$/.exec(url);
    if (history !== null && method === 'GET') {
      const read = historyFor.get(history[1]);
      return read ? read() : Promise.resolve(answer(200, { memories: [] }));
    }
    if (url.endsWith('/profile')) {
      return Promise.resolve(answer(200, { voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 } }));
    }
    if (url === `${GROUP_URL}?limit=200` && method === 'GET') {
      return Promise.resolve(answer(200, { thread_id: GROUP, messages: [] }));
    }
    if (url === `/api/threads/${GROUP}` && method === 'GET') {
      return Promise.resolve(answer(200, groupThread() as unknown as JsonValue));
    }
    if (url === GROUP_URL && method === 'POST') {
      const response = answer(groupAnswer.status, groupAnswer.body);
      groupResponses.push(response);
      return Promise.resolve(response);
    }
    if (/^\/api\/agent\/[^/]+\/chat$/.test(url) && method === 'POST') {
      return Promise.resolve(answer(200, { response: 'Answer.' }));
    }
    return Promise.resolve(answer(200, {}));
  }));
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', {
      configurable: true,
      value: vi.fn(),
    });
  }
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  window.history.replaceState({}, '', '/');
});

describe('BF-1108 the history read carries the page\'s crew-scope token and seeds only its own agent', () => {
  it('H1 the history read carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedAgents();
    await mountCold(HOST);

    await waitFor(() => expect(historyReads(HOST)).toHaveLength(1));
    expect(historyReads(HOST)[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('H2 with no token in the page the history read carries no header', async () => {
    seedAgents();
    await mountCold(HOST);

    await waitFor(() => expect(historyReads(HOST)).toHaveLength(1));
    expect([...historyReads(HOST)[0].headers.keys()]).toEqual([]);
  });

  it('H3 an agent\'s own history seeds its first send', async () => {
    seedAgents();
    const hostAnswer = answerHistory(HOST, [{ role: 'user', text: RECALL }]);
    await mountCold(HOST);
    await waitFor(() => expect(hostAnswer.json).toHaveBeenCalled());
    await flush();

    sendTyped('Host, status?');

    await waitFor(() => expect(sentHistories(HOST)).toHaveLength(1));
    expect(sentHistories(HOST)[0]).toContain(RECALL);
  });

  it('H4 a late answer to the previous agent\'s read does not seed the next agent\'s first send', async () => {
    seedAgents();
    const hostRead = holdHistory(HOST);
    const peerAnswer = answerHistory(PEER, []);
    try {
      const view = await mountCold(HOST);
      await waitFor(() => expect(hostRead.held()).toBe(true));
      await switchTo(view, PEER);
      await waitFor(() => expect(historyReads(PEER)).toHaveLength(1));
      await waitFor(() => expect(peerAnswer.json).toHaveBeenCalled());
      await flush();
      await act(async () => { hostRead.release([{ role: 'user', text: RECALL }]); });
      await flush();
      expect(hostRead.answered()?.json).toHaveBeenCalled();

      sendTyped('Peer, status?');

      await waitFor(() => expect(sentHistories(PEER)).toHaveLength(1));
      expect(sentHistories(PEER)[0]).not.toContain(RECALL);
    } finally {
      hostRead.release([]);
    }
  });

  it('H5 an agent switch drops the previous agent\'s seeds while the next agent\'s read is unanswered', async () => {
    seedAgents();
    const hostAnswer = answerHistory(HOST, [{ role: 'user', text: RECALL }]);
    const peerRead = holdHistory(PEER);
    try {
      const view = await mountCold(HOST);
      await waitFor(() => expect(hostAnswer.json).toHaveBeenCalled());
      await flush();
      sendTyped('Host, status?');
      await waitFor(() => expect(sentHistories(HOST)).toHaveLength(1));
      expect(sentHistories(HOST)[0]).toContain(RECALL);
      await waitFor(() => expect(
        (useStore.getState().agentConversations.get(HOST)?.messages ?? []).some((message) => message.role === 'agent'),
      ).toBe(true));
      await flush();
      await switchTo(view, PEER);
      await waitFor(() => expect(peerRead.held()).toBe(true));

      sendTyped('Peer, status?');

      await waitFor(() => expect(sentHistories(PEER)).toHaveLength(1));
      expect(sentHistories(PEER)[0]).not.toContain(RECALL);
    } finally {
      peerRead.release([]);
    }
  });
});

describe('BF-1108 the group-thread send carries the page\'s crew-scope token; a crew-scope refusal is named in the draft\'s error line', () => {
  it('G1 the group send carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(requests(GROUP_URL, 'POST')).toHaveLength(1));
    const post = requests(GROUP_URL, 'POST')[0];
    expect(JSON.parse(String(post.init?.body))).toMatchObject({ author_id: 'captain', role: 'captain', body: TEXT });
    expect(post.headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('G2 with no token in the page the group send carries only its Content-Type', async () => {
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(requests(GROUP_URL, 'POST')).toHaveLength(1));
    const post = requests(GROUP_URL, 'POST')[0];
    expect(JSON.parse(String(post.init?.body))).toMatchObject({
      author_id: 'captain', role: 'captain', body: TEXT, attachment_ids: [],
    });
    expect([...post.headers.keys()]).toEqual(['content-type']);
    expect(post.headers.get('Content-Type')).toBe('application/json');
  });

  it('G3 a crew-scope 401 names what to do in the draft\'s error line and keeps the draft', async () => {
    groupAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(screen.queryByText(REQUIRED) ?? screen.queryByText(NOT_SENT)).not.toBeNull());
    expect(requests(GROUP_URL, 'POST')).toHaveLength(1);
    expect(screen.queryByText(REQUIRED)).not.toBeNull();
    expect(screen.queryByText(NOT_SENT)).toBeNull();
    expect(composer().value).toBe(TEXT);
    expect((useStore.getState().threadMessages.get(GROUP) ?? []).filter((message) => message.optimistic)).toEqual([]);
  });

  it('G4 a 403 crew_scope_token_unavailable says the token cannot be read', async () => {
    groupAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(screen.queryByText(UNAVAILABLE) ?? screen.queryByText(NOT_SENT)).not.toBeNull());
    expect(screen.queryByText(UNAVAILABLE)).not.toBeNull();
    expect(screen.queryByText(NOT_SENT)).toBeNull();
    expect(composer().value).toBe(TEXT);
  });

  it('G5 a 500 keeps the existing failure line and the draft, and its body is not read', async () => {
    groupAnswer = { status: 500, body: { detail: 'internal_error' } };
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(screen.queryByText(NOT_SENT)).not.toBeNull());
    expect(groupResponses).toHaveLength(1);
    expect(groupResponses[0].json).not.toHaveBeenCalled();
    expect(composer().value).toBe(TEXT);
  });
});
