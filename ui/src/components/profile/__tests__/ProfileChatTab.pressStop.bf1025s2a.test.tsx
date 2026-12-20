/** BF-1025 slice 2a (#1959): a mic press while speech plays stops it and listens once the speech has ended; in
 *  conversation mode the open mic is the only capture, and a press after the controller released it arms it again.
 *
 *  Real ProfileChatTab, conversation controller and speech arbiter. Doubles only at the edges: the network, the
 *  speech-to-text hub (one job per armed capture, delivered to the listeners of its own scope, as transformersStt.ts
 *  dispatches them), speech output (a bus on which `stopSpeaking` ends what plays) and the meeting voice.
 *
 *  BF-1025 slice 2b-1: the W cases (the pause setting and the "Still listening..." cue) use the same harness; the
 *  voice-activity mock keeps its subscribers, so a case can tell the open mic's tap handler a pause began or ended.
 *
 *  BF-1025 slice 2b-2: the B cases (barge-in in a 1:1 call) send frames with a Silero score to every subscriber of the
 *  same mock, the real AD-760 detector among them.
 *
 *  BF-1025 slice 2b-4: the G cases (barge-in in a group call) run the real meeting voice (`meeting.real`) over the
 *  same speech bus, so its sequencer speaks each reply through `speakResponse` and waits for that reply's `'end'`.
 */
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
  type RenderResult,
} from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

type CaptureScope = symbol | undefined;
type SpeechEvent = { type: 'start' | 'end'; agent_id: string; utterance_id: number; final?: boolean };
type SpeechListener = (event: SpeechEvent) => void;
type GroupReply = { agent_id: string; callsign: string; text: string };
type MeetingHooks = {
  shouldContinue: () => boolean;
  onUtteranceStart: (reply: GroupReply) => void;
};
type PcmHandler = {
  onFrame?: (...args: unknown[]) => void;
  onSpeechStart?: (now: number) => void;
  onSpeechEnd?: (now: number) => void;
  onPauseChange?: (pausing: boolean, now: number) => void;
  onLoopStopped?: () => void;
  speechEndHangoverMs?: number;
};

/** The speech-to-text hub. `undefined` is the legacy capture's scope (the open mic); a symbol is a press capture's.
 *  `worker.resident` is false after `failWorker()` until a capture is armed: that arm starts a worker and publishes `loading`. */
const stt = vi.hoisted(() => {
  const model = 'Xenova/whisper-small.en';
  const captures = new Map<CaptureScope, string[]>();
  const arms: CaptureScope[] = [];
  const registrations = new Set<{ scope: CaptureScope; listener: (text: string) => void }>();
  const counts = { legacyDisarms: 0 };
  const worker: { resident: boolean; publish: (status: TransformersSttStatus) => void } = {
    resident: true,
    publish: () => undefined,
  };
  const disarm = (): void => {
    if (captures.delete(undefined)) counts.legacyDisarms += 1;
  };
  return {
    captures,
    arms,
    counts,
    worker,
    arm(scope?: symbol): () => void {
      if (!captures.has(scope)) {
        captures.set(scope, []);
        arms.push(scope);
        if (!worker.resident) {
          worker.resident = true;
          worker.publish({ state: 'loading', model, fraction: null });
        }
      }
      const jobs = captures.get(scope);
      return scope === undefined ? disarm : () => { if (captures.get(scope) === jobs) captures.delete(scope); };
    },
    disarm,
    listen(listener: (text: string) => void, scope?: symbol): () => void {
      const registration = { scope, listener };
      registrations.add(registration);
      return () => { registrations.delete(registration); };
    },
    heard(text: string): void {
      for (const jobs of captures.values()) jobs.push(text);
    },
    transcribe(): void {
      for (const [scope, jobs] of [...captures]) {
        for (const text of jobs.splice(0)) {
          for (const registration of [...registrations]) {
            if (registration.scope === scope && registrations.has(registration)) registration.listener(text);
          }
        }
      }
    },
    failWorker(): void {
      worker.resident = false;
      worker.publish({ state: 'error', model, failure: 'inference-failed' });
      captures.clear();
    },
    reset(): void {
      captures.clear();
      arms.length = 0;
      registrations.clear();
      counts.legacyDisarms = 0;
      worker.resident = true;
    },
  };
});

/** The speech-output bus: every subscriber hears every event; `stop` ends what plays, and emits nothing when nothing plays. */
const speech = vi.hoisted(() => {
  const listeners = new Set<SpeechListener>();
  const playing = new Map<string, number>();
  let utterances = 0;
  const emit = (event: SpeechEvent): void => {
    for (const listener of [...listeners]) listener(event);
  };
  return {
    subscribe(listener: SpeechListener): () => void {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    start(agentId: string): number {
      utterances += 1;
      playing.set(agentId, utterances);
      emit({ type: 'start', agent_id: agentId, utterance_id: utterances });
      return utterances;
    },
    endSentence(agentId: string): void {
      const utteranceId = playing.get(agentId) ?? 0;
      playing.delete(agentId);
      emit({ type: 'end', agent_id: agentId, utterance_id: utteranceId, final: false });
    },
    stop(): void {
      for (const [agentId, utteranceId] of [...playing]) {
        playing.delete(agentId);
        emit({ type: 'end', agent_id: agentId, utterance_id: utteranceId, final: true });
      }
    },
    isPlaying(): boolean {
      return playing.size > 0;
    },
    reset(): void {
      listeners.clear();
      playing.clear();
      utterances = 0;
    },
  };
});

/** The meeting voice: the stand-in's speaker, or `real` for the real hook (a G case sets it before it mounts). */
const meeting = vi.hoisted(() => ({ speaking: null as string | null, real: false }));

/** The voice-activity tap: it keeps its subscribers, so a case can reach the open mic's handler. */
const pcm = vi.hoisted(() => {
  const handlers = new Set<PcmHandler>();
  return {
    handlers,
    subscribe(handler: PcmHandler): () => void {
      handlers.add(handler);
      return () => { handlers.delete(handler); };
    },
  };
});

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn<(listener: SpeechListener) => () => void>(),
  stopSpeaking: vi.fn<() => void>(),
  stopSpeakingFor: vi.fn(),
  startListening: vi.fn(),
  stopListening: vi.fn(),
  speakMeetingReplies: vi.fn(),
  stopMeetingReplies: vi.fn<() => void>(),
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: mocks.stopSpeaking,
  stopSpeakingFor: mocks.stopSpeakingFor,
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
  armTransformersStt: (scope?: symbol) => stt.arm(scope),
  disarmTransformersStt: () => stt.disarm(),
  onTransformersTranscript: (listener: (text: string) => void, scope?: symbol) => stt.listen(listener, scope),
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: PcmHandler) => pcm.subscribe(handler),
}));

