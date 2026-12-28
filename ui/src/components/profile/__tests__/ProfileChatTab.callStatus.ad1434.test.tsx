/** AD-1434 (#2261): the call status across the seam. Real ProfileChatTab, conversation controller and MeetingView;
 *  doubles at the edges only: the network, the speech-to-text and voice-activity taps, speech output, and the avatar,
 *  which shows the status it is given. The harness is ProfileChatTab.bf1088.test.tsx's. */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  speech: new Set<(event: any) => void>(),
  taps: new Set<any>(), // BF-1148: the voice-activity handlers
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  stopSpeaking: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: (listener: (event: any) => void) => {
    hardware.speech.add(listener);
    return () => { hardware.speech.delete(listener); };
  },
  prewarmTts: vi.fn(),
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true, startListening: vi.fn(), stopListening: vi.fn(),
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
  subscribePcm: (tap: any) => {
    hardware.taps.add(tap);
    return () => { hardware.taps.delete(tap); };
  },
}));
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: vi.fn(), speakingAgentId: null }),
}));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
  getCameraStream: () => null,
}));
vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div>{children}</div>,
  useFrame: () => {},
  useThree: (sel: any) => sel({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => <div data-testid={`crew-vrm-${props.agentId}`} data-status={props.callStatus ?? 'none'} />,
}));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => <aside /> }));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import { getConversationState, _resetConversationControllerForTests } from '../../../audio/conversationController';
import { startListening } from '../../../audio/speechInput';
import { publishSpeechMicStatus } from '../../../audio/speechMicDevice';
import { noteSpeechEvent } from '../../../audio/speechPlaying';
import {
  setTransformersSttStatus, _resetTransformersSttStatus, type TransformersSttStatus,
} from '../../../audio/transformersSttStatus';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const HOST = 'audio-host';
const PEER = 'audio-peer';
const CHAT = `/api/agent/${HOST}/chat`;

interface Held {
  resolve: (value: Response) => void;
  reject: (reason: Error) => void;
}
/** One entry per Captain turn posted, in order; a case answers each. */
let held: Held[] = [];
/** Requests section 4 of the contract does not name, as `METHOD url`. */
let unmatched: string[] = [];
/** The status the real speech-to-text module publishes once its worker has loaded. */
const STT_READY: TransformersSttStatus = { state: 'ready', model: 'test/model' };

function response(body: unknown, status = 200): Response {
  return { ok: status < 400, status, json: () => Promise.resolve(body) } as Response;
}

function hold(): Promise<Response> {
  return new Promise<Response>((resolve, reject) => { held.push({ resolve, reject }); });
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const request = `${init?.method ?? 'GET'} ${String(input)}`;
    if (request === 'GET /api/voice/health') {
      return Promise.resolve(response({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true }));
    }
    if (request === 'GET /api/config') return Promise.resolve(response({}));
    if (request === 'GET /api/threads/dm') return Promise.resolve(response({ detail: 'not found' }, 404));
    if (request === `GET /api/agent/${HOST}/chat/history`) return Promise.resolve(response({ memories: [] }));
    if (request === `GET /api/agent/${HOST}/profile` || request === `GET /api/agent/${PEER}/profile`) {
      return Promise.resolve(response({
        voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 }, appearance: { vrm_url: 'Host.vrm' },
      }));
    }
    if (request === 'GET /api/threads/dm/messages?limit=200') {
      return Promise.resolve(response({ thread_id: 'dm', messages: [] }));
    }
    if (request === 'POST /api/threads/dm/messages') return hold();
    if (request === `POST ${CHAT}`) {
      const body = JSON.parse(String(init?.body ?? '{}')) as { system_trigger?: boolean };
      return body.system_trigger ? Promise.resolve(response({ response: 'Greeting.' })) : hold();
    }
    unmatched.push(request);
    return Promise.resolve(response({}));
  }));
}

