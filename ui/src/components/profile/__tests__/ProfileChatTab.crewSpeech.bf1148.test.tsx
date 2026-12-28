/** BF-1148 (#2034 F342): another member's voice is not taken for the Captain's words. Real ProfileChatTab, conversation
 *  controller, barge-in detector, voice.ts and speech arbiter. Doubles at the edges only: the network, the browser's speech
 *  engine, the speech-to-text and voice-activity taps, the group voice, and a call's tiles and files. The harness follows
 *  ProfileChatTab.bf918.test.tsx's. */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

interface Tap {
  onFrame?: (frame: Float32Array, sampleRate: number, score: number) => void;
  onSpeechStart?: () => void;
  onPauseChange?: (pausing: boolean) => void;
  onSpeechEnd?: () => void;
}
const edge = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  taps: new Set<Tap>(),
  /** The group voice's speaker, as the hook reports it. */
  speaker: null as string | null,
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true, startListening: vi.fn(), stopListening: vi.fn(),
}));
vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    edge.transcripts.add(fn);
    return () => { edge.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));
vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (tap: Tap) => {
    edge.taps.add(tap);
    return () => { edge.taps.delete(tap); };
  },
}));
vi.mock('../../../audio/useMeetingVoice', () => {
  const speakReplies = (): void => undefined;
  const stopReplies = (): void => { edge.speaker = null; }; // the real hook clears its speaker too
  return { useMeetingVoice: () => ({ speakReplies, speakingAgentId: edge.speaker, stopReplies }) };
});
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => <aside /> }));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import * as voice from '../../../audio/voice';
import { getConversationState, _resetConversationControllerForTests } from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';
import { publishSpeechMicStatus } from '../../../audio/speechMicDevice';
import { _resetTransformersSttStatus, setTransformersSttStatus } from '../../../audio/transformersSttStatus';

const HOST = 'a1';
const PEER = 'a2';
/** The thread of K-11's group call. */
const CALL = 'call';
/** About -20 dBFS: over the detector's default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);

class UtteranceDouble {
  rate = 1; pitch = 1; volume = 1;
  voice: unknown = null;
  onstart: (() => void) | null = null;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  text: string;
  constructor(text: string) { this.text = text; }
}
/** What the speech engine plays now. */
let playing: UtteranceDouble | null = null;

const respond = (body: unknown, status = 200): Response => (
  { ok: status < 400, status, json: async () => body }) as unknown as Response;
/** Requests that `answer` does not list, as `METHOD url`. Each case ends with none. */
let unmatched: string[] = [];
function answer(request: string): Response {
  if (request === 'GET /api/voice/health') {
    return respond({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true });
  }
  if (request === 'GET /api/config') return respond({});
  if (request === 'GET /api/avatars/tts/status') return respond({ enabled: false, backend: 'browser' });
  if (/^GET \/api\/agent\/(a1|a2)\/chat\/history$/.test(request)) return respond({ memories: [] });
  if (/^GET \/api\/agent\/(a1|a2)\/profile$/.test(request)) return respond({ voiceProfile: null });
  if (/^POST \/api\/agent\/(a1|a2)\/chat$/.test(request)) return respond({ response: 'Answer.' });
  if (request === `GET /api/threads/${CALL}`) return respond({ detail: 'not found' }, 404);
  if (request === `GET /api/threads/${CALL}/messages?limit=200`) return respond({ thread_id: CALL, messages: [] });
  if (request === `POST /api/threads/${CALL}/messages`) {
    return respond({ id: 'm1', thread_id: CALL, per_agent_replies: [] });
  }
  unmatched.push(request);
  return respond({});
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}
async function settle(run: () => void): Promise<void> {
  await act(async () => { run(); await flush(); });
}
async function advance(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}

async function speaks(agentId: string): Promise<void> {
  await settle(() => { voice.speakResponse('Report.', undefined, agentId); });
  expect(playing, 'premise: the speech plays').not.toBeNull();
}
async function speechEnds(): Promise<void> {
  await settle(() => {
    const utterance = playing!;
    playing = null;
    utterance.onend?.();
  });
}

const tellTaps = (tell: (tap: Tap) => void): Promise<void> => settle(() => { for (const tap of [...edge.taps]) tell(tap); });
const soundBegins = (): Promise<void> => tellTaps((tap) => tap.onSpeechStart?.());
const soundPauses = (): Promise<void> => tellTaps((tap) => tap.onPauseChange?.(true));
/** Eight loud frames with a speech score: what the barge-in detector needs to fire. */
const bargesIn = (): Promise<void> => tellTaps((tap) => { for (let i = 0; i < 8; i += 1) tap.onFrame?.(LOUD, 16000, 0.95); });
/** The last pause runs, the utterance closes, and its transcript arrives. */
async function soundCloses(text: string): Promise<void> {
  await soundPauses();
  await advance(1500);
  await tellTaps((tap) => tap.onSpeechEnd?.());
  await settle(() => { for (const listener of [...edge.transcripts]) listener(text); });
}
async function captainSays(text: string): Promise<void> {
  await soundBegins();
  await soundCloses(text);
}