vi.mock('../../../audio/useMeetingVoice', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../audio/useMeetingVoice')>();
  return {
    // A G case sets `meeting.real` before it mounts and never while mounted, so each view calls one hook throughout.
    useMeetingVoice: (opts: Parameters<typeof actual.useMeetingVoice>[0]) => (meeting.real
      ? actual.useMeetingVoice(opts)
      // Like the real hook, no crew member speaks outside an active meeting (useMeetingVoice.ts:126-129 settles such a batch at once).
      : {
        speakReplies: mocks.speakMeetingReplies,
        speakingAgentId: opts.meetingActive ? meeting.speaking : null,
        stopReplies: mocks.stopMeetingReplies,
      }),
  };
});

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
import { useSettingsStore, type ConfigSnapshot } from '../../../store/useSettingsStore';
import type { Agent } from '../../../store/types';
import {
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import {
  acquire,
  release,
  PRIORITY_PRESS_TO_TALK,
  _resetForTests as resetMicArbiter,
  type Lease,
} from '../../../audio/speechRecognitionArbiter';
import {
  getTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttStatus,
} from '../../../audio/transformersSttStatus';

const AGENT_ID = 'audio-host';
const PEER_ID = 'audio-peer';
const DM = 'dm';
const GROUP = 'group';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
const PEER_DM = 'dm-peer';
const PEER_MIC_KEY = `hxi_chat_mic_mode_${PEER_ID}`;
const CUE_TEXT = 'Open mic off. Press the mic to turn it back on.';

type JsonValue = Record<string, unknown>;

/** The group reply the next group POST answers with. */
let groupReplies: GroupReply[];
let snapshotBefore: ConfigSnapshot | null;

async function renderProfileChat(
  props: { agentId: string; threadId?: string },
): Promise<RenderResult> {
  let view!: RenderResult;
  await act(async () => {
    view = render(<ProfileChatTab {...props} />);
    await Promise.resolve();
  });
  return view;
}

function response(body: JsonValue): Response {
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

/** Every chat and group POST is answered at once. The voice health answer makes the press capture a local one. */
function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';

    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'transformers',
        engine: 'transformers',
        backend_available: true,
        healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(response({ thread_id: threadId, messages: [] }));
    }
    if (/\/api\/threads\/[^/?]+\/messages$/.test(url) && method === 'POST') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(response({
        id: 'group-response',
        thread_id: threadId,
        per_agent_replies: groupReplies,
      }));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') {
      const body = JSON.parse(String(init?.body ?? '{}')) as { system_trigger?: boolean };
      return Promise.resolve(response({ response: body.system_trigger ? 'Greeting response.' : 'Answer.' }));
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

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

/** The lead's 1:1 chat, in conversation mode or press-to-talk, as an ordinary chat or a live call; startup settled. */
async function mountDm(conversation: boolean, call: boolean): Promise<RenderResult> {
  seed(mkThread(DM, ['captain', AGENT_ID], call), { tts: false, callAudio: true, conversation });
  const view = await renderProfileChat({ agentId: AGENT_ID, threadId: DM });
  await act(async () => { await flush(); });
  expect(screen.queryByTestId(call ? 'call-end' : 'call-start')).not.toBeNull();
  return view;
}

/** A live group call of the lead and a peer, press-to-talk; startup settled. */
async function mountGroupCall(): Promise<void> {
  seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true });
  await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
  await act(async () => { await flush(); });
}

function sendTyped(text = 'Captain message'): void {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

function micButton(): HTMLButtonElement {
  return screen.getByTestId('mic-indicator').closest('button') as HTMLButtonElement;
}

function pressMic(): void {
  fireEvent.click(micButton());
}

function agentSpeaks(agentId: string): void {
  act(() => { speech.start(agentId); });
}

function sentenceEnds(agentId: string): void {
  act(() => { speech.endSentence(agentId); });
}

/** One utterance heard: a job queued for each armed capture. */
function heard(text: string): void {
  stt.heard(text);
}

/** Every queued job delivered to the listeners of its own capture's scope. */
async function transcribe(): Promise<void> {
  await act(async () => { stt.transcribe(); await flush(); });
}

async function captainSays(text: string): Promise<void> {
  heard(text);
  await transcribe();
}

async function advance(ms: number): Promise<void> {
  const before = Date.now();
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  expect(Date.now() - before).toBeGreaterThanOrEqual(ms);
}

async function advanceUntilInactive(): Promise<void> {
  for (let i = 0; i < 3 && getConversationState() !== 'inactive'; i += 1) await advance(1000);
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

const legacyArms = (): number => stt.arms.filter((scope) => scope === undefined).length;
const scopedArms = (): number => stt.arms.filter((scope) => scope !== undefined).length;
const legacyDisarms = (): number => stt.counts.legacyDisarms;
const legacyArmed = (): boolean => stt.captures.has(undefined);
const scopedArmed = (): boolean => [...stt.captures.keys()].some((scope) => typeof scope === 'symbol');
const legacyJobs = (): number => stt.captures.get(undefined)?.length ?? 0;
const muted = (): boolean => screen.queryByTestId('mic-indicator-ring-muted') !== null;
const cue = (): HTMLElement | null => screen.queryByTestId('bf1025-open-mic-released');
const STILL_TEXT = 'Still listening...';
const SAVE_FAILED_TEXT = 'Could not save the pause: this browser refused to store it.';
const PAUSE_KEY = 'hxi_conversation_pause_ms';
const stillCue = (): HTMLElement | null => screen.queryByTestId('bf1025-still-listening');

/** The open mic's tap handler: the subscriber that hears speech start (the view's level meter hears frames only). */
function openMicTap(): PcmHandler {
  const taps = [...pcm.handlers].filter((handler) => handler.onSpeechStart !== undefined);
  expect(taps).toHaveLength(1);
  return taps[0];
}

/** The open mic's tap tells the arm a pause began (true) or ended (false). */
function pauseChanges(pausing: boolean): void {
  act(() => { openMicTap().onPauseChange?.(pausing, Date.now()); });
}

function toggleMicMenu(): void {
  fireEvent.contextMenu(micButton());
}

beforeEach(() => {
  for (const mock of Object.values(mocks)) mock.mockReset();
  mocks.onSpeechEvent.mockImplementation((listener) => speech.subscribe(listener));
  mocks.stopSpeaking.mockImplementation(() => speech.stop());
  mocks.startCameraStream.mockResolvedValue(undefined);
  mocks.stopCameraStream.mockResolvedValue(undefined);
  stt.reset();
  stt.worker.publish = setTransformersSttStatus;
  _resetTransformersSttStatus();
  speech.reset();
  meeting.speaking = null;
  meeting.real = false;
  pcm.handlers.clear();
  groupReplies = [];
  snapshotBefore = useSettingsStore.getState().snapshot;
  resetMicArbiter();
  _resetConversationControllerForTests();
  localStorage.clear();
  resetStore();
  installNetwork();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', {
      configurable: true,
      value: vi.fn(),
    });
  }
  // The clock moves only when a case advances it: P4's 499 and 500 ms checks cannot drift with real time.
  vi.useFakeTimers();
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  _resetTransformersSttStatus();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  useSettingsStore.setState({ snapshot: snapshotBefore });
});