function posts(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>)
    .filter((body) => body.system_trigger !== true);
}

const said = (): unknown[] => posts(CHAT).map((body) => body.message);

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as unknown as Agent;
}

function setMeeting(active: boolean): void {
  const current = useStore.getState().chatThreads.get('dm')!;
  useStore.getState().setChatThread({ ...current, metadata: { ...(current.metadata ?? {}), meeting_active: active } });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}
async function settleUp(run: () => void): Promise<void> {
  await act(async () => { run(); await flush(); });
}
async function advance(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}
async function captainSays(text: string): Promise<void> {
  await settleUp(() => { for (const listener of [...hardware.transcripts]) listener(text); });
}
async function answer(index: number, value: Response): Promise<void> {
  await settleUp(() => { held[index]!.resolve(value); });
}
async function speech(type: 'start' | 'end', agentId?: string): Promise<void> {
  await settleUp(() => {
    noteSpeechEvent({ type }); // BF-1148: as the real voice.ts does, before its listeners
    for (const listener of [...hardware.speech]) listener({ type, agent_id: agentId, utterance: { text: 'x', rate: 1 } });
  });
}

const slot = (): HTMLElement => screen.getByTestId(`avatar-slot-${HOST}`);

/** The tile and the avatar show the same status, and the tile these words. */
function expectStatus(kind: string, words: string): void {
  expect(slot().getAttribute('data-call-status')).toBe(kind);
  expect(screen.getByTestId(`crew-vrm-${HOST}`).getAttribute('data-status')).toBe(kind);
  expect(screen.getByTestId(`call-status-text-${HOST}`).textContent).toBe(words);
}

/** A live call with its open mic listening, or in press-to-talk. Every request a case leaves unanswered is answered at
 *  the end, and then none may have been one the fixture does not know. */
async function inCall(
  participants: string[], body: () => Promise<void>, micMode: 'conversation' | 'ptt' = 'conversation',
): Promise<void> {
  const thread: AD791aChatThreadView = {
    id: 'dm', title: 'dm', participants, created_at: 1, last_active_at: 1,
    metadata: { ...(participants.length === 2 ? { is_default: true } : {}), meeting_active: true },
  };
  localStorage.setItem(`hxi_chat_tts_${HOST}`, '0');
  localStorage.setItem(`hxi_chat_mic_mode_${HOST}`, micMode);
  useStore.setState({
    activeProfileAgent: HOST, activeProfileThreadId: null,
    agents: new Map([[HOST, agent(HOST, 'Host')], [PEER, agent(PEER, 'Peer')]]),
    agentConversations: new Map(), threadIdByAgent: new Map([[HOST, 'dm']]),
    chatThreads: new Map([['dm', thread]]), threadMessages: new Map([['dm', []]]),
    callAudioEnabled: true, meetingChatVisible: true, typingAgent: null, voiceEnabled: false,
  });
  try {
    await act(async () => { render(<ProfileChatTab agentId={HOST} threadId="dm" />); await flush(); });
    if (micMode === 'conversation') await waitFor(() => expect(getConversationState()).toBe('listening'));
    await waitFor(() => expect(screen.getByTestId(`crew-vrm-${HOST}`)).toBeTruthy());
    await body();
  } finally {
    await settleUp(() => { for (const request of held) request.resolve(response({ response: 'Late.' })); });
  }
  expect(unmatched, 'every request is one the contract names').toEqual([]);
}
const ONE_TO_ONE = ['captain', HOST];

beforeEach(() => {
  held = [];
  unmatched = [];
  hardware.transcripts.clear();
  hardware.speech.clear();
  hardware.taps.clear();
  resetMicArbiter();
  _resetConversationControllerForTests();
  localStorage.clear();
  installNetwork();
  publishSpeechMicStatus({ state: 'open', label: 'Mic', missingChoice: null });
  setTransformersSttStatus(STT_READY);
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
  }
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  _resetTransformersSttStatus();
  publishSpeechMicStatus({ state: 'off' });
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  useStore.setState({
    activeProfileAgent: null, agents: new Map(), agentConversations: new Map(), threadIdByAgent: new Map(),
    chatThreads: new Map(), threadMessages: new Map(), typingAgent: null,
  });
});