function posts(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body)) as Record<string, unknown>);
}
const said = (agentId: string): unknown[] => posts(`/api/agent/${agentId}/chat`).map((body) => body.message);
const saidInCall = (): unknown[] => posts(`/api/threads/${CALL}/messages`).map((body) => body.body);
const shown = (testId: string): string | null => screen.queryByTestId(testId)?.textContent ?? null;
const LINE = 'Not listening while the crew is speaking.';
const notListening = (): string | null => shown('bf1148-not-listening');
const muted = (): boolean => screen.queryByTestId('mic-indicator-ring-muted') !== null;

async function open(threadId?: string): Promise<ReturnType<typeof render>> {
  let view!: ReturnType<typeof render>;
  await act(async () => { view = render(<ProfileChatTab agentId={HOST} threadId={threadId} />); await flush(); });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  return view;
}

beforeEach(() => {
  edge.transcripts.clear();
  edge.taps.clear();
  edge.speaker = null;
  playing = null;
  unmatched = [];
  resetMicArbiter();
  _resetConversationControllerForTests();
  voice._resetTtsStatusForTests();
  vi.stubGlobal('SpeechSynthesisUtterance', UtteranceDouble);
  vi.stubGlobal('speechSynthesis', {
    cancel: () => { const utterance = playing; playing = null; utterance?.onerror?.(); },
    speak: (utterance: UtteranceDouble) => { playing = utterance; utterance.onstart?.(); },
    getVoices: () => [],
    addEventListener: () => undefined,
  });
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => (
    answer(`${init?.method ?? 'GET'} ${String(input)}`))));
  localStorage.clear();
  for (const id of [HOST, PEER]) {
    localStorage.setItem(`hxi_chat_mic_mode_${id}`, 'conversation');
    localStorage.setItem(`hxi_chat_tts_${id}`, '0');
  }
  useStore.setState({
    voiceEnabled: false, agentConversations: new Map(), activeProfileThreadId: null, threadIdByAgent: new Map(),
    activeProfileAgent: null, agents: new Map(), chatThreads: new Map(), threadMessages: new Map(), typingAgent: null,
    callAudioEnabled: true, meetingChatVisible: true,
  });
  Element.prototype.scrollIntoView = vi.fn();
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  voice.stopSpeaking();
  _resetConversationControllerForTests();
  resetMicArbiter();
  _resetTransformersSttStatus();
  publishSpeechMicStatus({ state: 'off' });
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  expect(unmatched, 'every request is one that the double lists').toEqual([]);
});