describe('BF-1025 S2a a mic press while speech plays', () => {
  // P1 (section 4): in an ordinary chat in conversation mode, with the open mic live and nothing playing, a press opens no capture of its own.
  it('P1 a press in conversation mode opens no second capture: one utterance, one chat POST', async () => {
    await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);
    expect(legacyArmed()).toBe(true);
    expect(scopedArms()).toBe(0);

    pressMic();
    await captainSays('One utterance.');
    await advance(1000);

    expect({
      posts: chatPosts().map((body) => body.message),
      scopedArms: scopedArms(),
      stops: mocks.stopSpeaking.mock.calls.length,
    }).toEqual({ posts: ['One utterance.'], scopedArms: 0, stops: 0 });
  });

  // P2 (section 4): the same in a 1:1 call, where the open mic's utterance goes through the call arm's submitTranscript.
  it('P2 a press in a 1:1 call in conversation mode opens no second capture: one utterance, one chat POST', async () => {
    await mountDm(true, true);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);
    expect(legacyArmed()).toBe(true);
    expect(scopedArms()).toBe(0);

    pressMic();
    await captainSays('One utterance.');
    await advance(1000);

    expect(chatPosts().map((body) => body.message)).toEqual(['One utterance.']);
  });

  // P3 (section 4): press-to-talk while the agent speaks; the stop's 'end' comes inside stopSpeaking.
  it('P3 a press while the agent speaks stops it, and the capture starts a moment after the stop', async () => {
    await mountDm(false, false);
    expect(getConversationState()).toBe('inactive');
    expect(legacyArmed()).toBe(false);
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();

    pressMic();
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      scopedArms: scopedArms(),
      startListening: mocks.startListening.mock.calls.length,
    }).toEqual({ stops: 1, scopedArms: 0, startListening: 0 });

    await advance(1);
    expect(scopedArms()).toBe(1);

    await captainSays('One utterance.');
    await advance(1000);
    expect(chatPosts().map((body) => body.message)).toEqual(['One utterance.']);
  });

  // P4 (section 4): a 1:1 call, in conversation mode, between two sentences: no 'end' comes after the stop.
  it('P4 a press between two sentences restarts the open mic 500 ms after the press', async () => {
    await mountDm(true, true);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);
    agentSpeaks(AGENT_ID);
    sentenceEnds(AGENT_ID);
    expect(muted()).toBe(true);

    pressMic();
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);

    await advance(499);
    expect(legacyArms()).toBe(1);
    expect(muted()).toBe(true);
    await advance(1);
    expect(legacyArms()).toBe(2);
    expect(muted()).toBe(false);

    await captainSays('One utterance.');
    await advance(1000);
    expect(chatPosts().map((body) => body.message)).toEqual(['One utterance.']);
  });

  // P5 (section 4): a 1:1 call, in conversation mode, while the agent speaks: the open mic has heard an echo of it.
  it('P5 a press while the agent speaks restarts the open mic, and what it heard before is not sent', async () => {
    await mountDm(true, true);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);
    agentSpeaks(AGENT_ID);
    heard('echo');
    expect(legacyJobs()).toBe(1);

    pressMic();
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);

    await advance(1);
    expect({
      arms: legacyArms(),
      disarms: legacyDisarms(),
      scopedArms: scopedArms(),
      jobs: legacyJobs(),
    }).toEqual({ arms: 2, disarms: 1, scopedArms: 0, jobs: 0 });

    await transcribe();
    expect(chatPosts()).toEqual([]);
    await captainSays('After the stop.');
    expect(chatPosts().map((body) => body.message)).toEqual(['After the stop.']);
  });

  // P6 (section 4): the controller released the open mic after a turn, at a release time of 1000 ms.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'P6 after the controller released the open mic the view says so, and a press arms it again [%s]',
    async (_kind, call) => {
      useSettingsStore.setState({
        snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
      });
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      expect(legacyArms()).toBe(1);

      await captainSays('One turn.');
      await advanceUntilInactive();
      expect(getConversationState()).toBe('inactive');
      expect(legacyArmed()).toBe(false);
      expect(cue()?.textContent).toBe(CUE_TEXT);

      pressMic();
      await act(async () => { await flush(); });
      expect(getConversationState()).toBe('listening');
      expect(legacyArms()).toBe(2);
      expect(cue()).toBeNull();
      expect(scopedArms()).toBe(0);
    },
  );

  // P7 (section 4): a pre-emption's 'inactive' reaches the old arm a microtask late, after the view ended it and the press-to-talk run cleared the cue.
  // afterEach's resetMicArbiter() releases the test's lease.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'P7 switching to press-to-talk shows no released cue [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      expect(legacyArmed()).toBe(true);

      fireEvent.contextMenu(micButton());
      acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
      fireEvent.click(screen.getByTestId('profile-chat-mic-mode-ptt'));
      await act(async () => { await flush(); });

      expect(getConversationState()).toBe('inactive');
      expect(cue()).toBeNull();
    },
  );

  // P8 (section 4): press-to-talk between two sentences, with a second press while the first waits for the stop to settle.
  it('P8 a second press while the first waits for the stopped speech cancels the wait', async () => {
    await mountDm(false, false);
    expect(getConversationState()).toBe('inactive');
    agentSpeaks(AGENT_ID);
    sentenceEnds(AGENT_ID);
    expect(muted()).toBe(true);

    pressMic();
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    pressMic();
    await advance(500);

    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      scopedArms: scopedArms(),
      startListening: mocks.startListening.mock.calls.length,
    }).toEqual({ stops: 1, scopedArms: 0, startListening: 0 });
  });

  // P9 (section 4): press-to-talk in a group call while a peer's reply plays.
  it('P9 a press while a group call speaks ends the batch and stops the speech, and the capture starts after it', async () => {
    groupReplies = [{ agent_id: PEER_ID, callsign: 'Peer', text: 'Peer reply.' }];
    mocks.speakMeetingReplies.mockImplementation((replies: GroupReply[], hooks: MeetingHooks) => {
      meeting.speaking = PEER_ID;
      hooks.onUtteranceStart(replies[0]);
    });
    await mountGroupCall();
    expect(getConversationState()).toBe('inactive');

    sendTyped('Crew report');
    await act(async () => { await flush(); });
    expect(mocks.speakMeetingReplies).toHaveBeenCalledTimes(1);
    const [, hooks] = mocks.speakMeetingReplies.mock.calls[0] as [GroupReply[], MeetingHooks];
    expect(hooks.shouldContinue()).toBe(true);
    expect(useStore.getState().typingAgent).toEqual({
      threadId: GROUP,
      agentId: PEER_ID,
      callsign: 'Peer',
      verb: 'speaking',
    });
    agentSpeaks(PEER_ID);
    expect(muted()).toBe(false);

    pressMic();
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      continues: hooks.shouldContinue(),
      typingAgent: useStore.getState().typingAgent,
    }).toEqual({ stops: 1, continues: false, typingAgent: null });

    await advance(1);
    expect(scopedArms()).toBe(1);
  });

  // P10 (section 4): a speech-worker failure cancelled the open mic's capture; the controller's state is unchanged and no worker is loaded.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'P10 a press after a speech-worker failure restarts the open mic: no second capture, one chat POST [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      expect(legacyArms()).toBe(1);

      act(() => { stt.failWorker(); });
      await act(async () => { await flush(); });
      expect({
        state: getConversationState(),
        armed: legacyArmed(),
        arms: legacyArms(),
        status: getTransformersSttStatus().state,
      }).toEqual({ state: 'listening', armed: false, arms: 1, status: 'error' });

      pressMic();
      await act(async () => { await flush(); });
      expect({
        arms: legacyArms(),
        armed: legacyArmed(),
        scopedArms: scopedArms(),
        status: getTransformersSttStatus().state,
      }).toEqual({ arms: 2, armed: true, scopedArms: 0, status: 'loading' });

      await act(async () => { await flush(); });
      expect(legacyArms()).toBe(2);

      await captainSays('After the failure.');
      await advance(1000);
      expect(chatPosts().map((body) => body.message)).toEqual(['After the failure.']);
    },
  );

  // P11 (section 4): press-to-talk with a press capture listening when the Captain picks Conversation.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'P11 picking Conversation while a press capture listens ends it: one utterance, one chat POST [%s]',
    async (_kind, call) => {
      await mountDm(false, call);
      expect(getConversationState()).toBe('inactive');
      expect(legacyArmed()).toBe(false);

      pressMic();
      await advance(1);
      expect({ scopedArms: scopedArms(), scopedArmed: scopedArmed() }).toEqual({ scopedArms: 1, scopedArmed: true });

      fireEvent.contextMenu(micButton());
      fireEvent.click(screen.getByTestId('profile-chat-mic-mode-conversation'));
      await act(async () => { await flush(); });
      expect({
        state: getConversationState(),
        legacyArmed: legacyArmed(),
        scopedArmed: scopedArmed(),
      }).toEqual({ state: 'listening', legacyArmed: true, scopedArmed: false });

      await captainSays('One utterance.');
      await advance(1000);
      expect(chatPosts().map((body) => body.message)).toEqual(['One utterance.']);
    },
  );

  // P12 (section 4): press-to-talk between two sentences; a reply starts 100 ms after the press, while it waits for the stop to settle.
  it('P12 speech that starts while a press waits for the stop is stopped too, and the capture starts after it', async () => {
    await mountDm(false, false);
    expect(getConversationState()).toBe('inactive');
    agentSpeaks(AGENT_ID);
    sentenceEnds(AGENT_ID);
    expect(muted()).toBe(true);
    expect(speech.isPlaying()).toBe(false);

    pressMic();
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);

    await advance(100);
    agentSpeaks(AGENT_ID);
    expect(speech.isPlaying()).toBe(true);

    await act(async () => { await flush(); });
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      playing: speech.isPlaying(),
      scopedArms: scopedArms(),
    }).toEqual({ stops: 2, playing: false, scopedArms: 0 });

    await advance(1);
    expect(scopedArms()).toBe(1);

    await captainSays('One utterance.');
    await advance(1000);
    expect(chatPosts().map((body) => body.message)).toEqual(['One utterance.']);
  });

  // P13 (section 4): the controller released the open mic after a turn (release time 1000 ms), and a press-to-talk lease is held elsewhere.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'P13 a press while another holder has the microphone keeps the cue, and the press after its release arms the open mic [%s]',
    async (_kind, call) => {
      useSettingsStore.setState({
        snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
      });
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      expect(legacyArms()).toBe(1);

      await captainSays('One turn.');
      await advanceUntilInactive();
      expect(getConversationState()).toBe('inactive');
      expect(cue()?.textContent).toBe(CUE_TEXT);
      const lease = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
      expect(lease).not.toBeNull();

      pressMic();
      await act(async () => { await flush(); });
      expect({
        state: getConversationState(),
        cue: cue()?.textContent ?? null,
        arms: legacyArms(),
        scopedArms: scopedArms(),
      }).toEqual({ state: 'inactive', cue: CUE_TEXT, arms: 1, scopedArms: 0 });

      release(lease as Lease);
      await act(async () => { await flush(); });
      expect({ state: getConversationState(), cue: cue()?.textContent ?? null }).toEqual({ state: 'inactive', cue: CUE_TEXT });

      pressMic();
      await act(async () => { await flush(); });
      expect({
        state: getConversationState(),
        cue: cue()?.textContent ?? null,
        arms: legacyArms(),
        scopedArms: scopedArms(),
      }).toEqual({ state: 'listening', cue: null, arms: 2, scopedArms: 0 });
    },
  );

  // P14 (section 4): an ordinary chat whose open mic the controller released after a turn (release time 1000 ms); the Captain picks press-to-talk.
  it('P14 picking press-to-talk after a release clears the cue, and a press opens a press capture', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
    });
    await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);

    await captainSays('One turn.');
    await advanceUntilInactive();
    expect(getConversationState()).toBe('inactive');
    expect(cue()?.textContent).toBe(CUE_TEXT);
    expect(scopedArms()).toBe(0);

    fireEvent.contextMenu(micButton());
    fireEvent.click(screen.getByTestId('profile-chat-mic-mode-ptt'));
    await act(async () => { await flush(); });
    expect(cue()).toBeNull();

    pressMic();
    await advance(1);
    expect({
      scopedArms: scopedArms(),
      arms: legacyArms(),
      state: getConversationState(),
    }).toEqual({ scopedArms: 1, arms: 1, state: 'inactive' });
  });

  // P15 (section 4): a 1:1 call whose open mic the controller released after a turn (release time 1000 ms); call audio goes off.
  it('P15 turning call audio off after a release clears the cue', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
    });
    await mountDm(true, true);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);

    await captainSays('One turn.');
    await advanceUntilInactive();
    expect(getConversationState()).toBe('inactive');
    expect(cue()?.textContent).toBe(CUE_TEXT);

    act(() => { useStore.getState().setCallAudioEnabled(false); });
    await act(async () => { await flush(); });
    expect(cue()).toBeNull();
  });

  // P16 (section 4): agent A's open mic was released after a turn (release time 1000 ms), a press-to-talk lease is held elsewhere, and the view switches to agent B, whose mic mode is Conversation.
  it('P16 an agent switch leaves the released cue behind, and the next agent\'s queued arm lets a press open its own capture', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
    });
    const view = await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    expect(legacyArms()).toBe(1);

    await captainSays('One turn.');
    await advanceUntilInactive();
    expect(getConversationState()).toBe('inactive');
    expect(cue()?.textContent).toBe(CUE_TEXT);

    localStorage.setItem(PEER_MIC_KEY, 'conversation');
    const lease = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    expect(lease).not.toBeNull();
    const info = vi.spyOn(console, 'info').mockImplementation(() => undefined);
    try {
      await act(async () => {
        const state = useStore.getState();
        useStore.setState({
          activeProfileAgent: PEER_ID,
          chatThreads: new Map([...state.chatThreads, [PEER_DM, mkThread(PEER_DM, ['captain', PEER_ID])]]),
          threadIdByAgent: new Map([...state.threadIdByAgent, [PEER_ID, PEER_DM]]),
          threadMessages: new Map([...state.threadMessages, [PEER_DM, []]]),
        });
        view.rerender(<ProfileChatTab agentId={PEER_ID} threadId={PEER_DM} />);
        await flush();
      });
      expect(info.mock.calls.some((args) => String(args[0]) === `AD-760: mic mode conversation armed for agent ${PEER_ID}`)).toBe(true);
      expect({ state: getConversationState(), arms: legacyArms(), scopedArms: scopedArms() })
        .toEqual({ state: 'inactive', arms: 1, scopedArms: 0 });
      expect(cue()).toBeNull();

      pressMic();
      await advance(1);
      expect({ scopedArms: scopedArms(), arms: legacyArms(), state: getConversationState(), cue: cue()?.textContent ?? null })
        .toEqual({ scopedArms: 1, arms: 1, state: 'inactive', cue: null });
    } finally {
      info.mockRestore();
    }
  });
});