describe('AD-1434 the call status in a 1:1 call', () => {
  it('P1 a spoken turn is heard, thinking, still thinking, spoken, then listening', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      await captainSays('one');
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
      await advance(2100);
      expectStatus('thinking', 'Thinking\u2026');
      await advance(8000);
      expectStatus('still_thinking', 'Still thinking\u2026');
      await answer(0, response({ response: 'First answer.' }));
      expectStatus('idle', '');
      await speech('start', HOST);
      expectStatus('speaking', '');
      expect(slot().getAttribute('data-speaking')).toBe('true');
      await speech('end', HOST);
      expectStatus('listening', 'Listening');
    });
  });

  it('P2 a reply in parentheses that is a reply is not a failure', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      expect(said()).toEqual(['one']);
      await answer(0, response({ response: '(smiles) Hello.' }));
      expectStatus('idle', '');
      await advance(2100);
      expectStatus('listening', 'Listening');
    });
  });

  it.each([
    ['network', null],
    ['refusal', response({ detail: 'crew_scope_token_unavailable' }, 403)],
    ['empty', response({ response: '' })],
    ['blank', response({ response: ' \n ' })],
    ['placeholder', response({ response: '(no reply \u2014 agent did not respond to intent)' })],
  ] as Array<[string, Response | null]>)('P3-%s a failed turn says so until the next one', async (_id, value) => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      expect(said()).toEqual(['one']);
      if (value === null) await settleUp(() => { held[0]!.reject(new TypeError('network')); });
      else await answer(0, value);
      expectStatus('failed', 'No reply came');
      await captainSays('two');
      expect(said()).toEqual(['one', 'two']);
      expectStatus('heard', '\u201ctwo\u201d');
    });
  });

  it('P4 held speech keeps its line while she thinks, and is heard when it is sent', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      await advance(2100);
      await captainSays('two');
      expect(said()).toEqual(['one']);
      expect(screen.getByTestId('bf1088-held-utterance').textContent).toContain('"two"');
      expectStatus('thinking', 'Thinking\u2026');
      await answer(0, response({ response: 'First answer.' }));
      for (let i = 0; i < 40 && said().length < 2; i += 1) await advance(250);
      expect(said()).toEqual(['one', 'two']);
      expectStatus('heard', '\u201ctwo\u201d');
      expect(screen.queryByTestId('bf1088-held-utterance')).toBeNull();
    });
  });

  it('P5 leaving the call drops the status, and coming back does not claim the old turn', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
      await settleUp(() => { setMeeting(false); });
      expect(screen.queryByTestId(`avatar-slot-${HOST}`)).toBeNull();
      await settleUp(() => { setMeeting(true); });
      await waitFor(() => expect(screen.getByTestId(`crew-vrm-${HOST}`)).toBeTruthy());
      expectStatus('idle', '');
      await answer(0, response({ response: 'First answer.' }));
      await waitFor(() => expect(getConversationState()).toBe('listening'));
      expectStatus('listening', 'Listening');
    });
  });

  it('P6 a typed message goes straight to thinking', async () => {
    await inCall(ONE_TO_ONE, async () => {
      const input = screen.getByPlaceholderText('Message...');
      await settleUp(() => { fireEvent.change(input, { target: { value: 'typed' } }); });
      await settleUp(() => { fireEvent.keyDown(input, { key: 'Enter' }); });
      expect(said()).toEqual(['typed']);
      expectStatus('thinking', 'Thinking\u2026');
    });
  });

  it('P7 speech that names nobody is neither her voice nor listening', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      await speech('start');
      expectStatus('idle', '');
      await speech('end');
      expectStatus('listening', 'Listening');
    });
  });

  it('P8 it does not say listening while the microphone is not open', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      await settleUp(() => { publishSpeechMicStatus({ state: 'off' }); });
      expectStatus('idle', '');
    });
  });

  it('P9 a group call keeps its thinking line and claims nothing on a tile', async () => {
    await inCall(['captain', HOST, PEER], async () => {
      await captainSays('one');
      expect(posts('/api/threads/dm/messages').map((body) => body.body)).toEqual(['one']);
      expect(slot().getAttribute('data-call-status')).toBe('idle');
      expect(screen.queryByTestId(`call-status-${HOST}`)).toBeNull();
      expect(screen.getByTestId('typing-indicator').getAttribute('aria-label')).toBe('The crew is thinking');
      expect(screen.getByTestId(`crew-vrm-${HOST}`).getAttribute('data-status'), 'a rest pose (V6)').toBe('idle');
    });
  });

  it('P10 it does not say listening while the open mic has lost its capture', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      for (const lost of [
        { state: 'idle' }, { state: 'error', model: 'test/model', failure: 'worker-failed' },
      ] as const) {
        await settleUp(() => { setTransformersSttStatus(lost); });
        expect(getConversationState(), 'premise: the open mic is still armed').toBe('listening');
        expectStatus('idle', '');
        await settleUp(() => { setTransformersSttStatus(STT_READY); });
        expectStatus('listening', 'Listening');
      }
    });
  });

  it('P11 a press-to-talk does not say listening, and its recognized words are heard', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('idle', '');
      await settleUp(() => { fireEvent.click(screen.getByLabelText('Voice input')); });
      expect(screen.getByLabelText('Stop listening'), 'premise: the press is pending').toBeTruthy();
      expectStatus('idle', '');
      await settleUp(() => { vi.mocked(startListening).mock.lastCall![0]('one'); });
      await advance(150);
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
    }, 'ptt');
  });

  it('P12 it does not say listening while any speech plays; words begun before a peer\'s speech are sent after it, words within it are not', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await speech('start');
      expectStatus('idle', '');
      await captainSays('dropped');
      expect(said(), 'unnamed speech closes the echo gate').toEqual([]);
      await speech('end');
      expectStatus('listening', 'Listening');
      const mic = (tell: (tap: any) => void): Promise<void> => (
        settleUp(() => { for (const tap of [...hardware.taps]) tell(tap); }));
      // BF-1148 (#2034 F342): this case said Listening here, when words said then were taken.
      await speech('start', PEER);
      expectStatus('idle', '');
      await mic((tap) => tap.onSpeechStart?.()); // an utterance wholly inside her speech
      await mic((tap) => tap.onPauseChange?.(true));
      await mic((tap) => tap.onSpeechEnd?.());
      await captainSays('echo');
      expect(screen.queryByTestId('bf1088-held-utterance'), 'it is dropped, not held').toBeNull();
      await speech('end', PEER);
      expectStatus('listening', 'Listening');
      await mic((tap) => tap.onSpeechStart?.()); // he begins, and then she speaks
      await speech('start', PEER);
      expectStatus('idle', '');
      await mic((tap) => tap.onPauseChange?.(true));
      await mic((tap) => tap.onSpeechEnd?.());
      await captainSays('one');
      expect(said(), 'they wait for the end of her speech').toEqual([]);
      await speech('end', PEER);
      expectStatus('listening', 'Listening');
      for (let i = 0; i < 40 && said().length < 1; i += 1) await advance(250);
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
    });
  });

  it('P13 (BF-1148) speech that began before the call\'s view opened counts too', async () => {
    noteSpeechEvent({ type: 'start' });
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('idle', '');
      await speech('end', HOST);
      expectStatus('listening', 'Listening');
    });
  });
});