describe('BF-1148 the open mic while the crew speaks', () => {
  it('K-1 another member\'s echo is not sent, although her speech is over when it closes', async () => {
    await open();
    await speaks(PEER);
    await soundBegins();
    await advance(1000);
    await speechEnds();
    await advance(100);
    await soundCloses('Report.');
    expect(said(HOST)).toEqual([]);
    await captainSays('Mine.');
    expect(said(HOST), 'the next words are taken').toEqual(['Mine.']);
  });

  it('K-2 words he began before her speech wait for its end and are sent once', async () => {
    await open();
    await soundBegins();
    await speaks(PEER);
    await advance(500);
    await soundCloses('One.');
    expect(said(HOST)).toEqual([]);
    expect(shown('bf1088-held-utterance')).toContain('"One."');
    await speechEnds();
    for (let i = 0; i < 40 && said(HOST).length === 0; i += 1) await advance(250);
    await advance(6000);
    expect(said(HOST)).toEqual(['One.']);
  });

  it('K-3 words that go on past her end are sent', async () => {
    await open();
    await speaks(PEER);
    await soundBegins();
    await advance(500);
    await speechEnds();
    await advance(2000);
    await soundCloses('A long thought.');
    expect(said(HOST)).toEqual(['A long thought.']);
  });

  it.each([['another member', PEER], ['this agent', HOST]])(
    'K-4 speech that began before the view opened counts [%s]',
    async (_name, speaker) => {
      await speaks(speaker);
      await open();
      expect(notListening()).toBe(LINE);
      await soundBegins();
      await speechEnds();
      expect(notListening()).toBeNull();
      await advance(100);
      await soundCloses('Report.');
      expect(said(HOST)).toEqual([]);
    },
  );

  it('K-5 the voice of the agent he leaves is not sent to the one he opens', async () => {
    const view = await open();
    await speaks(HOST);
    expect(muted(), 'premise: this agent speaks').toBe(true);
    await act(async () => { view.rerender(<ProfileChatTab agentId={PEER} />); await flush(); });
    await waitFor(() => expect(getConversationState()).toBe('listening'));
    expect(muted()).toBe(false);
    await soundBegins();
    await speechEnds();
    await advance(100);
    await soundCloses('Report.');
    expect(said(PEER)).toEqual([]);
    await captainSays('Hello.');
    expect(said(PEER)).toEqual(['Hello.']);
  });

  it('K-6 the line stands while another member speaks, and not while this agent does', async () => {
    await open();
    expect(notListening()).toBeNull();
    await speaks(PEER);
    expect(notListening()).toBe(LINE);
    expect(muted(), 'the ring keeps its meaning').toBe(false);
    await speechEnds();
    expect(notListening()).toBeNull();
    await speaks(HOST);
    expect(muted()).toBe(true);
    expect(notListening()).toBeNull();
  });

  it('K-7 press-to-talk shows no line', async () => {
    localStorage.setItem(`hxi_chat_mic_mode_${HOST}`, 'ptt');
    await act(async () => { render(<ProfileChatTab agentId={HOST} />); await flush(); });
    await speaks(PEER);
    expect(notListening()).toBeNull();
  });

  it('K-8 the line takes the place of "Still listening..."', async () => {
    await open();
    await soundBegins();
    await soundPauses();
    await advance(800);
    expect(shown('bf1025-still-listening')).toBe('Still listening...');
    await speaks(PEER);
    expect(notListening()).toBe(LINE);
    expect(shown('bf1025-still-listening')).toBeNull();
  });

  it('K-9 a short word that stops this agent is sent', async () => {
    await open();
    await speaks(HOST);
    await soundBegins();
    await bargesIn();
    expect(playing, 'premise: the barge-in stopped her').toBeNull();
    await advance(100);
    await soundCloses('Wait.');
    expect(said(HOST)).toEqual(['Wait.']);
  });

  it('K-10 the release time does not run while another member speaks', async () => {
    await open();
    await captainSays('One.');
    expect(said(HOST)).toEqual(['One.']);
    await speaks(PEER);
    await advance(40_000);
    expect(getConversationState()).toBe('silence_pending');
    await speechEnds();
    await advance(20_000);
    expect(getConversationState()).toBe('silence_pending');
    await advance(12_000);
    expect(getConversationState()).toBe('inactive');
  });

  it('K-11 a short word that stops a group reply is sent', async () => {
    const member = (id: string, callsign: string): Agent => ({
      id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
      tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
    } as Agent);
    useStore.setState({
      activeProfileAgent: HOST,
      agents: new Map([[HOST, member(HOST, 'Host')], [PEER, member(PEER, 'Peer')]]),
      chatThreads: new Map([[CALL, {
        id: CALL, title: CALL, participants: ['captain', HOST, PEER], created_at: 1, last_active_at: 1,
        metadata: { meeting_active: true },
      }]]),
      threadMessages: new Map([[CALL, []]]),
    });
    const view = await open(CALL);
    expect(screen.queryByTestId('meeting-view-stub'), 'premise: a live call').not.toBeNull();
    /** The real hook keeps its speaker in state, so a change of it draws the view again. */
    const redraw = async (): Promise<void> => {
      await act(async () => { view.rerender(<ProfileChatTab agentId={HOST} threadId={CALL} />); await flush(); });
    };
    edge.speaker = PEER;
    await redraw();
    await speaks(PEER);
    expect(notListening()).toBeNull();
    await soundBegins();
    await bargesIn();
    expect(playing, 'the barge-in stopped the reply').toBeNull();
    expect(edge.speaker, 'and the group voice').toBeNull();
    await redraw();
    await advance(100);
    await soundCloses('Wait.');
    expect(saidInCall()).toEqual(['Wait.']);
  });

  it.each<[string, string, () => void]>([
    ['speech model', 'bf1029-stt-notice',
      () => setTransformersSttStatus({ state: 'loading', model: 'Xenova/whisper-small.en', fraction: null })],
    ['microphone', 'bf1022-mic-status',
      () => publishSpeechMicStatus({ state: 'open', label: 'Microphone A', missingChoice: 'Microphone B' })],
  ])('K-12 the corner over the line waits while the line stands [%s]', async (_name, corner, says) => {
    await open();
    await settle(says);
    const before = shown(corner);
    expect(before, 'premise: the corner says it').not.toBeNull();
    await speaks(PEER);
    expect(notListening(), 'premise: the line stands').toBe(LINE);
    expect(shown(corner), 'the corner waits').toBeNull();
    await speechEnds();
    expect(notListening()).toBeNull();
    expect(shown(corner), 'and says it again').toBe(before);
  });

  it('K-13 a microphone that failed is still said while the line stands', async () => {
    await open();
    await settle(() => publishSpeechMicStatus({ state: 'failed', kind: 'no_device', detail: '', stopped: false }));
    await speaks(PEER);
    expect(notListening(), 'premise: the line stands').toBe(LINE);
    expect(shown('bf1022-mic-status')).toContain('No microphone found.');
  });
});