describe('BF-1025 S2b-1 the pause setting and the still-listening cue', () => {
  // W1: conversation mode in ordinary chat; the menu opened with nothing stored, then with stored values.
  it('W1 the menu offers the pause choices in conversation mode and checks the stored one', async () => {
    await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    toggleMicMenu();
    const group = screen.getByRole('group', { name: 'Pause before sending' });
    const items = within(group).getAllByRole('menuitemradio');
    expect(items.map((item) => item.textContent)).toEqual(['1 s', '1.5 s', '2 s', '2.5 s', '3 s']);
    expect(items.map((item) => item.getAttribute('aria-checked'))).toEqual(['false', 'true', 'false', 'false', 'false']);
    toggleMicMenu();
    for (const [stored, checked] of [['abc', '1500'], ['2500', '2500'], [' 2000', '1500']] as const) {
      localStorage.setItem(PAUSE_KEY, stored);
      toggleMicMenu();
      expect(screen.getByTestId(`profile-chat-pause-${checked}`).getAttribute('aria-checked'), stored).toBe('true');
      toggleMicMenu();
    }
  });

  // W2: an armed open mic; 3 s picked in the menu.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W2 picking 3 s stores it and the armed open mic asks the tap for 3000 without re-arming [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      expect(legacyArms()).toBe(1);
      expect(openMicTap().speechEndHangoverMs).toBe(1500);

      toggleMicMenu();
      fireEvent.click(screen.getByTestId('profile-chat-pause-3000'));
      expect(localStorage.getItem(PAUSE_KEY)).toBe('3000');
      expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
      expect(openMicTap().speechEndHangoverMs).toBe(3000);
      expect(legacyArms()).toBe(1);
      expect(getConversationState()).toBe('listening');
    },
  );

  // W3: a 300 ms pause between words, then a pause that runs past 700 ms; speech resumes after each.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W3 a pause shows Still listening... once it has run 700 ms, and resumed speech clears it [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      pauseChanges(true);
      await advance(300);
      pauseChanges(false);
      await advance(1000);
      expect(stillCue()).toBeNull();

      pauseChanges(true);
      await advance(699);
      expect(stillCue()).toBeNull();
      await advance(1);
      expect(stillCue()?.textContent).toBe(STILL_TEXT);
      pauseChanges(false);
      expect(stillCue()).toBeNull();
    },
  );

  // W4: a shown cue, then the tap's end of speech; a shown cue, then a stop of the voice-activity loop.
  it('W4 the end of speech and a loop stop clear the cue', async () => {
    await mountDm(true, false);
    for (const end of ['speech end', 'loop stop'] as const) {
      pauseChanges(true);
      await advance(700);
      expect(stillCue(), end).not.toBeNull();
      act(() => {
        if (end === 'speech end') openMicTap().onSpeechEnd?.(Date.now());
        else openMicTap().onLoopStopped?.();
      });
      expect(stillCue(), end).toBeNull();
    }
  });

  // W5: a shown cue in ordinary chat while the agent's speech plays, then after it stops.
  it('W5 the cue is not shown while the agent speaks', async () => {
    await mountDm(true, false);
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).not.toBeNull();
    agentSpeaks(AGENT_ID);
    expect(stillCue()).toBeNull();
    act(() => { speech.stop(); });
    expect(stillCue()).not.toBeNull();
  });

  // W6: a shown cue when press-to-talk is picked in the mic-mode menu.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W6 picking press-to-talk clears the cue, and the menu then offers no pauses [%s]',
    async (_kind, call) => {
      await mountDm(true, call);
      pauseChanges(true);
      await advance(700);
      expect(stillCue()).not.toBeNull();

      toggleMicMenu();
      fireEvent.click(screen.getByTestId('profile-chat-mic-mode-ptt'));
      await act(async () => { await flush(); });
      expect(getConversationState()).toBe('inactive');
      expect(stillCue()).toBeNull();

      toggleMicMenu();
      expect(screen.getByTestId('profile-chat-mic-mode-menu')).not.toBeNull();
      expect(screen.queryByRole('group', { name: 'Pause before sending' })).toBeNull();
    },
  );

  // W7: release time 1000 ms; one turn, then a shown cue when the controller releases the open mic.
  it.each([['ordinary chat', false], ['call', true]] as Array<[string, boolean]>)(
    'W7 the controller releasing the open mic clears the cue [%s]',
    async (_kind, call) => {
      useSettingsStore.setState({
        snapshot: { config: { cognitive: { conversation_silence_timeout_ms: 1000 } } } as unknown as ConfigSnapshot,
      });
      await mountDm(true, call);
      expect(getConversationState()).toBe('listening');
      await captainSays('One turn.');
      expect(getConversationState()).not.toBe('inactive');
      pauseChanges(true);
      await advance(700);
      expect(stillCue()).not.toBeNull();

      await advanceUntilInactive();
      expect(getConversationState()).toBe('inactive');
      expect(cue()?.textContent).toBe(CUE_TEXT);
      expect(stillCue()).toBeNull();
    },
  );

  // W8: an armed open mic in ordinary chat; the browser refuses to store the pause; 3 s picked; the menu closed and opened again.
  it('W8 a pick the browser refuses to store keeps the menu open, the stored pick checked, and says so', async () => {
    await mountDm(true, false);
    expect(getConversationState()).toBe('listening');
    expect(openMicTap().speechEndHangoverMs).toBe(1500);
    const storeItem = Storage.prototype.setItem;
    const refuse = vi.spyOn(Storage.prototype, 'setItem').mockImplementation((key: string, value: string) => {
      if (key === PAUSE_KEY) throw new Error('quota');
      storeItem.call(localStorage, key, value);
    });
    try {
      toggleMicMenu();
      fireEvent.click(screen.getByTestId('profile-chat-pause-3000'));
      const menu = screen.getByTestId('profile-chat-mic-mode-menu');
      expect(within(menu).getByRole('alert').textContent).toBe(SAVE_FAILED_TEXT);
      expect(screen.getByTestId('profile-chat-pause-1500').getAttribute('aria-checked')).toBe('true');
      expect(screen.getByTestId('profile-chat-pause-3000').getAttribute('aria-checked')).toBe('false');
      expect(localStorage.getItem(PAUSE_KEY)).toBeNull();
      expect(openMicTap().speechEndHangoverMs).toBe(1500);
      expect(legacyArms()).toBe(1);
    } finally {
      refuse.mockRestore();
    }
    toggleMicMenu();
    expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
    toggleMicMenu();
    expect(screen.getByTestId('profile-chat-mic-mode-menu')).not.toBeNull();
    expect(screen.queryByTestId('profile-chat-pause-save-failed')).toBeNull();
  });

  // W9: a live group call of the lead and a peer in conversation mode; a typed message whose reply batch the meeting voice speaks as the peer, then the batch ends.
  it('W9 in a group call the cue is not shown while a crew member speaks', async () => {
    groupReplies = [{ agent_id: PEER_ID, callsign: 'Peer', text: 'Peer reply.' }];
    mocks.speakMeetingReplies.mockImplementation((replies: GroupReply[], hooks: MeetingHooks) => {
      meeting.speaking = PEER_ID;
      hooks.onUtteranceStart(replies[0]);
    });
    seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
    await act(async () => { await flush(); });
    expect(screen.queryByTestId('meeting-view-stub')).not.toBeNull();
    expect(getConversationState()).toBe('listening');

    sendTyped('Crew report');
    await act(async () => { await flush(); });
    expect(mocks.speakMeetingReplies).toHaveBeenCalledTimes(1);
    expect((mocks.speakMeetingReplies.mock.calls[0][0] as GroupReply[]).map((reply) => reply.agent_id)).toEqual([PEER_ID]);
    expect(meeting.speaking).toBe(PEER_ID);
    pauseChanges(true);
    await advance(700);
    expect(stillCue()).toBeNull();

    meeting.speaking = null;
    pauseChanges(true);
    await advance(700);
    expect(stillCue()?.textContent).toBe(STILL_TEXT);
  });
});

/** About -20 dBFS: over the default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
/** About -60 dBFS: under the floor. */
const QUIET = new Float32Array(480).fill(0.001);
/** The console.info lines of the B and G cases; each of their describes spies on it (`spyOnInfo`). */
let logged: string[] = [];

/** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
function voiceFrames(count: number, frame: Float32Array, score: number): void {
  act(() => {
    for (let i = 0; i < count; i += 1) {
      for (const handler of [...pcm.handlers]) handler.onFrame?.(frame, 16000, score);
    }
  });
}

const bargeInLines = (): string[] => logged.filter((line) => line.startsWith('BF-1025 barge-in '));

/** A live group call of the lead and a peer, in conversation mode; startup settled. */
async function mountGroupCallConversation(): Promise<void> {
  seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true, conversation: true });
  await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
  await act(async () => { await flush(); });
}

function spyOnInfo(): void {
  logged = [];
  vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => { logged.push(String(args[0])); });
}

describe('BF-1025 S2b-2 barge-in in a 1:1 call', () => {
  beforeEach(spyOnInfo);

  afterEach(() => {
    vi.mocked(console.info).mockRestore();
  });

  // B1: a 1:1 call in conversation mode; the agent's reply plays and the Captain's utterance has begun.
  it('B1 speaking over the reply in a 1:1 call stops it at once, restarts no capture, and sends his words at once', async () => {
    await mountDm(true, true);
    expect(getConversationState()).toBe('listening');
    const taps = pcm.handlers.size;
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(pcm.handlers.size).toBe(taps + 1);
    heard('Ezri, wait.');

    voiceFrames(8, LOUD, 0.95);
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      muted: muted(),
      taps: pcm.handlers.size,
      arms: legacyArms(),
      disarms: legacyDisarms(),
      jobs: legacyJobs(),
    }).toEqual({ stops: 1, muted: false, taps, arms: 1, disarms: 0, jobs: 1 });
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=call outcome=fired frames=8 /);

    await transcribe();
    expect(chatPosts().map((body) => body.message)).toEqual(['Ezri, wait.']);
  });

  // B2: a 1:1 call; frames over the onset score but under the -45 dB floor while the reply plays; then the reply ends.
  it('B2 speech under the floor does not stop the reply, and the reply\'s end logs a missed episode', async () => {
    await mountDm(true, true);
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    voiceFrames(20, QUIET, 0.99);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    expect(muted()).toBe(true);
    expect(bargeInLines()).toEqual([]);

    act(() => { speech.stop(); });
    expect(muted()).toBe(false);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=call outcome=missed frames=20 frames_over_floor=0 /);
  });

  // B3: a 1:1 call between two sentences of the reply, where no 'end' follows a stop (R25); the Captain speaks.
  it('B3 a barge-in between two sentences opens the echo gate at once, and his words go', async () => {
    await mountDm(true, true);
    agentSpeaks(AGENT_ID);
    sentenceEnds(AGENT_ID);
    expect(muted()).toBe(true);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    expect(muted()).toBe(false);
    await captainSays('Wait.');
    expect(chatPosts().map((body) => body.message)).toEqual(['Wait.']);
  });

  // B4: a 1:1 call; after a barge-in the next reply starts while the Captain is still speaking.
  it('B4 a reply that starts after a barge-in is listened to again and stopped again', async () => {
    await mountDm(true, true);
    agentSpeaks(AGENT_ID);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    expect(muted()).toBe(false);
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(2);
    expect(bargeInLines().filter((line) => line.includes(' outcome=fired '))).toHaveLength(2);
  });

  // B5: cognitive.conversation_barge_in_enabled false in the config snapshot; a 1:1 call; the reply plays, then ends.
  it('B5 with barge-in off in the config, speech over the reply stops nothing and no detector listens', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_barge_in_enabled: false } } } as unknown as ConfigSnapshot,
    });
    await mountDm(true, true);
    const taps = pcm.handlers.size;
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(pcm.handlers.size).toBe(taps);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    act(() => { speech.stop(); });
    expect(bargeInLines()).toEqual([]);
  });

  // B6: a group call of the lead and a peer in conversation mode; the lead's speech plays with no crew reply speaking, then ends.
  it('B6 in a group call the lead\'s speech with no crew reply speaking attaches no detector: speech over it stops nothing', async () => {
    await mountGroupCallConversation();
    expect(getConversationState()).toBe('listening');
    const taps = pcm.handlers.size;
    agentSpeaks(AGENT_ID);
    expect(pcm.handlers.size).toBe(taps);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).not.toHaveBeenCalled();
    act(() => { speech.stop(); });
    expect(bargeInLines()).toEqual([]);
  });

  // B7: a 1:1 call in press-to-talk while the reply plays; the Captain picks Conversation mode mid-reply.
  it('B7 an open mic armed while the reply plays listens for barge-in', async () => {
    await mountDm(false, true);
    expect(getConversationState()).toBe('inactive');
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    toggleMicMenu();
    fireEvent.click(screen.getByTestId('profile-chat-mic-mode-conversation'));
    await act(async () => { await flush(); });
    expect(getConversationState()).toBe('listening');
    expect(muted()).toBe(true);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
  });

  // B8: an ordinary 1:1 chat in conversation mode; one turn and its reply (TTS off, so the reply completes at once).
  it.each([['unset', 1], ['false', 0]] as Array<[string, number]>)(
    'B8 the ordinary chat open mic reads conversation_barge_in_enabled at the arm: a reply logs a chat episode unless it is false [%s]',
    async (setting, episodes) => {
      useSettingsStore.setState({
        snapshot: {
          config: { cognitive: setting === 'false' ? { conversation_barge_in_enabled: false } : {} },
        } as unknown as ConfigSnapshot,
      });
      await mountDm(true, false);
      expect(getConversationState()).toBe('listening');
      await captainSays('Hello.');
      await advance(1000);
      expect(chatPosts().map((body) => body.message)).toEqual(['Hello.']);
      expect(getConversationState()).toBe('silence_pending');
      const chatLines = bargeInLines()
        .filter((line) => line.startsWith('BF-1025 barge-in path=chat outcome=missed frames=0 '));
      expect(chatLines).toHaveLength(episodes);
    },
  );
});

describe('BF-1025 S2b-4 barge-in in a group call', () => {
  const FIRST: GroupReply = { agent_id: PEER_ID, callsign: 'Peer', text: 'First reply.' };
  const SECOND: GroupReply = { agent_id: AGENT_ID, callsign: 'Host', text: 'Second reply.' };

  /** The agent replies the group thread shows, sorted. */
  const shownReplies = (): string[] => (useStore.getState().threadMessages.get(GROUP) ?? [])
    .filter((message) => message.role === 'agent')
    .map((message) => message.text)
    .sort();

  /** The texts the meeting voice has asked to speak, in order. */
  const spokenTexts = (): string[] => mocks.speakResponse.mock.calls.map((call) => String(call[0]));

  const groupPosts = (): unknown[] => postsTo(`/api/threads/${GROUP}/messages`).map((body) => body.body);

  /** A group call in conversation mode with the real meeting voice; a typed message's two-reply batch starts with the
   *  peer speaking. Returns the tap count before the batch. */
  async function groupBatchPlays(): Promise<number> {
    meeting.real = true;
    mocks.speakResponse.mockImplementation((_text: string, _profile: unknown, agentId: string) => speech.start(agentId));
    groupReplies = [FIRST, SECOND];
    await mountGroupCallConversation();
    expect(getConversationState()).toBe('listening');
    const taps = pcm.handlers.size;
    sendTyped('Crew report');
    await act(async () => { await flush(); });
    await act(async () => { await flush(); });
    expect({ spoken: spokenTexts(), playing: speech.isPlaying(), shown: shownReplies() })
      .toEqual({ spoken: ['First reply.'], playing: true, shown: [] });
    return taps;
  }

  beforeEach(spyOnInfo);

  afterEach(() => {
    vi.mocked(console.info).mockRestore();
  });

  // G1: a group call in conversation mode; the peer speaks the first of two replies and the Captain's utterance has begun.
  it('G1 speaking over a crew reply in a group call stops it at once, speaks no later reply, shows both as text and sends his words', async () => {
    const taps = await groupBatchPlays();
    expect(pcm.handlers.size).toBe(taps + 1);
    expect(useStore.getState().typingAgent).toEqual({ threadId: GROUP, agentId: PEER_ID, callsign: 'Peer', verb: 'speaking' });
    heard('Wait, everyone.');

    voiceFrames(8, LOUD, 0.95);
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      taps: pcm.handlers.size,
      typingAgent: useStore.getState().typingAgent,
      shown: shownReplies(),
      arms: legacyArms(),
      disarms: legacyDisarms(),
      jobs: legacyJobs(),
    }).toEqual({ stops: 1, taps, typingAgent: null, shown: ['First reply.', 'Second reply.'], arms: 1, disarms: 0, jobs: 1 });
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=group outcome=fired frames=8 /);

    groupReplies = [{ agent_id: AGENT_ID, callsign: 'Host', text: 'Host answer.' }];
    await transcribe();
    await act(async () => { await flush(); });
    expect(groupPosts()).toEqual(['Crew report', 'Wait, everyone.']);
    expect(spokenTexts()).toEqual(['First reply.', 'Host answer.']);
  });

  // G2: cognitive.conversation_barge_in_enabled false in the config snapshot; a group call's crew reply plays.
  it('G2 with barge-in off in the config, speech over a crew reply stops nothing and no detector listens', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_barge_in_enabled: false } } } as unknown as ConfigSnapshot,
    });
    const taps = await groupBatchPlays();
    expect(pcm.handlers.size).toBe(taps);
    voiceFrames(8, LOUD, 0.95);
    expect({ stops: mocks.stopSpeaking.mock.calls.length, playing: speech.isPlaying(), lines: bargeInLines() })
      .toEqual({ stops: 0, playing: true, lines: [] });
  });

  // G3: a crew reply plays; the Captain types a second message whose answer is held; he speaks over the reply; then the answer arrives.
  it('G3 an answer to a message sent before a barge-in that arrives after it is shown as text and not spoken', async () => {
    await groupBatchPlays();
    const answer = vi.mocked(global.fetch).getMockImplementation();
    const held: Array<() => void> = [];
    vi.mocked(global.fetch).mockImplementation((input, init) => {
      const reply = answer!(input, init);
      if (String(input) !== `/api/threads/${GROUP}/messages` || init?.method !== 'POST') return reply;
      return new Promise<Response>((resolve) => { held.push(() => { void reply.then(resolve); }); });
    });
    groupReplies = [{ agent_id: PEER_ID, callsign: 'Peer', text: 'Late reply.' }];
    sendTyped('One more thing');
    await act(async () => { await flush(); });
    expect(held).toHaveLength(1);

    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    await act(async () => { held[0](); await flush(); });
    await act(async () => { await flush(); });
    expect({ spoken: spokenTexts(), shown: shownReplies() })
      .toEqual({ spoken: ['First reply.'], shown: ['First reply.', 'Late reply.', 'Second reply.'] });
  });

  // G4: the peer's reply is between two sentences, where no 'end' follows a stop (BF-918's R32); the Captain speaks.
  it('G4 a barge-in between two sentences of a crew reply clears the speaker at once, and his words go', async () => {
    const taps = await groupBatchPlays();
    sentenceEnds(PEER_ID);
    expect(speech.isPlaying()).toBe(false);
    expect(pcm.handlers.size).toBe(taps + 1);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    await captainSays('Hold on.');
    expect(groupPosts()).toEqual(['Crew report', 'Hold on.']);
  });

  // G5: a 1:1 call in conversation mode; the thread shows a beat and the agent's reply plays; the Captain speaks over it.
  it('G5 a barge-in in a 1:1 call ends no crew batch and leaves the thread\'s beat', async () => {
    await mountDm(true, true);
    const beat = { threadId: DM, agentId: AGENT_ID, callsign: 'Host', verb: 'thinking' as const };
    act(() => { useStore.getState().setTypingAgent(beat); });
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(useStore.getState().typingAgent).toEqual(beat);
    voiceFrames(8, LOUD, 0.95);
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      batchStops: mocks.stopMeetingReplies.mock.calls.length,
      typingAgent: useStore.getState().typingAgent,
    }).toEqual({ stops: 1, batchStops: 0, typingAgent: beat });
  });

  // G6: a group call in conversation mode; the peer's reply is between two sentences (R32); the Captain presses, then speaks.
  it('G6 a press between two sentences of a crew reply clears the speaker, and his words go after the press', async () => {
    const taps = await groupBatchPlays();
    sentenceEnds(PEER_ID);
    expect(pcm.handlers.size).toBe(taps + 1);
    pressMic();
    await advance(500);
    await captainSays('Hold on.');
    expect(groupPosts()).toEqual(['Crew report', 'Hold on.']);
  });
});
